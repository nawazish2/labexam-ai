#!/bin/sh
# Runs whole exams on the live server, through Caddy and its real https certificate, and says
# how many passed (docs/deploy.md, "Testing it many times"). On the server, from the repo:
#   sh deploy/check.sh        # once
#   sh deploy/check.sh 5      # five exams in a row
# Each exam is app.exam_check: a teacher, two students, hand in, grading, the viva with a spoken
# answer, the copy check and sign-off. It deletes what it made, so real exams are untouched.
set -u
cd "$(dirname "$0")/.."
times=${1:-1}
site=$(sed -n 's/^SITE_ADDRESS=//p' .env)
[ -n "$site" ] || { echo "SITE_ADDRESS is missing from .env (run deploy/setup.sh)"; exit 1; }

echo "== The sandbox runs every language"
docker compose exec -T api python -m app.sandbox || exit 1

passed=0
i=1
while [ "$i" -le "$times" ]; do
    echo "== Exam $i of $times at https://$site"
    if docker compose exec -T -e "API_URL=https://$site" api python -m app.exam_check; then
        passed=$((passed + 1))
    fi
    i=$((i + 1))
done
echo
echo "== $passed of $times exams passed"
[ "$passed" -eq "$times" ]
