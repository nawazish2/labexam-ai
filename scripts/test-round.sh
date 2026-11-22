#!/bin/sh
# One whole test round (docs/test-rounds.md): the 15 exam sessions, the browser drills and the
# load test with 30 virtual students, against this laptop's stack or the deployed site.
#
#   sh scripts/test-round.sh                               this laptop (docker compose up first)
#   sh scripts/test-round.sh https://labexam.example.org   the deployed site
#
# A teacher account on that site does the teacher's part. Give its login in the environment
# (or in .env), otherwise the demo teacher is used:
#
#   ROUND_TEACHER=you@college.edu ROUND_PASSWORD=... sh scripts/test-round.sh https://...
#
# Results land in docs/results/rounds/<tag>/. Skip a part with SKIP=load or SKIP=browser.
set -eu
cd "$(dirname "$0")/.."

# Settings from .env, so the teacher's login needn't be typed each time
if [ -f .env ]; then
  for name in ROUND_TEACHER ROUND_PASSWORD; do
    value=$(sed -n "s/^$name=//p" .env | tail -n 1)
    if [ -n "$value" ] && [ -z "$(printenv "$name" || true)" ]; then export "$name=$value"; fi
  done
fi

SITE=${1:-}
TAG=${ROUND_TAG:-RT$(date +%m%d%H%M)}
SKIP=${SKIP:-}
export ROUND_TAG="$TAG"
if [ -n "$SITE" ]; then
  SITE=${SITE%/}
  export ROUND_URL="$SITE"
  BROWSER_URL="$SITE"
  NO_DEPS=--no-deps
else
  # The containers reach the local API by its name; the browser goes through the web app
  export ROUND_URL=http://api:8000
  BROWSER_URL=${BASE_URL:-http://localhost:5173}
  NO_DEPS=
fi
echo "Test round $TAG on ${SITE:-this laptop}"
mkdir -p "docs/results/rounds/$TAG"

echo
echo "== 1/3  15 exam sessions: code, hand in, viva, copy check, detector, results"
round_ok=0
docker compose --profile rounds run --rm --build rounds || round_ok=$?

echo
echo "== 2/3  Browser drills: close the tab, Wi-Fi off and on"
case "$SKIP" in
  *browser*) echo "  skipped" ;;
  *)
    if command -v bun >/dev/null 2>&1 && [ -d frontend/node_modules/playwright ]; then
      drills="docs/results/rounds/$TAG/browser-drills.txt"
      (cd frontend && BASE_URL="$BROWSER_URL" E2E_TEACHER="${ROUND_TEACHER:-teacher@example.com}" \
        E2E_PASSWORD="${ROUND_PASSWORD:-labexam-demo}" DRILL_TAG="$TAG" bun run e2e:drills) \
        > "$drills" 2>&1 || round_ok=1
      cat "$drills"
    else
      echo "  needs Bun and Playwright once: cd frontend && bun install && bunx --bun playwright install chromium"
      echo "  (or do the two drills by hand, docs/test-rounds.md)"
    fi
    ;;
esac

echo
echo "== 3/3  Load test: 30 students hand in at once"
case "$SKIP" in
  *load*) echo "  skipped" ;;
  *)
    docker compose --profile rounds run --rm rounds python -m app.rounds load
    LOADTEST_HOST="$ROUND_URL" LOADTEST_SETUP="/mnt/loadtest/logins/$TAG.json" \
      LOADTEST_TEACHER="${ROUND_TEACHER:-teacher@example.com}" \
      LOADTEST_TEACHER_PASSWORD="${ROUND_PASSWORD:-labexam-demo}" \
      LOADTEST_CSV="rounds/$TAG/loadtest" \
      docker compose --profile loadtest run --rm $NO_DEPS loadtest || round_ok=1
    rm -f "loadtest/logins/$TAG.json"
    ;;
esac

echo
if [ "$round_ok" -eq 0 ]; then
  echo "Round $TAG passed. Results: docs/results/rounds/$TAG/ (start with round.md)"
else
  echo "Round $TAG had failures: see above and docs/results/rounds/$TAG/round.md"
fi
exit "$round_ok"
