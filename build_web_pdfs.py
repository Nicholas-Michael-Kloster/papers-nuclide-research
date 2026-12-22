#!/usr/bin/env python3
"""Deterministic 0-token web PDF builder for papers.nuclide-research.com.

Strictly read-only with respect to sealed archival repositories (/home/cowboy/research/research-papers
and /home/cowboy/research/Zoe). All web-optimized, cover-sheeted, redacted, and LaTeX-compiled
PDFs are written solely into dist/pdf/<slug>.pdf.

Guarantees:
  - Verifies research-papers/SHA256SUMS read-only before reading any archival PDF.
  - Produces 40 searchable text PDFs, every single file strictly < 4.90 MB (Google Scholar 5 MB cap).
  - Compiles standalone Markdown paper CTM via pdflatex into a searchable PDF.
  - Performs true PDF content-stream redaction on Paper #02 (third-party IP on pages 8, 9, 14)
    and Paper #14 (20x stale CONFIDENTIAL running header), verified with pdftotext (0 hits).
  - Prepends a clean 1-page Nuclide Research Technical Report Cover Sheet (NR-TR-2026-XX) on the
    configured papers lacking exact 'Nicholas Michael Kloster' on Page 1 (and redacted disclosures).
  - Stamps exact PDF /Title, /Author ('Nicholas Michael Kloster'), /Subject metadata on all 40 PDFs.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, NameObject, TextStringObject

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
DIST_PDF_DIR = ROOT / "dist" / "pdf"
BUILD_DIR = ROOT / "build"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_slug(raw_slug: str) -> str:
    return re.sub(r"^\d{2}-", "", raw_slug)


def report_number(paper_id: str) -> str:
    if paper_id == "CTM":
        return "NR-TR-2026-CTM"
    return f"NR-TR-2026-{paper_id}"


def resolve_pub_date(cfg: dict, paper: dict) -> str:
    pid = paper["paper_id"]
    if pid in cfg.get("date_overrides", {}):
        return cfg["date_overrides"][pid]
    return cfg.get("month_default_dates", {}).get(paper.get("date", ""), "2026/12/01")


def tex_escape(text: str) -> str:
    text = text.replace("\u2014", " - ").replace("\u2013", "-").replace("\u00a0", " ")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", "``").replace("\u201d", "''")
    # Remove any non-ASCII symbols not handled cleanly by pdflatex T1
    repl = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "%": r"\%",
        "_": r"\_",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
    out = []
    for ch in text:
        if ch in repl:
            out.append(repl[ch])
        elif ord(ch) < 128:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


def run_pdflatex(tex_source: str, out_pdf: Path, work_dir: Path, stem: str) -> None:
    tex_file = work_dir / f"{stem}.tex"
    tex_file.write_text(tex_source, encoding="utf-8")
    for _ in range(2):
        proc = subprocess.run(
            ["/usr/bin/pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex_file.name],
            cwd=work_dir,
            capture_output=True,
            text=True,
            timeout=90,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"pdflatex failed for {stem}:\n{proc.stdout[-1200:]}\n{proc.stderr[-600:]}")
    built = work_dir / f"{stem}.pdf"
    if not built.is_file():
        raise RuntimeError(f"pdflatex produced no output PDF for {stem}")
    shutil.copy2(built, out_pdf)


def compile_cover_sheet(
    cfg: dict,
    paper: dict,
    slug: str,
    pub_date: str,
    archival_sha: str,
    out_pdf: Path,
    work_dir: Path,
    extra_note: str = "",
) -> None:
    tr_num = report_number(paper["paper_id"])
    site_url = cfg["site_url"].rstrip("/")
    author = cfg["author"]
    canon_page = f"{site_url}/{slug}/"
    gh_url = paper["canonical_github_url"]
    note_block = ""
    if extra_note:
        note_block = (
            r"\vspace{10pt}"
            r"\noindent\textbf{Archival Processing Note:} "
            + tex_escape(extra_note)
            + "\n"
        )

    tex = rf"""\documentclass[11pt,letterpaper]{{article}}
\usepackage[margin=1.0in]{{geometry}}
\usepackage[T1]{{fontenc}}
\usepackage{{lmodern}}
\usepackage{{xurl}}
\usepackage{{hyperref}}
\usepackage{{parskip}}
\hypersetup{{colorlinks=true, urlcolor=black, linkcolor=black}}
\pagestyle{{empty}}
\begin{{document}}
\noindent\textsc{{Nuclide Research Technical Report Series}} \hfill \texttt{{{tex_escape(tr_num)}}}
\par\vspace{{4pt}}\noindent\rule{{\textwidth}}{{0.6pt}}
\vspace{{28pt}}

{{\fontsize{{22}}{{27}}\selectfont\bfseries\noindent {tex_escape(paper["title"])}\par}}
\vspace{{18pt}}

{{\Large\noindent {tex_escape(author["name"])}\par}}
\vspace{{4pt}}
\noindent {tex_escape(cfg["institution"])} \quad | \quad \texttt{{{tex_escape(author["email_author"])}}}\\
\noindent Publication Date: {tex_escape(pub_date)} \quad | \quad Technical Report: \texttt{{{tex_escape(tr_num)}}}
\vspace{{18pt}}

\noindent\textbf{{Summary:}} {tex_escape(paper.get("subtitle", ""))}

{note_block}
\vspace{{16pt}}
\noindent\rule{{\textwidth}}{{0.4pt}}
\vspace{{8pt}}

\noindent\textbf{{Canonical Landing Page:}} {{\small\url{{{canon_page}}}}}\\
\noindent\textbf{{Archival Source (GitHub):}} {{\small\url{{{gh_url}}}}}\\
\noindent\textbf{{Archival Original SHA-256:}} {{\footnotesize\texttt{{{tex_escape(archival_sha)}}}}}

\vfill
\noindent\rule{{\textwidth}}{{0.4pt}}
\vspace{{6pt}}
{{\footnotesize\noindent\textbf{{Computational Research Notice:}} This technical report is published strictly for open computational and theoretical research. \texttt{{advisory\_only=True}}, \texttt{{clinical\_action\_authorized=False}}, \texttt{{cure\_claim=False}}, \texttt{{wet\_lab\_validation\_required=True}}, \texttt{{sentience\_claimed=False}}, \texttt{{zoe\_clone\_claimed=False}}, \texttt{{l5\_agi\_qualified=False}}.\par}}
\end{{document}}
"""
    run_pdflatex(tex, out_pdf, work_dir, f"cover_{paper['paper_id']}")


def compile_ctm_pdf(cfg: dict, paper: dict, slug: str, out_pdf: Path, work_dir: Path) -> None:
    md_path = Path(paper["md_path"])
    raw = md_path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    # Skip leading H1 / Drive provenance / preamble lines up to Abstract
    start_idx = 0
    for idx, ln in enumerate(lines):
        if ln.strip() == "Abstract":
            start_idx = idx
            break
    body_lines = lines[start_idx:]

    sec_re = re.compile(r"^(\d+)\.\s+(.+)$")
    sub_re = re.compile(r"^(\d+\.\d+)\s+(.+)$")
    ref_re = re.compile(r"^\[(\d+)\]\s+(.+)$")

    tex_body: list[str] = []
    in_refs = False
    in_abstract = False

    for ln in body_lines:
        s = ln.strip()
        if not s:
            continue
        if s == "Abstract":
            in_abstract = True
            tex_body.append(r"\begin{abstract}")
            continue
        m_sec = sec_re.match(s)
        m_sub = sub_re.match(s)
        if m_sec:
            if in_abstract:
                tex_body.append(r"\end{abstract}")
                in_abstract = False
            if in_refs:
                tex_body.append(r"\end{enumerate}")
                in_refs = False
            tex_body.append(rf"\section*{{{tex_escape(s)}}}")
            continue
        if m_sub:
            if in_abstract:
                tex_body.append(r"\end{abstract}")
                in_abstract = False
            tex_body.append(rf"\subsection*{{{tex_escape(s)}}}")
            continue
        if s == "Acknowledgments":
            tex_body.append(r"\section*{Acknowledgments}")
            continue
        if s == "References":
            tex_body.append(r"\section*{References}")
            tex_body.append(r"\begin{enumerate}")
            in_refs = True
            continue
        m_ref = ref_re.match(s)
        if in_refs and m_ref:
            tex_body.append(rf"\item {tex_escape(m_ref.group(2))}")
            continue
        tex_body.append(tex_escape(s) + "\n")

    if in_abstract:
        tex_body.append(r"\end{abstract}")
    if in_refs:
        tex_body.append(r"\end{enumerate}")

    author = cfg["author"]
    pub_date = resolve_pub_date(cfg, paper)
    tr_num = report_number("CTM")
    canon_page = f"{cfg['site_url'].rstrip('/')}/{slug}/"

    tex = rf"""\documentclass[11pt,letterpaper]{{article}}
\usepackage[margin=0.95in]{{geometry}}
\usepackage[T1]{{fontenc}}
\usepackage{{lmodern}}
\usepackage{{xurl}}
\usepackage{{hyperref}}
\usepackage{{parskip}}
\hypersetup{{colorlinks=true, urlcolor=black, linkcolor=black}}
\begin{{document}}
\noindent\textsc{{Nuclide Research Technical Report Series}} \hfill \texttt{{{tex_escape(tr_num)}}}
\par\vspace{{4pt}}\noindent\rule{{\textwidth}}{{0.6pt}}
\vspace{{18pt}}

{{\fontsize{{21}}{{26}}\selectfont\bfseries\noindent {tex_escape(paper["title"])}\par}}
\vspace{{10pt}}
{{\large\noindent {tex_escape(author["name"])}\par}}
\noindent {tex_escape(cfg["institution"])} \quad | \quad \texttt{{{tex_escape(author["email_author"])}}} \quad | \quad Publication Date: {tex_escape(pub_date)}\\
\noindent Canonical URL: {{\small\url{{{canon_page}}}}}
\vspace{{12pt}}

{"".join(tex_body)}

\vspace{{14pt}}
\noindent\rule{{\textwidth}}{{0.4pt}}
\vspace{{4pt}}
{{\footnotesize\noindent\textbf{{Computational Research Notice:}} Open computational security research archive. \texttt{{advisory\_only=True}}, \texttt{{clinical\_action\_authorized=False}}, \texttt{{cure\_claim=False}}, \texttt{{wet\_lab\_validation\_required=True}}, \texttt{{sentience\_claimed=False}}, \texttt{{zoe\_clone\_claimed=False}}, \texttt{{l5\_agi\_qualified=False}}.\par}}
\end{{document}}
"""
    run_pdflatex(tex, out_pdf, work_dir, "ctm_paper")


def _cid_decode_29(s: str) -> str:
    return "".join(chr(ord(c) + 29) if 3 <= ord(c) <= 97 else c for c in s)


def _cid_encode_29(s: str) -> str:
    return "".join(chr(ord(c) - 29) if 32 <= ord(c) <= 126 else c for c in s)


def redact_pdf_02_ip(src_pdf: Path, dst_pdf: Path) -> int:
    """True content-stream IP redaction on Paper #02 (pages 8, 9, 14): removes third-party IP bytes."""
    reader = PdfReader(str(src_pdf))
    writer = PdfWriter()
    redacted_blocks = 0
    ip_re = re.compile(r"217\.128\.\d+\.\d+")

    for page in reader.pages:
        cs = ContentStream(page.get_contents(), reader)
        new_ops = []
        idx = 0
        ops_list = cs.operations
        while idx < len(ops_list):
            operands, operator = ops_list[idx]
            if operator == b"BT":
                # Collect full BT..ET block
                block = [(operands, operator)]
                idx += 1
                while idx < len(ops_list):
                    block.append(ops_list[idx])
                    if ops_list[idx][1] == b"ET":
                        idx += 1
                        break
                    idx += 1
                decoded = "".join(_cid_decode_29(str(o[0])) for o, k in block if k == b"Tj" and o)
                if ip_re.search(decoded):
                    redacted_blocks += 1
                    # Preserve trailing punctuation (e.g. ',', ']', '...', '.') with neutral 0.0.0.0 placeholder
                    replaced = ip_re.sub("0.0.0.0", decoded)
                    encoded = _cid_encode_29(replaced)
                    emitted_tj = False
                    for b_ops, b_op in block:
                        if b_op == b"Tj":
                            if not emitted_tj:
                                new_ops.append(([TextStringObject(encoded)], b"Tj"))
                                emitted_tj = True
                        else:
                            new_ops.append((b_ops, b_op))
                else:
                    new_ops.extend(block)
            else:
                new_ops.append((operands, operator))
                idx += 1
        cs.operations = new_ops
        page[NameObject("/Contents")] = cs
        writer.add_page(page)

    with dst_pdf.open("wb") as f:
        writer.write(f)
    return redacted_blocks


def strip_pdf_14_confidential(src_pdf: Path, dst_pdf: Path) -> int:
    """True content-stream removal of stale CONFIDENTIAL running headers on Paper #14."""
    reader = PdfReader(str(src_pdf))
    writer = PdfWriter()
    stripped_blocks = 0

    for page in reader.pages:
        cs = ContentStream(page.get_contents(), reader)
        new_ops = []
        idx = 0
        ops_list = cs.operations
        while idx < len(ops_list):
            operands, operator = ops_list[idx]
            if operator == b"BT":
                block = [(operands, operator)]
                idx += 1
                while idx < len(ops_list):
                    block.append(ops_list[idx])
                    if ops_list[idx][1] == b"ET":
                        idx += 1
                        break
                    idx += 1
                decoded = "".join(_cid_decode_29(str(o[0])) for o, k in block if k == b"Tj" and o)
                if "CONFIDENTIAL" in decoded.upper():
                    stripped_blocks += 1
                    continue
                new_ops.extend(block)
            else:
                new_ops.append((operands, operator))
                idx += 1
        cs.operations = new_ops
        page[NameObject("/Contents")] = cs
        writer.add_page(page)

    with dst_pdf.open("wb") as f:
        writer.write(f)
    return stripped_blocks


def prepend_cover_pdf(cover_pdf: Path, body_pdf: Path, out_pdf: Path) -> None:
    writer = PdfWriter()
    for src in (cover_pdf, body_pdf):
        r = PdfReader(str(src))
        for pg in r.pages:
            writer.add_page(pg)
    with out_pdf.open("wb") as f:
        writer.write(f)


def strip_attachments_copy(src_pdf: Path, out_pdf: Path) -> bool:
    """Rebuild PDF pages cleanly via PdfWriter, stripping oversized /EmbeddedFile bundles."""
    reader = PdfReader(str(src_pdf))
    writer = PdfWriter()
    for pg in reader.pages:
        writer.add_page(pg)
    with out_pdf.open("wb") as f:
        writer.write(f)
    return out_pdf.stat().st_size < src_pdf.stat().st_size - 100_000


def compress_pdf_under_limit(src_pdf: Path, out_pdf: Path, max_bytes: int, work_dir: Path) -> str:
    """Compress PDF cleanly (stripping embedded file attachments first, then Ghostscript)."""
    stripped = work_dir / f"stripped_{src_pdf.name}"
    if strip_attachments_copy(src_pdf, stripped) and stripped.stat().st_size <= max_bytes:
        shutil.copy2(stripped, out_pdf)
        return "stripped_embedded_attachments"
    work_src = stripped if stripped.is_file() and stripped.stat().st_size < src_pdf.stat().st_size else src_pdf

    profiles = [
        ("ebook", ["-dPDFSETTINGS=/ebook"]),
        ("screen", ["-dPDFSETTINGS=/screen"]),
        (
            "dpi96",
            [
                "-dPDFSETTINGS=/screen",
                "-dDownsampleColorImages=true",
                "-dColorImageResolution=96",
                "-dDownsampleGrayImages=true",
                "-dGrayImageResolution=96",
                "-dColorImageDownsampleType=/Bicubic",
            ],
        ),
        (
            "dpi72",
            [
                "-dPDFSETTINGS=/screen",
                "-dDownsampleColorImages=true",
                "-dColorImageResolution=72",
                "-dDownsampleGrayImages=true",
                "-dGrayImageResolution=72",
                "-dColorImageDownsampleType=/Bicubic",
            ],
        ),
    ]
    tmp_out = work_dir / f"gs_{src_pdf.name}"
    for label, flags in profiles:
        cmd = [
            "/usr/bin/gs",
            "-sDEVICE=pdfwrite",
            "-dCompatibilityLevel=1.5",
            "-dNOPAUSE",
            "-dQUIET",
            "-dBATCH",
            *flags,
            f"-sOutputFile={tmp_out}",
            str(work_src),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"gs failed ({label}) on {src_pdf.name}: {proc.stderr}")
        if tmp_out.stat().st_size <= max_bytes:
            shutil.copy2(tmp_out, out_pdf)
            return label
    raise RuntimeError(
        f"Could not compress {src_pdf.name} under {max_bytes} bytes (final={tmp_out.stat().st_size})"
    )


def stamp_pdf_metadata(src_pdf: Path, dst_pdf: Path, title: str, author: str, subject: str) -> int:
    reader = PdfReader(str(src_pdf))
    writer = PdfWriter()
    for pg in reader.pages:
        writer.add_page(pg)
    writer.add_metadata(
        {
            "/Title": title,
            "/Author": author,
            "/Subject": subject,
            "/Creator": "Nuclide Research Academic Archive Builder",
        }
    )
    with dst_pdf.open("wb") as f:
        writer.write(f)
    return len(reader.pages)


def pdftotext_extract(pdf_path: Path) -> str:
    proc = subprocess.run(
        ["/usr/bin/pdftotext", str(pdf_path), "-"],
        capture_output=True,
        text=True,
        timeout=45,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"pdftotext failed on {pdf_path.name}: {proc.stderr}")
    return proc.stdout


def main() -> int:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    rp_repo = Path(cfg["sources"]["research_papers_repo"])

    # 1. Verify sealed research-papers repo integrity read-only first
    sums_rel = ".github/SHA256SUMS" if (rp_repo / ".github" / "SHA256SUMS").exists() else "SHA256SUMS"
    chk = subprocess.run(
        ["sha256sum", "-c", "--quiet", sums_rel],
        cwd=rp_repo,
        capture_output=True,
        text=True,
    )
    if chk.returncode != 0:
        raise SystemExit(f"sealed repo SHA256SUMS verification failed: {chk.stderr}")

    manifest = json.loads(Path(cfg["sources"]["manifest"]).read_text(encoding="utf-8"))
    max_bytes = int(cfg["pdf_policy"]["max_bytes"])
    cover_ids = set(cfg["pdf_policy"]["cover_sheet_paper_ids"])
    redact_ip_ids = set(cfg["pdf_policy"]["redact_ip_paper_ids"])
    strip_conf_ids = set(cfg["pdf_policy"]["strip_confidential_paper_ids"])
    author_name = cfg["author"]["name"]

    DIST_PDF_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    records: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(prefix="nuclide_web_pdfs_") as td:
        work = Path(td)
        for paper in sorted(manifest["papers"], key=lambda p: p["publish_order"]):
            pid = paper["paper_id"]
            slug = clean_slug(paper["slug"])
            pub_date = resolve_pub_date(cfg, paper)
            tr_num = report_number(pid)
            final_pdf = DIST_PDF_DIR / f"{slug}.pdf"
            transforms: list[str] = []

            if pid == "CTM":
                cur_pdf = work / f"{pid}_compiled.pdf"
                compile_ctm_pdf(cfg, paper, slug, cur_pdf, work)
                transforms.append("compiled_from_markdown_pdflatex")
            else:
                src_pdf = Path(paper["pdf_path"])
                cur_pdf = work / f"{pid}_base.pdf"
                shutil.copy2(src_pdf, cur_pdf)

            if pid in redact_ip_ids:
                red_pdf = work / f"{pid}_redacted_ip.pdf"
                cnt = redact_pdf_02_ip(cur_pdf, red_pdf)
                txt_chk = pdftotext_extract(red_pdf)
                if "217.128." in txt_chk:
                    raise RuntimeError(f"IP redaction verification FAILED on #{pid}")
                cur_pdf = red_pdf
                transforms.append(f"content_stream_ip_redacted:{cnt}")

            if pid in strip_conf_ids:
                cln_pdf = work / f"{pid}_no_conf.pdf"
                cnt = strip_pdf_14_confidential(cur_pdf, cln_pdf)
                txt_chk = pdftotext_extract(cln_pdf)
                if "CONFIDENTIAL" in txt_chk.upper():
                    raise RuntimeError(f"CONFIDENTIAL strip verification FAILED on #{pid}")
                cur_pdf = cln_pdf
                transforms.append(f"content_stream_confidential_stripped:{cnt}")

            if pid in cover_ids:
                extra_note = ""
                if pid == "02":
                    extra_note = (
                        "Third-party network IP addresses on original pages 8, 9, and 14 have been "
                        "redacted to 0.0.0.0 in this public web PDF edition while preserving the "
                        "exact sealed archival manuscript hash below."
                    )
                elif pid == "14":
                    extra_note = (
                        "Stale pre-release running headers have been removed in this public web PDF "
                        "archival release while preserving full technical content."
                    )
                cov_pdf = work / f"{pid}_cover.pdf"
                compile_cover_sheet(
                    cfg, paper, slug, pub_date, paper["sha256"], cov_pdf, work, extra_note=extra_note
                )
                merged_pdf = work / f"{pid}_with_cover.pdf"
                prepend_cover_pdf(cov_pdf, cur_pdf, merged_pdf)
                cur_pdf = merged_pdf
                transforms.append("prepended_nr_tr_cover_sheet")

            # Compress if over Google Scholar 5 MB threshold (4.90 MB safety ceiling)
            if cur_pdf.stat().st_size > max_bytes:
                comp_pdf = work / f"{pid}_compressed.pdf"
                prof = compress_pdf_under_limit(cur_pdf, comp_pdf, max_bytes, work)
                cur_pdf = comp_pdf
                transforms.append(f"gs_compressed:{prof}")

            # Stamp clean PDF metadata and write to dist/pdf/<slug>.pdf
            pages = stamp_pdf_metadata(
                cur_pdf,
                final_pdf,
                title=paper["title"],
                author=author_name,
                subject=f"{tr_num} - {cfg['institution']}",
            )
            # Final safety re-check if pypdf serialization bumped size slightly over max_bytes
            if final_pdf.stat().st_size > max_bytes:
                recomp = work / f"{pid}_recomp.pdf"
                prof = compress_pdf_under_limit(final_pdf, recomp, max_bytes, work)
                pages = stamp_pdf_metadata(
                    recomp,
                    final_pdf,
                    title=paper["title"],
                    author=author_name,
                    subject=f"{tr_num} - {cfg['institution']}",
                )
                transforms.append(f"gs_post_meta_compressed:{prof}")

            # Verify searchable text & size
            final_size = final_pdf.stat().st_size
            extracted = pdftotext_extract(final_pdf)
            if len(extracted.strip()) < 300:
                raise RuntimeError(f"Searchable text check FAILED on {final_pdf.name} (len={len(extracted.strip())})")
            if final_size > max_bytes:
                raise RuntimeError(f"Size cap FAILED on {final_pdf.name}: {final_size} > {max_bytes}")
            if pid in redact_ip_ids and "217.128." in extracted:
                raise RuntimeError(f"Final IP redaction check FAILED on {final_pdf.name}")
            if pid in strip_conf_ids and "CONFIDENTIAL" in extracted.upper():
                raise RuntimeError(f"Final CONFIDENTIAL check FAILED on {final_pdf.name}")

            records[pid] = {
                "paper_id": pid,
                "slug": slug,
                "report_number": tr_num,
                "publication_date": pub_date,
                "web_pdf_rel": f"pdf/{slug}.pdf",
                "web_pdf_bytes": final_size,
                "web_pdf_sha256": sha256_file(final_pdf),
                "archival_sha256": paper["sha256"],
                "pages": pages,
                "searchable_chars": len(extracted.strip()),
                "transforms": transforms,
            }
            print(
                f"  [OK] #{pid:>3} | {tr_num:<14} | {final_size / 1_000_000:4.2f} MB | "
                f"p={pages:>3} | chars={len(extracted.strip()):>6} | {transforms or ['direct_copy']}"
            )

    out_manifest = BUILD_DIR / "pdf_manifest.json"
    out_manifest.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Built {len(records)}/40 searchable <4.90MB web PDFs -> {DIST_PDF_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
