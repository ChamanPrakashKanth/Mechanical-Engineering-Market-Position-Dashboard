(function () {
  "use strict";

  const core = typeof window !== "undefined" ? window.FrontierCore : null;
  const grid = document.getElementById("opportunities-grid");
  const countEl = document.getElementById("result-count");
  const bannerEl = document.getElementById("section-banner");
  const sectionTabs = document.getElementById("section-tabs");
  const searchEl = document.getElementById("filter-search");
  const domainEl = document.getElementById("filter-domain");
  const roleTypeEl = document.getElementById("filter-role-type");
  const regionEl = document.getElementById("filter-region");
  const phdEl = document.getElementById("filter-phd");
  const accessEl = document.getElementById("filter-access");
  const deadlineEl = document.getElementById("filter-deadline");
  const sortEl = document.getElementById("filter-sort");
  const resetBtn = document.getElementById("btn-reset");
  const exportJsonBtn = document.getElementById("btn-export-json");
  const exportCsvBtn = document.getElementById("btn-export-csv");

  const state = {
    section: "all",
    search: "",
    domain: "all",
    roleType: "all",
    region: "all",
    phdFilter: "all",
    accessFilter: "all",
    deadlineFilter: "active",
    sortBy: "score"
  };

  let dataset = null;
  let currentFiltered = [];

  function esc(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(raw) {
    try {
      const u = new URL(String(raw || ""));
      return u.protocol === "https:" || u.protocol === "http:" ? u.href : "#";
    } catch {
      return "#";
    }
  }

  function renderCard(rec) {
    const f = rec.verifiedFacts || {};
    const inf = rec.inferredRelevance || {};
    const exp = rec.expiration || {};
    const acc = f.independentAccessibility || {};
    const caps = Array.isArray(f.technicalCapabilities) ? f.technicalCapabilities : [];
    const dims = inf.dimensions ? Object.values(inf.dimensions) : [];
    const phdBadge = f.phdRequired === false ? "No PhD Required" : "PhD Required / Track-Specific";
    const accTag = acc.supported ? '<span class="tag access">Independent / Open Path</span>' : "";

    return (
      `<article class="opp-card" id="${esc(rec.id)}">` +
      `<div class="opp-top">` +
      `<span class="tag domain">${esc(f.domainLabel)}</span>` +
      `<span class="tag role">${esc(rec.roleType)}</span>` +
      accTag +
      `<span class="tag status-${esc(exp.status || "not_stated")}">${esc(exp.label || "Check Notice")}</span>` +
      `</div>` +
      `<h3>${esc(f.title)}</h3>` +
      `<p class="org-line"><strong>${esc(f.organization)}</strong> · ${esc(f.country)} · ${esc(f.workMode)}</p>` +
      `<div class="fact-block">` +
      `<h4>Verified Source Facts</h4>` +
      `<p><strong>Problem addressed:</strong> ${esc(f.problemStatement)}</p>` +
      (f.supportSummary ? `<p><strong>Verified program details:</strong> ${esc(f.supportSummary)}</p>` : "") +
      `<p><strong>Required technical capabilities:</strong></p>` +
      `<ul>${caps.map(c => `<li>${esc(c)}</li>`).join("")}</ul>` +
      `<dl class="fact-grid">` +
      `<div><dt>Education</dt><dd>${esc(f.educationalRequirements)} (${esc(phdBadge)})</dd></div>` +
      `<div><dt>Experience</dt><dd>${esc(f.experienceRequirements)}</dd></div>` +
      `<div><dt>Geography</dt><dd>${esc(f.geographicRestrictions)}</dd></div>` +
      `<div><dt>Deadline</dt><dd>${esc(f.deadlineDisplay)}</dd></div>` +
      `<div><dt>Accessibility</dt><dd>${esc(acc.evidence || "Not stated in source.")}</dd></div>` +
      `<div><dt>Verified on</dt><dd>${esc(f.verifiedOn)}</dd></div>` +
      `</dl>` +
      `<p class="source-links">` +
      `<a href="${esc(safeUrl(f.applicationUrl))}" target="_blank" rel="noopener noreferrer">Original application link ↗</a> · ` +
      `<a href="${esc(safeUrl(f.sourceUrl))}" target="_blank" rel="noopener noreferrer">Official source notice ↗</a>` +
      `</p>` +
      `</div>` +
      `<div class="inferred-block">` +
      `<h4>Inferred Frontier Relevance (Rule-Based · ${esc(inf.totalScore)}/100 · ${esc(inf.tier)})</h4>` +
      `<p class="inferred-note">${esc(inf.note || "")}</p>` +
      `<details><summary>Inspect 7-dimension rule breakdown</summary>` +
      `<ul>${dims.map(d => `<li><strong>${esc(d.label)}:</strong> ${esc(d.score)}/${esc(d.maxScore)} — ${esc(d.explanation)}</li>`).join("")}</ul>` +
      `</details>` +
      `</div>` +
      `</article>`
    );
  }

  function populateSelectors(data) {
    const domains = (data.classificationRules && data.classificationRules.domains) || [];
    if (domainEl && domainEl.options.length <= 1) {
      for (const d of domains) {
        const opt = document.createElement("option");
        opt.value = d.id;
        opt.textContent = d.label;
        domainEl.appendChild(opt);
      }
    }
    const roleTypes = Array.from(new Set((data.opportunities || []).map(r => r.roleType).filter(Boolean))).sort();
    if (roleTypeEl && roleTypeEl.options.length <= 1) {
      for (const rt of roleTypes) {
        const opt = document.createElement("option");
        opt.value = rt;
        opt.textContent = rt;
        roleTypeEl.appendChild(opt);
      }
    }
  }

  function syncBanner() {
    if (!dataset || !bannerEl) return;
    const secs = (dataset.classificationRules && dataset.classificationRules.sections) || [];
    const found = secs.find(s => s.id === state.section);
    if (found) bannerEl.textContent = found.summary;
  }

  function applyFilters() {
    if (!dataset || !core) return;
    state.search = searchEl ? searchEl.value : "";
    state.domain = domainEl ? domainEl.value : "all";
    state.roleType = roleTypeEl ? roleTypeEl.value : "all";
    state.region = regionEl ? regionEl.value : "all";
    state.phdFilter = phdEl ? phdEl.value : "all";
    state.accessFilter = accessEl ? accessEl.value : "all";
    state.deadlineFilter = deadlineEl ? deadlineEl.value : "active";
    state.sortBy = sortEl ? sortEl.value : "score";

    currentFiltered = core.filterOpportunities(dataset.opportunities || [], state);
    if (grid) {
      grid.innerHTML = currentFiltered.length
        ? currentFiltered.map(renderCard).join("")
        : '<div class="empty-state">No verified opportunities match your current filter combination. Try resetting filters or switching to "Include expired archive".</div>';
    }
    if (countEl) {
      countEl.textContent = `Showing ${currentFiltered.length} of ${(dataset.opportunities || []).length} verified opportunities`;
    }
    syncBanner();
  }

  function setSection(sectionId) {
    state.section = sectionId || "all";
    if (sectionTabs) {
      for (const btn of sectionTabs.querySelectorAll(".tab-btn")) {
        btn.setAttribute("aria-pressed", btn.dataset.section === state.section ? "true" : "false");
      }
    }
    applyFilters();
  }

  function triggerDownload(content, filename, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 500);
  }

  function applyUrlParams() {
    if (typeof location === "undefined" || !location.search) return;
    const params = new URLSearchParams(location.search);
    const sec = params.get("section");
    const dom = params.get("domain");
    const reg = params.get("region");
    const q = params.get("search");
    if (dom && domainEl) domainEl.value = dom;
    if (reg && regionEl) regionEl.value = reg;
    if (q && searchEl) searchEl.value = q;
    if (sec) setSection(sec);
  }

  function bindEvents() {
    if (sectionTabs) {
      sectionTabs.addEventListener("click", ev => {
        const btn = ev.target && ev.target.closest ? ev.target.closest(".tab-btn") : null;
        if (btn && btn.dataset.section) setSection(btn.dataset.section);
      });
    }
    for (const el of [searchEl, domainEl, roleTypeEl, regionEl, phdEl, accessEl, deadlineEl, sortEl]) {
      if (!el) continue;
      el.addEventListener(el === searchEl ? "input" : "change", applyFilters);
    }
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        if (searchEl) searchEl.value = "";
        if (domainEl) domainEl.value = "all";
        if (roleTypeEl) roleTypeEl.value = "all";
        if (regionEl) regionEl.value = "all";
        if (phdEl) phdEl.value = "all";
        if (accessEl) accessEl.value = "all";
        if (deadlineEl) deadlineEl.value = "active";
        if (sortEl) sortEl.value = "score";
        setSection("all");
      });
    }
    if (exportJsonBtn) {
      exportJsonBtn.addEventListener("click", () => {
        if (!core || !dataset) return;
        triggerDownload(core.exportJson(currentFiltered, dataset.stats), "mechintel-frontier-opportunities.json", "application/json");
      });
    }
    if (exportCsvBtn) {
      exportCsvBtn.addEventListener("click", () => {
        if (!core) return;
        triggerDownload(core.exportCsv(currentFiltered), "mechintel-frontier-opportunities.csv", "text/csv;charset=utf-8");
      });
    }
  }

  async function init() {
    bindEvents();
    try {
      const resp = await fetch("data.json");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      dataset = await resp.json();
      populateSelectors(dataset);
      applyUrlParams();
      applyFilters();
    } catch (err) {
      if (countEl) {
        countEl.textContent = "Interactive JSON load failed; displaying pre-rendered verified static records.";
      }
    }
  }

  return init();
})();
