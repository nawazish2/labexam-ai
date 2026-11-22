#!/bin/sh
# Keeps asking Oracle Cloud for an Always Free ARM server until it gets one (docs/deploy.md).
# Free ARM machines are often "Out of capacity"; they free up at random times, so this tries
# every few minutes, first 4 cores / 24 GB, then 2 cores / 12 GB, and stops at the first success.
#
# Needs the OCI command-line tool with an API key (`brew install oci-cli`, then ~/.oci/config
# from Oracle's Profile -> API keys -> Add API key) and an SSH public key for logging in:
#   sh deploy/oracle-retry.sh ~/.ssh/labexam-oracle.pub
# It only ever asks for Always Free shapes, so it can't create anything that costs money.
set -u
ssh_key=${1:?give the SSH public key file, for example ~/.ssh/labexam-oracle.pub}
wait_seconds=${WAIT_SECONDS:-180}
name=labexam

tenancy=$(sed -n 's/^tenancy *= *//p' ~/.oci/config | head -1)
[ -n "$tenancy" ] || { echo "No tenancy in ~/.oci/config; set up the OCI CLI first."; exit 1; }

say() { printf '%s  %s\n' "$(date '+%H:%M:%S')" "$*"; }

if oci compute instance list -c "$tenancy" --display-name "$name" --lifecycle-state RUNNING \
    --query 'data[0].id' --raw-output 2>/dev/null | grep -q ocid; then
    say "A running '$name' server already exists; nothing to do."
    exit 0
fi

ad=$(oci iam availability-domain list -c "$tenancy" --query 'data[0].name' --raw-output)
image=$(oci compute image list -c "$tenancy" --operating-system "Canonical Ubuntu" \
    --operating-system-version 24.04 --shape VM.Standard.A1.Flex \
    --sort-by TIMECREATED --sort-order DESC --query 'data[0].id' --raw-output)

# A network with a public subnet: the one the console made, or a new one
subnet=$(oci network subnet list -c "$tenancy" --query 'data[0].id' --raw-output 2>/dev/null)
if [ -z "$subnet" ] || [ "$subnet" = "None" ]; then
    say "Making a network with a public subnet"
    vcn=$(oci network vcn create -c "$tenancy" --cidr-blocks '["10.0.0.0/16"]' \
        --display-name labexam-vcn --wait-for-state AVAILABLE --query 'data.id' --raw-output)
    gateway=$(oci network internet-gateway create -c "$tenancy" --vcn-id "$vcn" --is-enabled true \
        --display-name labexam-gw --wait-for-state AVAILABLE --query 'data.id' --raw-output)
    table=$(oci network vcn get --vcn-id "$vcn" --query 'data."default-route-table-id"' --raw-output)
    oci network route-table update --rt-id "$table" --force \
        --route-rules "[{\"destination\":\"0.0.0.0/0\",\"networkEntityId\":\"$gateway\"}]" >/dev/null
    subnet=$(oci network subnet create -c "$tenancy" --vcn-id "$vcn" --cidr-block 10.0.0.0/24 \
        --display-name labexam-subnet --wait-for-state AVAILABLE --query 'data.id' --raw-output)
fi

# The web ports, next to SSH, in the subnet's security list (the CLI prints kebab-case keys
# but takes camelCase ones)
list=$(oci network subnet get --subnet-id "$subnet" --query 'data."security-list-ids"[0]' --raw-output)
rules=$(oci network security-list get --security-list-id "$list" --query 'data."ingress-security-rules"' |
    python3 -c '
import json, sys

def camel(value):
    if isinstance(value, dict):
        return {key.split("-")[0] + "".join(w.title() for w in key.split("-")[1:]): camel(v)
                for key, v in value.items() if v is not None}
    if isinstance(value, list):
        return [camel(v) for v in value]
    return value

rules = camel(json.load(sys.stdin))
have = {(r["protocol"], (r.get("tcpOptions") or r.get("udpOptions") or {})
         .get("destinationPortRange", {}).get("min")) for r in rules}
for proto, port in (("6", 80), ("6", 443), ("17", 443)):
    if (proto, port) not in have:
        key = "tcpOptions" if proto == "6" else "udpOptions"
        rules.append({"source": "0.0.0.0/0", "protocol": proto,
                      key: {"destinationPortRange": {"min": port, "max": port}}})
print(json.dumps(rules))')
oci network security-list update --security-list-id "$list" --force \
    --ingress-security-rules "$rules" >/dev/null

say "Asking for a free ARM server in $ad, every ${wait_seconds}s (Ctrl+C stops)"
while :; do
    for size in "4 24" "2 12"; do
        set -- $size
        out=$(oci compute instance launch -c "$tenancy" --availability-domain "$ad" \
            --display-name "$name" --shape VM.Standard.A1.Flex \
            --shape-config "{\"ocpus\": $1, \"memoryInGBs\": $2}" \
            --image-id "$image" --subnet-id "$subnet" --assign-public-ip true \
            --boot-volume-size-in-gbs 100 --ssh-authorized-keys-file "$ssh_key" \
            --wait-for-state RUNNING 2>&1)
        if echo "$out" | grep -q '"lifecycle-state": "RUNNING"'; then
            id=$(echo "$out" | python3 -c "import json,sys; print(json.load(sys.stdin)['data']['id'])")
            ip=$(oci compute instance list-vnics --instance-id "$id" \
                --query 'data[0]."public-ip"' --raw-output)
            say "Got it: $1 cores, $2 GB. Public IP: $ip"
            exit 0
        fi
        say "No $1-core / $2 GB machine yet: $(echo "$out" | grep -o '"message": "[^"]*' | head -1 | cut -c13-90)"
    done
    sleep "$wait_seconds"
done
