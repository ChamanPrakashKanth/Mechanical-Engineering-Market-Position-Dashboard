"""Build an accessible quick-download index from existing standard-parts entries."""
from html import escape
from html.parser import HTMLParser
from pathlib import PurePosixPath
import re

# Summary dimensions are nominal model dimensions, not standardized fits.
DETAILS = {
    "go-no-go-plug-gauge": ("Fixtures", "Ø10.00 / Ø10.30 mm plugs; three nominal bores"),
    "three-point-support-plane": ("Fixtures", "Three Ø6 × 8 mm pads; 0.30 mm fourth-pad gap"),
    "m8-joint": ("Fasteners", "M8 × 25; 12 mm plate grip"),
    "locating-pin-fixture": ("Fixtures", "Ø10 mm pin; 40 mm nominal pitch"),
    "machine-foot-shim-stack": ("Fixtures", "0.20 + 0.10 mm shims; 0.40 mm gap"),
    "shaft-retaining-ring": ("Shaft assemblies", "Ø20 mm shaft; 1.00 mm nominal axial play"),
    "fixed-floating-bearing": ("Bearing arrangements", "Ø20 mm shaft; 120 mm support span"),
    "keyed-shaft-hub": ("Shaft assemblies", "Ø20 mm shaft; 6 × 6 mm key"),
    "two-piece-shaft-collar": ("Shaft assemblies", "Ø20 mm shaft; 1.00 mm split"),
    "piloted-flange-pair": ("Shaft assemblies", "Ø60 mm flange; Ø20 mm pilot"),
    "flanged-bushing-clearance": ("Bearing arrangements", "Ø12 mm shaft; 0.15 mm nominal aligned centre offset"),
    "shoulder-spacer-clearance": ("Shaft assemblies", "Ø12 mm journal; 1.20 mm chamfer relief"),
    "counterbore-head-clearance": ("Fasteners", "Ø6 mm shank; 0.50 mm nominal head recess"),
    "eccentric-cam-follower": ("Other assemblies", "Ø40 mm disk; 4 mm eccentricity; 8 mm ideal stroke"),
    "gauge-block-stack": ("Fixtures", "20 + 5 + 1.3 mm; 26.300 mm nominal stack"),
    "v-block-centre-height": ("Fixtures", "90° V; Ø20 mm workpiece; 14.142 mm centre height"),
    "slotted-mount-travel": ("Fixtures", "Ø8 mm shank; 20.60 mm centered travel"),
}
GROUPS = ["Fasteners", "Shaft assemblies", "Bearing arrangements", "Fixtures", "Other assemblies"]
ASSET = re.compile(r"^\.\./assets/cad/standard-parts/[a-z0-9-]+\.(step|py|svg)$")


class EntryParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.entries = []
        self.entry = None
        self.heading = False
        self.link = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h3":
            self.entry = {"id": a.get("id", ""), "title": "", "img": None, "links": []}
            self.entries.append(self.entry)
            self.heading = True
        if not self.entry:
            return
        if tag == "img" and ASSET.fullmatch(a.get("src") or "") and a["src"].endswith(".svg") and not self.entry["img"]:
            self.entry["img"] = (a["src"], a.get("alt") or "")
        if tag == "a" and "download" in a and ASSET.fullmatch(a.get("href") or ""):
            self.link = [a["href"], ""]
            self.entry["links"].append(self.link)

    def handle_endtag(self, tag):
        if tag == "h3":
            self.heading = False
        if tag == "a":
            self.link = None

    def handle_data(self, data):
        if self.heading:
            self.entry["title"] += data
        if self.link is not None:
            self.link[1] += data


def make_step_quick_index(section):
    parser = EntryParser()
    parser.feed(section)
    rows = []
    for entry in parser.entries:
        steps = [(url, label) for url, label in entry["links"] if url.endswith(".step")]
        sources = [(url, label) for url, label in entry["links"] if url.endswith(".py")]
        if not steps:
            continue
        stem = PurePosixPath(steps[0][0]).stem
        title = entry["title"].strip()
        fallback = ("Bearing arrangements" if "bearing" in title.lower()
                    else "Shaft assemblies" if "shaft" in title.lower() or "collar" in title.lower()
                    else "Fasteners" if "bolt" in title.lower() or "fastener" in title.lower()
                    else "Fixtures" if "fixture" in title.lower() or "shim" in title.lower()
                    else "Other assemblies")
        group, dims = DETAILS.get(stem, (fallback, "See worked example for dimensions"))
        target = "#" + (entry["id"] or "standard-parts-step")
        preview = ""
        if entry["img"]:
            src, alt = entry["img"]
            preview = f'<img src="{escape(src, quote=True)}" alt="{escape(alt, quote=True)}" loading="lazy" width="128" height="72" style="display:block;width:128px;max-width:100%;height:auto;margin-top:.45rem">'
        links = [f'<a class="cta secondary" download href="{escape(steps[0][0], quote=True)}" aria-label="Download STEP: {escape(title, quote=True)}">STEP</a>']
        for href, label in steps[1:]:
            links.append(f'<a download href="{escape(href, quote=True)}">{escape(label.strip())}</a>')
        for href, label in sources:
            links.append(f'<a download href="{escape(href, quote=True)}" aria-label="Editable Python source: {escape(title, quote=True)}">Python source</a>')
        match = escape(f"{title} {group} {dims} {stem} STEP Python CAD", quote=True)
        rows.append((GROUPS.index(group), title, f'<tr data-step-row="{match}"><th scope="row"><small>{escape(group)}</small><br><a href="{escape(target, quote=True)}">{escape(title)}</a><br><span style="font-weight:normal">{escape(dims)}</span>{preview}</th><td><div style="display:flex;flex-wrap:wrap;align-items:center;gap:.6rem">{"".join(links)}</div></td></tr>'))
    rows.sort(key=lambda row: (row[0], row[1]))
    if not rows:
        return ""
    return (
        '\n<section class="card" id="quick-step-downloads" aria-labelledby="quick-step-heading">'
        '<h2 id="quick-step-heading">Free standard parts CAD downloads (STEP)</h2>'
        '<p>Download original mechanical assemblies as STEP files, with editable Python sources where listed. '
        'These are simplified educational models in millimetres, not supplier-certified standard parts or fabrication drawings. '
        '<a href="#standard-parts-step">Read worked examples and limitations</a>.</p>'
        '<div id="step-filter-controls" hidden><label for="step-search">Filter STEP assemblies</label><br>'
        '<input id="step-search" type="search" placeholder="Bearing, shaft, fastener, fixture…" autocomplete="off"></div>'
        f'<p id="step-count" role="status">{len(rows)} {"assembly" if len(rows) == 1 else "assemblies"}</p>'
        '<div class="table-wrap" style="overflow-x:auto"><table style="width:100%;table-layout:fixed;overflow-wrap:anywhere">'
        '<caption>Model, dimensions and direct downloads</caption><thead><tr><th scope="col">Model and preview</th><th scope="col">Downloads</th></tr></thead><tbody>'
        + "".join(row[2] for row in rows) +
        '</tbody></table></div><script>(function(){const root=document.getElementById("quick-step-downloads");'
        'const input=root.querySelector("#step-search");const rows=[...root.querySelectorAll("[data-step-row]")];'
        'root.querySelector("#step-filter-controls").hidden=false;'
        'input.addEventListener("input",function(){const q=input.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);'
        'let count=0;for(const row of rows){const text=row.dataset.stepRow.toLowerCase();'
        'row.hidden=!q.every(term=>text.includes(term));if(!row.hidden)count++;}'
        'root.querySelector("#step-count").textContent=count+" "+(count===1?"assembly":"assemblies")'
        '+(count?"":" — try shaft, bearing, fastener or fixture");});})();</script></section>\n'
    )
