#!/usr/bin/env python3
"""MechIntel Frontier Discovery Engine: public source scanner, deterministic classifier,
deduplicator, expiration tracker, and static site/RSS builder (stdlib-only, zero cost).
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import escape as esc
from html import unescape
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
FRONTIER_DIR = ROOT / "frontier"
BASE_URL = "https://chamanprakashkanth.github.io/Mechanical-Engineering-Market-Position-Dashboard"
USER_AGENT = "MechIntel-Frontier-Discovery/1.0 (+https://chamanprakashkanth.github.io/Mechanical-Engineering-Market-Position-Dashboard/frontier/)"
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid",
}
MAX_BYTES = 1_500_000


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def canonicalize_url(raw_url: str) -> str:
    if not raw_url or not isinstance(raw_url, str):
        return ""
    try:
        parsed = urlparse(raw_url.strip())
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return ""
    host = parsed.hostname.lower()
    if host.startswith("www."):
        host = host[4:]
    params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k.lower() not in TRACKING_PARAMS]
    params.sort(key=lambda item: (item[0], item[1]))
    query = urlencode(params)
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(("https", host, path, "", query, ""))


def normalize_token(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (value or "").lower())).strip()


def duplicate_fingerprint(record: dict[str, Any]) -> str:
    facts = record.get("verifiedFacts", record)
    return f"{normalize_token(facts.get('organization', ''))}::{normalize_token(facts.get('title', ''))}"


def detect_duplicates(records: list[dict[str, Any]]) -> dict[str, Any]:
    seen_pairs: dict[str, str] = {}
    seen_fps: dict[str, str] = {}
    duplicates: list[dict[str, str]] = []
    for rec in records:
        facts = rec.get("verifiedFacts", rec)
        src_key = canonicalize_url(facts.get("sourceUrl") or "")
        app_key = canonicalize_url(facts.get("applicationUrl") or "")
        url_pair = f"{src_key}|{app_key}"
        fp_key = duplicate_fingerprint(rec)
        if (src_key or app_key) and url_pair in seen_pairs:
            duplicates.append({"id": rec["id"], "duplicateOf": seen_pairs[url_pair], "reason": "canonical_url_pair", "key": url_pair})
        elif src_key or app_key:
            seen_pairs[url_pair] = rec["id"]
        if fp_key != "::" and fp_key in seen_fps:
            duplicates.append({"id": rec["id"], "duplicateOf": seen_fps[fp_key], "reason": "org_title_fingerprint", "key": fp_key})
        elif fp_key != "::":
            seen_fps[fp_key] = rec["id"]
    return {"duplicateCount": len(duplicates), "duplicates": duplicates}


def parse_iso_date(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", value.strip())
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
    except ValueError:
        return None


def evaluate_expiration(record: dict[str, Any], as_of_iso: str) -> dict[str, Any]:
    facts = record.get("verifiedFacts", record)
    as_of_dt = parse_iso_date(as_of_iso) or datetime.now(timezone.utc)
    deadline_dt = parse_iso_date(facts.get("deadline"))
    dtype = facts.get("deadlineType") or ("fixed" if deadline_dt else "not_stated")
    if deadline_dt is not None:
        diff_days = (deadline_dt - as_of_dt).days
        if diff_days < 0:
            return {"status": "expired", "label": "Expired", "daysRemaining": diff_days, "isActive": False}
        if diff_days <= 21:
            return {"status": "closing_soon", "label": f"Closing in {diff_days}d", "daysRemaining": diff_days, "isActive": True}
        return {"status": "open", "label": f"Open ({diff_days}d left)", "daysRemaining": diff_days, "isActive": True}
    if dtype == "rolling":
        return {"status": "rolling", "label": "Rolling / Ongoing", "daysRemaining": None, "isActive": True}
    if dtype == "upcoming":
        return {"status": "upcoming", "label": "Opening Soon", "daysRemaining": None, "isActive": True}
    if dtype == "open":
        return {"status": "open", "label": "Open Until Filled", "daysRemaining": None, "isActive": True}
    return {"status": "not_stated", "label": "Check Source Notice", "daysRemaining": None, "isActive": True}


def collect_search_text(record: dict[str, Any]) -> str:
    f = record.get("verifiedFacts", record)
    acc = f.get("independentAccessibility") or {}
    parts = [
        f.get("title", ""),
        f.get("organization", ""),
        f.get("domainLabel", ""),
        f.get("problemStatement", ""),
        " ".join(f.get("technicalCapabilities") or []),
        f.get("educationalRequirements", ""),
        f.get("experienceRequirements", ""),
        f.get("supportSummary", ""),
        acc.get("evidence", ""),
    ]
    return " ".join(p for p in parts if p).lower()


def classify_opportunity(record: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    f = record.get("verifiedFacts", record)
    corpus = collect_search_text(record)
    dims = rules.get("dimensions") or []
    fluff_terms = rules.get("fluffPenaltyTerms") or []

    breakdown: dict[str, Any] = {}
    total = 0
    for dim in dims:
        matches = [sig for sig in dim.get("signals", []) if sig.lower() in corpus]
        cap = int(dim.get("maxScore", 15))
        dim_id = dim["id"]
        score = 0
        if dim_id in ("technicalComplexity", "scientificDepth", "researchOriginality", "newTechnologyContribution", "substantiveResponsibilities"):
            score = min(cap, 3 + len(matches) * 4) if matches else 0
        elif dim_id == "unconventionalAccessibility":
            base = 0
            if f.get("phdRequired") is False:
                base += 5
            acc = f.get("independentAccessibility") or {}
            if acc.get("supported"):
                level = acc.get("level")
                if level in ("explicit", "open_teams"):
                    base += 6
                elif level == "graduates_early_career":
                    base += 4
                else:
                    base += 2
            score = min(cap, base + len(matches) * 2)
        elif dim_id == "problemEvidence":
            base = 0
            if len(f.get("problemStatement") or "") >= 90:
                base += 4
            if f.get("sourceUrl") and f.get("verifiedOn"):
                base += 3
            if len(f.get("technicalCapabilities") or []) >= 2:
                base += 2
            score = min(cap, base + (1 if matches else 0))

        total += score
        if matches:
            explanation = f"Matched {len(matches)} verified signal(s): {', '.join(matches[:4])}."
        elif score > 0:
            explanation = "Supported by verified structural criteria (education/accessibility/provenance)."
        else:
            explanation = "No rule signal matched in current verified text."
        breakdown[dim_id] = {
            "label": dim["label"],
            "score": score,
            "maxScore": cap,
            "matchedSignals": matches[:8],
            "explanation": explanation,
        }

    fluff_matches = [term for term in fluff_terms if term.lower() in corpus]
    penalty = min(15, len(fluff_matches) * 5)
    final_score = max(0, min(100, total - penalty))

    tier = "Emerging / Needs Review"
    if final_score >= 72:
        tier = "High-Signal Frontier"
    elif final_score >= 52:
        tier = "Verified Frontier"

    sorted_dims = sorted(breakdown.items(), key=lambda kv: kv[1]["score"], reverse=True)
    why_frontier = [
        f"{info['label']} ({info['score']}/{info['maxScore']}): {info['explanation']}"
        for _, info in sorted_dims[:3]
        if info["score"] > 0
    ]

    return {
        "classificationBasis": "rule_based_text_inference",
        "isInferred": True,
        "note": rules.get("inferenceDisclaimer", "Inferred deterministically from verified source text."),
        "totalScore": final_score,
        "tier": tier,
        "fluffPenalty": penalty,
        "fluffMatches": fluff_matches,
        "dimensions": breakdown,
        "whyFrontierSummary": why_frontier,
    }


def assign_sections(record: dict[str, Any], inferred: dict[str, Any], expiration: dict[str, Any]) -> list[str]:
    f = record.get("verifiedFacts", record)
    sections = ["all"]
    if record.get("orgClass") == "hidden_lab":
        sections.append("hidden_labs")
    if record.get("emergingOrg"):
        sections.append("emerging_orgs")
    if record.get("governmentRecruitment"):
        sections.append("government_research")
    if f.get("region") == "India" or f.get("country") == "India":
        sections.append("india_frontier")
    else:
        sections.append("global_research")
    if f.get("phdRequired") is False:
        sections.append("beyond_phd")
    acc = f.get("independentAccessibility") or {}
    if acc.get("supported") and acc.get("level") in ("explicit", "open_teams"):
        sections.append("independent_researchers")
    dims = inferred.get("dimensions") or {}
    comp = (dims.get("technicalComplexity") or {}).get("score", 0)
    orig = (dims.get("researchOriginality") or {}).get("score", 0)
    if comp + orig >= 21 or f.get("workMode") == "Global Challenge":
        sections.append("extraordinary_problems")
    if f.get("verifiedOn") or f.get("publishedOn"):
        sections.append("recently_discovered")
    if not expiration.get("isActive", True):
        sections.append("expired_archive")
    return sections


def check_robots_allowed(url: str, user_agent: str = USER_AGENT) -> tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "invalid_url"
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        req = Request(robots_url, headers={"User-Agent": user_agent})
        with urlopen(req, timeout=8) as resp:
            lines = resp.read(65536).decode("utf-8", "ignore").splitlines()
        rp.parse(lines)
        allowed = rp.can_fetch(user_agent, url)
        return allowed, ("allowed" if allowed else "disallowed_by_robots_txt")
    except HTTPError as exc:
        if exc.code in (404, 410):
            return True, f"robots_http_{exc.code}_allowed"
        return False, f"robots_http_{exc.code}_restricted"
    except Exception as exc:
        return False, f"robots_error_{type(exc).__name__}"


def fetch_public_text(url: str, timeout: int = 12) -> tuple[int | None, str, str]:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raw = raw[:MAX_BYTES]
            return resp.status, resp.geturl(), raw.decode("utf-8", "ignore")
    except HTTPError as exc:
        return exc.code, url, ""
    except (URLError, TimeoutError, Exception):
        return None, url, ""


def extract_feed_candidates(raw_xml: str, source: dict[str, Any]) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError:
        return candidates
    atom = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall(".//item") or root.findall(f".//{atom}entry")
    for node in nodes[:12]:
        title_node = node.find("title")
        if title_node is None:
            title_node = node.find(f"{atom}title")
        title = (title_node.text or "").strip() if title_node is not None else ""
        link = ""
        link_node = node.find("link")
        if link_node is not None and link_node.text:
            link = link_node.text.strip()
        else:
            atom_link = node.find(f"{atom}link")
            if atom_link is not None:
                link = (atom_link.attrib.get("href") or "").strip()
        if title and link.startswith("http"):
            candidates.append({
                "title": re.sub(r"\s+", " ", title)[:220],
                "url": link,
                "sourceId": source["id"],
                "organization": source["name"],
            })
    return candidates


def extract_html_candidates(raw_html: str, base_url: str, source: dict[str, Any]) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    keywords = ("fellow", "scientist", "engineer", "research", "residen", "intern", "advt", "oces", "ddfs", "postdoc", "challenge", "prize", "open-position")
    for href, label_html in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', raw_html, flags=re.I | re.S):
        label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(label_html))).strip()
        full_url = urljoin(base_url, href)
        combined = f"{href} {label}".lower()
        if len(label) < 12 or not full_url.startswith("http"):
            continue
        if any(k in combined for k in keywords):
            candidates.append({
                "title": label[:220],
                "url": full_url,
                "sourceId": source["id"],
                "organization": source["name"],
            })
    return candidates[:20]


def run_discovery(now_iso: str) -> dict[str, Any]:
    sources_doc = load_json(FRONTIER_DIR / "sources.json")
    curated_doc = load_json(FRONTIER_DIR / "curated_records.json")
    rules = load_json(FRONTIER_DIR / "rules.json")

    known_urls = {
        canonicalize_url(r["verifiedFacts"].get("applicationUrl") or "")
        for r in curated_doc["records"]
    } | {
        canonicalize_url(r["verifiedFacts"].get("sourceUrl") or "")
        for r in curated_doc["records"]
    }
    known_fps = {duplicate_fingerprint(r) for r in curated_doc["records"]}

    discovered_leads: list[dict[str, Any]] = []
    seen_lead_urls: set[str] = set()
    checked_count = 0
    ok_count = 0

    for src in sources_doc["sources"]:
        if not src.get("automated") or src.get("status") == "manual_only":
            continue
        allowed, robots_note = check_robots_allowed(src["url"])
        src["lastChecked"] = now_iso
        if not allowed:
            src["robotsPolicy"] = f"Blocked by safety check ({robots_note})"
            src["status"] = "manual_only"
            src["automated"] = False
            continue
        checked_count += 1
        delay = float(src.get("rateLimitSeconds") or 1)
        if delay > 0:
            time.sleep(min(delay, 2.0))
        status_code, final_url, body = fetch_public_text(src["url"])
        src["httpStatus"] = status_code
        if status_code != 200 or not body:
            continue
        ok_count += 1
        method = src.get("discoveryMethod", "")
        if method in ("rss", "atom"):
            raw_candidates = extract_feed_candidates(body, src)
        else:
            raw_candidates = extract_html_candidates(body, final_url, src)

        for cand in raw_candidates:
            c_url = canonicalize_url(cand["url"])
            fp = f"{normalize_token(cand['organization'])}::{normalize_token(cand['title'])}"
            if not c_url or c_url in known_urls or c_url in seen_lead_urls or fp in known_fps:
                continue
            seen_lead_urls.add(c_url)
            lead_stub = {
                "id": "lead-" + re.sub(r"[^a-z0-9]+", "-", cand["title"].lower()).strip("-")[:48],
                "verifiedFacts": {
                    "title": cand["title"],
                    "organization": cand["organization"],
                    "domainLabel": "Pending Review",
                    "problemStatement": cand["title"],
                    "technicalCapabilities": [],
                    "educationalRequirements": "Not yet extracted; verify on primary source.",
                    "phdRequired": None,
                    "experienceRequirements": "Not yet extracted; verify on primary source.",
                    "sourceUrl": cand["url"],
                    "applicationUrl": cand["url"],
                    "verifiedOn": now_iso,
                },
            }
            score = classify_opportunity(lead_stub, rules)
            if score["totalScore"] >= 15:
                discovered_leads.append({
                    "title": cand["title"],
                    "organization": cand["organization"],
                    "sourceId": cand["sourceId"],
                    "url": cand["url"],
                    "canonicalUrl": c_url,
                    "spottedOn": now_iso,
                    "status": "unreviewed_lead",
                    "inferredSignalScore": score["totalScore"],
                })

    sources_doc["updatedOn"] = now_iso
    save_json(FRONTIER_DIR / "sources.json", sources_doc)
    leads_payload = {
        "schemaVersion": 1,
        "generatedOn": now_iso,
        "note": "Unreviewed public link leads spotted by automated robots.txt-compliant polling. Leads are never auto-promoted into curated opportunities without fact verification.",
        "checkedSources": checked_count,
        "reachableSources": ok_count,
        "leads": discovered_leads[:60],
    }
    save_json(FRONTIER_DIR / "discovered_leads.json", leads_payload)
    return leads_payload


def render_static_card(rec: dict[str, Any]) -> str:
    f = rec["verifiedFacts"]
    inf = rec["inferredRelevance"]
    exp = rec["expiration"]
    acc = f.get("independentAccessibility") or {}
    caps = "".join(f"<li>{esc(c)}</li>" for c in f.get("technicalCapabilities") or [])
    dim_rows = "".join(
        f"<li><strong>{esc(d['label'])}:</strong> {d['score']}/{d['maxScore']} — {esc(d['explanation'])}</li>"
        for d in inf["dimensions"].values()
    )
    acc_badge = "Independent / Open Access Supported" if acc.get("supported") else "Standard Institutional Eligibility"
    phd_badge = "No PhD Required" if f.get("phdRequired") is False else "PhD Required / Track-Specific"
    return (
        f'<article class="opp-card" id="{esc(rec["id"], quote=True)}" '
        f'data-domain="{esc(f["domain"], quote=True)}" data-region="{esc(f["region"], quote=True)}">'
        f'<div class="opp-top">'
        f'<span class="tag domain">{esc(f["domainLabel"])}</span>'
        f'<span class="tag role">{esc(rec["roleType"])}</span>'
        f'<span class="tag status-{esc(exp["status"], quote=True)}">{esc(exp["label"])}</span>'
        f'</div>'
        f'<h3>{esc(f["title"])}</h3>'
        f'<p class="org-line"><strong>{esc(f["organization"])}</strong> · {esc(f["country"])} · {esc(f["workMode"])}</p>'
        f'<div class="fact-block"><h4>Verified Source Facts</h4>'
        f'<p><strong>Problem addressed:</strong> {esc(f["problemStatement"])}</p>'
        f'<p><strong>Required technical capabilities:</strong></p><ul>{caps}</ul>'
        f'<dl class="fact-grid">'
        f'<div><dt>Education</dt><dd>{esc(f["educationalRequirements"])} ({esc(phd_badge)})</dd></div>'
        f'<div><dt>Experience</dt><dd>{esc(f["experienceRequirements"])}</dd></div>'
        f'<div><dt>Geography</dt><dd>{esc(f["geographicRestrictions"])}</dd></div>'
        f'<div><dt>Deadline</dt><dd>{esc(f["deadlineDisplay"])}</dd></div>'
        f'<div><dt>Accessibility</dt><dd>{esc(acc_badge)}: {esc(acc.get("evidence") or "Not stated in source.")}</dd></div>'
        f'<div><dt>Verified on</dt><dd>{esc(f["verifiedOn"])}</dd></div>'
        f'</dl>'
        f'<p class="source-links">'
        f'<a href="{esc(f["applicationUrl"], quote=True)}" target="_blank" rel="noopener noreferrer">Original application link ↗</a> · '
        f'<a href="{esc(f["sourceUrl"], quote=True)}" target="_blank" rel="noopener noreferrer">Official source notice ↗</a>'
        f'</p></div>'
        f'<div class="inferred-block"><h4>Inferred Frontier Relevance (Deterministic Rule Engine · {inf["totalScore"]}/100 · {esc(inf["tier"])})</h4>'
        f'<p class="inferred-note">{esc(inf["note"])}</p>'
        f'<details><summary>Inspect 7-dimension rule breakdown</summary><ul>{dim_rows}</ul></details>'
        f'</div></article>'
    )


def write_rss_feed(path: Path, records: list[dict[str, Any]], now_dt: datetime) -> None:
    ET.register_namespace("atom", "http://www.w3.org/2005/Atom")
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "MechIntel — Frontier Discovery Engine"
    ET.SubElement(channel, "link").text = f"{BASE_URL}/frontier/"
    ET.SubElement(channel, "description").text = (
        "Verified scientific, research engineering, fellowship, and open challenge opportunities "
        "classified deterministically without social metrics, ads, or API keys."
    )
    ET.SubElement(channel, "language").text = "en"
    ET.SubElement(channel, "lastBuildDate").text = now_dt.strftime("%a, %d %b %Y %H:%M:%S +0000")
    ET.SubElement(
        channel,
        "{http://www.w3.org/2005/Atom}link",
        {"href": f"{BASE_URL}/frontier/feed.xml", "rel": "self", "type": "application/rss+xml"},
    )
    for rec in records:
        f = rec["verifiedFacts"]
        inf = rec["inferredRelevance"]
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"{f['title']} — {f['organization']}"
        ET.SubElement(item, "link").text = f["applicationUrl"]
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = f"{BASE_URL}/frontier/#{rec['id']}"
        vdate = parse_iso_date(f.get("publishedOn") or f.get("verifiedOn")) or now_dt
        ET.SubElement(item, "pubDate").text = vdate.strftime("%a, %d %b %Y 00:00:00 +0000")
        ET.SubElement(item, "category").text = f["domainLabel"]
        ET.SubElement(
            item,
            "description",
        ).text = (
            f"Verified problem: {f['problemStatement']} | Deadline: {f['deadlineDisplay']} | "
            f"Inferred frontier score: {inf['totalScore']}/100 ({inf['tier']}). Source: {f['sourceUrl']}"
        )
    path.write_bytes(b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(rss, encoding="utf-8"))


def update_sitemap(sitemap_path: Path, date_iso: str) -> None:
    content = sitemap_path.read_text(encoding="utf-8")
    targets = [f"{BASE_URL}/frontier/", f"{BASE_URL}/frontier/methodology.html"]
    for url in targets:
        content = re.sub(r"\s*<url>\s*<loc>" + re.escape(url) + r"</loc>.*?</url>", "", content, flags=re.S)
    entries = "\n".join(f"  <url><loc>{u}</loc><lastmod>{date_iso}</lastmod><changefreq>daily</changefreq><priority>0.9</priority></url>" for u in targets)
    content = content.replace("</urlset>", entries + "\n</urlset>")
    sitemap_path.write_text(content, encoding="utf-8")


def build_site(as_of_iso: str | None = None) -> dict[str, Any]:
    now_dt = datetime.now(timezone.utc).replace(microsecond=0)
    today_iso = as_of_iso or now_dt.date().isoformat()

    rules = load_json(FRONTIER_DIR / "rules.json")
    sources_doc = load_json(FRONTIER_DIR / "sources.json")
    curated_doc = load_json(FRONTIER_DIR / "curated_records.json")
    leads_path = FRONTIER_DIR / "discovered_leads.json"
    leads_doc = load_json(leads_path) if leads_path.exists() else {"leads": []}

    dup_check = detect_duplicates(curated_doc["records"])
    if dup_check["duplicateCount"] > 0:
        raise RuntimeError(f"Duplicate curated records detected: {dup_check['duplicates']}")

    source_map = {s["id"]: s for s in sources_doc["sources"]}
    enriched: list[dict[str, Any]] = []
    for raw in curated_doc["records"]:
        rec = json.loads(json.dumps(raw))
        src = source_map.get(rec["sourceId"])
        if not src:
            raise RuntimeError(f"Unknown sourceId {rec['sourceId']} on {rec['id']}")
        inferred = classify_opportunity(rec, rules)
        expiration = evaluate_expiration(rec, today_iso)
        sections = assign_sections(rec, inferred, expiration)
        rec["canonicalUrl"] = canonicalize_url(rec["verifiedFacts"].get("applicationUrl") or rec["verifiedFacts"].get("sourceUrl"))
        rec["inferredRelevance"] = inferred
        rec["expiration"] = expiration
        rec["sections"] = sections
        enriched.append(rec)

    enriched.sort(key=lambda r: (-r["inferredRelevance"]["totalScore"], r["id"]))

    active_count = sum(1 for r in enriched if r["expiration"]["isActive"])
    india_count = sum(1 for r in enriched if r["verifiedFacts"]["region"] == "India")
    no_phd_count = sum(1 for r in enriched if r["verifiedFacts"]["phdRequired"] is False)
    indep_count = sum(1 for r in enriched if "independent_researchers" in r["sections"])
    auto_sources = sum(1 for s in sources_doc["sources"] if s.get("automated"))
    manual_sources = len(sources_doc["sources"]) - auto_sources

    data_payload = {
        "schemaVersion": 1,
        "generatedOn": today_iso,
        "updatedIso": now_dt.isoformat().replace("+00:00", "Z"),
        "stats": {
            "totalVerified": len(enriched),
            "activeOpportunities": active_count,
            "indiaOpportunities": india_count,
            "noPhdRequired": no_phd_count,
            "independentAccessible": indep_count,
            "monitoredSources": len(sources_doc["sources"]),
            "automatedSources": auto_sources,
            "manualCurationSources": manual_sources,
            "duplicatesRemoved": dup_check["duplicateCount"],
        },
        "classificationRules": rules,
        "sources": sources_doc["sources"],
        "recentLeadsCount": len(leads_doc.get("leads", [])),
        "opportunities": enriched,
    }
    save_json(FRONTIER_DIR / "data.json", data_payload)

    template = (FRONTIER_DIR / "template.html").read_text(encoding="utf-8")
    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"{BASE_URL}/frontier/#page",
                "url": f"{BASE_URL}/frontier/",
                "name": "MechIntel — Frontier Discovery Engine",
                "description": "Zero-cost, independent discovery engine for frontier scientific and engineering opportunities, hidden labs, fellowships, and open technical challenges.",
                "inLanguage": "en",
                "isAccessibleForFree": True,
                "dateModified": today_iso,
                "publisher": {"@type": "Organization", "name": "MechIntel", "url": f"{BASE_URL}/"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": "Frontier Discovery Engine", "item": f"{BASE_URL}/frontier/"},
                ],
            },
            {
                "@type": "Dataset",
                "@id": f"{BASE_URL}/frontier/#dataset",
                "name": "MechIntel Frontier Discovery Dataset",
                "description": "Verified primary-source scientific and engineering opportunities with deterministic rule-based relevance classification.",
                "url": f"{BASE_URL}/frontier/",
                "isAccessibleForFree": True,
                "dateModified": today_iso,
                "distribution": {
                    "@type": "DataDownload",
                    "encodingFormat": "application/json",
                    "contentUrl": f"{BASE_URL}/frontier/data.json",
                },
            },
        ],
    }
    schema_text = json.dumps(schema, ensure_ascii=False).replace("</", "<\\/")
    static_cards = "\n".join(render_static_card(r) for r in enriched)
    source_rows = "".join(
        f"<tr><td>{esc(s['name'])}</td><td>{esc(s['country'])}</td><td><code>{esc(s['discoveryMethod'])}</code></td>"
        f"<td>{esc(s['status'])}</td><td>{esc(s['robotsPolicy'])}</td><td>{esc(s['notes'])}</td></tr>"
        for s in sources_doc["sources"]
    )
    html = template.replace("__FRONTIER_SCHEMA__", schema_text)
    html = html.replace("__FRONTIER_UPDATED_ISO__", now_dt.isoformat().replace("+00:00", "Z"))
    html = html.replace("__FRONTIER_UPDATED_DATE__", today_iso)
    html = html.replace("__FRONTIER_TOTAL__", str(len(enriched)))
    html = html.replace("__FRONTIER_ACTIVE__", str(active_count))
    html = html.replace("__FRONTIER_NO_PHD__", str(no_phd_count))
    html = html.replace("__FRONTIER_INDIA__", str(india_count))
    html = html.replace("__FRONTIER_SOURCES_COUNT__", str(len(sources_doc["sources"])))
    html = html.replace("__FRONTIER_STATIC_CARDS__", static_cards)
    html = html.replace("__FRONTIER_SOURCE_ROWS__", source_rows)
    if re.search(r"__FRONTIER_[A-Z_]+__", html):
        raise RuntimeError("Unfilled frontier template marker remains")
    (FRONTIER_DIR / "index.html").write_text(html, encoding="utf-8")

    write_rss_feed(FRONTIER_DIR / "feed.xml", enriched, now_dt)
    update_sitemap(ROOT / "sitemap.xml", today_iso)
    return data_payload


def main() -> int:
    parser = argparse.ArgumentParser(description="MechIntel Frontier Discovery Engine pipeline")
    parser.add_argument("--discover", action="store_true", help="Poll permitted public sources (respecting robots.txt) for new leads")
    parser.add_argument("--build", action="store_true", help="Classify records, check expiration/duplicates, and build static HTML/JSON/RSS")
    parser.add_argument("--as-of", type=str, default=None, help="Override ISO date YYYY-MM-DD for deterministic expiration evaluation")
    args = parser.parse_args()

    now_dt = datetime.now(timezone.utc).replace(microsecond=0)
    today_iso = args.as_of or now_dt.date().isoformat()

    if args.discover:
        try:
            leads = run_discovery(today_iso)
            print(f"Discovery checked {leads['checkedSources']} automated sources ({leads['reachableSources']} HTTP 200); spotted {len(leads['leads'])} new leads.")
        except Exception as exc:
            print(f"Discovery warning (preserving verified curated dataset): {type(exc).__name__}: {exc}", file=sys.stderr)

    if args.build or not args.discover:
        payload = build_site(as_of_iso=today_iso)
        print(f"Built Frontier Discovery Engine: {payload['stats']['totalVerified']} verified opportunities, {payload['stats']['monitoredSources']} registered sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
