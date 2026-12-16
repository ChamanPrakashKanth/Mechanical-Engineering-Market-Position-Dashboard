"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const core = require("../frontier/core.js");
const rules = require("../frontier/rules.json");
const sourcesDoc = require("../frontier/sources.json");
const data = require("../frontier/data.json");

const root = path.resolve(__dirname, "..");

test("frontier dataset integrity: required fields, https links, and strict verified/inferred separation", () => {
  assert.ok(data.opportunities.length >= 25, "Expected at least 25 verified opportunities");
  assert.equal(core.detectDuplicates(data.opportunities).duplicateCount, 0);

  const sourceMap = new Map(sourcesDoc.sources.map(s => [s.id, s]));
  for (const opp of data.opportunities) {
    assert.ok(sourceMap.has(opp.sourceId), `Unknown sourceId: ${opp.sourceId}`);
    const f = opp.verifiedFacts;
    assert.ok(f.title && f.organization && f.domain && f.domainLabel);
    assert.ok(f.problemStatement && f.problemStatement.length > 40);
    assert.ok(Array.isArray(f.technicalCapabilities) && f.technicalCapabilities.length >= 1);
    assert.ok(f.educationalRequirements);
    assert.ok(f.experienceRequirements);
    assert.ok(f.geographicRestrictions);
    assert.ok(f.deadlineDisplay);
    assert.ok(f.verifiedOn);
    assert.ok(f.independentAccessibility && typeof f.independentAccessibility.supported === "boolean");
    assert.match(f.applicationUrl, /^https:\/\//);
    assert.match(f.sourceUrl, /^https:\/\//);

    const inf = opp.inferredRelevance;
    assert.equal(inf.isInferred, true);
    assert.equal(inf.classificationBasis, "rule_based_text_inference");
    assert.ok(inf.totalScore >= 0 && inf.totalScore <= 100);
    assert.equal(Object.keys(inf.dimensions).length, 7);
  }

  for (const manualId of ["tifr_positions", "drdo_rac", "pppl_careers", "pixxel_darwinbox"]) {
    const src = sourceMap.get(manualId);
    assert.ok(src, `Missing documented manual source: ${manualId}`);
    assert.equal(src.automated, false);
    assert.equal(src.status, "manual_only");
  }
});

test("JS FrontierCore classifier matches Python build output identically and penalizes fluff", () => {
  for (const opp of data.opportunities) {
    const recomputed = core.classifyOpportunity(opp, rules);
    assert.equal(recomputed.totalScore, opp.inferredRelevance.totalScore, `Score mismatch on ${opp.id}`);
    assert.equal(recomputed.tier, opp.inferredRelevance.tier, `Tier mismatch on ${opp.id}`);
    for (const dimId of Object.keys(recomputed.dimensions)) {
      assert.equal(
        recomputed.dimensions[dimId].score,
        opp.inferredRelevance.dimensions[dimId].score,
        `Dimension ${dimId} mismatch on ${opp.id}`
      );
    }
  }

  const fluffRecord = {
    id: "fluff-sample",
    verifiedFacts: {
      title: "Rockstar Ninja 10x Thought Leader Influencer",
      organization: "Famous Prestige Corp",
      domainLabel: "Marketing",
      problemStatement: "Join a synergy hustle team.",
      technicalCapabilities: [],
      educationalRequirements: "PhD",
      phdRequired: true,
      experienceRequirements: "10 years",
      sourceUrl: "https://example.org/fluff",
      verifiedOn: "2026-12-16"
    }
  };
  const scored = core.classifyOpportunity(fluffRecord, rules);
  assert.ok(scored.fluffPenalty >= 15);
  assert.ok(scored.totalScore <= 10);
});

test("duplicate detection and expiration tracking handle tracking params, shared portals, and deadlines", () => {
  const sample = [
    {
      id: "a",
      verifiedFacts: {
        title: "Quantum Engineer",
        organization: "Lab One",
        sourceUrl: "https://lab.example.org/jobs/1",
        applicationUrl: "https://apply.example.org/?id=1&utm_source=x"
      }
    },
    {
      id: "b",
      verifiedFacts: {
        title: "Quantum Engineer",
        organization: "Lab One",
        sourceUrl: "https://www.lab.example.org/jobs/1/",
        applicationUrl: "https://apply.example.org/?id=1&ref=newsletter"
      }
    }
  ];
  const dup = core.detectDuplicates(sample);
  assert.equal(dup.duplicateCount, 2);

  assert.equal(core.evaluateExpiration({ verifiedFacts: { deadline: "2026-12-10" } }, "2026-12-16").status, "expired");
  assert.equal(core.evaluateExpiration({ verifiedFacts: { deadline: "2026-12-31" } }, "2026-12-16").status, "closing_soon");
  assert.equal(core.evaluateExpiration({ verifiedFacts: { deadline: "2027-02-15" } }, "2026-12-16").status, "open");
  assert.equal(core.evaluateExpiration({ verifiedFacts: { deadline: null, deadlineType: "rolling" } }, "2026-12-16").status, "rolling");
});

test("static HTML, methodology page, RSS feed, and sitemap integration are valid", () => {
  const indexHtml = fs.readFileSync(path.join(root, "frontier/index.html"), "utf8");
  const methodHtml = fs.readFileSync(path.join(root, "frontier/methodology.html"), "utf8");
  const feedXml = fs.readFileSync(path.join(root, "frontier/feed.xml"), "utf8");
  const sitemap = fs.readFileSync(path.join(root, "sitemap.xml"), "utf8");

  assert.match(indexHtml, /rel="canonical" href="https:\/\/chamanprakashkanth\.github\.io\/Mechanical-Engineering-Market-Position-Dashboard\/frontier\/"/);
  assert.match(methodHtml, /rel="canonical" href="https:\/\/chamanprakashkanth\.github\.io\/Mechanical-Engineering-Market-Position-Dashboard\/frontier\/methodology\.html"/);
  assert.ok(sitemap.includes("/frontier/</loc>"));
  assert.ok(sitemap.includes("/frontier/methodology.html</loc>"));

  for (const opp of data.opportunities) {
    assert.ok(indexHtml.includes(`id="${opp.id}"`), `Missing static card for ${opp.id}`);
  }
  assert.equal((feedXml.match(/<item>/g) || []).length, data.opportunities.length);
});

test("interactive Frontier terminal filters, sections, search, and exports work deterministically", async () => {
  const nodes = new Map();
  const makeNode = (id, initialVal = "") => ({
    id,
    value: initialVal,
    innerHTML: "",
    textContent: "",
    options: [{ value: "all" }],
    dataset: {},
    listeners: {},
    appendChild(opt) { this.options.push(opt); },
    addEventListener(type, fn) { this.listeners[type] = fn; },
    setAttribute(k, v) { this[k] = v; },
    querySelectorAll() { return []; }
  });
  for (const [id, val] of [
    ["opportunities-grid", ""], ["result-count", ""], ["section-banner", ""], ["section-tabs", ""],
    ["filter-search", ""], ["filter-domain", "all"], ["filter-role-type", "all"], ["filter-region", "all"],
    ["filter-phd", "all"], ["filter-access", "all"], ["filter-deadline", "active"], ["filter-sort", "score"],
    ["btn-reset", ""], ["btn-export-json", ""], ["btn-export-csv", ""]
  ]) {
    nodes.set(id, makeNode(id, val));
  }

  let exportedBlob = null;
  class FakeURL extends URL {
    static createObjectURL(b) { exportedBlob = b; return "blob:frontier-test"; }
    static revokeObjectURL() {}
  }

  const context = {
    window: { FrontierCore: core },
    document: {
      getElementById: id => nodes.get(id) || null,
      createElement: () => ({ value: "", textContent: "", href: "", download: "", click() {} })
    },
    fetch: async () => ({ ok: true, json: async () => structuredClone(data) }),
    URL: FakeURL,
    URLSearchParams,
    Blob,
    Set,
    Date,
    location: { search: "" },
    setTimeout: fn => fn()
  };

  await vm.runInNewContext(fs.readFileSync(path.join(root, "frontier/app.js"), "utf8"), context);
  assert.match(nodes.get("result-count").textContent, /Showing 28 of 28/);

  // Filter by India region
  nodes.get("filter-region").value = "India";
  nodes.get("filter-region").listeners.change();
  assert.match(nodes.get("result-count").textContent, /Showing 10 of 28/);
  assert.match(nodes.get("opportunities-grid").innerHTML, /BARC OCES/);

  // Filter by search query
  nodes.get("filter-region").value = "all";
  nodes.get("filter-region").listeners.change();
  nodes.get("filter-search").value = "stellarator";
  nodes.get("filter-search").listeners.input();
  assert.match(nodes.get("opportunities-grid").innerHTML, /Proxima Fusion/);
  assert.doesNotMatch(nodes.get("opportunities-grid").innerHTML, /Sarvam AI/);

  // Export CSV preserves provenance
  nodes.get("btn-export-csv").listeners.click();
  const csvText = await exportedBlob.text();
  assert.match(csvText, /inferred_frontier_score/);
  assert.match(csvText, /Proxima Fusion/);

  // Reset returns all active records
  nodes.get("btn-reset").listeners.click();
  assert.match(nodes.get("result-count").textContent, /Showing 28 of 28/);
});
