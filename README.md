# `papers.nuclide-research.com` - Academic Archive & Google Scholar Site

Dedicated zero-CDN static academic repository hosting all **39 unique Tier A research papers** authored by **Nicholas Michael Kloster** (**Nuclide Research**) with full Google Scholar Highwire Press metadata, Schema.org `ScholarlyArticle` + `Person`/`Organization` Entity Graph JSON-LD, and direct searchable `< 5 MB` PDFs.

Main showcase website (`https://www.nuclide-research.com/`) remains hosted on New Google Sites (with GitHub Pages permanently disabled on `nuclide-research.com`). This standalone repository deploys `dist/` cleanly to **Cloudflare Pages** at **`https://papers.nuclide-research.com/`**.

## Build & Verification Commands

```bash
# 1. Verify sealed archival source repo read-only
(cd /home/cowboy/research/research-papers && sha256sum -c --quiet SHA256SUMS)

# 2. Build all 39 searchable < 4.90 MB web PDFs (with cover sheets, #02/#14 redactions, CTM LaTeX PDF)
/home/cowboy/security-tools/bin/python3 /home/cowboy/research/papers-nuclide-research/build_web_pdfs.py

# 3. Generate all 39 /<slug>/ landing pages, index, sitemap.xml, robots.txt, security.txt, _headers, SHA256SUMS.papers
python3 /home/cowboy/research/papers-nuclide-research/build_papers_site.py

# 4. Run full Google Scholar + Mono hygiene + PDF searchability + SHA-256 verifier
python3 /home/cowboy/research/papers-nuclide-research/verify_papers_site.py

# 5. Local preview server
python3 -m http.server 8799 -d /home/cowboy/research/papers-nuclide-research/dist
```

## Updating ORCID, DOIs, and Live Medium Companion Links

- **ORCID iD:** Once registered via GitHub/ORCID (`https://orcid.org/`), set `"orcid_id": "0000-000X-XXXX-XXXX"` inside `config.json` and re-run `build_papers_site.py` + `verify_papers_site.py`. It will automatically populate `citation_author_orcid` and `sameAs` JSON-LD on all 39 pages and the root Entity Graph.
- **Zenodo / OSF DOIs:** Add `"19": "10.5281/zenodo.XXXXXXX"` entries under `"dois"` in `config.json` and re-run `build_papers_site.py`.
- **Medium Companion Links:** Automatically imported from `/home/cowboy/teamwork_projects/medium_paper_publisher/ledger.json` for every paper with `status == "published"`.

## Deployment & External Setup Checklist

1. **Cloudflare Pages (`papers.nuclide-research.com`):**
   - Connect GitHub repo `Nicholas-Michael-Kloster/papers-nuclide-research`.
   - Build command: *(leave blank, pre-built static output)* | Build output directory: `dist`.
   - Add custom domain `papers.nuclide-research.com` in Cloudflare Pages.
2. **Squarespace / Google Domains DNS (`nuclide-research.com`):**
   - Add `CNAME` record: Host `papers` -> `<project>.pages.dev` (provided by Cloudflare Pages).
3. **Google Workspace Free Aliases (`smtp.google.com`):**
   - Verified active addresses: `nicholas@nuclide-research.com` (author/research), `ablation@nuclide-research.com` (security/Ablation), and `zoe@nuclide-research.com` (Zoe). Do not publish unconfigured aliases (`research@`, `security@`, `contact@`, `admin@`).
4. **Google Search Console & Bing IndexNow:**
   - Verify `nuclide-research.com` as a **Domain property** in Google Search Console, submit `https://papers.nuclide-research.com/sitemap.xml`, and import into Bing Webmaster Tools + enable IndexNow.
5. **ORCID & Google Scholar Profile:**
   - Create ORCID via GitHub login and verify public Google Scholar profile with `nicholas@nuclide-research.com`, linking `https://papers.nuclide-research.com` and `https://www.nuclide-research.com`.

## Constitutional & Hygiene Invariants

- Zero mutations to sealed archival files in `research-papers` or `Zoe`.
- Zero `U+2014` em dashes, zero external CDNs, zero items for sale, zero leaked IPs or secrets.
- `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.
