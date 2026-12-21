#!/usr/bin/env python3
"""Zero-CDN Google Scholar & Entity Graph static site generator for papers.nuclide-research.com.

Emits into dist/:
  - index.html                Master 4-domain archive directory + Person/Organization JSON-LD Entity Graph
  - <slug>/index.html         39 dedicated single-paper landing pages with Highwire Press citation_*
                              meta tags, Schema.org ScholarlyArticle JSON-LD, plain HTML Abstract,
                              direct <5MB PDF link, BibTeX block, GitHub & Medium links, 7 constitutional flags
  - assets/style.css          Self-contained dark luxury academic CSS (0 external CDNs, 0 Google Fonts)
  - robots.txt                Full crawler permission + Sitemap pointer
  - sitemap.xml               Root + all 39 /<slug>/ landing pages + all 39 /pdf/<slug>.pdf URLs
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
    return "\n".join(lines)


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


def render_topbar(cfg: dict, is_root: bool) -> str:
    home_href = "/" if not is_root else "/"
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="{home_href}">NUCLIDE<span>.PAPERS</span></a>
    <nav class="nav" aria-label="Primary navigation">
      <a href="/">All 39 Papers</a>
      <a href="{esc(cfg['main_site_url'])}/">Nuclide Research</a>
      <a href="https://github.com/Nicholas-Michael-Kloster/research-papers">GitHub Archive</a>
      <a href="https://medium.com/@zellkernel">Medium</a>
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
      <a href="https://github.com/Nicholas-Michael-Kloster">GitHub (Nicholas-Michael-Kloster)</a>
      <a href="https://medium.com/@zellkernel">Medium (@zellkernel)</a>
      <a href="https://x.com/nicholasplus">X (@nicholasplus)</a>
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
        "headline": title_clean,
        "name": title_clean,
        "identifier": tr_num,
        "author": {
            "@type": "Person",
            "name": author["name"],
            "alternateName": author["alternate_name"],
            "email": f"mailto:{author['email_author']}",
            "affiliation": {
                "@type": "Organization",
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
{json.dumps(json_ld, indent=2, ensure_ascii=False)}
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


def render_index_page(cfg: dict, papers: list[dict], pdf_records: dict[str, dict]) -> str:
    site_url = cfg["site_url"].rstrip("/")
    author = cfg["author"]
    same_as = author_same_as(cfg)
    total_pages = sum(pdf_records[p["paper_id"]]["pages"] for p in papers)
    max_mb = max(pdf_records[p["paper_id"]]["web_pdf_bytes"] for p in papers) / 1_000_000

    graph_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Person",
                "@id": f"{cfg['main_site_url']}/#nicholas-michael-kloster",
                "name": author["name"],
                "alternateName": author["alternate_name"],
                "jobTitle": "Founder & Independent Researcher",
                "email": f"mailto:{author['email_author']}",
                "url": cfg["main_site_url"],
                "affiliation": {"@id": f"{cfg['main_site_url']}/#organization"},
                "sameAs": same_as,
            },
            {
                "@type": "Organization",
                "@id": f"{cfg['main_site_url']}/#organization",
                "name": cfg["institution"],
                "url": cfg["main_site_url"],
                "email": f"mailto:{author['email_research']}",
                "founder": {"@id": f"{cfg['main_site_url']}/#nicholas-michael-kloster"},
                "sameAs": [
                    cfg["main_site_url"],
                    site_url,
                    "https://github.com/Nicholas-Michael-Kloster",
                ],
            },
            {
                "@type": "CollectionPage",
                "@id": f"{site_url}/#archive",
                "name": f"{cfg['institution']} Research Papers Archive",
                "description": (
                    f"Complete open-access archive of {len(papers)} technical reports and monographs "
                    f"by {author['name']} ({cfg['institution']}) with Highwire Press citation metadata "
                    "and direct searchable PDFs."
                ),
                "url": f"{site_url}/",
                "author": {"@id": f"{cfg['main_site_url']}/#nicholas-michael-kloster"},
                "publisher": {"@id": f"{cfg['main_site_url']}/#organization"},
                "numberOfItems": len(papers),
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
  <link rel="stylesheet" href="/assets/style.css">
  <script type="application/ld+json">
{json.dumps(graph_ld, indent=2, ensure_ascii=False)}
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
    <a class="btn-primary" href="/">Browse All 39 Papers</a>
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
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="12" fill="#070709"/>'
        '<rect x="4" y="4" width="56" height="56" rx="10" fill="none" stroke="#4FD1C5" stroke-width="3"/>'
        '<text x="32" y="42" text-anchor="middle" font-family="monospace" font-weight="700" font-size="28" fill="#4FD1C5">NR</text>'
        "</svg>\n",
        encoding="utf-8",
    )

    # Emit 39 dedicated single-paper landing pages
    for p in papers:
        pid = p["paper_id"]
        rec = pdf_records[pid]
        slug = rec["slug"]
        post_path = posts_dir / f"{pid}-{p['slug']}" / "post.json"
        post = json.loads(post_path.read_text(encoding="utf-8")) if post_path.is_file() else None
        abstract_paras = extract_abstract_paragraphs(p, post)
        ent = ledger.get("entries", {}).get(pid, {})
        raw_med = ent.get("published_url") if ent.get("status") == "published" else None
        medium_url = raw_med.split("?", 1)[0] if raw_med else None

        page_dir = DIST_DIR / slug
        page_dir.mkdir(parents=True, exist_ok=True)
        html_out = render_paper_page(cfg, p, rec, abstract_paras, medium_url)
        (page_dir / "index.html").write_text(html_out, encoding="utf-8")

    # Emit index, 404, robots.txt, sitemap.xml, .well-known/security.txt, Cloudflare _headers
    (DIST_DIR / "index.html").write_text(render_index_page(cfg, papers, pdf_records), encoding="utf-8")
    (DIST_DIR / "404.html").write_text(render_404(cfg), encoding="utf-8")
    site_url = cfg["site_url"].rstrip("/")
    (DIST_DIR / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {site_url}/sitemap.xml\n",
        encoding="utf-8",
    )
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
