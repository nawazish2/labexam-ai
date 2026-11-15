#!/bin/sh
# Makes the https certificate for the lab's Wi-Fi when nginx starts (browsers only open the
# microphone for spoken viva answers on an https page). Two files, kept in the "certs" volume:
#
# - labexam-ca.crt: a certificate authority made once on this laptop. A laptop that installs
#   it (http://<server>/labexam-ca.crt) trusts this server with no warning, also after the
#   server certificate is remade, until the volume is deleted.
# - server.crt: the certificate nginx shows, signed by that authority, for localhost, the
#   "nginx" name inside Docker and every name or address in LAN_HOSTS. It is remade whenever
#   LAN_HOSTS changes, or a month before it runs out.
#
# The authority can only vouch for private addresses (10.x, 172.16-31.x, 192.168.x, 127.x) and
# names ending in .local, so a laptop that trusts it can't be fooled about any real website,
# even if someone copied the key off this laptop. Remove it from the laptops after the trial.
set -eu

# On the lab's Wi-Fi anyone could forge a login signed with the public development key
if [ "${JWT_SECRET_SET:-}" != "yes" ]; then
    echo "labexam: JWT_SECRET is not set, so nginx will not start for the lab's Wi-Fi." >&2
    echo "labexam: set JWT_SECRET in .env to the output of 'openssl rand -hex 32', then run:" >&2
    echo "labexam:   docker compose -f docker-compose.yml --profile lan up -d --force-recreate" >&2
    exit 1
fi

dir=/etc/nginx/certs
mkdir -p "$dir"
cd "$dir"

if [ ! -s labexam-ca.key ] || [ ! -s labexam-ca.crt ]; then
    echo "labexam: making this laptop's certificate authority"
    openssl req -x509 -new -nodes -newkey rsa:2048 -sha256 -days 3650 \
        -keyout labexam-ca.key -out labexam-ca.crt \
        -subj "/O=LabExam AI/CN=LabExam AI local CA $(date -u +%Y-%m-%d)" \
        -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" \
        -addext "nameConstraints=critical,permitted;IP:10.0.0.0/255.0.0.0,permitted;IP:172.16.0.0/255.240.0.0,permitted;IP:192.168.0.0/255.255.0.0,permitted;IP:127.0.0.0/255.0.0.0,permitted;DNS:local,permitted;DNS:localhost,permitted;DNS:nginx" \
        2>/dev/null
    chmod 600 labexam-ca.key
    rm -f server.crt
fi

names="DNS:localhost,DNS:nginx,IP:127.0.0.1"
for host in $(echo "${LAN_HOSTS:-}" | tr ',' ' '); do
    if echo "$host" | grep -Eq '^(10|127)\.[0-9]+\.[0-9]+\.[0-9]+$|^172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+$|^192\.168\.[0-9]+\.[0-9]+$'; then
        names="$names,IP:$host"
    elif echo "$host" | grep -Eq '^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.local$'; then
        names="$names,DNS:$host"
    else
        echo "labexam: left $host out of LAN_HOSTS: only private addresses (10.x, 172.16-31.x, 192.168.x) and names ending in .local can be used" >&2
    fi
done

if [ -s server.crt ] && [ "$(cat server.names 2>/dev/null)" = "$names" ] \
    && openssl x509 -in server.crt -noout -checkend 2592000 >/dev/null; then
    echo "labexam: https certificate for $names"
else
    echo "labexam: making the https certificate for $names"
    # Browsers refuse server certificates valid for more than 825 days (Apple), so a year
    openssl req -new -nodes -newkey rsa:2048 -sha256 -keyout server.key -out server.csr \
        -subj "/O=LabExam AI/CN=LabExam AI server" 2>/dev/null
    printf '%s\n' "subjectAltName=$names" "basicConstraints=critical,CA:FALSE" \
        "keyUsage=critical,digitalSignature,keyEncipherment" "extendedKeyUsage=serverAuth" > server.ext
    openssl x509 -req -in server.csr -CA labexam-ca.crt -CAkey labexam-ca.key -CAcreateserial \
        -days 365 -sha256 -extfile server.ext -out server.crt 2>/dev/null
    chmod 600 server.key
    rm -f server.csr server.ext
    echo "$names" > server.names
fi

# The plain-http door sends every page to https on the port the laptops use for it
port="${LAN_HTTPS_PORT:-443}"
if [ "$port" = 443 ]; then suffix=""; else suffix=":$port"; fi
echo "return 301 https://\$host$suffix\$request_uri;" > /etc/nginx/https-redirect.conf
