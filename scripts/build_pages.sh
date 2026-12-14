#!/bin/sh
# Build what GitHub Pages serves for this repo, under https://sreklaoui.github.io/ai-engineering-portfolio/
# Used by .github/workflows/pages.yml and by `make pages`. Data is generated from evals/runs/, never committed twice.
#   sh scripts/build_pages.sh [out_dir]
set -eu
out="${1:-_site}"
rm -rf "$out"
mkdir -p "$out/01-document-intelligence"

cp 01-document-intelligence/site/index.html "$out/01-document-intelligence/"
python3 01-document-intelligence/scripts/export_site_data.py "$out/01-document-intelligence/data"
rm -f "$out/01-document-intelligence/data/gold_set.json"  # the page reads only meta.json and the runs

# The repo root has no page of its own: the portfolio index on the main site lists the projects.
cat > "$out/index.html" <<'HTML'
<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>AI engineering portfolio</title>
<meta http-equiv="refresh" content="0; url=/portfolio/"><link rel="canonical" href="/portfolio/"></head>
<body><a href="/portfolio/">AI engineering portfolio</a></body></html>
HTML
echo "built $out"
