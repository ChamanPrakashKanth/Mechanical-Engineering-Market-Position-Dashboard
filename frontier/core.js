(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.FrontierCore = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const TRACKING_PARAMS = new Set([
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid"
  ]);

  function canonicalizeUrl(rawUrl) {
    if (!rawUrl || typeof rawUrl !== "string") return "";
    let parsed;
    try {
      parsed = new URL(rawUrl.trim());
    } catch {
      return "";
    }
    if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return "";
    const host = parsed.hostname.toLowerCase().replace(/^www\./, "");
    const cleanParams = [];
    for (const [k, v] of parsed.searchParams.entries()) {
      if (!TRACKING_PARAMS.has(k.toLowerCase())) cleanParams.push([k, v]);
    }
    cleanParams.sort((a, b) => (a[0] === b[0] ? a[1].localeCompare(b[1]) : a[0].localeCompare(b[0])));
    const query = cleanParams.length ? "?" + cleanParams.map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`).join("&") : "";
    const pathname = (parsed.pathname || "/").replace(/\/+$/, "") || "/";
    return `https://${host}${pathname}${query}`;
  }

  function normalizeTextToken(value) {
    return String(value || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim()
      .replace(/\s+/g, " ");
  }

  function duplicateFingerprint(record) {
    const facts = record && record.verifiedFacts ? record.verifiedFacts : record || {};
    const org = normalizeTextToken(facts.organization);
    const title = normalizeTextToken(facts.title);
    return `${org}::${title}`;
  }

  function detectDuplicates(records) {
    const seenUrlPairs = new Map();
    const seenFingerprints = new Map();
    const duplicates = [];
    for (const rec of records || []) {
      const facts = rec.verifiedFacts || rec;
      const srcKey = canonicalizeUrl(facts.sourceUrl || "");
      const appKey = canonicalizeUrl(facts.applicationUrl || "");
      const urlPair = `${srcKey}|${appKey}`;
      const fpKey = duplicateFingerprint(rec);
      if ((srcKey || appKey) && seenUrlPairs.has(urlPair)) {
        duplicates.push({ id: rec.id, duplicateOf: seenUrlPairs.get(urlPair), reason: "canonical_url_pair", key: urlPair });
      } else if (srcKey || appKey) {
        seenUrlPairs.set(urlPair, rec.id);
      }
      if (fpKey !== "::" && seenFingerprints.has(fpKey)) {
        duplicates.push({ id: rec.id, duplicateOf: seenFingerprints.get(fpKey), reason: "org_title_fingerprint", key: fpKey });
      } else if (fpKey !== "::") {
        seenFingerprints.set(fpKey, rec.id);
      }
    }
    return {
      duplicateCount: duplicates.length,
      duplicates
    };
  }

  function parseIsoDate(iso) {
    if (!iso || typeof iso !== "string") return null;
    const m = iso.trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (!m) return null;
    const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
    return Number.isNaN(d.getTime()) ? null : d;
  }

  function evaluateExpiration(record, asOfIso) {
    const facts = record.verifiedFacts || record;
    const asOfDate = parseIsoDate(asOfIso) || new Date();
    const deadlineDate = parseIsoDate(facts.deadline);
    const dtype = facts.deadlineType || (deadlineDate ? "fixed" : "not_stated");

    if (deadlineDate) {
      const diffDays = Math.floor((deadlineDate.getTime() - asOfDate.getTime()) / 86400000);
      if (diffDays < 0) {
        return {
          status: "expired",
          label: "Expired",
          daysRemaining: diffDays,
          isActive: false
        };
      }
      if (diffDays <= 21) {
        return {
          status: "closing_soon",
          label: `Closing in ${diffDays}d`,
          daysRemaining: diffDays,
          isActive: true
        };
      }
      return {
        status: "open",
        label: `Open (${diffDays}d left)`,
        daysRemaining: diffDays,
        isActive: true
      };
    }

    if (dtype === "rolling") {
      return { status: "rolling", label: "Rolling / Ongoing", daysRemaining: null, isActive: true };
    }
    if (dtype === "upcoming") {
      return { status: "upcoming", label: "Opening Soon", daysRemaining: null, isActive: true };
    }
    if (dtype === "open") {
      return { status: "open", label: "Open Until Filled", daysRemaining: null, isActive: true };
    }
    return { status: "not_stated", label: "Check Source Notice", daysRemaining: null, isActive: true };
  }

  function collectSearchText(record) {
    const f = record.verifiedFacts || record;
    const parts = [
      f.title,
      f.organization,
      f.domainLabel,
      f.problemStatement,
      Array.isArray(f.technicalCapabilities) ? f.technicalCapabilities.join(" ") : "",
      f.educationalRequirements,
      f.experienceRequirements,
      f.supportSummary,
      f.independentAccessibility && f.independentAccessibility.evidence ? f.independentAccessibility.evidence : ""
    ];
    return parts.filter(Boolean).join(" ").toLowerCase();
  }

  function classifyOpportunity(record, rules) {
    const f = record.verifiedFacts || record;
    const corpus = collectSearchText(record);
    const dims = (rules && rules.dimensions) || [];
    const fluffTerms = (rules && rules.fluffPenaltyTerms) || [];

    const breakdown = {};
    let total = 0;

    for (const dim of dims) {
      const matches = [];
      for (const sig of dim.signals || []) {
        if (corpus.includes(sig.toLowerCase())) matches.push(sig);
      }
      let score = 0;
      const cap = Number(dim.maxScore || 15);

      if (dim.id === "technicalComplexity" || dim.id === "scientificDepth" || dim.id === "researchOriginality" || dim.id === "newTechnologyContribution" || dim.id === "substantiveResponsibilities") {
        // 3 base points for first matched signal + 4 points per matched signal up to dimension cap
        score = matches.length ? Math.min(cap, 3 + matches.length * 4) : 0;
      } else if (dim.id === "unconventionalAccessibility") {
        let base = 0;
        if (f.phdRequired === false) base += 5;
        if (f.independentAccessibility && f.independentAccessibility.supported) {
          if (f.independentAccessibility.level === "explicit" || f.independentAccessibility.level === "open_teams") base += 6;
          else if (f.independentAccessibility.level === "graduates_early_career") base += 4;
          else base += 2;
        }
        score = Math.min(cap, base + matches.length * 2);
      } else if (dim.id === "problemEvidence") {
        let base = 0;
        if (f.problemStatement && f.problemStatement.length >= 90) base += 4;
        if (f.sourceUrl && f.verifiedOn) base += 3;
        if (Array.isArray(f.technicalCapabilities) && f.technicalCapabilities.length >= 2) base += 2;
        score = Math.min(cap, base + (matches.length > 0 ? 1 : 0));
      }

      total += score;
      breakdown[dim.id] = {
        label: dim.label,
        score,
        maxScore: cap,
        matchedSignals: matches.slice(0, 8),
        explanation: matches.length
          ? `Matched ${matches.length} verified signal(s): ${matches.slice(0, 4).join(", ")}.`
          : (score > 0 ? "Supported by verified structural criteria (education/accessibility/provenance)." : "No rule signal matched in current verified text.")
      };
    }

    const fluffMatches = fluffTerms.filter(term => corpus.includes(term.toLowerCase()));
    const penalty = Math.min(15, fluffMatches.length * 5);
    const finalScore = Math.max(0, Math.min(100, total - penalty));

    let tier = "Emerging / Needs Review";
    if (finalScore >= 72) tier = "High-Signal Frontier";
    else if (finalScore >= 52) tier = "Verified Frontier";

    const whyFrontier = [];
    const sortedDims = Object.entries(breakdown).sort((a, b) => b[1].score - a[1].score);
    for (const [, info] of sortedDims.slice(0, 3)) {
      if (info.score > 0) whyFrontier.push(`${info.label} (${info.score}/${info.maxScore}): ${info.explanation}`);
    }

    return {
      classificationBasis: "rule_based_text_inference",
      isInferred: true,
      note: (rules && rules.inferenceDisclaimer) || "Inferred deterministically from verified source text; excludes company prestige, salary, and popularity.",
      totalScore: finalScore,
      tier,
      fluffPenalty: penalty,
      fluffMatches,
      dimensions: breakdown,
      whyFrontierSummary: whyFrontier
    };
  }

  function assignSections(record, inferred, expiration) {
    const f = record.verifiedFacts || record;
    const sections = new Set(["all"]);
    if (record.orgClass === "hidden_lab") sections.add("hidden_labs");
    if (record.emergingOrg) sections.add("emerging_orgs");
    if (record.governmentRecruitment) sections.add("government_research");
    if (f.region === "India" || f.country === "India") sections.add("india_frontier");
    else sections.add("global_research");

    if (f.phdRequired === false) sections.add("beyond_phd");
    if (f.independentAccessibility && f.independentAccessibility.supported && (f.independentAccessibility.level === "explicit" || f.independentAccessibility.level === "open_teams")) {
      sections.add("independent_researchers");
    }
    const comp = inferred && inferred.dimensions && inferred.dimensions.technicalComplexity ? inferred.dimensions.technicalComplexity.score : 0;
    const orig = inferred && inferred.dimensions && inferred.dimensions.researchOriginality ? inferred.dimensions.researchOriginality.score : 0;
    if (comp + orig >= 21 || f.workMode === "Global Challenge") {
      sections.add("extraordinary_problems");
    }
    if (f.verifiedOn || f.publishedOn) {
      sections.add("recently_discovered");
    }
    if (expiration && !expiration.isActive) {
      sections.add("expired_archive");
    }
    return Array.from(sections);
  }

  function filterOpportunities(records, queryState) {
    const q = normalizeTextToken(queryState && queryState.search);
    const domain = (queryState && queryState.domain) || "all";
    const section = (queryState && queryState.section) || "all";
    const roleType = (queryState && queryState.roleType) || "all";
    const region = (queryState && queryState.region) || "all";
    const phdFilter = (queryState && queryState.phdFilter) || "all";
    const accessFilter = (queryState && queryState.accessFilter) || "all";
    const deadlineFilter = (queryState && queryState.deadlineFilter) || "active";
    const sortBy = (queryState && queryState.sortBy) || "score";

    const filtered = (records || []).filter(rec => {
      const f = rec.verifiedFacts || {};
      const inf = rec.inferredRelevance || {};
      const exp = rec.expiration || {};
      const secs = rec.sections || [];

      if (deadlineFilter === "active" && exp.status === "expired") return false;
      if (deadlineFilter === "closing_soon" && exp.status !== "closing_soon") return false;
      if (deadlineFilter === "rolling_open" && !["rolling", "open", "upcoming"].includes(exp.status)) return false;
      if (deadlineFilter === "expired" && exp.status !== "expired") return false;

      if (section !== "all" && !secs.includes(section)) return false;
      if (domain !== "all" && f.domain !== domain && !(Array.isArray(f.secondaryDomains) && f.secondaryDomains.includes(domain))) return false;
      if (roleType !== "all" && rec.roleType !== roleType) return false;
      if (region === "India" && f.region !== "India") return false;
      if (region === "Global" && f.region === "India") return false;
      if (phdFilter === "no_phd" && f.phdRequired !== false) return false;
      if (phdFilter === "phd_required" && f.phdRequired !== true) return false;
      if (accessFilter === "independent" && !(f.independentAccessibility && f.independentAccessibility.supported && (f.independentAccessibility.level === "explicit" || f.independentAccessibility.level === "open_teams"))) return false;
      if (accessFilter === "graduates" && !(f.independentAccessibility && f.independentAccessibility.supported)) return false;

      if (q) {
        const hay = normalizeTextToken([
          f.title, f.organization, f.domainLabel, f.problemStatement,
          (f.technicalCapabilities || []).join(" "),
          f.country, f.educationalRequirements, rec.roleType,
          inf.tier
        ].join(" "));
        for (const token of q.split(" ")) {
          if (token && !hay.includes(token)) return false;
        }
      }
      return true;
    });

    filtered.sort((a, b) => {
      if (sortBy === "deadline") {
        const da = (a.verifiedFacts && a.verifiedFacts.deadline) || "9999-12-31";
        const db = (b.verifiedFacts && b.verifiedFacts.deadline) || "9999-12-31";
        if (da !== db) return da.localeCompare(db);
      } else if (sortBy === "recent") {
        const ra = (a.verifiedFacts && (a.verifiedFacts.publishedOn || a.verifiedFacts.verifiedOn)) || "";
        const rb = (b.verifiedFacts && (b.verifiedFacts.publishedOn || b.verifiedFacts.verifiedOn)) || "";
        if (ra !== rb) return rb.localeCompare(ra);
      }
      const sa = (a.inferredRelevance && a.inferredRelevance.totalScore) || 0;
      const sb = (b.inferredRelevance && b.inferredRelevance.totalScore) || 0;
      if (sb !== sa) return sb - sa;
      return String(a.id).localeCompare(String(b.id));
    });

    return filtered;
  }

  function csvEscape(val) {
    const s = String(val == null ? "" : val);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  }

  function exportCsv(records) {
    const headers = [
      "id", "title", "organization", "role_type", "verified_domain",
      "country", "region", "work_mode", "phd_required", "educational_requirements",
      "experience_requirements", "deadline", "deadline_display", "expiration_status",
      "independent_accessibility_supported", "independent_accessibility_level",
      "application_url", "source_url", "verified_on",
      "inferred_frontier_score", "inferred_tier", "inference_basis"
    ];
    const rows = [headers.join(",")];
    for (const r of records || []) {
      const f = r.verifiedFacts || {};
      const inf = r.inferredRelevance || {};
      const exp = r.expiration || {};
      const acc = f.independentAccessibility || {};
      rows.push([
        r.id, f.title, f.organization, r.roleType, f.domainLabel,
        f.country, f.region, f.workMode, f.phdRequired, f.educationalRequirements,
        f.experienceRequirements, f.deadline || "", f.deadlineDisplay, exp.status,
        Boolean(acc.supported), acc.level || "",
        f.applicationUrl, f.sourceUrl, f.verifiedOn,
        inf.totalScore, inf.tier, inf.classificationBasis || "rule_based_text_inference"
      ].map(csvEscape).join(","));
    }
    return rows.join("\n") + "\n";
  }

  function exportJson(records, meta) {
    return JSON.stringify({
      exportedAt: new Date().toISOString(),
      disclaimer: "Verified source facts and deterministic rule-based inferred relevance are stored in separate fields.",
      datasetMeta: meta || {},
      count: (records || []).length,
      opportunities: records || []
    }, null, 2) + "\n";
  }

  return {
    canonicalizeUrl,
    normalizeTextToken,
    duplicateFingerprint,
    detectDuplicates,
    evaluateExpiration,
    classifyOpportunity,
    assignSections,
    filterOpportunities,
    exportCsv,
    exportJson
  };
});
