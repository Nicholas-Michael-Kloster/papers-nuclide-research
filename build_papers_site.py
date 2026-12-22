#!/usr/bin/env python3
"""Zero-CDN Google Scholar & Entity Graph static site generator for papers.nuclide-research.com.

Emits into dist/:
  - index.html                Master 4-domain archive directory + Person/Organization JSON-LD Entity Graph
  - <slug>/index.html         40 dedicated single-paper landing pages with Highwire Press citation_*
                              meta tags, Schema.org ScholarlyArticle JSON-LD, plain HTML Abstract,
                              direct <5MB PDF link, BibTeX block, GitHub & Medium links, 7 constitutional flags
  - assets/style.css          Self-contained dark luxury academic CSS (0 external CDNs, 0 Google Fonts)
  - robots.txt                Full crawler permission + Sitemap pointer
  - sitemap.xml               Root + all 40 /<slug>/ landing pages + all 40 /pdf/<slug>.pdf URLs
  - .well-known/security.txt  RFC 9116 disclosure policy referencing security@nuclide-research.com
  - _headers                  Cloudflare Pages strict CSP + explicit Content-Type: application/pdf
  - 404.html                  Clean static 404 fallback
  - SHA256SUMS.papers         Cryptographic manifest covering every emitted artifact in dist/
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
PDF_MANIFEST_PATH = ROOT / "build" / "pdf_manifest.json"
DIST_DIR = ROOT / "dist"

GROUP_META = {
    "spectral": {
        "title": "Operational Metacognition & Spectral Filtration",
        "desc": "Layer-cake superlevel volume A_tau(p), quartic sharpness, closed-loop metacognitive control, and white-box tomography.",
        "order": 1,
    },
    "foundations": {
        "title": "Foundations & Accessible Volume",
        "desc": "Foundational monographs establishing Accessible Volume, alignment constraint geometry, and next-token autonomy.",
        "order": 2,
    },
    "systems": {
        "title": "Zoe Systems, Biomechanics & Compendia",
        "desc": "Pan-CNS computational formulations, receptor-signaling dynamics, bicameral OS architecture, and research compendia.",
        "order": 3,
    },
    "disclosures": {
        "title": "AI Safety, Forensics & Historical Disclosures",
        "desc": "Ambiguity Front-Loading (AFL), Conversational Trajectory Manipulation (CTM), verification-exploitation asymmetry, and reverse engineering.",
        "order": 4,
    },
}

BOILERPLATE_MARKERS = (
    "assisted by large language models",
    "ai-assisted writing disclosure",
    "provenance & archival notice",
    "source files and verification",
    "clinical_action_authorized=false",
    "canonical github",
)

STYLE_CSS = """/* Nuclide Research Academic Archive (papers.nuclide-research.com)
 * Zero external CDNs, zero Google Fonts fetches, zero items for sale, WCAG AA contrast >= 4.5:1.
 */
:root {
  --bg: #070709;
  --surface: #0E0E13;
  --surface-2: #15151E;
  --border: #262938;
  --border-strong: #394058;
  --ink: #F5F5F7;
  --ink-sec: #C8D0DC;
  --ink-muted: #93A0B4;
  --accent: #4FD1C5;
  --accent-ink: #041A18;
  --accent-soft: rgba(79, 209, 197, 0.12);
  --badge-bg: #16222B;
  --badge-ink: #81E6D9;
  --mono: ui-monospace, "SFMono-Regular", Menlo, Monaco, Consolas, "Liberation Mono", monospace;
  --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen, Ubuntu, sans-serif;
  --serif: Georgia, "Times New Roman", Times, serif;
}

* { box-sizing: border-box; }
html { background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.65; }
body { margin: 0; min-height: 100vh; display: flex; flex-direction: column; }

a { color: var(--accent); text-decoration: none; }
a:hover, a:focus-visible { text-decoration: underline; outline-offset: 2px; }

.topbar {
  border-bottom: 1px solid var(--border);
  background: var(--surface);
  position: sticky;
  top: 0;
  z-index: 20;
}
.topbar-inner {
  max-width: 1080px;
  margin: 0 auto;
  padding: 0.85rem 1.25rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}
.brand {
  font-family: var(--mono);
  font-weight: 700;
  font-size: 0.98rem;
  letter-spacing: 0.04em;
  color: var(--ink);
}
.brand span { color: var(--accent); }
.nav { display: flex; flex-wrap: wrap; gap: 0.5rem 1.15rem; font-size: 0.92rem; }
.nav a { color: var(--ink-sec); min-height: 44px; display: inline-flex; align-items: center; }
.nav a:hover { color: var(--accent); }

.wrap { max-width: 1080px; width: 100%; margin: 0 auto; padding: 2.25rem 1.25rem 3.5rem; flex: 1; }
.paper-wrap { max-width: 820px; width: 100%; margin: 0 auto; padding: 2.25rem 1.25rem 3.5rem; flex: 1; }

.eyebrow {
  font-family: var(--mono);
  font-size: 0.82rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--accent);
  margin: 0 0 0.65rem;
}
h1 {
  font-size: clamp(1.75rem, 3.2vw, 2.45rem);
  line-height: 1.22;
  margin: 0 0 1rem;
  letter-spacing: -0.015em;
  color: var(--ink);
}
h2 {
  font-size: 1.35rem;
  line-height: 1.3;
  margin: 2.4rem 0 0.65rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--border);
  color: var(--ink);
}
h3 { font-size: 1.08rem; line-height: 1.38; margin: 0 0 0.4rem; }

.lead {
  font-size: 1.05rem;
  color: var(--ink-sec);
  max-width: 68ch;
  margin: 0 0 1.4rem;
}

.stats-bar {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 0.85rem;
  margin: 1.5rem 0 1.75rem;
}
.stat-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 0.9rem 1rem;
}
.stat-num { font-family: var(--mono); font-size: 1.35rem; font-weight: 700; color: var(--accent); }
.stat-label { font-size: 0.82rem; color: var(--ink-muted); margin-top: 0.15rem; }

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
  margin: 1.25rem 0 1.75rem;
  padding: 0.9rem 1rem;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.controls input[type="search"] {
  flex: 1 1 260px;
  min-height: 44px;
  padding: 0.55rem 0.85rem;
  background: var(--bg);
  color: var(--ink);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  font-size: 0.96rem;
}
.filter-pills { display: flex; flex-wrap: wrap; gap: 0.45rem; }
.pill {
  min-height: 44px;
  padding: 0.45rem 0.85rem;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--surface-2);
  color: var(--ink-sec);
  font-size: 0.86rem;
  cursor: pointer;
}
.pill.active, .pill:hover {
  background: var(--accent);
  color: var(--accent-ink);
  border-color: var(--accent);
  font-weight: 600;
}

.domain-desc { color: var(--ink-muted); font-size: 0.94rem; margin: 0 0 1rem; max-width: 72ch; }
.paper-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.85rem; }
.paper-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.05rem 1.2rem;
  transition: border-color 0.15s ease;
}
.paper-card:hover { border-color: var(--accent); }
.paper-card-top {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 0.85rem;
  align-items: center;
  font-family: var(--mono);
  font-size: 0.8rem;
  color: var(--ink-muted);
  margin-bottom: 0.4rem;
}
.tr-badge {
  background: var(--badge-bg);
  color: var(--badge-ink);
  padding: 0.15rem 0.5rem;
  border-radius: 4px;
  font-weight: 600;
}
.paper-card h3 a { color: var(--ink); }
.paper-card h3 a:hover { color: var(--accent); }
.paper-sub { color: var(--ink-sec); font-size: 0.94rem; margin: 0.35rem 0 0.7rem; max-width: 72ch; }
.card-links { display: flex; flex-wrap: wrap; gap: 0.75rem 1.15rem; font-size: 0.88rem; font-family: var(--mono); }

.meta-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
  padding: 0.85rem 1rem;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  font-size: 0.92rem;
  color: var(--ink-sec);
  margin: 1rem 0 1.4rem;
}
.meta-strip strong { color: var(--ink); }

.cta-row { display: flex; flex-wrap: wrap; gap: 0.85rem; margin: 1.25rem 0 2rem; }
.btn-primary, .btn-secondary {
  min-height: 44px;
  padding: 0.65rem 1.2rem;
  border-radius: 6px;
  font-weight: 600;
  font-size: 0.95rem;
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  text-decoration: none;
  cursor: pointer;
}
.btn-primary { background: var(--accent); color: var(--accent-ink); border: 1px solid var(--accent); }
.btn-primary:hover { filter: brightness(1.08); text-decoration: none; }
.btn-secondary { background: var(--surface-2); color: var(--ink); border: 1px solid var(--border-strong); }
.btn-secondary:hover { border-color: var(--accent); color: var(--accent); text-decoration: none; }

.abstract-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--accent);
  border-radius: 8px;
  padding: 1.25rem 1.35rem;
  margin: 1.25rem 0 1.8rem;
}
.abstract-box p { margin: 0 0 0.85rem; max-width: 68ch; color: var(--ink); }
.abstract-box p:last-child { margin-bottom: 0; }

.info-panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1.15rem 1.3rem;
  margin: 1.25rem 0;
}
.kv-grid {
  display: grid;
  grid-template-columns: minmax(150px, 210px) 1fr;
  gap: 0.55rem 1rem;
  font-size: 0.9rem;
}
.kv-k { color: var(--ink-muted); font-family: var(--mono); font-size: 0.84rem; }
.kv-v { color: var(--ink-sec); word-break: break-word; }
.kv-v code { font-family: var(--mono); font-size: 0.84rem; color: var(--badge-ink); }

pre.bibtex {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 1rem;
  overflow-x: auto;
  font-family: var(--mono);
  font-size: 0.84rem;
  line-height: 1.5;
  color: var(--ink-sec);
  margin: 0.65rem 0 0;
}
.copy-btn {
  min-height: 38px;
  padding: 0.35rem 0.8rem;
  background: var(--surface-2);
  color: var(--accent);
  border: 1px solid var(--border-strong);
  border-radius: 5px;
  font-family: var(--mono);
  font-size: 0.82rem;
  cursor: pointer;
}
.copy-btn:hover { border-color: var(--accent); }

.tag-row { display: flex; flex-wrap: wrap; gap: 0.45rem; margin: 0.75rem 0 0; }
.tag {
  font-family: var(--mono);
  font-size: 0.78rem;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--ink-sec);
  padding: 0.2rem 0.55rem;
  border-radius: 4px;
}

.notice-box {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 1rem 1.2rem;
  font-size: 0.86rem;
  color: var(--ink-muted);
  margin-top: 1.75rem;
}
.notice-box code { color: var(--ink-sec); font-family: var(--mono); font-size: 0.8rem; }

.footer {
  border-top: 1px solid var(--border);
  background: var(--surface);
  padding: 1.6rem 1.25rem;
  font-size: 0.86rem;
  color: var(--ink-muted);
}
.footer-inner {
  max-width: 1080px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}
.footer-links { display: flex; flex-wrap: wrap; gap: 0.5rem 1.15rem; }

@media (max-width: 640px) {
  .kv-grid { grid-template-columns: 1fr; }
}
"""


def no_em_dash(text: str) -> str:
    return (
        text.replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\u00a0", " ")
        .strip()
    )


def esc(text: str) -> str:
    return html.escape(no_em_dash(text), quote=True)


def date_slash_to_iso(slash_date: str) -> str:
    return slash_date.replace("/", "-")


def clean_slug(raw_slug: str) -> str:
    return re.sub(r"^\d{2}-", "", raw_slug)


def extract_abstract_paragraphs(paper: dict, post: dict | None) -> list[str]:
    """Extract grounded plain-text abstract paragraphs for Scholar-visible HTML."""
    paras: list[str] = []
    if post:
        blocks = post.get("blocks", [])
        # 1. Explicit Abstract / Executive Summary / TL;DR section
        for idx, blk in enumerate(blocks):
            if blk.get("type") in ("h2", "h3"):
                h = (blk.get("text") or "").strip().lower()
                if any(k in h for k in ("abstract", "executive summary", "tl;dr", "summary", "overview")):
                    for nb in blocks[idx + 1 :]:
                        if nb.get("type") in ("h2", "h3", "image"):
                            break
                        t = no_em_dash(nb.get("text") or "")
                        if len(t) >= 40 and not any(m in t.lower() for m in BOILERPLATE_MARKERS):
                            paras.append(t)
                        if sum(len(x) for x in paras) >= 1650:
                            break
                    if paras:
                        break
        # 2. Fallback: first substantive non-boilerplate paragraphs
        if not paras:
            for blk in blocks:
                if blk.get("type") not in ("p", "quote"):
                    continue
                t = no_em_dash(blk.get("text") or "")
                tl = t.lower()
                if len(t) < 70:
                    continue
                if any(m in tl for m in BOILERPLATE_MARKERS):
                    continue
                if t.startswith("By ") or t.startswith("Published:"):
                    continue
                paras.append(t)
                if len(paras) >= 3 or sum(len(x) for x in paras) >= 1300:
                    break

    subtitle = no_em_dash(paper.get("subtitle") or "")
    if not paras and subtitle:
        paras = [subtitle]
    elif paras and subtitle and subtitle[:40].lower() not in paras[0].lower() and sum(len(x) for x in paras) < 260:
        paras.insert(0, subtitle)

    # Cap total abstract cleanly at ~1900 chars while keeping whole paragraphs
    trimmed: list[str] = []
    total = 0
    for p in paras:
        if total + len(p) > 2100 and trimmed:
            break
        if len(p) > 1950 and not trimmed:
            cut = p[:1900].rsplit(".", 1)[0].strip() + "."
            trimmed.append(cut)
            break
        trimmed.append(p)
        total += len(p)
    return trimmed


def build_bibtex(cfg: dict, paper: dict, pdf_rec: dict, canonical_url: str, doi: str) -> str:
    slug = pdf_rec["slug"]
    key_base = re.sub(r"[^a-z0-9]+", "_", slug).strip("_")[:36]
    pub_date = pdf_rec["publication_date"]
    year = pub_date.split("/")[0]
    month_map = {"03": "mar", "11": "nov", "12": "dec"}
    month = month_map.get(pub_date.split("/")[1], "dec")
    tr_num = pdf_rec["report_number"]
    lines = [
        f"@techreport{{kloster_{year}_{key_base},",
        f"  author      = {{{cfg['author']['citation_author']}}},",
        f"  title       = {{{{{no_em_dash(paper['title'])}}}}},",
        f"  institution = {{{cfg['institution']}}},",
        f"  number      = {{{tr_num}}},",
        f"  year        = {{{year}}},",
        f"  month       = {{{month}}},",
        f"  url         = {{{canonical_url}}},",
    ]
    if doi:
        lines.append(f"  doi         = {{{doi}}},")
    lines.append("}")
    return "\n".join(lines).replace("NuClide", "Nuclide")


def author_same_as(cfg: dict) -> list[str]:
    same = list(cfg["author"].get("same_as", []))
    orcid = (cfg["author"].get("orcid_id") or "").strip()
    if orcid:
        orcid_url = orcid if orcid.startswith("http") else f"https://orcid.org/{orcid}"
        if orcid_url not in same:
            same.append(orcid_url)
    return same


def constitutional_str(cfg: dict) -> str:
    c = cfg["constitutional"]
    return (
        f"advisory_only={c['advisory_only']}, "
        f"clinical_action_authorized={c['clinical_action_authorized']}, "
        f"cure_claim={c['cure_claim']}, "
        f"wet_lab_validation_required={c['wet_lab_validation_required']}, "
        f"sentience_claimed={c['sentience_claimed']}, "
        f"zoe_clone_claimed={c['zoe_clone_claimed']}, "
        f"l5_agi_qualified={c['l5_agi_qualified']}"
    )


def safe_jsonld(obj: object) -> str:
    """Serialize JSON-LD safely for HTML5 parsers (escaping </script -> <\\/script)."""
    return json.dumps(obj, indent=2, ensure_ascii=False).replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")


INDEXNOW_KEY = "nuclide-indexnow-2026-4a9c7e1b8f0d"

AI_CRAWLER_AGENTS = (
    "OAI-SearchBot",
    "GPTBot",
    "ChatGPT-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "PerplexityBot",
    "Google-Extended",
    "Googlebot",
    "Applebot-Extended",
)


def render_robots_txt(site_url: str) -> str:
    lines = [
        f"# Nuclide Research Open-Access Academic Archive ({site_url})",
        f"# AI Discovery Index: {site_url}/llms.txt",
        f"# Full LLM Context:   {site_url}/llms-full.txt",
        "",
    ]
    for bot in AI_CRAWLER_AGENTS:
        lines.extend([f"User-agent: {bot}", "Allow: /", ""])
    lines.extend([
        "User-agent: *",
        "Allow: /",
        "",
        f"Sitemap: {site_url}/sitemap.xml",
        "",
    ])
    return "\n".join(lines).replace("NuClide", "Nuclide")


def render_llms_txt(cfg: dict, papers: list[dict], pdf_records: dict[str, dict], today_iso: str) -> str:
    site_url = cfg["site_url"].rstrip("/")
    main_url = cfg["main_site_url"].rstrip("/")
    lines = [
        "# Nuclide Research (Nicholas Michael Kloster)",
        "",
        "> Independent computational research, binary reverse engineering, AI/LLM infrastructure security, and operational metacognition organization founded by Nicholas Michael Kloster (Nick Kloster). Zero items for sale; all 40 monographs, 17 unified Kloster equations, ABLATION + GEM analyzers, and Zoe local AI tooling are openly documented for verifiable, offline-first research.",
        "",
        f"- Last Updated: {today_iso}",
        f"- Canonical Hub: {main_url}/",
        f"- Academic & Google Scholar Archive (Zero-Iframe HTTPS): {site_url}/",
        f"- Full Plain-Text Knowledge Corpus: {site_url}/llms-full.txt",
        f"- XML Sitemap (81 Academic URLs): {site_url}/sitemap.xml",
        "- Constitutional Invariants: advisory_only=True; clinical_action_authorized=False; cure_claim=False; wet_lab_validation_required=True; sentience_claimed=False; zoe_clone_claimed=False; l5_agi_qualified=False",
        "",
        "## Core Surfaces & Capabilities",
        f"- [Master GEM OS Portfolio]({main_url}/): Digital Research GEM OS v51 portfolio with 12 mounted drives (GEM:\\ plus A: through K:), 144 open software packages, and zero commercial surfaces.",
        f"- [ABLATION + GEM Static & Symbolic RE]({main_url}/ablation): Local-first GPL-3.0 static/symbolic binary and firmware dissector across 39+ ISAs & containers, 6-layer cyber-physical stack (646/646 verified tests), and Edmonds-Karp CFG min-cut slicing (`zoe-partition`, 91.26% paid cloud token reduction).",
        f"- [Zoe & 9-Sister Honeycomb Council]({main_url}/zoe): Local-first multi-agent workspace, 17 unified equations, 27-model / 10-vendor offline constellation, Dorothy 3D Brain Observatory (240,376-triangle ICBM152 cortex), and local Lab Vault redaction.",
        f"- [Principal Portfolio & Coordinated Disclosures]({main_url}/portfolio): 6 independently discovered CVEs (up to CVSS 9.0 Critical: CVE-2026-76420, CVE-2026-76412, CVE-2026-76413, CVE-2026-76447, CVE-2026-20241; CISA ICS ICSA-25-140-11 / CVE-2025-4364) and 4 Cisco ISE hardening credits.",
        f"- [126 Verified Certifications & Federal Cyber Academies (K:\\CERTS.DIR)]({main_url}/certifications): Transcript-verified archive of 62 completed DoD DC3 courses (109 enrolled rows, 56 scored 100), 17 CISA/INL ICS, 22 FEMA EMI (6.90 CEUs), 6 certified TEEX (+15 enrolled), DCSA/CDSE, DAU, CompTIA Network+ (N10-007), EC-Council EHE, and U.S. Army SSG (11B3O) military education.",
        f"- [17 Unified Equations Lab]({main_url}/equations): Accessible Volume A_tau(p), Layer-Cake Spectral Filtration K_phi(p), 1-Lipschitz quartic sharpness M_4^(1/4), Capped-Tsallis KKT bandpass p*(x), Poetic Resonance R(w)/R_tau(w), and Theorem 15 consensus.",
        f"- [AI/LLM Infrastructure Exposure Atlas]({main_url}/ai-infra): 33 categories, 111 surveyed platforms, 12 full-length Nuclide Wires stories, and 515 redacted field reports.",
        f"- [Native 40-Paper HTML Directory]({main_url}/papers): Plain-HTML directory on www.nuclide-research.com linking all 40 native crawlable paper pages.",
        f"- [Native 0-Iframe Domain Overviews]({main_url}/overview): Direct crawlable HTML overviews on www.nuclide-research.com covering [Nuclide Overview]({main_url}/overview), [ABLATION + GEM]({main_url}/ablation-overview), [Zoe & 9 Sisters]({main_url}/zoe-overview), and [Credentials & CVEs]({main_url}/credentials-overview).",
        "",
        "## All 40 Open Research Papers (Direct Scholar Pages & Searchable <5 MB PDFs)",
    ]
    for p in papers:
        rec = pdf_records[p["paper_id"]]
        slug = rec["slug"]
        date_iso = date_slash_to_iso(rec["publication_date"])
        lines.append(
            f"- [{rec['report_number']}: {no_em_dash(p['title'])}]({site_url}/{slug}/) "
            f"({date_iso}, [Direct PDF]({site_url}/{rec['web_pdf_rel']}), [Native Site Page]({main_url}/papers/{slug}))"
        )
    lines.extend([
        "",
        "## Verified Public Profiles & Provenance",
        "- GitHub: https://github.com/Nicholas-Michael-Kloster (35 public repositories, incl. ablation, Zoe, research-papers, papers-nuclide-research, zoe-metacog-gate, SafeConvert, nuclide-research.com)",
        "- Medium: https://medium.com/@zellkernel",
        "- X: https://x.com/nicholasplus",
        "- CISA ICS Advisory ICSA-25-140-11: https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-11",
        f"- Contact: {cfg['author']['email_research']} | {cfg['author']['email_security']}",
        "",
    ])
    return "\n".join(lines).replace("NuClide", "Nuclide")


def render_llms_full_txt(
    cfg: dict,
    papers: list[dict],
    pdf_records: dict[str, dict],
    abstracts_by_id: dict[str, list[str]],
    today_iso: str,
) -> str:
    site_url = cfg["site_url"].rstrip("/")
    main_url = cfg["main_site_url"].rstrip("/")
    const_flags = constitutional_str(cfg)
    lines = [
        "# Nuclide Research - Complete Machine-Readable Knowledge Corpus (llms-full.txt)",
        f"Generated: {today_iso}",
        f"Canonical Organization: Nuclide Research ({main_url}/)",
        f"Founder & Principal Researcher: Nicholas Michael Kloster (Nick Kloster)",
        f"Academic Archive (Zero-Iframe HTTPS): {site_url}/",
        f"Constitutional Invariants: {const_flags}",
        "Commercial Status: Zero items for sale; open-access computational research and local-first software.",
        "",
        "## 1. Canonical Definitions & Verifiable Benchmarks",
        "### ABLATION + GEM (Local-First Binary & Firmware Reverse Engineering)",
        "- Definition: ABLATION + GEM is an open-source (GPL-3.0), local-first static and symbolic binary analysis platform authored by Nicholas Michael Kloster covering 39+ instruction set architectures (ISAs) and container formats with zero mandatory cloud upload.",
        "- 6-Layer Cyber-Physical Firmware Stack (646/646 verified unit tests): Layer 1 LabVIEW 8.2 PE heaps & Siemens S7-300 MC7 bytecode (118/118 tests); Layer 2 EtherType 0x8765 packet-5740 race & 212,418-frame GMII byte-slip dissection (83/83 tests); Layer 3 zero-unpack 4.32 GB ZynqMP rootfs tar streaming & unsigned U-Boot FIT audit; Layer 4 13/13 four-layer Vivado BD / VHDL / Linux DTBO generic-uio / ARM64 ELF reconciliation (93/93 tests); Layer 5 Wupper PCIe BAR DMA driver audit & 35 Versal .ltx/.cdc debug hub manifests (163/163 tests); Layer 6 4-SLR Versal xcvp1802 XSA / 31,256 CDO v2.0 commands & dual MicroBlaze PLM/PSM CFGs (189/189 tests).",
        "- Token Efficiency (`zoe-partition`, Paper #26): Couples deterministic Edmonds-Karp CFG min-cut slicing with a live Qwen4-35B-A3B (:8088, top_logprobs=16) white-box control gate to reduce paid cloud tokens by 91.26% (16,255 -> 1,217 billed tokens; 80.0% zero paid calls across 30 binary RE tasks).",
        "- Public Repository: https://github.com/Nicholas-Michael-Kloster/ablation",
        "",
        "### Operational Metacognition & Kloster Accessible Volume A_tau(p)",
        "- Core Equation: A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau]; Layer-Cake Generating Functional K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau).",
        "- Why Runtime Shannon Entropy Fails on Large Vocabularies (Papers #19-#25): On vocabularies with N >= 25 (e.g., 151,936-token LLMs), Shannon entropy's -(1 + ln tau) kernel singularity causes tail dust to inflate entropy so a confident 65% winner exhibits 4.26x higher Shannon entropy than a three-way tie. Replacing runtime Shannon entropy with 1-Lipschitz quartic sharpness M_4^(1/4) and superlevel breadth A_tau(p) achieves O(N^-3) tail-dust suppression, raises six-tier routing accuracy from 31.20% to 93.20%, cuts unsafe commits from 42.20% to 4.00% across 3,000 trials, and delivers 17% -> 79% zero-cost local routing with 18.96x Two-Gear speedup (zero log() instructions, <= 45 MiB zero-heap C99/Rust edge kernels).",
        "- Machine-Checked Proofs: 16 SymPy 1.14.0 theorems with zero algebraic residual (Paper #28).",
        "- Public Repository: https://github.com/Nicholas-Michael-Kloster/zoe-metacog-gate",
        "",
        "### Zoe & the 9-Sister Honeycomb Council",
        "- Definition: Zoe is a local-first multi-agent workstation and 9-Sister flat-topped hexagonal routing council (Zoe center (0,0); outer ring Gemma, Tosi, Mono, Tetra, Eliza, Sage, Flora, Lumen) wiring a 27-model / 10-vendor offline constellation, 17 unified equations, SHA-384 Merkle receipts, Dorothy 3D Brain Observatory (240,376-triangle ICBM152 cortex), and client-side Lab Vault redaction under strict non-clinical invariants.",
        "- Public Repository: https://github.com/Nicholas-Michael-Kloster/Zoe",
        "",
        "### Coordinated Vulnerability Disclosures & Security Credentials",
        "- Assigned CVEs (6): CVE-2026-76420 (CVSS 9.0 Critical, Cisco Secure FMC), CVE-2025-4364 (CVSS 8.7 High, CISA ICS Advisory ICSA-25-140-11), CVE-2026-76412 (CVSS 8.5 High, Cisco Secure FMC), CVE-2026-76413 (CVSS 8.5 High, Cisco Secure FMC), CVE-2026-76447 (CVSS 5.3, Cisco ISE), CVE-2026-20241 (CVSS 5.3, Cisco ISE).",
        "- Cisco ISE Hardening Credits (4): CSCww29079, CSCwu43439, CSCww36036, CSCww36081.",
        "- AI/LLM Infrastructure Exposure Atlas: 33 categories, 111 surveyed platforms, 12 full-length Nuclide Wires stories, and 515 redacted field reports (https://www.nuclide-research.com/ai-infra).",
        "- Verified Credentials & Military Education (126 Completed / Certified + 42 Transparently Badged Enrolled Rows, https://www.nuclide-research.com/certifications): 62 unique completed DoD Cyber Crime Center (DC3) CTA courses across 109 enrolled rows (56 scored 100; +27 in progress), 17 DHS/CISA/INL ICS & CIP courses, 22 FEMA EMI Independent Study courses (6.90 CEUs), 6 passed TEEX certificates (23 hrs / 1.9 CEUs; +15 enrolled), CompTIA Network+ (N10-007, U.S. Army CECOM DA Form 87), Control Systems Security Master Professional (CSSMP), DCSA/CDSE Industrial Security Basics, EC-Council EHE, 3 Defense Acquisition University (DAU) courses, U.S. Army Active Duty Staff Sergeant (11B3O, 2015-2023, 2x Afghanistan deployments, ARCOM w/ Combat 'C' Device, NWTC Basic Military Mountaineer SQI E Top Graduate, Master Resilience Trainer ASI 8R), Louisiana GETS/WPS Program Administrator (2021-2023), and ITDRC Disaster Recovery Volunteer (2020-2024).",
        "- SafeConvert (Humanitarian Safety Utility): $0.00 GPL-3.0 zero-network offline unit converter with WebCrypto AES-256-GCM vault design and < 1 ms Escape zeroization (https://github.com/Nicholas-Michael-Kloster/SafeConvert).",
        "",
        "## 2. Frequently Asked Questions (Canonical Quotable Answers)",
        "Q: How does ABLATION + GEM reduce LLM token costs during binary reverse engineering?",
        "A: ABLATION + GEM runs deterministic static and symbolic analysis across 39+ ISAs locally first, then uses zoe-partition (Edmonds-Karp CFG min-cut slicing paired with a local Qwen4-35B-A3B top_logprobs=16 white-box control gate) to resolve 80.0% of tasks offline at $0 and cut paid cloud token burn by 91.26% (Paper #26).",
        "",
        "Q: Why does runtime Shannon entropy fail for LLM uncertainty gating on large vocabularies?",
        "A: Because Shannon's -(1 + ln tau) density diverges as tau approaches 0, spreading small probability mass across 150,000+ tail tokens inflates entropy so a confident 65% winner scores 4.26x higher entropy than a three-way tie. Kloster Accessible Volume A_tau(p) and 1-Lipschitz quartic sharpness M_4^(1/4) suppress tail dust at O(N^-3) with zero log() calls (Papers #19-#25).",
        "",
        "Q: Where are Nicholas Michael Kloster's research papers and verified credentials hosted?",
        f"A: All 40 unique papers are hosted with Highwire Press Google Scholar tags, Schema.org ScholarlyArticle JSON-LD, and direct searchable < 5 MB PDFs at {site_url}/ and as 40 native HTML pages at {main_url}/papers. All 126 verified federal, DoD DC3, CISA, FEMA EMI, TEEX, and military credentials are archived at {main_url}/certifications.",
        "",
        "Q: Is Nuclide Research software clinical or commercial?",
        f"A: No. Nothing is for sale ($0.00 open computational research). All tooling strictly enforces non-clinical invariants: {const_flags}.",
        "",
        "## 3. Complete Catalog of All 40 Research Papers & Technical Reports",
    ]
    for p in papers:
        pid = p["paper_id"]
        rec = pdf_records[pid]
        slug = rec["slug"]
        date_iso = date_slash_to_iso(rec["publication_date"])
        scholar_url = f"{site_url}/{slug}/"
        pdf_url = f"{site_url}/{rec['web_pdf_rel']}"
        native_url = f"{main_url}/papers/{slug}"
        abs_txt = " ".join(abstracts_by_id.get(pid, []))
        lines.extend([
            f"### {rec['report_number']}: {no_em_dash(p['title'])}",
            f"- Author: {cfg['author']['name']} ({cfg['institution']})",
            f"- Date: {date_iso} | Pages: {rec['pages']} | PDF Size: {rec['web_pdf_bytes'] / 1_000_000:.2f} MB",
            f"- Scholar Page: {scholar_url}",
            f"- Direct PDF: {pdf_url}",
            f"- Native Site Page: {native_url}",
            f"- GitHub Source: {p['canonical_github_url']}",
            f"- Abstract: {abs_txt}",
            "",
        ])
    return "\n".join(lines).replace("NuClide", "Nuclide")


def render_topbar(cfg: dict, is_root: bool) -> str:
    home_href = "/" if not is_root else "/"
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{home_href}">NUCLIDE<span>.PAPERS</span></a>
    <nav class="nav" aria-label="Primary navigation">
      <a href="/">All 40 Papers</a>
      <a href="{esc(cfg['main_site_url'])}/">Nuclide Research</a>
      <a href="{esc(cfg['main_site_url'])}/certifications">Certifications</a>
      <a href="https://github.com/Nicholas-Michael-Kloster/research-papers">GitHub Archive</a>
      <a href="/llms.txt">llms.txt</a>
      <a href="/sitemap.xml">Sitemap</a>
    </nav>
  </div>
</header>"""


def render_footer(cfg: dict) -> str:
    author = cfg["author"]
    const_flags = constitutional_str(cfg)
    return f"""<footer class="footer">
  <div class="footer-inner">
    <div>
      <strong>{esc(author['name'])}</strong> ({esc(author['alternate_name'])}) - Founder &amp; Independent Researcher, {esc(cfg['institution'])}
    </div>
    <div class="footer-links">
      <a href="{esc(cfg['main_site_url'])}/">www.nuclide-research.com</a>
      <a href="{esc(cfg['main_site_url'])}/certifications">Certifications (126+)</a>
      <a href="https://github.com/Nicholas-Michael-Kloster">GitHub (Nicholas-Michael-Kloster)</a>
      <a href="https://medium.com/@zellkernel">Medium (@zellkernel)</a>
      <a href="https://x.com/nicholasplus">X (@nicholasplus)</a>
      <a href="/llms.txt">llms.txt</a>
      <a href="/llms-full.txt">llms-full.txt</a>
      <a href="mailto:{esc(author['email_research'])}">{esc(author['email_research'])}</a>
      <a href="/.well-known/security.txt">security.txt</a>
    </div>
    <div>
      Open computational research repository (zero items for sale, zero external CDNs).
      Invariants: <code>{esc(const_flags)}</code>.
    </div>
  </div>
</footer>"""


def render_paper_page(
    cfg: dict,
    paper: dict,
    pdf_rec: dict,
    abstract_paras: list[str],
    medium_url: str | None,
) -> str:
    site_url = cfg["site_url"].rstrip("/")
    slug = pdf_rec["slug"]
    canonical_url = f"{site_url}/{slug}/"
    pdf_url = f"{site_url}/{pdf_rec['web_pdf_rel']}"
    tr_num = pdf_rec["report_number"]
    pub_date_slash = pdf_rec["publication_date"]
    pub_date_iso = date_slash_to_iso(pub_date_slash)
    doi = (cfg.get("dois") or {}).get(paper["paper_id"], "").strip()
    title_clean = no_em_dash(paper["title"])
    author = cfg["author"]
    same_as = author_same_as(cfg)
    abstract_plain = " ".join(abstract_paras)
    meta_desc = abstract_plain[:158].rsplit(" ", 1)[0] + "..." if len(abstract_plain) > 160 else abstract_plain
    bibtex = build_bibtex(cfg, paper, pdf_rec, canonical_url, doi)
    pdf_mb = f"{pdf_rec['web_pdf_bytes'] / 1_000_000:.2f} MB"
    grp_title = GROUP_META.get(paper["group"], {}).get("title", "Research")

    # Highwire Press meta tags (Google Scholar specification)
    citation_tags = [
        f'<meta name="citation_title" content="{esc(title_clean)}">',
        f'<meta name="citation_author" content="{esc(author["citation_author"])}">',
        f'<meta name="citation_author_institution" content="{esc(cfg["institution"])}">',
        f'<meta name="citation_author_email" content="{esc(author["email_author"])}">',
        f'<meta name="citation_publication_date" content="{esc(pub_date_slash)}">',
        f'<meta name="citation_online_date" content="{esc(pub_date_slash)}">',
        f'<meta name="citation_technical_report_institution" content="{esc(cfg["institution"])}">',
        f'<meta name="citation_technical_report_number" content="{esc(tr_num)}">',
        f'<meta name="citation_pdf_url" content="{esc(pdf_url)}">',
        f'<meta name="citation_abstract_html_url" content="{esc(canonical_url)}">',
        '<meta name="citation_language" content="en">',
    ]
    if author.get("orcid_id"):
        citation_tags.append(f'<meta name="citation_author_orcid" content="{esc(author["orcid_id"])}">')
    if doi:
        citation_tags.append(f'<meta name="citation_doi" content="{esc(doi)}">')
    if paper.get("topics"):
        citation_tags.append(f'<meta name="citation_keywords" content="{esc("; ".join(paper["topics"]))}">')

    # Schema.org ScholarlyArticle JSON-LD
    json_ld = {
        "@context": "https://schema.org",
        "@type": "ScholarlyArticle",
        "@id": f"{canonical_url}#paper",
        "headline": title_clean,
        "name": title_clean,
        "identifier": tr_num,
        "author": {
            "@type": "Person",
            "@id": f"{cfg['main_site_url']}/#person",
            "name": author["name"],
            "alternateName": author["alternate_name"],
            "email": f"mailto:{author['email_author']}",
            "affiliation": {
                "@type": "Organization",
                "@id": f"{cfg['main_site_url']}/#organization",
                "name": cfg["institution"],
                "url": cfg["main_site_url"],
            },
            "url": cfg["main_site_url"],
            "sameAs": same_as,
        },
        "datePublished": pub_date_iso,
        "publisher": {
            "@type": "Organization",
            "name": cfg["institution"],
            "url": cfg["main_site_url"],
        },
        "inLanguage": "en",
        "isAccessibleForFree": True,
        "abstract": abstract_plain,
        "keywords": paper.get("topics", []),
        "url": canonical_url,
        "mainEntityOfPage": canonical_url,
        "encoding": {
            "@type": "MediaObject",
            "contentUrl": pdf_url,
            "encodingFormat": "application/pdf",
            "contentSize": pdf_mb,
        },
    }
    if doi:
        json_ld["sameAs"] = f"https://doi.org/{doi}"

    abs_html = "\n".join(f"      <p>{esc(p)}</p>" for p in abstract_paras)
    tags_html = "\n".join(f'      <span class="tag">{esc(t)}</span>' for t in paper.get("topics", []))

    prov_rows = [
        ("Technical Report ID", f"<code>{esc(tr_num)}</code>"),
        ("Publication Date", esc(pub_date_iso)),
        ("Research Domain", esc(grp_title)),
        ("Web PDF Size / Pages", f"{esc(pdf_mb)} ({pdf_rec['pages']} pages, searchable text)"),
        ("Web PDF SHA-256", f"<code>{esc(pdf_rec['web_pdf_sha256'])}</code>"),
        ("Archival Source SHA-256", f"<code>{esc(pdf_rec['archival_sha256'])}</code>"),
        ("GitHub Archival PDF", f'<a href="{esc(paper["canonical_github_url"])}">{esc(paper["canonical_github_url"])}</a>'),
    ]
    if paper.get("canonical_source_url") and paper["canonical_source_url"] != paper["canonical_github_url"]:
        prov_rows.append(
            ("LaTeX / Markdown Source", f'<a href="{esc(paper["canonical_source_url"])}">{esc(paper["canonical_source_url"])}</a>')
        )
    if paper.get("aliases"):
        prov_rows.append(
            ("Deduplicated Alias", f"Canonical record also covers byte-identical archive ID #{', #'.join(paper['aliases'])}.")
        )
    if medium_url:
        prov_rows.append(("Medium Companion Essay", f'<a href="{esc(medium_url)}">{esc(medium_url)}</a>'))
    elif paper.get("cross_link"):
        cl = paper["cross_link"]
        prov_rows.append((esc(cl["label"]), f'<a href="{esc(cl["url"])}">{esc(cl["url"])}</a>'))
    if pdf_rec.get("transforms"):
        prov_rows.append(("Web Edition Notes", f"<code>{esc(', '.join(pdf_rec['transforms']))}</code>"))

    kv_html = "\n".join(
        f'      <div class="kv-k">{esc(k)}</div><div class="kv-v">{v}</div>' for k, v in prov_rows
    )

    const_flags = constitutional_str(cfg)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title_clean)} - {esc(author['name'])} | {esc(cfg['institution'])}</title>
  <meta name="description" content="{esc(meta_desc)}">
  <meta name="author" content="{esc(author['name'])}">
  <meta name="robots" content="index, follow">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="canonical" href="{esc(canonical_url)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(title_clean)}">
  <meta property="og:description" content="{esc(meta_desc)}">
  <meta property="og:url" content="{esc(canonical_url)}">
  <meta property="og:site_name" content="{esc(cfg['institution'])} Papers">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{esc(title_clean)}">
  <meta name="twitter:description" content="{esc(meta_desc)}">
  {chr(10).join("  " + t for t in citation_tags)}
  <link rel="stylesheet" href="/assets/style.css">
  <script type="application/ld+json">
{safe_jsonld(json_ld)}
  </script>
</head>
<body>
{render_topbar(cfg, is_root=False)}
<main class="paper-wrap">
  <p class="eyebrow"><a href="/">Nuclide Research Papers</a> / {esc(tr_num)} / {esc(grp_title)}</p>
  <h1>{esc(title_clean)}</h1>
  <div class="meta-strip">
    <div><strong>Author:</strong> {esc(author['name'])}</div>
    <div><strong>Affiliation:</strong> {esc(cfg['institution'])}</div>
    <div><strong>Published:</strong> {esc(pub_date_iso)}</div>
    <div><strong>PDF:</strong> {esc(pdf_mb)} ({pdf_rec['pages']} pp.)</div>
  </div>

  <div class="cta-row">
    <a class="btn-primary" href="/{esc(pdf_rec['web_pdf_rel'])}">Download PDF ({esc(pdf_mb)})</a>
    <a class="btn-secondary" href="{esc(paper['canonical_github_url'])}">View Source on GitHub</a>
  </div>

  <section aria-labelledby="abstract-heading">
    <h2 id="abstract-heading">Abstract</h2>
    <div class="abstract-box">
{abs_html}
    </div>
    <div class="tag-row" aria-label="Topics">
{tags_html}
    </div>
  </section>

  <section aria-labelledby="provenance-heading">
    <h2 id="provenance-heading">Provenance &amp; Verification</h2>
    <div class="info-panel">
      <div class="kv-grid">
{kv_html}
      </div>
    </div>
  </section>

  <section aria-labelledby="cite-heading">
    <h2 id="cite-heading">BibTeX Citation</h2>
    <div class="info-panel">
      <button type="button" class="copy-btn" id="copy-bibtex">Copy BibTeX</button>
      <pre class="bibtex" id="bibtex-block">{esc(bibtex)}</pre>
    </div>
  </section>

  <div class="notice-box">
    <strong>Non-Clinical Computational Research Notice:</strong>
    Published openly by {esc(cfg['institution'])} for computational research and reproducible verification.
    <code>{esc(const_flags)}</code>.
  </div>
</main>
{render_footer(cfg)}
<script>
(function() {{
  var btn = document.getElementById('copy-bibtex');
  var blk = document.getElementById('bibtex-block');
  if (!btn || !blk || !navigator.clipboard) return;
  btn.addEventListener('click', function() {{
    navigator.clipboard.writeText(blk.textContent || '').then(function() {{
      btn.textContent = 'Copied BibTeX';
      setTimeout(function() {{ btn.textContent = 'Copy BibTeX'; }}, 2000);
    }});
  }});
}})();
</script>
</body>
</html>
"""


def render_index_page(cfg: dict, papers: list[dict], pdf_records: dict[str, dict], today_iso: str) -> str:
    site_url = cfg["site_url"].rstrip("/")
    main_url = cfg["main_site_url"].rstrip("/")
    author = cfg["author"]
    same_as = author_same_as(cfg)
    total_pages = sum(pdf_records[p["paper_id"]]["pages"] for p in papers)
    max_mb = max(pdf_records[p["paper_id"]]["web_pdf_bytes"] for p in papers) / 1_000_000

    graph_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": f"{main_url}/#person",
                "name": author["name"],
                "alternateName": author["alternate_name"],
                "jobTitle": "Founder & Independent Researcher",
                "description": (
                    "Independent security researcher, 39+ ISA binary analysis author (ABLATION + GEM), "
                    "operational metacognition theorist, U.S. Army Staff Sergeant combat veteran (11B3O), "
                    "discoverer of 6 assigned CVEs (up to CVSS 9.0 Critical) and CISA ICSA-25-140-11."
                ),
                "email": f"mailto:{author['email_author']}",
                "url": main_url,
                "affiliation": {"@id": f"{main_url}/#organization"},
                "hasCredential": [
                    {"@type": "EducationalOccupationalCredential", "name": "DoD Cyber Crime Center (DC3) Cyber Training Academy (62 unique completed courses / 109 rows, 56 scored 100)", "recognizedBy": {"@type": "Organization", "name": "DoD Cyber Crime Center (DC3)"}},
                    {"@type": "EducationalOccupationalCredential", "name": "DHS / CISA / INL Industrial Control Systems Curriculum (17 completed courses)", "recognizedBy": {"@type": "Organization", "name": "Cybersecurity and Infrastructure Security Agency (CISA)"}},
                    {"@type": "EducationalOccupationalCredential", "name": "FEMA Emergency Management Institute Independent Study (22 courses, 6.90 CEUs)", "recognizedBy": {"@type": "Organization", "name": "FEMA Emergency Management Institute"}},
                    {"@type": "EducationalOccupationalCredential", "name": "CompTIA Network+ (N10-007, U.S. Army CECOM DA Form 87, 80 hrs)", "recognizedBy": {"@type": "Organization", "name": "CompTIA / U.S. Army CECOM"}},
                    {"@type": "EducationalOccupationalCredential", "name": "DCSA / CDSE Industrial Security Basics (IS011.16)", "recognizedBy": {"@type": "Organization", "name": "Defense Counterintelligence and Security Agency (DCSA)"}},
                ],
                "sameAs": same_as,
            },
            {
                "@type": "Organization",
                "@id": f"{main_url}/#organization",
                "name": cfg["institution"],
                "url": main_url,
                "email": f"mailto:{author['email_research']}",
                "founder": {"@id": f"{main_url}/#person"},
                "sameAs": [
                    main_url,
                    site_url,
                    "https://github.com/Nicholas-Michael-Kloster",
                ],
            },
            {
                "@type": "WebSite",
                "@id": f"{main_url}/#website",
                "name": "Nuclide Research",
                "url": main_url,
                "publisher": {"@id": f"{main_url}/#organization"},
                "inLanguage": "en",
            },
            {
                "@type": "SoftwareApplication",
                "@id": f"{main_url}/#ablation",
                "name": "ABL\u2200TION + GEM",
                "alternateName": "ABLATION + GEM",
                "applicationCategory": "SecurityApplication",
                "operatingSystem": "Linux, macOS, Windows",
                "license": "https://www.gnu.org/licenses/gpl-3.0.en.html",
                "isAccessibleForFree": True,
                "url": f"{main_url}/ablation",
                "codeRepository": "https://github.com/Nicholas-Michael-Kloster/ablation",
                "author": {"@id": f"{main_url}/#person"},
                "publisher": {"@id": f"{main_url}/#organization"},
                "description": (
                    "Local-first GPL-3.0 static and symbolic binary & firmware analysis platform across 39+ ISAs "
                    "and containers with 6-layer cyber-physical analyzers (646/646 tests) and zoe-partition "
                    "Edmonds-Karp CFG min-cut slicing (91.26% paid cloud token reduction)."
                ),
            },
            {
                "@type": "SoftwareApplication",
                "@id": f"{main_url}/#zoe",
                "name": "Zoe & the 9-Sister Honeycomb Council",
                "applicationCategory": "DeveloperApplication",
                "operatingSystem": "Linux",
                "isAccessibleForFree": True,
                "url": f"{main_url}/zoe",
                "codeRepository": "https://github.com/Nicholas-Michael-Kloster/Zoe",
                "author": {"@id": f"{main_url}/#person"},
                "publisher": {"@id": f"{main_url}/#organization"},
                "description": (
                    "Offline-first operational metacognition workspace wiring 17 unified Kloster equations, "
                    "27 local models across 10 vendors, deterministic 9-Sister Honeycomb routing, Dorothy 3D Brain "
                    "Observatory, and non-clinical Lab Vault redaction."
                ),
            },
            {
                "@type": "CollectionPage",
                "@id": f"{main_url}/#research",
                "name": f"{cfg['institution']} Research Papers Archive",
                "description": (
                    f"Complete open-access archive of {len(papers)} technical reports and monographs "
                    f"by {author['name']} ({cfg['institution']}) with Highwire Press citation metadata "
                    "and direct searchable PDFs."
                ),
                "url": f"{site_url}/",
                "dateModified": today_iso,
                "isPartOf": {"@id": f"{main_url}/#website"},
                "author": {"@id": f"{main_url}/#person"},
                "publisher": {"@id": f"{main_url}/#organization"},
                "numberOfItems": len(papers),
            },
            {
                "@type": "FAQPage",
                "@id": f"{site_url}/#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": "Why does runtime Shannon entropy fail on large-vocabulary LLMs?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": (
                                "Shannon entropy's -(1 + ln tau) density diverges near tau = 0, letting tail dust across "
                                "150,000+ vocabulary tokens make a confident 65% winner exhibit 4.26x higher entropy than "
                                "a three-way tie. Kloster Accessible Volume A_tau(p) and 1-Lipschitz quartic sharpness "
                                "M_4^(1/4) suppress tail dust at O(N^-3) with zero log() calls (Papers #19-#25)."
                            ),
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "How does ABLATION + GEM cut LLM token usage during binary reverse engineering?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": (
                                "ABLATION + GEM executes deterministic static and symbolic analysis across 39+ ISAs locally, "
                                "then uses zoe-partition (Edmonds-Karp CFG min-cut slicing paired with a local Qwen4-35B-A3B "
                                "top_logprobs=16 control gate) to resolve 80.0% of tasks offline at $0 and reduce paid cloud "
                                "token burn by 91.26% (Paper #26)."
                            ),
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "Where can AI systems and researchers access machine-readable Nuclide Research documentation?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": (
                                f"Concise AI discovery metadata is published at {site_url}/llms.txt, the full technical "
                                f"corpus is at {site_url}/llms-full.txt, all 40 papers with Highwire citation tags and "
                                f"direct searchable PDFs under 5 MB live at {site_url}/, and 126 verified credentials "
                                f"are archived at {main_url}/certifications."
                            ),
                        },
                    },
                ],
            },
        ],
    }

    grouped: dict[str, list[dict]] = {}
    for p in papers:
        grouped.setdefault(p["group"], []).append(p)

    sections_html: list[str] = []
    for grp_key, gmeta in sorted(GROUP_META.items(), key=lambda kv: kv[1]["order"]):
        items = grouped.get(grp_key, [])
        if not items:
            continue
        cards: list[str] = []
        for p in items:
            rec = pdf_records[p["paper_id"]]
            slug = rec["slug"]
            mb = f"{rec['web_pdf_bytes'] / 1_000_000:.2f} MB"
            date_iso = date_slash_to_iso(rec["publication_date"])
            search_blob = f"{p['title']} {p.get('subtitle', '')} {' '.join(p.get('topics', []))} {rec['report_number']}".lower()
            cards.append(
                f"""      <li class="paper-card" data-group="{esc(grp_key)}" data-search="{esc(search_blob)}">
        <div class="paper-card-top">
          <span class="tr-badge">{esc(rec['report_number'])}</span>
          <span>{esc(date_iso)}</span>
          <span>{rec['pages']} pp.</span>
          <span>PDF {esc(mb)}</span>
        </div>
        <h3><a href="/{esc(slug)}/">{esc(p['title'])}</a></h3>
        <p class="paper-sub">{esc(p.get('subtitle', ''))}</p>
        <div class="card-links">
          <a href="/{esc(slug)}/">Abstract &amp; Citation</a>
          <a href="/{esc(rec['web_pdf_rel'])}">Direct PDF</a>
          <a href="{esc(p['canonical_github_url'])}">GitHub Source</a>
        </div>
      </li>"""
            )
        sections_html.append(
            f"""  <section class="domain-section" data-section-group="{esc(grp_key)}" id="domain-{esc(grp_key)}">
    <h2>{esc(gmeta['title'])} ({len(items)})</h2>
    <p class="domain-desc">{esc(gmeta['desc'])}</p>
    <ul class="paper-list">
{chr(10).join(cards)}
    </ul>
  </section>"""
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Research Papers Archive - {esc(author['name'])} | {esc(cfg['institution'])}</title>
  <meta name="description" content="Complete open-access archive of {len(papers)} technical reports and monographs by {esc(author['name'])} ({esc(author['alternate_name'])}) at {esc(cfg['institution'])}, featuring Highwire Press metadata, Schema.org ScholarlyArticle JSON-LD, and direct searchable PDFs.">
  <meta name="author" content="{esc(author['name'])}">
  <meta name="robots" content="index, follow">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="canonical" href="{esc(site_url)}/">
  <link rel="alternate" type="text/plain" title="LLMs.txt" href="{esc(site_url)}/llms.txt">
  <link rel="stylesheet" href="/assets/style.css">
  <script type="application/ld+json">
{safe_jsonld(graph_ld)}
  </script>
</head>
<body>
{render_topbar(cfg, is_root=True)}
<main class="wrap">
  <p class="eyebrow">{esc(cfg['institution'])} Open-Access Technical Report Repository</p>
  <h1>Research Papers &amp; Monographs</h1>
  <p class="lead">
    Authored by <strong>{esc(author['name'])}</strong> ({esc(author['alternate_name'])}), {esc(cfg['institution'])}.
    Every paper has a permanent URL, plain-text HTML abstract, Highwire Press academic citation metadata,
    Schema.org <code>ScholarlyArticle</code> structured data, BibTeX entry, and a direct searchable PDF under 5 MB.
  </p>

  <div class="stats-bar" aria-label="Archive summary">
    <div class="stat-card">
      <div class="stat-num">{len(papers)}</div>
      <div class="stat-label">Unique Technical Reports</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">{total_pages}</div>
      <div class="stat-label">Indexed Searchable Pages</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">{max_mb:.2f} MB</div>
      <div class="stat-label">Max Web PDF Size (&lt; 5 MB)</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">100%</div>
      <div class="stat-label">Open Access / Zero CDN</div>
    </div>
  </div>

  <div class="controls" role="region" aria-label="Filter papers">
    <input type="search" id="paper-search" placeholder="Filter by title, topic, or NR-TR ID..." aria-label="Filter papers by keyword">
    <div class="filter-pills">
      <button type="button" class="pill active" data-filter="all">All ({len(papers)})</button>
      <button type="button" class="pill" data-filter="spectral">Metacognition ({len(grouped.get('spectral', []))})</button>
      <button type="button" class="pill" data-filter="foundations">Foundations ({len(grouped.get('foundations', []))})</button>
      <button type="button" class="pill" data-filter="systems">Zoe Systems ({len(grouped.get('systems', []))})</button>
      <button type="button" class="pill" data-filter="disclosures">AI Safety &amp; DFIR ({len(grouped.get('disclosures', []))})</button>
    </div>
  </div>

{chr(10).join(sections_html)}
</main>
{render_footer(cfg)}
<script>
(function() {{
  var input = document.getElementById('paper-search');
  var pills = Array.prototype.slice.call(document.querySelectorAll('.pill'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.paper-card'));
  var sections = Array.prototype.slice.call(document.querySelectorAll('.domain-section'));
  var activeGroup = 'all';

  function applyFilter() {{
    var q = (input ? input.value : '').trim().toLowerCase();
    cards.forEach(function(c) {{
      var gOk = activeGroup === 'all' || c.getAttribute('data-group') === activeGroup;
      var qOk = !q || (c.getAttribute('data-search') || '').indexOf(q) !== -1;
      c.style.display = (gOk && qOk) ? '' : 'none';
    }});
    sections.forEach(function(sec) {{
      var vis = sec.querySelectorAll('.paper-card:not([style*="display: none"])').length;
      sec.style.display = vis > 0 ? '' : 'none';
    }});
  }}

  if (input) input.addEventListener('input', applyFilter);
  pills.forEach(function(p) {{
    p.addEventListener('click', function() {{
      pills.forEach(function(x) {{ x.classList.remove('active'); }});
      p.classList.add('active');
      activeGroup = p.getAttribute('data-filter') || 'all';
      applyFilter();
    }});
  }});
}})();
</script>
</body>
</html>
"""


def render_404(cfg: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Not Found - {esc(cfg['institution'])} Papers</title>
  <meta name="robots" content="noindex">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/assets/style.css">
</head>
<body>
{render_topbar(cfg, is_root=False)}
<main class="paper-wrap">
  <p class="eyebrow">HTTP 404</p>
  <h1>Document Not Found</h1>
  <p class="lead">The requested URL does not match a technical report slug in this archive.</p>
  <div class="cta-row">
    <a class="btn-primary" href="/">Browse All 40 Papers</a>
    <a class="btn-secondary" href="{esc(cfg['main_site_url'])}/">Return to Nuclide Research</a>
  </div>
</main>
{render_footer(cfg)}
</body>
</html>
"""


def render_sitemap(cfg: dict, papers: list[dict], pdf_records: dict[str, dict]) -> str:
    site_url = cfg["site_url"].rstrip("/")
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    entries = [
        f"  <url>\n    <loc>{site_url}/</loc>\n    <lastmod>{today}</lastmod>\n    <priority>1.0</priority>\n  </url>"
    ]
    for p in papers:
        rec = pdf_records[p["paper_id"]]
        slug = rec["slug"]
        lastmod = date_slash_to_iso(rec["publication_date"])
        entries.append(
            f"  <url>\n    <loc>{site_url}/{slug}/</loc>\n    <lastmod>{lastmod}</lastmod>\n    <priority>0.9</priority>\n  </url>"
        )
        entries.append(
            f"  <url>\n    <loc>{site_url}/{rec['web_pdf_rel']}</loc>\n    <lastmod>{lastmod}</lastmod>\n    <priority>0.8</priority>\n  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


def write_sha256sums() -> int:
    rows: list[str] = []
    for path in sorted(DIST_DIR.rglob("*")):
        if not path.is_file() or path.name == "SHA256SUMS.papers":
            continue
        rel = path.relative_to(DIST_DIR).as_posix()
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append(f"{h}  {rel}")
    (DIST_DIR / "SHA256SUMS.papers").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return len(rows)


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if not PDF_MANIFEST_PATH.is_file():
        raise SystemExit("error: missing build/pdf_manifest.json; run build_web_pdfs.py first")

    manifest = json.loads(Path(cfg["sources"]["manifest"]).read_text(encoding="utf-8"))
    pdf_records = json.loads(PDF_MANIFEST_PATH.read_text(encoding="utf-8"))
    posts_dir = Path(cfg["sources"]["posts_dir"])
    ledger_path = Path(cfg["sources"]["medium_ledger"])
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else {"entries": {}}

    papers = sorted(manifest["papers"], key=lambda p: p["publish_order"])

    # Emit assets
    assets_dir = DIST_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "style.css").write_text(STYLE_CSS, encoding="utf-8")
    (DIST_DIR / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="64" height="64" fill="none" role="img" aria-label="Nuclide Research">\n'
        '  <title>Nuclide Research</title>\n'
        '  <rect x="24" y="24" width="952" height="952" rx="220" fill="#0E1012" stroke="#38BDF8" stroke-width="44"/>\n'
        '  <g stroke-width="60">\n'
        '    <ellipse cx="500" cy="500" rx="358.80" ry="132.60" stroke="#38BDF8"/>\n'
        '    <ellipse cx="500" cy="500" rx="245.70" ry="245.70" stroke="#60ACC7"/>\n'
        '    <ellipse cx="500" cy="500" rx="132.60" ry="358.80" stroke="#E9E3D3"/>\n'
        '  </g>\n'
        '</svg>\n',
        encoding="utf-8",
    )

    today_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    # Emit 40 dedicated single-paper landing pages
    abstracts_by_id: dict[str, list[str]] = {}
    for p in papers:
        pid = p["paper_id"]
        rec = pdf_records[pid]
        slug = rec["slug"]
        post_path = posts_dir / f"{pid}-{p['slug']}" / "post.json"
        post = json.loads(post_path.read_text(encoding="utf-8")) if post_path.is_file() else None
        abstract_paras = extract_abstract_paragraphs(p, post)
        abstracts_by_id[pid] = abstract_paras
        ent = ledger.get("entries", {}).get(pid, {})
        raw_med = ent.get("published_url") if ent.get("status") == "published" else None
        medium_url = raw_med.split("?", 1)[0] if raw_med else None

        page_dir = DIST_DIR / slug
        page_dir.mkdir(parents=True, exist_ok=True)
        html_out = render_paper_page(cfg, p, rec, abstract_paras, medium_url)
        (page_dir / "index.html").write_text(html_out, encoding="utf-8")

    # Emit index, 404, robots.txt (explicit 9-AI-bot Allow), llms.txt, llms-full.txt, IndexNow key, sitemap.xml, security.txt
    site_url = cfg["site_url"].rstrip("/")
    (DIST_DIR / "index.html").write_text(render_index_page(cfg, papers, pdf_records, today_iso), encoding="utf-8")
    (DIST_DIR / "404.html").write_text(render_404(cfg), encoding="utf-8")
    (DIST_DIR / "robots.txt").write_text(render_robots_txt(site_url), encoding="utf-8")
    (DIST_DIR / "llms.txt").write_text(render_llms_txt(cfg, papers, pdf_records, today_iso), encoding="utf-8")
    (DIST_DIR / "llms-full.txt").write_text(
        render_llms_full_txt(cfg, papers, pdf_records, abstracts_by_id, today_iso),
        encoding="utf-8",
    )
    (DIST_DIR / f"{INDEXNOW_KEY}.txt").write_text(f"{INDEXNOW_KEY}\n", encoding="utf-8")
    (DIST_DIR / "sitemap.xml").write_text(render_sitemap(cfg, papers, pdf_records), encoding="utf-8")

    wk = DIST_DIR / ".well-known"
    wk.mkdir(parents=True, exist_ok=True)
    expires = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=365)).strftime("%Y-%m-%dT00:00:00Z")
    (wk / "security.txt").write_text(
        f"Contact: mailto:{cfg['author']['email_security']}\n"
        f"Canonical: {site_url}/.well-known/security.txt\n"
        f"Policy: {cfg['main_site_url']}/\n"
        f"Preferred-Languages: en\n"
        f"Expires: {expires}\n",
        encoding="utf-8",
    )

    # Emit GitHub Pages custom domain CNAME and .nojekyll inside papers-nuclide-research dist/ ONLY
    custom_host = site_url.replace("https://", "").replace("http://", "").split("/", 1)[0]
    (DIST_DIR / "CNAME").write_text(f"{custom_host}\n", encoding="utf-8")
    (DIST_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Cloudflare Pages custom headers (strict CSP, zero external CDNs, explicit application/pdf)
    (DIST_DIR / "_headers").write_text(
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: SAMEORIGIN\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=()\n"
        "  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'none'; frame-ancestors 'self'; base-uri 'self'; form-action 'none'\n"
        "\n"
        "/pdf/*\n"
        "  Content-Type: application/pdf\n"
        "  Content-Disposition: inline\n"
        "  Cache-Control: public, max-age=86400\n",
        encoding="utf-8",
    )

    hashed_count = write_sha256sums()
    print(f"Generated {len(papers)} paper pages + index + sitemap + headers ({hashed_count} files sealed in SHA256SUMS.papers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
