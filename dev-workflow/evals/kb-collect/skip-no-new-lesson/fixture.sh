#!/bin/bash
set -e
git init -q
printf 'docs/\n' > .gitignore
mkdir -p docs/09-lessons-learned
cat > docs/09-lessons-learned/2026-07-02-scroll-check.md <<'MD'
# Follow Live
After layout settles, compare the last card against the actual scroll clip bounds.
Its reported position alone can pass even when the bottom is clipped.
MD
