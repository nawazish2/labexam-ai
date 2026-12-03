#!/bin/sh
# Puts LabExam AI online for free from the Mac, through a Cloudflare quick tunnel
# (docs/deploy.md, "Free: from the Mac"). From the repo's folder:
#   sh deploy/tunnel.sh          # build, start everything and print the public https link
#   sh deploy/tunnel.sh link     # print the link again
#   sh deploy/tunnel.sh stop     # take the site offline (the data stays)
#   sh deploy/tunnel.sh logs     # follow the logs of everything, the tunnel included
# The link changes every time the tunnel starts again, so send the new one round after a restart.
set -u
cd "$(dirname "$0")/.."
compose() { docker compose -f docker-compose.yml -f deploy/compose.tunnel.yml "$@"; }
say() { printf '\n== %s\n' "$*"; }

link() {
    # cloudflared prints the link once, in a box, when the tunnel comes up
    compose logs tunnel 2>/dev/null | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -n 1
}

case "${1:-start}" in
link)
    url=$(link)
    [ -n "$url" ] && echo "$url" || { echo "No link yet: is the tunnel running? (sh deploy/tunnel.sh)"; exit 1; }
    exit 0
    ;;
stop)
    say "Taking the site offline (the database and everything in it stay)"
    compose stop tunnel web
    exit 0
    ;;
logs)
    compose logs -f --tail 50
    exit 0
    ;;
start) ;;
*)
    echo "Usage: sh deploy/tunnel.sh [start|link|stop|logs]"
    exit 1
    ;;
esac

if ! grep -Eq '^JWT_SECRET=.+' .env 2>/dev/null; then
    echo "Set JWT_SECRET in .env first: the site is public, so it must not use the development key."
    echo "  sed -i '' \"s/^JWT_SECRET=.*/JWT_SECRET=\$(openssl rand -hex 32)/\" .env"
    exit 1
fi

if ! curl -fsS -m 3 http://localhost:11434/api/tags >/dev/null 2>&1; then
    echo "Warning: Ollama isn't answering on this Mac, so new variants and viva questions will"
    echo "wait. Open the Ollama app (or run 'ollama serve') and 'ollama pull qwen2.5-coder:7b'."
fi

say "Building and starting everything (the first time takes a few minutes)"
compose up -d --build --wait --remove-orphans || exit 1

say "Waiting for Cloudflare to hand out the link"
url=""
i=0
while [ -z "$url" ] && [ "$i" -lt 60 ]; do
    sleep 2
    url=$(link)
    i=$((i + 1))
done
[ -n "$url" ] || { echo "No link after 2 minutes; see: sh deploy/tunnel.sh logs"; exit 1; }

# A new name can take a few seconds to reach every Cloudflare server
i=0
until curl -fsS -m 10 "$url/api/health" >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -ge 15 ] && { echo "The link doesn't answer yet; try it in a minute: $url"; break; }
    sleep 4
done

say "The AI-code detector"
docker compose exec -T api python -m app.detector check || echo "(off: copy the model into detector/model/, see docs/deploy.md)"

say "LabExam AI is online at $url"
echo "Keep the Mac on, awake and plugged in. In another Terminal window: caffeinate -dis"
