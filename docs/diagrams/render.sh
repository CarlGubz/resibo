#!/usr/bin/env bash
# Redraws the pictures in docs/images after you edit a .mmd file.
# (The .svg pictures there are drawn by hand. Edit those directly.)
# Needs the Mermaid command line: npm install -g @mermaid-js/mermaid-cli
set -euo pipefail
cd "$(dirname "$0")"
for file in *.mmd; do
  mmdc --quiet -i "$file" -o "../images/${file%.mmd}.png" -c theme.json -b white -s 2 -w 1400
done
