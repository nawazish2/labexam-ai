#!/bin/sh
# Sets up LabExam AI on a fresh Ubuntu 24.04 cloud server (docs/deploy.md), from the repo's
# folder:   sh deploy/setup.sh
# Safe to run again: it only installs what is missing and never changes an existing .env.
set -eu
cd "$(dirname "$0")/.."

say() { printf '\n== %s\n' "$*"; }

if ! command -v docker >/dev/null 2>&1; then
    say "Installing Docker"
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER"
fi
# Until the next login this shell isn't in the docker group yet
DOCKER="docker"
docker info >/dev/null 2>&1 || DOCKER="sudo docker"

# Oracle's Ubuntu images block every port but SSH in the server's own firewall, on top of the
# subnet's security list; open the two the web app needs and keep them open after a reboot
if sudo iptables -L INPUT -n 2>/dev/null | grep -q REJECT; then
    say "Opening ports 80 and 443 in the server's firewall"
    for rule in "tcp 80" "tcp 443" "udp 443"; do
        set -- $rule
        sudo iptables -C INPUT -p "$1" --dport "$2" -j ACCEPT 2>/dev/null ||
            sudo iptables -I INPUT 5 -p "$1" --dport "$2" -j ACCEPT
    done
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent >/dev/null
    sudo netfilter-persistent save
fi

if [ ! -f .env ]; then
    say "Making .env with new secrets"
    ip=$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')
    site=${SITE_ADDRESS:-labexam.$(echo "$ip" | tr . -).sslip.io}
    cp .env.example .env
    sed -i \
        -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|" \
        -e "s|^JWT_SECRET=.*|JWT_SECRET=$(openssl rand -hex 32)|" \
        -e "s|^DATABASE_URL=.*|# DATABASE_URL is set by docker-compose.yml on the server|" \
        .env
    cat >>.env <<ENV

# Online (docs/deploy.md): both compose files, and the site's public name for its certificate
COMPOSE_FILE=docker-compose.yml:deploy/compose.cloud.yml
SITE_ADDRESS=$site
ENV
fi
site=$(sed -n 's/^SITE_ADDRESS=//p' .env)

say "Building and starting everything (the first time takes 10 to 20 minutes)"
$DOCKER compose up -d --build --wait

model=$(sed -n 's/^OLLAMA_MODEL=//p' .env)
say "Downloading ${model:-qwen2.5-coder:7b} into Ollama (about 5 GB)"
$DOCKER compose exec -T ollama ollama pull "${model:-qwen2.5-coder:7b}"

say "Done. LabExam AI is at https://$site"
if [ "$DOCKER" != "docker" ]; then
    echo "First log out and SSH in again, so docker works without sudo for the commands below."
fi
echo "Next: make a teacher account (never the demo accounts online):"
echo "  docker compose exec api python -m app.users add-teacher --name \"Your Name\" --email you@college.edu"
echo "Then check it end to end:  sh deploy/check.sh"
