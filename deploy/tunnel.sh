#!/bin/sh
# Puts LabExam AI online for free from the Mac, through a Cloudflare tunnel
# (docs/deploy.md, "Free: from the Mac"). Supports both:
#   - Quick tunnel (default, no account): random https://<words>.trycloudflare.com link
#   - Named tunnel (custom domain): set CLOUDFLARE_TUNNEL_TOKEN and TUNNEL_URL in .env
#
# From the repo's folder:
#   sh deploy/tunnel.sh          # build, start everything and print the public https link
#   sh deploy/tunnel.sh link     # print the link again
#   sh deploy/tunnel.sh stop     # take the site offline (the data stays)
#   sh deploy/tunnel.sh logs     # follow the logs of everything, the tunnel included
set -u
cd "$(dirname "$0")/.."

env_val() {
    [ -f .env ] || return 0
    grep -E "^$1=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- | tr -d '\r' | sed 's/^["'\'']//;s/["'\'']$//'
}

NAMED_TOKEN="${CLOUDFLARE_TUNNEL_TOKEN:-$(env_val CLOUDFLARE_TUNNEL_TOKEN)}"
NAMED_URL="${TUNNEL_URL:-$(env_val TUNNEL_URL)}"
NAMED_URL="${NAMED_URL%/}"

compose() {
    if [ -n "$NAMED_TOKEN" ]; then
        docker compose -f docker-compose.yml -f deploy/compose.tunnel.yml -f deploy/compose.tunnel-named.yml "$@"
    else
        docker compose -f docker-compose.yml -f deploy/compose.tunnel.yml "$@"
    fi
}
say() { printf '\n== %s\n' "$*"; }

link() {
    if [ -n "$NAMED_TOKEN" ]; then
        [ -n "$NAMED_URL" ] && echo "$NAMED_URL"
        return 0
    fi
    # cloudflared prints the quick-tunnel link once, in a box, when the tunnel comes up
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

if [ -n "$NAMED_TOKEN" ] && [ -z "$NAMED_URL" ]; then
    echo "CLOUDFLARE_TUNNEL_TOKEN is set, so also set TUNNEL_URL in .env (for example: TUNNEL_URL=https://labexam.yourdomain.com)."
    exit 1
fi

if ! curl -fsS -m 3 http://localhost:11434/api/tags >/dev/null 2>&1; then
    echo "Warning: Ollama isn't answering on this Mac, so new variants and viva questions will"
    echo "wait (unless LLM_MODE=fallback or LLM_MODE=api is configured). Open Ollama and 'ollama pull qwen2.5-coder:7b'."
fi

say "Building and starting everything (the first time takes a few minutes)"
compose up -d --build --wait --remove-orphans || exit 1

if [ -n "$NAMED_TOKEN" ]; then
    say "Waiting for Cloudflare named tunnel ($NAMED_URL) to connect"
    i=0
    while [ "$i" -lt 30 ]; do
        compose logs --tail 40 tunnel 2>/dev/null | grep -q "Registered tunnel connection" && break
        sleep 2
        i=$((i + 1))
    done
    url="$NAMED_URL"
else
    say "Waiting for Cloudflare to hand out the link"
    url=""
    i=0
    while [ -z "$url" ] && [ "$i" -lt 60 ]; do
        sleep 2
        url=$(link)
        i=$((i + 1))
    done
    [ -n "$url" ] || { echo "No link after 2 minutes; see: sh deploy/tunnel.sh logs"; exit 1; }
fi

# A new name can take a few seconds to reach every Cloudflare server
i=0
until curl -fsS -m 10 "$url/api/health" >/dev/null 2>&1; do
    i=$((i + 1))
    [ "$i" -ge 15 ] && { echo "The link doesn't answer yet; try it in a minute: $url"; break; }
    sleep 4
done

say "The AI-code detector"
compose exec -T api python -m app.detector check || echo "(off: copy the model into detector/model/, see docs/deploy.md)"

say "LabExam AI is online at $url"
echo "Keep the Mac on, awake and plugged in. In another Terminal window: caffeinate -dis"
