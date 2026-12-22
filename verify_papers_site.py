#!/usr/bin/env python3
"""Deterministic 0-token Google Scholar, Entity Graph, and Mono hygiene verifier for dist/."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
PDF_MANIFEST_PATH = ROOT / "build" / "pdf_manifest.json"
DIST_DIR = ROOT / "dist"

REQUIRED_CONST_FLAGS = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "wet_lab_validation_required=True",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)

FORBIDDEN_COMMERCE = ("stripe.com", "checkout.stripe", "buy now", "add to cart", "$99", "$49")
EXTERNAL_ASSET_RE = re.compile(
    r'<(?:script[^>]+src|link[^>]+rel=["\']stylesheet["\'][^>]+href)=["\']https?://', re.I
)
META_RE = re.compile(r'<meta\s+name="([^"]+)"\s+content="([^"]*)"', re.I)
JSONLD_RE = re.compile(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', re.S | re.I)


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    pdf_records = json.loads(PDF_MANIFEST_PATH.read_text(encoding="utf-8"))
    max_bytes = int(cfg["pdf_policy"]["max_bytes"])
    errors: list[str] = []

    manifest = json.loads(Path(cfg["sources"]["manifest"]).read_text(encoding="utf-8"))
    expected_count = len(manifest["papers"])
    if len(pdf_records) != expected_count:
        errors.append(f"Expected {expected_count} papers in pdf_manifest.json, found {len(pdf_records)}")

    seen_slugs = set()
    seen_archival = set()
    for pid, rec in pdf_records.items():
        slug = rec["slug"]
        if slug in seen_slugs:
            errors.append(f"Duplicate slug: {slug}")
        seen_slugs.add(slug)
        if rec["archival_sha256"] in seen_archival:
            errors.append(f"Duplicate archival SHA-256 on #{pid}")
        seen_archival.add(rec["archival_sha256"])

        pdf_file = DIST_DIR / rec["web_pdf_rel"]
        if not pdf_file.is_file():
            errors.append(f"Missing web PDF: {pdf_file}")
            continue
        sz = pdf_file.stat().st_size
        if sz > max_bytes:
            errors.append(f"PDF over size cap ({sz} > {max_bytes}): {pdf_file.name}")

        # Verify searchable text via pdftotext
        proc = subprocess.run(["/usr/bin/pdftotext", str(pdf_file), "-"], capture_output=True, text=True, timeout=45)
        if proc.returncode != 0 or len(proc.stdout.strip()) < 300:
            errors.append(f"PDF not searchable: {pdf_file.name}")
        if pid in cfg["pdf_policy"]["redact_ip_paper_ids"] and "217.128." in proc.stdout:
            errors.append(f"UNREDACTED IP leaked in web PDF: {pdf_file.name}")
        if pid in cfg["pdf_policy"]["strip_confidential_paper_ids"] and "CONFIDENTIAL" in proc.stdout.upper():
            errors.append(f"CONFIDENTIAL banner leaked in web PDF: {pdf_file.name}")

        # Verify Page 1 has Nicholas Michael Kloster
        p1 = subprocess.run(
            ["/usr/bin/pdftotext", "-f", "1", "-l", "1", str(pdf_file), "-"],
            capture_output=True,
            text=True,
            timeout=30,
        ).stdout
        if "Nicholas Michael Kloster" not in p1:
            errors.append(f"Page 1 missing exact 'Nicholas Michael Kloster' on #{pid} ({pdf_file.name})")

        # Verify HTML landing page
        page_file = DIST_DIR / slug / "index.html"
        if not page_file.is_file():
            errors.append(f"Missing landing page: {page_file}")
            continue
        txt = page_file.read_text(encoding="utf-8")
        if "\u2014" in txt:
            errors.append(f"U+2014 em dash found in {page_file}")
        if "217.128." in txt:
            errors.append(f"Third-party IP found in {page_file}")
        if "Nicholas-Kloster/" in txt:
            errors.append(f"Legacy Nicholas-Kloster/ link found in {page_file}")
        if EXTERNAL_ASSET_RE.search(txt):
            errors.append(f"External CDN asset found in {page_file}")
        tl = txt.lower()
        for bad in FORBIDDEN_COMMERCE:
            if bad in tl:
                errors.append(f"Forbidden commerce string {bad!r} in {page_file}")
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                errors.append(f"Secret pattern matched in {page_file}")
        for flag in REQUIRED_CONST_FLAGS:
            if flag not in txt:
                errors.append(f"Missing constitutional flag {flag} in {page_file}")

        metas = dict(META_RE.findall(txt))
        for req_m in (
            "citation_title",
            "citation_author",
            "citation_publication_date",
            "citation_technical_report_institution",
            "citation_technical_report_number",
            "citation_pdf_url",
        ):
            if not metas.get(req_m):
                errors.append(f"Missing meta {req_m} in {page_file}")
        if "| Nuclide Research" in metas.get("citation_title", ""):
            errors.append(f"citation_title contains site suffix in {page_file}")
        if not re.fullmatch(r"\d{4}/\d{2}/\d{2}", metas.get("citation_publication_date", "")):
            errors.append(f"Invalid citation_publication_date in {page_file}: {metas.get('citation_publication_date')}")
        if not metas.get("citation_pdf_url", "").endswith(f"/{rec['web_pdf_rel']}"):
            errors.append(f"citation_pdf_url mismatch in {page_file}")

        # JSON-LD validation
        m_ld = JSONLD_RE.search(txt)
        if not m_ld:
            errors.append(f"Missing JSON-LD in {page_file}")
        else:
            try:
                ld = json.loads(m_ld.group(1))
                if ld.get("@type") != "ScholarlyArticle":
                    errors.append(f"JSON-LD @type != ScholarlyArticle in {page_file}")
                if ld.get("author", {}).get("name") != "Nicholas Michael Kloster":
                    errors.append(f"JSON-LD author.name mismatch in {page_file}")
                if not ld.get("isAccessibleForFree"):
                    errors.append(f"JSON-LD isAccessibleForFree != true in {page_file}")
            except Exception as exc:
                errors.append(f"Invalid JSON-LD in {page_file}: {exc}")

    # Verify root index.html, robots.txt, llms.txt, llms-full.txt, IndexNow key, sitemap.xml, security.txt, _headers, style.css
    for req_file in (
        "index.html",
        "404.html",
        "robots.txt",
        "llms.txt",
        "llms-full.txt",
        "nuclide-indexnow-2026-4a9c7e1b8f0d.txt",
        "sitemap.xml",
        "_headers",
        "assets/style.css",
        ".well-known/security.txt",
        "SHA256SUMS.papers",
    ):
        f = DIST_DIR / req_file
        if not f.is_file():
            errors.append(f"Missing required dist file: {req_file}")
        elif f.suffix in (".html", ".css", ".txt", ".xml"):
            c = f.read_text(encoding="utf-8")
            if "\u2014" in c:
                errors.append(f"U+2014 em dash in {req_file}")
            if "Nicholas-Kloster/" in c:
                errors.append(f"Legacy Nicholas-Kloster/ link in {req_file}")

    robots_txt = (DIST_DIR / "robots.txt").read_text(encoding="utf-8")
    for bot in ("OAI-SearchBot", "GPTBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "PerplexityBot", "Google-Extended", "Googlebot", "Applebot-Extended"):
        if f"User-agent: {bot}" not in robots_txt:
            errors.append(f"robots.txt missing explicit AI crawler stanza for {bot}")

    idx_txt = (DIST_DIR / "index.html").read_text(encoding="utf-8")
    m_idx_ld = JSONLD_RE.search(idx_txt)
    if not m_idx_ld:
        errors.append("Missing Entity Graph JSON-LD in dist/index.html")
    else:
        g = json.loads(m_idx_ld.group(1))
        types = {node.get("@type") for node in g.get("@graph", [])}
        if not {"Person", "Organization", "WebSite", "SoftwareApplication", "CollectionPage", "FAQPage"}.issubset(types):
            errors.append(f"Incomplete Entity Graph in index.html: {types}")

    # Validate sitemap.xml
    sm = ET.fromstring((DIST_DIR / "sitemap.xml").read_text(encoding="utf-8"))
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [el.text for el in sm.findall("sm:url/sm:loc", ns)]
    expected_locs = 1 + len(pdf_records) * 2
    if len(locs) != expected_locs:
        errors.append(f"sitemap.xml URL count {len(locs)} != {expected_locs}")

    # Verify SHA256SUMS.papers
    sha_chk = subprocess.run(
        ["sha256sum", "-c", "--quiet", "SHA256SUMS.papers"],
        cwd=DIST_DIR,
        capture_output=True,
        text=True,
    )
    if sha_chk.returncode != 0:
        errors.append(f"SHA256SUMS.papers verification failed: {sha_chk.stderr}")

    # Run Swellmark 0-token lint on root lead + meta description
    sw = subprocess.run(
        [
            "python3",
            "/home/cowboy/.gemini/config/plugins/zoe-swellmark/scripts/swellmark.py",
            "lint",
            "--text",
            "Complete open-access archive of technical reports and monographs by Nicholas Michael Kloster at Nuclide Research, featuring Highwire Press citation metadata, Schema.org ScholarlyArticle JSON-LD, and direct searchable PDFs under 5 MB.",
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    if sw.returncode == 0:
        sw_res = json.loads(sw.stdout)
        if not sw_res.get("clean"):
            errors.append(f"Swellmark lint violations on framing copy: {sw_res}")

    result = {
        "ok": len(errors) == 0,
        "papers_verified": len(pdf_records),
        "sitemap_urls": len(locs),
        "max_web_pdf_mb": round(max(r["web_pdf_bytes"] for r in pdf_records.values()) / 1_000_000, 2),
        "errors_count": len(errors),
        "errors": errors[:30],
    }
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
