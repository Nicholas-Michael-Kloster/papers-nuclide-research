#!/usr/bin/env python3
"""Zero-CDN Google Scholar & Entity Graph static site generator for papers.nuclide-research.com.

Emits into dist/:
  - index.html                Master 4-domain archive directory + Person/Organization JSON-LD Entity Graph
  - <slug>/index.html         40 dedicated single-paper landing pages with Highwire Press citation_*
                              meta tags, Schema.org ScholarlyArticle JSON-LD, plain HTML Abstract,
                              direct <5MB PDF link, BibTeX block, GitHub & Medium links, 7 constitutional flags
  - assets/style.css          Self-contained DeepMind / gemma.ai editorial CSS with Light & Dark modes (0 external CDNs)
  - robots.txt                Full crawler permission + Sitemap pointer
  - sitemap.xml               Root + all 40 /<slug>/ landing pages + all 40 /pdf/<slug>.pdf URLs
  - .well-known/security.txt  RFC 9116 disclosure policy referencing ablation@nuclide-research.com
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

STYLE_CSS = """/* Nuclide Research Papers Archive (papers.nuclide-research.com)
 * Google Editorial Research & Technical Documentation System in Obsidian Dark (#0B0B0D)
 * Zero external CDNs, zero Google Fonts fetches, zero items for sale, inline PDF.js reader.
 */
@font-face {
  font-family: "Google Sans Flex";
  src: url("google-sans-flex.woff2") format("woff2");
  font-weight: 400 600;
  font-style: normal;
  font-display: swap;
}
:root {
  --bg: #0B0B0D;
  --surface: #12141A;
  --surface-alt: #161820;
  --hero-bg: #0B0B0D;
  --hero-border: rgba(255, 255, 255, 0.10);
  --ink: #F8F9FA;
  --ink-sec: #C4C7CE;
  --ink-muted: #9AA0A6;
  --border: rgba(255, 255, 255, 0.10);
  --border-strong: rgba(255, 255, 255, 0.20);
  --accent: #8AB4F8;
  --accent-hover: #AECBFA;
  --accent-soft: rgba(138, 180, 248, 0.14);
  --pill-dark-bg: #FFFFFF;
  --pill-dark-ink: #0B0B0D;
  --pill-light-bg: rgba(255, 255, 255, 0.06);
  --pill-light-ink: #F8F9FA;
  --shadow-soft: 0 8px 32px rgba(0, 0, 0, 0.42);
  --font-sans: "Google Sans Flex", "Google Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace;
  --radius-card: 24px;
  --radius-hero: 28px;
  --radius-pill: 9999px;
  --caustic-a: #60A5FA;
  --caustic-b: #E0F2FE;
  --caustic-c: #6366F1;
  --caustic-glow: rgba(96, 165, 250, 0.48);
  --caustic-bg-a: #102A63;
  color-scheme: dark;
}
html[data-caustic-mood="spectral"]    { --caustic-a: #FF5CAA; --caustic-b: #F472B6; --caustic-c: #7C3AED; --caustic-glow: rgba(255, 92, 170, 0.44); --caustic-bg-a: #45092A; }
html[data-caustic-mood="foundations"] { --caustic-a: #60A5FA; --caustic-b: #E0F2FE; --caustic-c: #6366F1; --caustic-glow: rgba(96, 165, 250, 0.44); --caustic-bg-a: #102A63; }
html[data-caustic-mood="systems"]     { --caustic-a: #34D399; --caustic-b: #CCFBF1; --caustic-c: #38BDF8; --caustic-glow: rgba(52, 211, 153, 0.44); --caustic-bg-a: #083B38; }
html[data-caustic-mood="disclosures"] { --caustic-a: #FBBF24; --caustic-b: #FDE68A; --caustic-c: #F43F5E; --caustic-glow: rgba(244, 63, 94, 0.44); --caustic-bg-a: #3D1220; }

@keyframes causticRingFlow {
  0%, 100% { stroke: var(--caustic-a); stroke-opacity: 0.94; }
  33%      { stroke: var(--caustic-b); stroke-opacity: 0.72; }
  66%      { stroke: var(--caustic-c); stroke-opacity: 0.96; }
}
@keyframes causticBreath {
  0%, 100% { transform: scale(1) rotate(0deg); }
  50%      { transform: scale(1.032) rotate(1.8deg); }
}
.caustic-mark .caustic-rings .cr { stroke: var(--caustic-a); stroke-width: 18; animation: causticRingFlow 7.2s ease-in-out infinite; transition: stroke 550ms ease; }
.gemma-hero-caustic .caustic-rings .cr { stroke: var(--caustic-a); stroke-width: 8.8; animation: causticRingFlow 8.4s ease-in-out infinite; transition: stroke 650ms ease; }
.caustic-rings .cr-0 { animation-delay: 0s; } .caustic-rings .cr-1 { animation-delay: -.45s; }
.caustic-rings .cr-2 { animation-delay: -.9s; } .caustic-rings .cr-3 { animation-delay: -1.35s; }
.caustic-rings .cr-4 { animation-delay: -1.8s; } .caustic-rings .cr-5 { animation-delay: -2.25s; }
.caustic-rings .cr-6 { animation-delay: -2.7s; } .caustic-rings .cr-7 { animation-delay: -3.15s; }
.caustic-rings .cr-8 { animation-delay: -3.6s; } .caustic-rings .cr-9 { animation-delay: -4.05s; }
.caustic-rings .cr-10 { animation-delay: -4.5s; } .caustic-rings .cr-11 { animation-delay: -4.95s; }
.caustic-rings .cr-12 { animation-delay: -5.4s; } .caustic-rings .cr-13 { animation-delay: -5.85s; }
.caustic-rings .cr-14 { animation-delay: -6.3s; } .caustic-rings .cr-15 { animation-delay: -6.75s; }
.brand-icon { width: 24px; height: 24px; flex-shrink: 0; display: block; filter: drop-shadow(0 0 6px var(--caustic-glow)); }
.gemma-hero-caustic {
  position: absolute;
  left: 50%;
  top: 50%;
  width: clamp(280px, 38vw, 440px);
  height: auto;
  margin-left: calc(clamp(280px, 38vw, 440px) * -0.5);
  margin-top: calc(clamp(280px, 38vw, 440px) * -0.5);
  opacity: 0.34;
  pointer-events: none;
  filter: drop-shadow(0 0 32px var(--caustic-glow));
  animation: causticBreath 13s ease-in-out infinite;
}
@media (prefers-reduced-motion: reduce) {
  .caustic-rings .cr, .gemma-hero-caustic { animation: none !important; }
}

*, *::before, *::after { box-sizing: border-box; }
html {
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 16.5px;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
  scroll-behavior: smooth;
  scroll-padding-top: 84px;
}
body {
  margin: 0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg);
  color: var(--ink);
  overflow-x: hidden;
}
body.pdf-fs-open { overflow: hidden; }

a { color: var(--ink); text-decoration: none; }
a:hover, a:focus-visible { color: var(--accent); text-decoration: none; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
code, pre { font-family: var(--font-mono); }

/* Clean Sticky Topbar + Live Google Blog Scroll Progress Bar */
.site-header {
  position: sticky;
  top: 0;
  z-index: 60;
  background: rgba(11, 11, 13, 0.88);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  border-bottom: 1px solid var(--border);
}
.header-top {
  max-width: 1320px;
  margin: 0 auto;
  min-height: 60px;
  padding: 0 clamp(16px, 3vw, 32px);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 20px;
  min-width: 0;
  flex: 1 1 auto;
}
.brand-mark {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 1rem;
  font-weight: 500;
  letter-spacing: -0.015em;
  color: #FFFFFF;
  white-space: nowrap;
  flex-shrink: 0;
}
.brand-mark:hover { color: #FFFFFF; }
.header-actions { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; }
.header-search-pill,
.header-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  height: 36px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border-strong);
  background: rgba(255, 255, 255, 0.04);
  color: var(--ink-sec);
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
}
.header-search-pill:hover,
.header-icon-btn:hover {
  background: rgba(255, 255, 255, 0.10);
  border-color: rgba(255, 255, 255, 0.34);
  color: #FFFFFF;
}
.kbd-hint {
  font-family: var(--font-mono);
  font-size: 0.72rem;
  padding: 2px 6px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  color: var(--ink-muted);
}
.header-subnav {
  display: flex;
  align-items: center;
  gap: 2px;
  overflow-x: auto;
  scrollbar-width: none;
}
.header-subnav::-webkit-scrollbar { display: none; }
.header-subnav a {
  display: inline-flex;
  align-items: center;
  height: 34px;
  padding: 0 12px;
  border-radius: var(--radius-pill);
  font-size: 0.875rem;
  font-weight: 450;
  color: var(--ink-sec);
  white-space: nowrap;
}
.header-subnav a:hover { background: rgba(255, 255, 255, 0.08); color: #FFFFFF; }
.header-subnav a[aria-current="page"] { color: #FFFFFF; font-weight: 500; }

.reading-progress-track {
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2.5px;
  background: transparent;
  pointer-events: none;
}
.reading-progress-bar {
  height: 100%;
  width: 0%;
  background: var(--accent);
  transition: width 80ms linear;
}

/* =========================================================================
 * Root Archive Page (papers.nuclide-research.com/)
 * ========================================================================= */
.wrap { max-width: 1280px; width: 100%; margin: 0 auto; padding: 0 clamp(20px, 4vw, 48px) 80px; flex: 1; }
.paper-wrap { max-width: 856px; width: 100%; margin: 0 auto; padding: 48px clamp(20px, 4vw, 32px) 80px; flex: 1; }

.archive-hero {
  position: relative;
  overflow: hidden;
  padding: clamp(56px, 8vw, 96px) clamp(16px, 4vw, 32px) clamp(44px, 6vw, 72px);
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background-image: radial-gradient(ellipse 68% 72% at 50% 44%, var(--caustic-bg-a) 0%, rgba(11, 11, 13, 0) 74%);
}
.gemma-hero-inner {
  position: relative;
  z-index: 2;
  max-width: 720px;
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.hero-kicker {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--ink-muted);
  margin: 0 0 12px;
}
.archive-hero h1 {
  font-size: clamp(2.25rem, 5vw, 3.6rem);
  font-weight: 400;
  line-height: 1.08;
  letter-spacing: -0.028em;
  color: #FFFFFF;
  margin: 0 0 28px;
  max-width: 18ch;
}
.hero-search-form {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  max-width: 480px;
  padding: 5px 6px 5px 18px;
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.16);
  margin: 0 auto;
}
.hero-search-form input[type="search"] {
  flex: 1;
  min-width: 0;
  border: 0;
  background: transparent;
  color: #FFFFFF;
  font-size: 0.94rem;
  outline: none;
  padding: 8px 0;
}
.hero-search-form input::placeholder { color: var(--ink-muted); }
.search-explore-btn {
  border: 0;
  border-radius: var(--radius-pill);
  padding: 8px 16px;
  background: #FFFFFF;
  color: #0B0B0D;
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
}
.search-explore-btn:hover { opacity: 0.9; }

.pill-row { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; }
.pill-row-left { display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-start; margin: 20px 0 28px; }
.btn-pill-dark, .btn-pill-light, .btn-pill-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 40px;
  padding: 0 20px;
  border-radius: var(--radius-pill);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity 150ms ease, background-color 150ms ease, border-color 150ms ease;
}
.btn-pill-dark {
  background: #FFFFFF;
  color: #0B0B0D;
  border: 1px solid #FFFFFF;
}
.btn-pill-dark:hover { opacity: 0.9; color: #0B0B0D; }
.btn-pill-light {
  background: rgba(255, 255, 255, 0.06);
  color: #F8F9FA;
  border: 1px solid rgba(255, 255, 255, 0.16);
}
.btn-pill-light:hover { background: rgba(255, 255, 255, 0.12); border-color: rgba(255, 255, 255, 0.30); color: #FFFFFF; }
.btn-pill-outline {
  background: transparent;
  color: var(--ink);
  border: 1px solid var(--border-strong);
  min-height: 36px;
  padding: 0 16px;
  font-size: 0.85rem;
}
.btn-pill-outline:hover { background: rgba(255, 255, 255, 0.08); color: #FFFFFF; }

.dm-section {
  padding-top: clamp(48px, 6vw, 72px);
  margin-top: clamp(48px, 6vw, 72px);
  border-top: 1px solid var(--border);
}
.dm-section-first { padding-top: 24px; margin-top: 0; border-top: 0; }
.dm-section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 28px;
}
.dm-section-head h2 {
  font-size: clamp(1.5rem, 2.5vw, 2rem);
  font-weight: 450;
  letter-spacing: -0.02em;
  line-height: 1.2;
  color: #FFFFFF;
  margin: 0;
}

.breakthrough-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 28px;
}
.bt-card { display: flex; flex-direction: column; }
.bt-visual {
  display: block;
  aspect-ratio: 16 / 10;
  border-radius: 20px;
  background: #12141A;
  border: 1px solid rgba(255, 255, 255, 0.08);
  margin-bottom: 16px;
  overflow: hidden;
}
.bt-visual img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 320ms cubic-bezier(0.2, 0, 0, 1);
}
.bt-visual:hover img { transform: scale(1.03); }
.bt-card h3 {
  font-size: 1.15rem;
  font-weight: 450;
  letter-spacing: -0.014em;
  line-height: 1.3;
  margin: 0 0 6px;
  color: #FFFFFF;
}
.bt-card p {
  font-size: 0.92rem;
  color: var(--ink-muted);
  margin: 0 0 12px;
  line-height: 1.48;
}
.learn-more {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.875rem;
  font-weight: 450;
  color: var(--ink-sec);
}
.learn-more:hover { color: var(--accent); }

.filter-pills { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 28px; }
.pill {
  min-height: 36px;
  padding: 0 15px;
  border-radius: var(--radius-pill);
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: transparent;
  color: var(--ink-sec);
  font-size: 0.85rem;
  font-weight: 450;
  cursor: pointer;
}
.pill:hover { background: rgba(255, 255, 255, 0.08); color: #FFFFFF; }
.pill.active { background: #FFFFFF; color: #0B0B0D; border-color: #FFFFFF; font-weight: 500; }

.domain-section { padding-top: 32px; margin-top: 32px; border-top: 1px solid var(--border); }
.domain-section:first-of-type { padding-top: 0; margin-top: 0; border-top: 0; }
.domain-section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 12px;
}
.domain-section h2 { font-size: 1.25rem; font-weight: 450; letter-spacing: -0.015em; margin: 0; color: #FFFFFF; }
.domain-count { font-size: 0.84rem; color: var(--ink-muted); }

.paper-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 44px;
}
.paper-card {
  padding: 22px 0;
  border-bottom: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
}
.paper-card h3 {
  font-size: 1.12rem;
  font-weight: 450;
  letter-spacing: -0.012em;
  line-height: 1.34;
  margin: 0;
}
.paper-card h3 a { color: #F8F9FA; }
.paper-card h3 a:hover { color: var(--accent); }
.card-links {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  font-size: 0.85rem;
  color: var(--ink-muted);
}
.card-links a { color: var(--ink-sec); font-weight: 450; }
.card-links a:hover { color: var(--accent); }

/* =========================================================================
 * Google Blog Editorial Single-Paper Page + Inline PDF.js Reader (/<slug>/)
 * Modeled after blog.google/innovation-and-ai/technology/developers-tools/
 * ========================================================================= */
.article-page {
  width: 100%;
  flex: 1;
  padding: clamp(28px, 4vw, 52px) clamp(18px, 4vw, 32px) 84px;
}

.article-hero {
  max-width: 856px;
  margin: 0 auto 36px;
}
.article-breadcrumb {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 0.85rem;
  font-weight: 500;
  color: var(--accent);
  margin: 0 0 22px;
}
.article-breadcrumb a { color: var(--accent); }
.article-breadcrumb a:hover { color: var(--accent-hover); text-decoration: underline; }
.article-breadcrumb .bc-sep { color: var(--ink-muted); font-weight: 400; }

.article-hero h1 {
  font-size: clamp(2rem, 4.5vw, 3.35rem);
  font-weight: 400;
  line-height: 1.14;
  letter-spacing: -0.024em;
  color: #FFFFFF;
  margin: 0 0 28px;
}

.article-lead-grid {
  display: grid;
  grid-template-columns: 128px minmax(0, 1fr);
  gap: 16px 28px;
  align-items: start;
  margin-bottom: 28px;
}
.article-date-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.84rem;
  line-height: 1.4;
  color: var(--ink-muted);
  padding-top: 4px;
}
.article-lead-copy {
  font-size: clamp(1.06rem, 1.4vw, 1.22rem);
  font-weight: 400;
  line-height: 1.5;
  color: var(--ink-sec);
  margin: 0;
}

.article-byline-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px 24px;
  padding: 18px 0;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}
.article-author-block {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.article-author-name {
  font-size: 0.94rem;
  font-weight: 500;
  color: #FFFFFF;
}
.article-author-role {
  font-size: 0.84rem;
  color: var(--ink-muted);
}
.article-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
}
.action-pill-primary {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 38px;
  padding: 0 18px;
  border-radius: var(--radius-pill);
  border: 0;
  background: #FFFFFF;
  color: #0B0B0D;
  font-size: 0.86rem;
  font-weight: 500;
  cursor: pointer;
}
.action-pill-primary:hover { opacity: 0.9; color: #0B0B0D; }
.action-ghost {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 38px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: transparent;
  color: var(--ink-sec);
  font-size: 0.84rem;
  font-weight: 450;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease, border-color 140ms ease;
}
.action-ghost:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.28);
  color: #FFFFFF;
}

/* Wide Rounded Inline PDF Reader Stage (Exact Google Hero-Media Proportion) */
.pdf-reader-wrap {
  max-width: 1020px;
  margin: 0 auto 48px;
}
.pdf-reader-shell {
  background: #111319;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 24px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-soft);
}
.pdf-reader-shell.is-fullscreen {
  position: fixed;
  inset: 0;
  z-index: 200;
  border-radius: 0;
  border: 0;
  background: #0B0B0D;
}
.pdf-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  padding: 12px 18px;
  background: #161922;
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
}
.pdf-tb-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.pdf-tb-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  min-width: 34px;
  padding: 0 12px;
  border-radius: var(--radius-pill);
  border: 1px solid rgba(255, 255, 255, 0.15);
  background: rgba(255, 255, 255, 0.05);
  color: #F8F9FA;
  font-size: 0.82rem;
  font-weight: 500;
  cursor: pointer;
}
.pdf-tb-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.30);
}
.pdf-tb-btn:disabled { opacity: 0.38; cursor: default; }
.pdf-tb-btn-primary {
  background: #FFFFFF;
  color: #0B0B0D;
  border-color: #FFFFFF;
}
.pdf-tb-btn-primary:hover:not(:disabled) { opacity: 0.9; background: #FFFFFF; color: #0B0B0D; }
.pdf-page-jump {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.84rem;
  color: var(--ink-sec);
  font-variant-numeric: tabular-nums;
}
.pdf-page-input {
  width: 48px;
  height: 34px;
  padding: 0 6px;
  text-align: center;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: #0B0B0D;
  color: #FFFFFF;
  font-size: 0.84rem;
  font-family: var(--font-mono);
}
.pdf-stage {
  position: relative;
  height: min(78vh, 880px);
  overflow: auto;
  -webkit-overflow-scrolling: touch;
  padding: 24px 16px 32px;
  background: #0E1016;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.pdf-reader-shell.is-fullscreen .pdf-stage {
  height: auto;
  flex: 1 1 auto;
}
.pdf-status {
  margin: 12px auto 16px;
  padding: 10px 18px;
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.06);
  color: var(--ink-sec);
  font-size: 0.88rem;
}
.pdf-status.is-error { color: #F28B82; background: rgba(234, 67, 53, 0.14); }
.pdf-pages {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 18px;
  width: 100%;
}
.pdf-page-sheet {
  position: relative;
  background: #FFFFFF;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
  max-width: 100%;
}
.pdf-page-canvas {
  display: block;
  margin: 0 auto;
}
.pdf-page-badge {
  position: absolute;
  right: 10px;
  bottom: 10px;
  padding: 3px 9px;
  border-radius: var(--radius-pill);
  background: rgba(11, 11, 13, 0.72);
  color: #E8EAED;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  pointer-events: none;
}
.pdf-noscript-frame {
  width: 100%;
  height: 760px;
  border: 0;
  display: block;
}

/* DeepMind Institute 2-Column Editorial Layout (Sticky Left Contents + Reading Column) */
.inst-grid {
  max-width: 1120px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  gap: 56px;
  align-items: start;
}
.inst-toc {
  position: sticky;
  top: 84px;
  align-self: start;
}
.inst-toc-title {
  font-size: 1.05rem;
  font-weight: 500;
  color: #FFFFFF;
  margin: 0 0 14px;
  letter-spacing: -0.012em;
}
.inst-toc-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
.inst-toc-list li {
  position: relative;
  border-bottom: 1px solid var(--border);
}
.inst-toc-list a {
  display: block;
  padding: 12px 0;
  font-size: 0.9rem;
  line-height: 1.38;
  color: var(--ink-muted);
  transition: color 160ms ease;
}
.inst-toc-list a:hover { color: #FFFFFF; }
.inst-toc-list a.is-active {
  color: #FFFFFF;
  font-weight: 500;
}
.inst-toc-list li::after {
  content: "";
  position: absolute;
  left: 0;
  bottom: -1px;
  height: 1.5px;
  width: 0%;
  background: var(--accent);
  transition: width 220ms ease;
}
.inst-toc-list li.is-active::after {
  width: 100%;
}
.inst-content {
  min-width: 0;
  max-width: 680px;
}

/* Mobile Sticky Bottom Contents Bar (Exact institute.deepmind.com Functionality) */
.mobile-toc-bar {
  display: none;
}
.mobile-toc-sheet {
  position: fixed;
  inset: 0;
  z-index: 150;
  background: rgba(11, 11, 13, 0.88);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}
.mobile-toc-sheet[hidden] { display: none; }
.mobile-toc-panel {
  background: #12141A;
  border-top: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 24px 24px 0 0;
  padding: 20px 20px 28px;
  max-height: 72dvh;
  overflow-y: auto;
}
.mobile-toc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.mobile-toc-head strong { font-size: 1rem; color: #FFFFFF; font-weight: 500; }
.mobile-toc-close {
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(255, 255, 255, 0.06);
  color: #FFFFFF;
  border-radius: var(--radius-pill);
  height: 32px;
  padding: 0 12px;
  font-size: 0.82rem;
  cursor: pointer;
}
.mobile-toc-panel ul { list-style: none; margin: 0; padding: 0; }
.mobile-toc-panel li { border-bottom: 1px solid var(--border); }
.mobile-toc-panel a {
  display: block;
  padding: 13px 0;
  font-size: 0.96rem;
  color: var(--ink-sec);
}
.mobile-toc-panel a.is-active { color: #FFFFFF; font-weight: 500; }

/* Centered 680px Editorial Reading Column (Exact Google Blog Measure) */
.article-body {
  min-width: 0;
}
.article-section {
  margin-top: 40px;
  padding-top: 32px;
  border-top: 1px solid var(--border);
}
.article-section-first {
  margin-top: 0;
  padding-top: 0;
  border-top: 0;
}
.article-section h2 {
  font-size: clamp(1.38rem, 2.2vw, 1.72rem);
  font-weight: 450;
  letter-spacing: -0.018em;
  line-height: 1.25;
  margin: 0 0 16px;
  color: #FFFFFF;
}
.article-prose p {
  font-size: 1.0625rem;
  line-height: 1.7;
  color: #D2D5DC;
  margin: 0 0 18px;
}
.article-prose p:last-child { margin-bottom: 0; }

.posted-in {
  margin-top: 36px;
  padding-top: 28px;
  border-top: 1px solid var(--border);
}
.posted-in-label {
  font-size: 0.9rem;
  font-weight: 500;
  color: var(--ink-muted);
  margin: 0 0 12px;
}
.tag-row { display: flex; flex-wrap: wrap; gap: 8px; }
.tag {
  font-size: 0.84rem;
  background: #161820;
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: #E8EAED;
  padding: 6px 14px;
  border-radius: var(--radius-pill);
}

/* Hairline Collapsible Reference Panels (Citation + Provenance) */
details.meta-drawer {
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
  margin-top: 28px;
}
details.meta-drawer + details.meta-drawer {
  margin-top: 0;
  border-top: 0;
}
details.meta-drawer > summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 0;
  font-size: 1.02rem;
  font-weight: 500;
  color: #FFFFFF;
  list-style: none;
  cursor: pointer;
}
details.meta-drawer > summary::-webkit-details-marker { display: none; }
details.meta-drawer > summary::after {
  content: "+";
  font-family: var(--font-mono);
  font-size: 1.15rem;
  color: var(--ink-muted);
}
details.meta-drawer[open] > summary::after { content: "-"; }
.meta-drawer-body { padding: 0 0 22px; }

.kv-grid {
  display: grid;
  grid-template-columns: minmax(150px, 200px) 1fr;
  gap: 10px 18px;
  font-size: 0.88rem;
}
.kv-k { color: var(--ink-muted); font-weight: 500; }
.kv-v { color: var(--ink-sec); word-break: break-word; }
.kv-v a { color: var(--accent); }
.kv-v code { font-size: 0.8rem; color: #F8F9FA; background: #161820; padding: 2px 6px; border-radius: 6px; }

pre.bibtex {
  background: #12141A;
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 16px;
  overflow-x: auto;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  line-height: 1.55;
  color: #E8EAED;
  margin: 12px 0 0;
}
.copy-btn {
  min-height: 36px;
  padding: 0 16px;
  background: #FFFFFF;
  color: #0B0B0D;
  border: 0;
  border-radius: var(--radius-pill);
  font-size: 0.84rem;
  font-weight: 500;
  cursor: pointer;
}
.copy-btn:hover { opacity: 0.9; }

/* Related Papers Band (Google Blog "Related stories" 3-Column Strip) */
.related-band {
  max-width: 1020px;
  margin: 64px auto 0;
  padding-top: 40px;
  border-top: 1px solid var(--border);
}
.related-band h2 {
  font-size: clamp(1.45rem, 2.5vw, 1.9rem);
  font-weight: 450;
  letter-spacing: -0.02em;
  color: #FFFFFF;
  margin: 0 0 24px;
}
.related-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 24px;
}
.related-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
  padding: 22px;
  border-radius: 20px;
  background: #12141A;
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition: border-color 180ms ease, transform 180ms ease;
}
.related-card:hover {
  border-color: rgba(255, 255, 255, 0.22);
  transform: translateY(-2px);
}
.related-card h3 {
  font-size: 1.05rem;
  font-weight: 450;
  line-height: 1.35;
  margin: 0;
  color: #FFFFFF;
}
.related-card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 0.84rem;
  color: var(--ink-muted);
}
.related-card-meta span:last-child { color: var(--accent); font-weight: 500; }

/* Clean Restrained Obsidian Footer */
.footer {
  border-top: 1px solid var(--border);
  background: #0B0B0D;
  padding: 48px clamp(20px, 4vw, 48px) 36px;
  font-size: 0.88rem;
  color: var(--ink-muted);
}
.footer-grid {
  max-width: 1280px;
  margin: 0 auto 32px;
  display: grid;
  grid-template-columns: 1.5fr repeat(3, 1fr);
  gap: 28px;
}
.footer-statement {
  font-size: 1.25rem;
  font-weight: 450;
  letter-spacing: -0.02em;
  line-height: 1.28;
  color: #FFFFFF;
  max-width: 24ch;
  margin: 0 0 10px;
}
.footer-col h4 { font-size: 0.88rem; font-weight: 500; color: #FFFFFF; margin: 0 0 12px; }
.footer-col ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 9px; }
.footer-col a { color: var(--ink-sec); font-size: 0.88rem; }
.footer-col a:hover { color: #FFFFFF; }
.footer-bottom {
  max-width: 1280px;
  margin: 0 auto;
  padding-top: 20px;
  border-top: 1px solid var(--border);
  font-size: 0.82rem;
  color: var(--ink-muted);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 10px;
}

@media (max-width: 960px) {
  .breakthrough-grid, .related-grid { grid-template-columns: 1fr; }
  .paper-list { grid-template-columns: 1fr; }
  .footer-grid { grid-template-columns: 1fr 1fr; }
  .header-subnav { display: none; }
  .inst-grid { grid-template-columns: 1fr; gap: 0; }
  .inst-toc { display: none; }
  .inst-content { max-width: 100%; }
  .mobile-toc-bar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 90;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 20px;
    background: rgba(18, 20, 26, 0.95);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border-top: 1px solid rgba(255, 255, 255, 0.14);
    color: #FFFFFF;
    font-size: 0.94rem;
    font-weight: 450;
    width: 100%;
    text-align: left;
    cursor: pointer;
  }
  .mobile-toc-bar span:first-child {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .article-page { padding-bottom: 112px; }
}
@media (max-width: 680px) {
  .article-lead-grid { grid-template-columns: 1fr; gap: 12px; }
  .article-date-col { flex-direction: row; gap: 12px; padding-top: 0; }
  .kv-grid { grid-template-columns: 1fr; }
  .footer-grid { grid-template-columns: 1fr; }
  .kbd-hint { display: none; }
  .brand-doc-suffix { display: none; }
  .header-search-pill { display: none; }
  .pdf-reader-shell { border-radius: 18px; }
  .pdf-stage { height: min(70dvh, 620px); padding: 14px 10px 22px; }
  .pdf-toolbar { padding: 10px 12px; gap: 8px; }
  .pdf-tb-btn { height: 32px; padding: 0 10px; font-size: 0.78rem; }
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
                            if paras and t and t[0].islower() and not paras[-1].endswith((".", "!", "?", ":")):
                                paras[-1] = paras[-1].rstrip() + " " + t
                            else:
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
        "> Independent computational research, binary reverse engineering, AI/LLM infrastructure security, and operational metacognition organization founded by Nicholas Michael Kloster (Nick Kloster). Zero items for sale; open research monographs, 17 unified Kloster equations, ABLATION + GEM analyzers, and Zoe local AI tooling are openly documented for verifiable, offline-first research.",
        "",
        f"- Last Updated: {today_iso}",
        f"- Canonical Hub: {main_url}/",
        f"- Academic & Google Scholar Archive (Zero-Iframe HTTPS): {site_url}/",
        f"- Full Plain-Text Knowledge Corpus: {site_url}/llms-full.txt",
        f"- XML Sitemap (81 Academic URLs): {site_url}/sitemap.xml",
        "- Constitutional Invariants: advisory_only=True; clinical_action_authorized=False; cure_claim=False; wet_lab_validation_required=True; sentience_claimed=False; zoe_clone_claimed=False; l5_agi_qualified=False",
        "",
        "## Core Surfaces & Capabilities",
        f"- [Nuclide Research Front Page]({main_url}/): Open computational research hub housing open research monographs, 17 unified Kloster equations, binary analysis software, and cyber-physical security disclosures with zero commercial surfaces.",
        f"- [ABLATION + GEM Static & Symbolic RE]({main_url}/ablation): Open-source static and symbolic binary and firmware analyzer covering 39+ ISAs and containers, 6-layer cyber-physical stack (646 verified tests), and Edmonds-Karp CFG min-cut slicing (`zoe-partition`, 91.26% paid cloud token reduction).",
        f"- [Zoe & 9-Sister Honeycomb Council]({main_url}/zoe): Local multi-agent operational metacognition workspace, 17 unified equations, 27-model / 10-vendor offline constellation, Dorothy 3D Brain Observatory (240,376-triangle ICBM152 cortex), and local Lab Vault redaction.",
        f"- [Coordinated Security Disclosures & Portfolio]({main_url}/portfolio): 6 independently discovered CVEs (up to CVSS 9.0 Critical: CVE-2026-76420, CVE-2026-76412, CVE-2026-76413, CVE-2026-76447, CVE-2026-20241; CISA ICS ICSA-25-140-11 / CVE-2025-4364) and 4 Cisco ISE hardening credits.",
        f"- [126 Earned Certifications & Training Archive]({main_url}/certifications): Directory of 126 earned certifications across the Department of Defense Cyber Crime Center, Cybersecurity and Infrastructure Security Agency and Idaho National Laboratory, Federal Emergency Management Agency, Texas A&M Engineering Extension Service, Defense Counterintelligence and Security Agency, Defense Acquisition University, and United States Army.",
        f"- [17 Unified Equations Lab]({main_url}/equations): Accessible Volume A_tau(p), Layer-Cake Spectral Filtration K_phi(p), 1-Lipschitz quartic sharpness M_4^(1/4), Cluster-Quotiented Bandpass KKT (Resolving Multi-LLM Semantic Collapse), Poetic Resonance R(w)/R_tau(w), and Theorem 15 consensus.",
        f"- [AI/LLM Infrastructure Exposure Atlas]({main_url}/ai-infra): 33 categories, 111 surveyed platforms, 12 Nuclide Wires reports, and 515 redacted field reports.",
        f"- [Native Research HTML Directory]({main_url}/papers): Plain-HTML directory on www.nuclide-research.com linking native crawlable paper pages.",
        f"- [Native 0-Iframe Domain Overviews]({main_url}/overview): Direct crawlable HTML overviews on www.nuclide-research.com covering [Nuclide Overview]({main_url}/overview), [ABLATION + GEM]({main_url}/ablation-overview), [Zoe & 9 Sisters]({main_url}/zoe-overview), and [Credentials & CVEs]({main_url}/credentials-overview).",
        "",
        "## Open Research Papers (Direct Scholar Pages & Searchable <5 MB PDFs)",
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
        "- Machine-Checked Proofs: 16 SymPy 1.14.0 theorems with zero algebraic residual (Kloster Information Geometry) plus 4 SymPy zero-residual theorems in Resolving Multi-LLM Semantic Collapse bracketing Kong et al. (Nature Machine Intelligence Vol. 8, pp. 1901-1911) and Huang et al. CASCADE (pp. 1912-1926), including Theorem 4 clone majority amplification (70.0% to 78.4%) and Kevlar MCP isolation.",
        "- Public Repositories: https://github.com/Nicholas-Michael-Kloster/zoe-metacog-gate | https://github.com/Nicholas-Michael-Kloster/scyther-protocol-verification | https://github.com/Nicholas-Michael-Kloster/multi-llm-semantic-collapse | https://github.com/Nicholas-Michael-Kloster/next-token-predictability",
        "",
        "### Zoe & the 9-Sister Honeycomb Council",
        "- Definition: Zoe is a local-first multi-agent workstation and 9-Sister flat-topped hexagonal routing council (Zoe center (0,0); outer ring Gemma, Tosi, Mono, Tetra, Eliza, Sage, Flora, Lumen) wiring a 27-model / 10-vendor offline constellation, 17 unified equations, SHA-384 Merkle receipts, Dorothy 3D Brain Observatory (240,376-triangle ICBM152 cortex), and client-side Lab Vault redaction under strict non-clinical invariants.",
        "- Public Repository: https://github.com/Nicholas-Michael-Kloster/Zoe",
        "",
        "### Coordinated Vulnerability Disclosures & Security Credentials",
        "- Assigned CVEs (6): CVE-2026-76420 (CVSS 9.0 Critical, Cisco Secure FMC), CVE-2025-4364 (CVSS 8.7 High, CISA ICS Advisory ICSA-25-140-11), CVE-2026-76412 (CVSS 8.5 High, Cisco Secure FMC), CVE-2026-76413 (CVSS 8.5 High, Cisco Secure FMC), CVE-2026-76447 (CVSS 5.3, Cisco ISE), CVE-2026-20241 (CVSS 5.3, Cisco ISE).",
        "- Cisco ISE Hardening Credits (4): CSCww29079, CSCwu43439, CSCww36036, CSCww36081.",
        "- AI/LLM Infrastructure Exposure Atlas: 33 categories, 111 surveyed platforms, 12 full-length Nuclide Wires stories, and 515 redacted field reports (https://www.nuclide-research.com/ai-infra).",
        "- Verified Credentials & Military Education (126 Earned Credentials, https://www.nuclide-research.com/certifications): 62 Department of Defense Cyber Crime Center certifications, 17 Department of Homeland Security / Cybersecurity and Infrastructure Security Agency / Idaho National Laboratory certifications, 22 Federal Emergency Management Agency Emergency Management Institute certifications, 6 Texas A&M Engineering Extension Service certifications, CompTIA Network+, Control Systems Security Master Professional, Defense Counterintelligence and Security Agency Industrial Security Basics, Ethical Hacking Essentials, Defense Acquisition University coursework, and United States Army Non-Commissioned Officer education.",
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


CAUSTIC_ELLIPSES = (
    ("460.00", "170.00"), ("440.67", "189.33"), ("421.33", "208.67"), ("402.00", "228.00"),
    ("382.67", "247.33"), ("363.33", "266.67"), ("344.00", "286.00"), ("324.67", "305.33"),
    ("305.33", "324.67"), ("286.00", "344.00"), ("266.67", "363.33"), ("247.33", "382.67"),
    ("228.00", "402.00"), ("208.67", "421.33"), ("189.33", "440.67"), ("170.00", "460.00"),
)


def render_caustic_svg(cls: str, size: int) -> str:
    rings = "".join(
        f'<ellipse class="cr cr-{i}" cx="500" cy="500" rx="{rx}" ry="{ry}"/>'
        for i, (rx, ry) in enumerate(CAUSTIC_ELLIPSES)
    )
    return (
        f'<svg class="{cls}" viewBox="0 0 1000 1000" width="{size}" height="{size}" fill="none" '
        'aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">'
        f'<g class="caustic-rings">{rings}</g></svg>'
    )


HERO_DOT_SVG = render_caustic_svg("gemma-hero-caustic", 460)


def format_human_date(iso_date: str) -> str:
    months = {
        "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr",
        "05": "May", "06": "Jun", "07": "Jul", "08": "Aug",
        "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
    }
    parts = iso_date.split("-")
    if len(parts) == 3:
        return f"{months.get(parts[1], parts[1])} {int(parts[2])}, {parts[0]}"
    return iso_date


def render_topbar(cfg: dict, is_root: bool, show_progress: bool = False) -> str:
    main_url = esc(cfg["main_site_url"].rstrip("/"))
    papers_aria = ' aria-current="page"' if is_root else ""
    right_ctrl = (
        '<button type="button" class="header-search-pill" id="header-search-trigger" aria-label="Focus paper search">'
        '<span>Search</span><span class="kbd-hint">Ctrl+K</span></button>'
        if is_root
        else '<a class="header-icon-btn" href="/">All papers</a>'
    )
    brand_svg = render_caustic_svg("brand-icon caustic-mark", 24)
    progress_html = (
        '\n  <div class="reading-progress-track" aria-hidden="true"><div class="reading-progress-bar" id="reading-progress-bar"></div></div>'
        if show_progress
        else ""
    )
    return f"""<header class="site-header">
  <div class="header-top">
    <div class="header-left">
      <a class="brand-mark" href="/">
        {brand_svg}
        <span>Nuclide Research<span class="brand-doc-suffix"> Papers</span></span>
      </a>
      <nav class="header-subnav" aria-label="Primary navigation">
        <a href="/"{papers_aria}>Papers</a>
        <a href="{main_url}/research">Research</a>
        <a href="{main_url}/equations">Equations</a>
        <a href="{main_url}/ablation">Ablation</a>
        <a href="{main_url}/zoe">Zoe</a>
        <a href="{main_url}/about">About</a>
      </nav>
    </div>
    <div class="header-actions">
      {right_ctrl}
    </div>
  </div>{progress_html}
</header>"""


def render_footer(cfg: dict) -> str:
    author = cfg["author"]
    main_url = esc(cfg["main_site_url"].rstrip("/"))
    return f"""<footer class="footer">
  <div class="footer-grid">
    <div>
      <p class="footer-statement">Open computational research and verifiable systems</p>
      <div>Published by {esc(cfg['institution'])}.</div>
    </div>
    <div class="footer-col">
      <h4>Research</h4>
      <ul>
        <li><a href="/">All Publications</a></li>
        <li><a href="/cluster-bandpass-kkt-semantic-collapse/">Multi-LLM Semantic Collapse</a></li>
        <li><a href="{main_url}/equations">17 Unified Equations</a></li>
        <li><a href="{main_url}/evidence">Cyber-Physical Evidence</a></li>
      </ul>
    </div>
    <div class="footer-col">
      <h4>Systems</h4>
      <ul>
        <li><a href="{main_url}/ablation">Ablation Binary Analysis</a></li>
        <li><a href="{main_url}/zoe">Zoe Local Workspace</a></li>
        <li><a href="{main_url}/ai-infra">AI Infrastructure Atlas</a></li>
        <li><a href="https://github.com/Nicholas-Michael-Kloster">GitHub Archive</a></li>
      </ul>
    </div>
    <div class="footer-col">
      <h4>Archive &amp; Discovery</h4>
      <ul>
        <li><a href="/llms.txt">llms.txt</a></li>
        <li><a href="/llms-full.txt">llms-full.txt</a></li>
        <li><a href="/sitemap.xml">sitemap.xml</a></li>
        <li><a href="mailto:{esc(author['email_research'])}">{esc(author['email_research'])}</a></li>
        <li><a href="{main_url}/certifications">Certifications</a> &middot; <a href="{main_url}/portfolio">Portfolio</a></li>
      </ul>
    </div>
  </div>
  <div class="footer-bottom">
    <span>&copy; 2026 {esc(cfg['institution'])}</span>
    <span><a href="/.well-known/security.txt">security.txt</a></span>
  </div>
</footer>"""


THEME_SCRIPT = ""


def render_paper_page(
    cfg: dict,
    paper: dict,
    pdf_rec: dict,
    abstract_paras: list[str],
    medium_url: str | None,
    all_papers: list[dict],
    pdf_records: dict[str, dict],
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

    # Build concise lead sentence (Google Blog editorial hero deck)
    raw_sub = no_em_dash(paper.get("subtitle") or "")
    lead_deck = raw_sub if len(raw_sub) >= 24 else (abstract_paras[0] if abstract_paras else title_clean)
    if len(lead_deck) > 220:
        lead_deck = lead_deck[:216].rsplit(".", 1)[0].strip()
        if not lead_deck.endswith("."):
            lead_deck = lead_deck.rsplit(" ", 1)[0].strip() + "."

    human_date = format_human_date(pub_date_iso)
    short_grp = {
        "spectral": "Operational Metacognition",
        "foundations": "Foundations",
        "systems": "Systems",
        "disclosures": "AI Safety & Forensics",
    }.get(paper["group"], "Research")

    # Select 3 related papers from same research group
    same_group = [x for x in all_papers if x["group"] == paper["group"] and x["paper_id"] != paper["paper_id"]]
    if len(same_group) < 3:
        same_group.extend([x for x in all_papers if x["paper_id"] != paper["paper_id"] and x not in same_group])
    related_cards: list[str] = []
    for rp in same_group[:3]:
        rrec = pdf_records[rp["paper_id"]]
        rdate = format_human_date(date_slash_to_iso(rrec["publication_date"]))
        related_cards.append(
            f'      <a class="related-card" href="/{esc(rrec["slug"])}/">\n'
            f'        <h3>{esc(no_em_dash(rp["title"]))}</h3>\n'
            f'        <div class="related-card-meta"><span>{esc(rdate)}</span><span>Read paper &rsaquo;</span></div>\n'
            '      </a>'
        )
    related_html = "\n".join(related_cards)

    main_url = cfg["main_site_url"].rstrip("/")
    extra_actions = ""
    if paper.get("paper_id") == "40":
        extra_actions = (
            '\n          <a class="action-ghost" href="https://github.com/Nicholas-Michael-Kloster/multi-llm-semantic-collapse">SymPy Proofs &#8599;</a>'
        )
    elif paper.get("paper_id") in ("19", "20", "22", "23", "25"):
        extra_actions = (
            '\n          <a class="action-ghost" href="https://github.com/Nicholas-Michael-Kloster/next-token-predictability">19-Model Benchmark &#8599;</a>'
        )

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark" data-caustic-mood="{esc(paper['group'])}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title_clean)} - {esc(author['name'])} | {esc(cfg['institution'])}</title>
  <meta name="description" content="{esc(meta_desc)}">
  <meta name="theme-color" content="#0B0B0D">
  <meta name="author" content="{esc(author['name'])}">
  <meta name="zoe-constitutional" content="{esc(constitutional_str(cfg))}">
  <meta name="robots" content="index, follow">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="canonical" href="{esc(canonical_url)}">
  <link rel="alternate" type="text/plain" title="LLMs.txt" href="{esc(site_url)}/llms.txt">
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
{render_topbar(cfg, is_root=False, show_progress=True)}
<main class="article-page">
  <header class="article-hero">
    <nav class="article-breadcrumb" aria-label="Breadcrumb">
      <a href="/">Papers</a>
      <span class="bc-sep" aria-hidden="true">&rsaquo;</span>
      <a href="/#domain-{esc(paper['group'])}">{esc(short_grp)}</a>
      <span class="bc-sep" aria-hidden="true">&rsaquo;</span>
      <span>{esc(tr_num)}</span>
    </nav>
    <h1>{esc(title_clean)}</h1>
    <div class="article-lead-grid">
      <div class="article-date-col">
        <span>{esc(human_date)}</span>
        <span>{pdf_rec['pages']} pages</span>
      </div>
      <p class="article-lead-copy">{esc(lead_deck)}</p>
    </div>
    <div class="article-byline-bar">
      <div class="article-author-block">
        <span class="article-author-name">{esc(author['name'])}</span>
        <span class="article-author-role">{esc(cfg['institution'])}</span>
      </div>
      <div class="article-actions">
        <button type="button" class="action-pill-primary" id="open-fullscreen-reader">Read full screen</button>
        <button type="button" class="action-ghost" id="share-paper-btn" data-share-url="{esc(canonical_url)}">Share</button>
        <a class="action-ghost" href="{esc(paper['canonical_github_url'])}">Source &#8599;</a>{extra_actions}
        <a class="action-ghost" href="/{esc(pdf_rec['web_pdf_rel'])}" download>Save PDF</a>
      </div>
    </div>
  </header>

  <section class="pdf-reader-wrap" id="pdf-reader" aria-label="Inline PDF document reader">
    <div class="pdf-reader-shell" id="pdf-reader-shell" data-pdf-url="/{esc(pdf_rec['web_pdf_rel'])}" data-total-pages="{pdf_rec['pages']}">
      <div class="pdf-toolbar" role="toolbar" aria-label="Document controls">
        <div class="pdf-tb-group">
          <button type="button" class="pdf-tb-btn" id="pdf-prev" aria-label="Previous page">&lsaquo;</button>
          <label class="pdf-page-jump">
            <input type="number" class="pdf-page-input" id="pdf-page-input" min="1" max="{pdf_rec['pages']}" value="1" aria-label="Page number">
            <span id="pdf-page-total">/ {pdf_rec['pages']}</span>
          </label>
          <button type="button" class="pdf-tb-btn" id="pdf-next" aria-label="Next page">&rsaquo;</button>
        </div>
        <div class="pdf-tb-group">
          <button type="button" class="pdf-tb-btn" id="pdf-zoom-out" aria-label="Zoom out">&minus;</button>
          <button type="button" class="pdf-tb-btn" id="pdf-zoom-fit" aria-label="Fit width">Fit</button>
          <button type="button" class="pdf-tb-btn" id="pdf-zoom-in" aria-label="Zoom in">+</button>
          <button type="button" class="pdf-tb-btn pdf-tb-btn-primary" id="pdf-fs-toggle" aria-pressed="false">Full screen</button>
        </div>
      </div>
      <div class="pdf-stage" id="pdf-stage" tabindex="0">
        <div class="pdf-status" id="pdf-status" aria-live="polite">Loading {pdf_rec['pages']} pages...</div>
        <div class="pdf-pages" id="pdf-pages"></div>
        <noscript>
          <object class="pdf-noscript-frame" data="/{esc(pdf_rec['web_pdf_rel'])}" type="application/pdf">
            <p><a href="/{esc(pdf_rec['web_pdf_rel'])}">Open PDF ({esc(pdf_mb)})</a></p>
          </object>
        </noscript>
      </div>
    </div>
  </section>

  <div class="inst-grid">
    <aside class="inst-toc" aria-label="Contents">
      <p class="inst-toc-title">Contents</p>
      <ul class="inst-toc-list" id="inst-toc-list">
        <li class="is-active"><a class="is-active" href="#pdf-reader" data-toc-target="pdf-reader">Document reader</a></li>
        <li><a href="#abstract-heading" data-toc-target="abstract-heading">Overview</a></li>
        <li><a href="#topics-section" data-toc-target="topics-section">Topics</a></li>
        <li><a href="#cite-heading" data-toc-target="cite-heading">BibTeX citation</a></li>
        <li><a href="#provenance-heading" data-toc-target="provenance-heading">Provenance</a></li>
        <li><a href="#related-heading" data-toc-target="related-heading">Related papers</a></li>
      </ul>
    </aside>

    <article class="article-body inst-content">
      <section class="article-section article-section-first" id="abstract-heading" aria-labelledby="abstract-title">
        <h2 id="abstract-title">Overview</h2>
        <div class="article-prose">
{abs_html}
        </div>
      </section>

      <div class="posted-in" id="topics-section" aria-label="Topics">
        <p class="posted-in-label">Posted in:</p>
        <div class="tag-row">
{tags_html}
        </div>
      </div>

      <details class="meta-drawer" id="cite-heading">
        <summary>BibTeX Citation</summary>
        <div class="meta-drawer-body">
          <button type="button" class="copy-btn" id="copy-bibtex">Copy BibTeX</button>
          <pre class="bibtex" id="bibtex-block">{esc(bibtex)}</pre>
        </div>
      </details>

      <details class="meta-drawer" id="provenance-heading">
        <summary>Provenance &amp; Verification</summary>
        <div class="meta-drawer-body">
          <div class="kv-grid">
{kv_html}
          </div>
        </div>
      </details>
    </article>
  </div>

  <section class="related-band" id="related-heading" aria-labelledby="related-title">
    <h2 id="related-title">Related papers</h2>
    <div class="related-grid">
{related_html}
    </div>
  </section>

  <button type="button" class="mobile-toc-bar" id="mobile-toc-trigger" aria-expanded="false" aria-controls="mobile-toc-sheet">
    <span id="mobile-toc-current">Document reader</span>
    <span aria-hidden="true">&#8963;</span>
  </button>
  <div class="mobile-toc-sheet" id="mobile-toc-sheet" hidden>
    <div class="mobile-toc-panel" role="dialog" aria-label="Contents">
      <div class="mobile-toc-head">
        <strong>Contents</strong>
        <button type="button" class="mobile-toc-close" id="mobile-toc-close">Close</button>
      </div>
      <ul id="mobile-toc-list">
        <li><a class="is-active" href="#pdf-reader" data-toc-target="pdf-reader">Document reader</a></li>
        <li><a href="#abstract-heading" data-toc-target="abstract-heading">Overview</a></li>
        <li><a href="#topics-section" data-toc-target="topics-section">Topics</a></li>
        <li><a href="#cite-heading" data-toc-target="cite-heading">BibTeX citation</a></li>
        <li><a href="#provenance-heading" data-toc-target="provenance-heading">Provenance</a></li>
        <li><a href="#related-heading" data-toc-target="related-heading">Related papers</a></li>
      </ul>
    </div>
  </div>
</main>
{render_footer(cfg)}
<script type="module" src="/assets/pdfjs/reader.js"></script>
<script>
(function() {{
  var bar = document.getElementById('reading-progress-bar');
  if (bar) {{
    var updateProgress = function() {{
      var doc = document.documentElement;
      var max = Math.max(1, doc.scrollHeight - window.innerHeight);
      var pct = Math.max(0, Math.min(100, (window.scrollY / max) * 100));
      bar.style.width = pct.toFixed(1) + '%';
    }};
    window.addEventListener('scroll', updateProgress, {{ passive: true }});
    updateProgress();
  }}
  var tocLinks = Array.prototype.slice.call(document.querySelectorAll('[data-toc-target]'));
  var mobCurrent = document.getElementById('mobile-toc-current');
  var mobTrigger = document.getElementById('mobile-toc-trigger');
  var mobSheet = document.getElementById('mobile-toc-sheet');
  var mobClose = document.getElementById('mobile-toc-close');
  var sectionIds = ['pdf-reader', 'abstract-heading', 'topics-section', 'cite-heading', 'provenance-heading', 'related-heading'];
  function setActiveToc(id) {{
    var label = 'Document reader';
    tocLinks.forEach(function(a) {{
      var on = a.getAttribute('data-toc-target') === id;
      a.classList.toggle('is-active', on);
      if (a.parentElement) a.parentElement.classList.toggle('is-active', on);
      if (on) label = (a.textContent || label).trim();
    }});
    if (mobCurrent) mobCurrent.textContent = label;
  }}
  function syncActiveSection() {{
    var cur = sectionIds[0];
    var y = window.scrollY + 180;
    for (var i = 0; i < sectionIds.length; i += 1) {{
      var el = document.getElementById(sectionIds[i]);
      if (el && el.offsetTop <= y) cur = sectionIds[i];
    }}
    setActiveToc(cur);
  }}
  window.addEventListener('scroll', syncActiveSection, {{ passive: true }});
  syncActiveSection();
  if (mobTrigger && mobSheet) {{
    var closeMob = function() {{
      mobSheet.hidden = true;
      mobTrigger.setAttribute('aria-expanded', 'false');
    }};
    mobTrigger.addEventListener('click', function() {{
      var nextOpen = mobSheet.hidden;
      mobSheet.hidden = !nextOpen;
      mobTrigger.setAttribute('aria-expanded', nextOpen ? 'true' : 'false');
    }});
    if (mobClose) mobClose.addEventListener('click', closeMob);
    mobSheet.addEventListener('click', function(e) {{
      if (e.target === mobSheet) closeMob();
    }});
    tocLinks.forEach(function(a) {{
      a.addEventListener('click', function() {{
        var tid = a.getAttribute('data-toc-target');
        var det = tid ? document.getElementById(tid) : null;
        if (det && det.tagName === 'DETAILS') det.open = true;
        closeMob();
      }});
    }});
  }}
  var shareBtn = document.getElementById('share-paper-btn');
  if (shareBtn) {{
    shareBtn.addEventListener('click', function() {{
      var url = shareBtn.getAttribute('data-share-url') || window.location.href;
      if (navigator.share) {{
        navigator.share({{ title: document.title, url: url }}).catch(function() {{}});
      }} else if (navigator.clipboard) {{
        navigator.clipboard.writeText(url).then(function() {{
          shareBtn.textContent = 'Copied link';
          setTimeout(function() {{ shareBtn.textContent = 'Share'; }}, 1800);
        }});
      }}
    }});
  }}
  var btn = document.getElementById('copy-bibtex');
  var blk = document.getElementById('bibtex-block');
  if (btn && blk && navigator.clipboard) {{
    btn.addEventListener('click', function() {{
      navigator.clipboard.writeText(blk.textContent || '').then(function() {{
        btn.textContent = 'Copied BibTeX';
        setTimeout(function() {{ btn.textContent = 'Copy BibTeX'; }}, 2000);
      }});
    }});
  }}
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
                    {"@type": "EducationalOccupationalCredential", "name": "Cyber Training Academy Curriculum (62 certifications)", "recognizedBy": {"@type": "Organization", "name": "Department of Defense Cyber Crime Center, Cyber Training Academy"}},
                    {"@type": "EducationalOccupationalCredential", "name": "Industrial Control Systems Cybersecurity Curriculum (17 certifications)", "recognizedBy": {"@type": "Organization", "name": "Department of Homeland Security, Cybersecurity and Infrastructure Security Agency, and Idaho National Laboratory"}},
                    {"@type": "EducationalOccupationalCredential", "name": "Emergency Management Institute Independent Study Curriculum (22 certifications)", "recognizedBy": {"@type": "Organization", "name": "Federal Emergency Management Agency, Emergency Management Institute"}},
                    {"@type": "EducationalOccupationalCredential", "name": "CompTIA Network+", "recognizedBy": {"@type": "Organization", "name": "United States Army Communications-Electronics Command and United States Cyber Command"}},
                    {"@type": "EducationalOccupationalCredential", "name": "Industrial Security Basics", "recognizedBy": {"@type": "Organization", "name": "Defense Counterintelligence and Security Agency, Center for Development of Security Excellence"}},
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
                                f"corpus is at {site_url}/llms-full.txt, open research papers with Highwire citation tags and "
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
        <h3><a href="/{esc(slug)}/">{esc(p['title'])}</a></h3>
        <div class="card-links">
          <span>{esc(format_human_date(date_iso))}</span>
          <a href="/{esc(slug)}/">Read paper &rsaquo;</a>
          <a href="{esc(p['canonical_github_url'])}">Source</a>
        </div>
      </li>"""
            )
        sections_html.append(
            f"""  <section class="domain-section" data-section-group="{esc(grp_key)}" id="domain-{esc(grp_key)}">
    <div class="domain-section-head">
      <h2>{esc(gmeta['title'])}</h2>
      <span class="domain-count">{len(items)} publications</span>
    </div>
    <ul class="paper-list">
{chr(10).join(cards)}
    </ul>
  </section>"""
        )

    by_id = {p["paper_id"]: p for p in papers}
    p40 = by_id.get("40") or papers[-1]
    r40 = pdf_records[p40["paper_id"]]
    p28 = by_id.get("28") or papers[0]
    r28 = pdf_records[p28["paper_id"]]
    p26 = by_id.get("26") or papers[1]
    r26 = pdf_records[p26["paper_id"]]

    def _bt_math_svg(kind: str, label: str) -> str:
        mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
        v_g = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="360"/>' for x in range(80, 640, 80))
        h_g = "".join(f'<line x1="0" y1="{y}" x2="640" y2="{y}"/>' for y in range(60, 360, 60))
        bg = (
            f'<defs><radialGradient id="p-{kind}-bg" cx="54%" cy="46%" r="68%">'
            '<stop offset="0%" stop-color="#4A0A3B" stop-opacity="0.72"/>'
            '<stop offset="56%" stop-color="#1A0618" stop-opacity="0.88"/>'
            '<stop offset="100%" stop-color="#0B0B10" stop-opacity="1"/></radialGradient>'
            f'<linearGradient id="p-{kind}-m" x1="0%" y1="0%" x2="100%" y2="0%">'
            '<stop offset="0%" stop-color="#961490"/><stop offset="55%" stop-color="#FF5DF9"/><stop offset="100%" stop-color="#FFFFFF"/>'
            '</linearGradient>'
            f'<linearGradient id="p-{kind}-a" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#FF5DF9" stop-opacity="0.34"/><stop offset="100%" stop-color="#961490" stop-opacity="0.02"/>'
            '</linearGradient></defs>'
            f'<rect width="640" height="360" fill="#0B0B10"/><rect width="640" height="360" fill="url(#p-{kind}-bg)"/>'
            f'<g stroke="#FFFFFF" stroke-opacity="0.055" stroke-width="1">{v_g}{h_g}</g>'
        )
        if kind == "collapse":
            inner = (
                '<rect x="64" y="64" width="496" height="232" rx="8" fill="#FF5DF9" fill-opacity="0.045" stroke="#FF5DF9" stroke-opacity="0.28" stroke-dasharray="5 6" stroke-width="1.1"/>'
                '<g fill="none" stroke="#94A3B8" stroke-opacity="0.46" stroke-width="1.4" stroke-dasharray="4 5">'
                '<path d="M 72 140 C 190 144, 320 206, 536 226"/><path d="M 72 180 C 195 186, 330 218, 536 226"/><path d="M 72 222 C 195 224, 330 226, 536 226"/></g>'
                f'<g fill="none" stroke="url(#p-{kind}-m)" stroke-linecap="round">'
                '<path d="M 72 180 C 175 168, 290 92, 540 88" stroke-width="2.2"/><path d="M 72 180 C 185 172, 305 134, 540 132" stroke-width="1.9"/>'
                '<path d="M 72 180 C 200 180, 340 178, 540 176" stroke-width="2.0"/><path d="M 72 180 C 185 190, 310 264, 540 272" stroke-width="2.1"/></g>'
                '<circle cx="72" cy="180" r="6" fill="#FFFFFF" stroke="#FF5DF9" stroke-width="2"/>'
                '<g fill="#FFFFFF"><circle cx="540" cy="88" r="4"/><circle cx="540" cy="132" r="3.6"/><circle cx="540" cy="176" r="3.8"/><circle cx="540" cy="272" r="4"/></g>'
                f'<text x="76" y="54" fill="#FF9DF8" font-family="{mono}" font-size="11">BANDPASS KKT &middot; D_K &gt; 0</text>'
                f'<text x="556" y="54" text-anchor="end" fill="#F8F9FA" font-family="{mono}" font-size="11">0.00% tail leak</text>'
            )
        elif kind == "simplex":
            inner = (
                '<polygon points="320,44 134,312 506,312" fill="#FFFFFF" fill-opacity="0.02" stroke="#F8F9FA" stroke-opacity="0.72" stroke-width="1.35"/>'
                f'<polygon points="320,44 223,184 417,184" fill="url(#p-{kind}-a)" stroke="#FF5DF9" stroke-width="1.6"/>'
                '<line x1="92" y1="184" x2="548" y2="184" stroke="#FF5DF9" stroke-width="1.8" stroke-dasharray="6 5"/>'
                '<g fill="#FFFFFF" stroke="#FF5DF9" stroke-width="2">'
                '<circle cx="320" cy="88" r="5.5"/><circle cx="286" cy="126" r="4.5"/><circle cx="354" cy="138" r="4.5"/>'
                '<circle cx="262" cy="158" r="3.8"/><circle cx="382" cy="162" r="3.8"/></g>'
                f'<text x="92" y="94" fill="#F8F9FA" font-family="{mono}" font-size="12">A_&#964;(p) = 5</text>'
                f'<text x="548" y="174" text-anchor="end" fill="#FF9DF8" font-family="{mono}" font-size="11.5">p(x) &gt; &#964;</text>'
            )
        else:
            inner = (
                '<g fill="none" stroke="#94A3B8" stroke-opacity="0.34" stroke-width="1.3">'
                '<path d="M 96 180 L 184 106 L 274 88"/><path d="M 96 180 L 184 180 L 274 166"/><path d="M 96 180 L 184 256 L 274 268"/></g>'
                '<g fill="#161822" stroke="#94A3B8" stroke-opacity="0.52" stroke-width="1.3">'
                '<rect x="74" y="164" width="44" height="32" rx="7"/><rect x="162" y="90" width="44" height="32" rx="7"/>'
                '<rect x="162" y="164" width="44" height="32" rx="7"/><rect x="162" y="240" width="44" height="32" rx="7"/></g>'
                f'<g fill="none" stroke="url(#p-{kind}-m)" stroke-width="2.1">'
                '<path d="M 296 166 L 392 126 L 516 180"/><path d="M 296 166 L 392 224 L 516 180"/><path d="M 392 126 L 392 224"/></g>'
                '<path d="M 358 34 C 334 140, 326 226, 302 326" fill="none" stroke="#FF5DF9" stroke-width="2.2" stroke-dasharray="7 6"/>'
                '<g fill="#220A24" stroke="#FF5DF9" stroke-width="1.8">'
                '<rect x="252" y="150" width="48" height="32" rx="7"/><rect x="370" y="110" width="52" height="32" rx="7"/>'
                '<rect x="370" y="208" width="52" height="32" rx="7"/><rect x="494" y="164" width="58" height="32" rx="8" stroke="#FFFFFF"/></g>'
                f'<text x="558" y="54" text-anchor="end" fill="#FF9DF8" font-family="{mono}" font-size="11">WHITE-BOX CFG SLICE</text>'
            )
        return (
            f'<svg viewBox="0 0 640 360" width="640" height="360" role="img" aria-label="{esc(label)}" '
            f'focusable="false" xmlns="http://www.w3.org/2000/svg">{bg}{inner}</svg>'
        )

    bt_svg_collapse = _bt_math_svg("collapse", "Multi-agent divergence trajectories under Cluster Bandpass KKT")
    bt_svg_simplex = _bt_math_svg("simplex", "Probability simplex superlevel set slice A_tau(p)")
    bt_svg_cfg = _bt_math_svg("cfg", "Control-flow graph partitioned by Edmonds-Karp min-cut")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark" data-caustic-mood="all">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0B0B0D">
  <title>Research Papers | {esc(cfg['institution'])}</title>
  <meta name="description" content="Open-access archive of {len(papers)} technical reports and monographs published by {esc(cfg['institution'])}, featuring Highwire Press citation metadata, Schema.org ScholarlyArticle JSON-LD, and inline browser PDF reading.">
  <meta name="author" content="{esc(author['name'])}">
  <meta name="zoe-constitutional" content="{esc(constitutional_str(cfg))}">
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
  <section class="archive-hero" aria-label="Nuclide Research Papers">
    {HERO_DOT_SVG}
    <div class="gemma-hero-inner">
      <p class="hero-kicker">Research Archive</p>
      <h1>Nuclide Papers</h1>
      <form class="hero-search-form" onsubmit="return false;" role="search">
        <input type="search" id="paper-search" placeholder="Search 40 papers..." aria-label="Search papers by keyword">
        <button type="button" class="search-explore-btn" id="search-jump-btn">Search</button>
      </form>
    </div>
  </section>

  <section class="dm-section dm-section-first" aria-labelledby="bt-heading">
    <div class="dm-section-head">
      <h2 id="bt-heading">Featured</h2>
      <a class="btn-pill-outline" href="#publications">All publications</a>
    </div>
    <div class="breakthrough-grid">
      <article class="bt-card">
        <a class="bt-visual" href="/{esc(r40['slug'])}/">
          <img src="/media/res-collapse.webp" width="1200" height="1200" alt="Resolving multi-LLM semantic collapse" decoding="async">
        </a>
        <h3><a href="/{esc(r40['slug'])}/">Resolving multi-LLM semantic collapse</a></h3>
        <p>Cluster bandpass control and bicameral loop stopping.</p>
        <a class="learn-more" href="/{esc(r40['slug'])}/">Read paper &rsaquo;</a>
      </article>
      <article class="bt-card">
        <a class="bt-visual" href="/{esc(r28['slug'])}/">
          <img src="/media/res-volume.webp" width="1200" height="1200" alt="Kloster Information Geometry and Accessible Volume" decoding="async">
        </a>
        <h3><a href="/{esc(r28['slug'])}/">Kloster Information Geometry</a></h3>
        <p>Sixteen verified theorems and multi-horizon phase transitions.</p>
        <a class="learn-more" href="/{esc(r28['slug'])}/">Read paper &rsaquo;</a>
      </article>
      <article class="bt-card">
        <a class="bt-visual" href="/{esc(r26['slug'])}/">
          <img src="/media/res-entropy.webp" width="1200" height="1200" alt="Equation-gated control-flow partitioning" decoding="async">
        </a>
        <h3><a href="/{esc(r26['slug'])}/">Equation-gated CFG slicing</a></h3>
        <p>Deterministic binary slicing with white-box token gates.</p>
        <a class="learn-more" href="/{esc(r26['slug'])}/">Read paper &rsaquo;</a>
      </article>
    </div>
  </section>

  <section class="dm-section" id="publications" aria-labelledby="pub-heading">
    <div class="dm-section-head">
      <h2 id="pub-heading">Publications</h2>
    </div>
    <div class="filter-pills" role="group" aria-label="Filter papers by discipline">
      <button type="button" class="pill active" data-filter="all">All ({len(papers)})</button>
      <button type="button" class="pill" data-filter="spectral">Operational Metacognition ({len(grouped.get('spectral', []))})</button>
      <button type="button" class="pill" data-filter="foundations">Foundations ({len(grouped.get('foundations', []))})</button>
      <button type="button" class="pill" data-filter="systems">Systems ({len(grouped.get('systems', []))})</button>
      <button type="button" class="pill" data-filter="disclosures">AI Safety &amp; Forensics ({len(grouped.get('disclosures', []))})</button>
    </div>

{chr(10).join(sections_html)}
  </section>
</main>
{render_footer(cfg)}
{THEME_SCRIPT}
<script>
(function() {{
  var input = document.getElementById('paper-search');
  var trigger = document.getElementById('header-search-trigger');
  var jumpBtn = document.getElementById('search-jump-btn');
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
  if (jumpBtn) jumpBtn.addEventListener('click', function() {{
    applyFilter();
    var pub = document.getElementById('publications');
    if (pub) pub.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
  }});
  if (trigger && input) trigger.addEventListener('click', function() {{
    input.focus();
    input.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }});
  document.addEventListener('keydown', function(e) {{
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' && input) {{
      e.preventDefault();
      input.focus();
    }}
  }});
  pills.forEach(function(p) {{
    p.addEventListener('click', function() {{
      pills.forEach(function(x) {{ x.classList.remove('active'); }});
      p.classList.add('active');
      activeGroup = p.getAttribute('data-filter') || 'all';
      document.documentElement.setAttribute('data-caustic-mood', activeGroup);
      applyFilter();
    }});
  }});
}})();
</script>
</body>
</html>
"""


def render_404(cfg: dict) -> str:
    def _bt_math_svg(kind: str, label: str) -> str:
        mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
        v_g = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="360"/>' for x in range(80, 640, 80))
        h_g = "".join(f'<line x1="0" y1="{y}" x2="640" y2="{y}"/>' for y in range(60, 360, 60))
        bg = (
            f'<defs><radialGradient id="p-{kind}-bg" cx="54%" cy="46%" r="68%">'
            '<stop offset="0%" stop-color="#4A0A3B" stop-opacity="0.72"/>'
            '<stop offset="56%" stop-color="#1A0618" stop-opacity="0.88"/>'
            '<stop offset="100%" stop-color="#0B0B10" stop-opacity="1"/></radialGradient>'
            f'<linearGradient id="p-{kind}-m" x1="0%" y1="0%" x2="100%" y2="0%">'
            '<stop offset="0%" stop-color="#961490"/><stop offset="55%" stop-color="#FF5DF9"/><stop offset="100%" stop-color="#FFFFFF"/>'
            '</linearGradient>'
            f'<linearGradient id="p-{kind}-a" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#FF5DF9" stop-opacity="0.34"/><stop offset="100%" stop-color="#961490" stop-opacity="0.02"/>'
            '</linearGradient></defs>'
            f'<rect width="640" height="360" fill="#0B0B10"/><rect width="640" height="360" fill="url(#p-{kind}-bg)"/>'
            f'<g stroke="#FFFFFF" stroke-opacity="0.055" stroke-width="1">{v_g}{h_g}</g>'
        )
        if kind == "collapse":
            inner = (
                '<rect x="64" y="64" width="496" height="232" rx="8" fill="#FF5DF9" fill-opacity="0.045" stroke="#FF5DF9" stroke-opacity="0.28" stroke-dasharray="5 6" stroke-width="1.1"/>'
                '<g fill="none" stroke="#94A3B8" stroke-opacity="0.46" stroke-width="1.4" stroke-dasharray="4 5">'
                '<path d="M 72 140 C 190 144, 320 206, 536 226"/><path d="M 72 180 C 195 186, 330 218, 536 226"/><path d="M 72 222 C 195 224, 330 226, 536 226"/></g>'
                f'<g fill="none" stroke="url(#p-{kind}-m)" stroke-linecap="round">'
                '<path d="M 72 180 C 175 168, 290 92, 540 88" stroke-width="2.2"/><path d="M 72 180 C 185 172, 305 134, 540 132" stroke-width="1.9"/>'
                '<path d="M 72 180 C 200 180, 340 178, 540 176" stroke-width="2.0"/><path d="M 72 180 C 185 190, 310 264, 540 272" stroke-width="2.1"/></g>'
                '<circle cx="72" cy="180" r="6" fill="#FFFFFF" stroke="#FF5DF9" stroke-width="2"/>'
                '<g fill="#FFFFFF"><circle cx="540" cy="88" r="4"/><circle cx="540" cy="132" r="3.6"/><circle cx="540" cy="176" r="3.8"/><circle cx="540" cy="272" r="4"/></g>'
                f'<text x="76" y="54" fill="#FF9DF8" font-family="{mono}" font-size="11">BANDPASS KKT &middot; D_K &gt; 0</text>'
                f'<text x="556" y="54" text-anchor="end" fill="#F8F9FA" font-family="{mono}" font-size="11">0.00% tail leak</text>'
            )
        elif kind == "simplex":
            inner = (
                '<polygon points="320,44 134,312 506,312" fill="#FFFFFF" fill-opacity="0.02" stroke="#F8F9FA" stroke-opacity="0.72" stroke-width="1.35"/>'
                f'<polygon points="320,44 223,184 417,184" fill="url(#p-{kind}-a)" stroke="#FF5DF9" stroke-width="1.6"/>'
                '<line x1="92" y1="184" x2="548" y2="184" stroke="#FF5DF9" stroke-width="1.8" stroke-dasharray="6 5"/>'
                '<g fill="#FFFFFF" stroke="#FF5DF9" stroke-width="2">'
                '<circle cx="320" cy="88" r="5.5"/><circle cx="286" cy="126" r="4.5"/><circle cx="354" cy="138" r="4.5"/>'
                '<circle cx="262" cy="158" r="3.8"/><circle cx="382" cy="162" r="3.8"/></g>'
                f'<text x="92" y="94" fill="#F8F9FA" font-family="{mono}" font-size="12">A_&#964;(p) = 5</text>'
                f'<text x="548" y="174" text-anchor="end" fill="#FF9DF8" font-family="{mono}" font-size="11.5">p(x) &gt; &#964;</text>'
            )
        else:
            inner = (
                '<g fill="none" stroke="#94A3B8" stroke-opacity="0.34" stroke-width="1.3">'
                '<path d="M 96 180 L 184 106 L 274 88"/><path d="M 96 180 L 184 180 L 274 166"/><path d="M 96 180 L 184 256 L 274 268"/></g>'
                '<g fill="#161822" stroke="#94A3B8" stroke-opacity="0.52" stroke-width="1.3">'
                '<rect x="74" y="164" width="44" height="32" rx="7"/><rect x="162" y="90" width="44" height="32" rx="7"/>'
                '<rect x="162" y="164" width="44" height="32" rx="7"/><rect x="162" y="240" width="44" height="32" rx="7"/></g>'
                f'<g fill="none" stroke="url(#p-{kind}-m)" stroke-width="2.1">'
                '<path d="M 296 166 L 392 126 L 516 180"/><path d="M 296 166 L 392 224 L 516 180"/><path d="M 392 126 L 392 224"/></g>'
                '<path d="M 358 34 C 334 140, 326 226, 302 326" fill="none" stroke="#FF5DF9" stroke-width="2.2" stroke-dasharray="7 6"/>'
                '<g fill="#220A24" stroke="#FF5DF9" stroke-width="1.8">'
                '<rect x="252" y="150" width="48" height="32" rx="7"/><rect x="370" y="110" width="52" height="32" rx="7"/>'
                '<rect x="370" y="208" width="52" height="32" rx="7"/><rect x="494" y="164" width="58" height="32" rx="8" stroke="#FFFFFF"/></g>'
                f'<text x="558" y="54" text-anchor="end" fill="#FF9DF8" font-family="{mono}" font-size="11">WHITE-BOX CFG SLICE</text>'
            )
        return (
            f'<svg viewBox="0 0 640 360" width="640" height="360" role="img" aria-label="{esc(label)}" '
            f'focusable="false" xmlns="http://www.w3.org/2000/svg">{bg}{inner}</svg>'
        )

    bt_svg_collapse = _bt_math_svg("collapse", "Multi-agent divergence trajectories under Cluster Bandpass KKT")
    bt_svg_simplex = _bt_math_svg("simplex", "Probability simplex superlevel set slice A_tau(p)")
    bt_svg_cfg = _bt_math_svg("cfg", "Control-flow graph partitioned by Edmonds-Karp min-cut")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Not Found - {esc(cfg['institution'])} Papers</title>
  <meta name="zoe-constitutional" content="{esc(constitutional_str(cfg))}">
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
  <div class="pill-row-left">
    <a class="btn-pill-dark" href="/">Browse Publications &rarr;</a>
    <a class="btn-pill-light" href="{esc(cfg['main_site_url'])}/">Return to Nuclide Research</a>
  </div>
</main>
{render_footer(cfg)}
{THEME_SCRIPT}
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

    # Emit assets (CSS + bespoke DeepMind WebP artworks)
    assets_dir = DIST_DIR / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "style.css").write_text(STYLE_CSS, encoding="utf-8")
    src_assets = ROOT / "assets"
    if src_assets.is_dir():
        for font_path in sorted(src_assets.glob("*.woff2")):
            (assets_dir / font_path.name).write_bytes(font_path.read_bytes())
        src_media = src_assets / "media"
        if src_media.is_dir():
            media_dir = DIST_DIR / "media"
            media_dir.mkdir(parents=True, exist_ok=True)
            for media_path in sorted(src_media.iterdir()):
                if media_path.is_file() and media_path.suffix.lower() in {".webp", ".webm", ".mp4", ".json"}:
                    (media_dir / media_path.name).write_bytes(media_path.read_bytes())
        src_pdfjs = src_assets / "pdfjs"
        if src_pdfjs.is_dir():
            pdfjs_out = assets_dir / "pdfjs"
            pdfjs_out.mkdir(parents=True, exist_ok=True)
            for src_file in sorted(src_pdfjs.rglob("*")):
                if src_file.is_file():
                    rel_p = src_file.relative_to(src_pdfjs)
                    dst_p = pdfjs_out / rel_p
                    dst_p.parent.mkdir(parents=True, exist_ok=True)
                    dst_p.write_bytes(src_file.read_bytes())
    (DIST_DIR / "favicon.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000" width="1000" height="1000" fill="none" role="img" aria-label="Nuclide Research Master Mark">\n'
        '  <title>Nuclide Research Master Mark</title>\n'
        '  <rect x="24" y="24" width="952" height="952" rx="220" fill="#0B0D14"/>\n'
        '  <g stroke-width="14.5" stroke-opacity="0.94">\n'
        '    <ellipse cx="500" cy="500" rx="460.00" ry="170.00" stroke="#1967D2"/>\n'
        '    <ellipse cx="500" cy="500" rx="440.67" ry="189.33" stroke="#216DD8"/>\n'
        '    <ellipse cx="500" cy="500" rx="421.33" ry="208.67" stroke="#2A73DF"/>\n'
        '    <ellipse cx="500" cy="500" rx="402.00" ry="228.00" stroke="#3279E6"/>\n'
        '    <ellipse cx="500" cy="500" rx="382.67" ry="247.33" stroke="#3A7FED"/>\n'
        '    <ellipse cx="500" cy="500" rx="363.33" ry="266.67" stroke="#4285F4"/>\n'
        '    <ellipse cx="500" cy="500" rx="344.00" ry="286.00" stroke="#4D7DF5"/>\n'
        '    <ellipse cx="500" cy="500" rx="324.67" ry="305.33" stroke="#5975F6"/>\n'
        '    <ellipse cx="500" cy="500" rx="305.33" ry="324.67" stroke="#646CF7"/>\n'
        '    <ellipse cx="500" cy="500" rx="286.00" ry="344.00" stroke="#7064F9"/>\n'
        '    <ellipse cx="500" cy="500" rx="266.67" ry="363.33" stroke="#7C5CFA"/>\n'
        '    <ellipse cx="500" cy="500" rx="247.33" ry="382.67" stroke="#9258E6"/>\n'
        '    <ellipse cx="500" cy="500" rx="228.00" ry="402.00" stroke="#A954D3"/>\n'
        '    <ellipse cx="500" cy="500" rx="208.67" ry="421.33" stroke="#BF50C0"/>\n'
        '    <ellipse cx="500" cy="500" rx="189.33" ry="440.67" stroke="#D64CAC"/>\n'
        '    <ellipse cx="500" cy="500" rx="170.00" ry="460.00" stroke="#EC4899"/>\n'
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
        html_out = render_paper_page(cfg, p, rec, abstract_paras, medium_url, papers, pdf_records)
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

    # Cloudflare Pages custom headers (strict CSP, zero external CDNs, explicit application/pdf + same-origin PDF.js)
    (DIST_DIR / "_headers").write_text(
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: SAMEORIGIN\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "  Permissions-Policy: camera=(), microphone=(), geolocation=()\n"
        "  Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; worker-src 'self' blob:; child-src 'self' blob:; frame-ancestors 'self'; base-uri 'self'; form-action 'none'\n"
        "\n"
        "/pdf/*\n"
        "  Content-Type: application/pdf\n"
        "  Content-Disposition: inline\n"
        "  Cache-Control: public, max-age=86400\n"
        "\n"
        "/assets/pdfjs/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "\n"
        "/media/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "  Access-Control-Allow-Origin: *\n",
        encoding="utf-8",
    )

    hashed_count = write_sha256sums()
    print(f"Generated {len(papers)} paper pages + index + sitemap + headers ({hashed_count} files sealed in SHA256SUMS.papers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
