#!/bin/sh
# Turns each diagram page in docs/diagrams/ into a PNG for the report, at twice the size for print:
#   sh docs/diagrams/render.sh
# Needs Bun and the Inter and JetBrains Mono fonts (the app's own). The first run downloads
# Playwright's Chromium.
set -e
cd "$(dirname "$0")"
bunx playwright@1.63.0 install chromium
for page in architecture exam-flow data-model; do
  bunx playwright@1.63.0 screenshot --device="Desktop Chrome HiDPI" --viewport-size="1200,600" \
    --wait-for-selector="body[data-ready]" --full-page "file://$PWD/$page.html" "$page.png"
done
