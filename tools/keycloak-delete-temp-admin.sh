#!/bin/bash
# Runs on the node (ansible -m script): deletes the operator's temporary admin from realm
# master after a fresh install, signed in as the service account of keycloak-config-cli.
# Does nothing if the user is gone. See docs/runbooks/login.md.
set -euo pipefail
# The secret goes in over stdin, not as an argument of kubectl
kubectl -n keycloak get secret keycloak-config-cli-client -o jsonpath='{.data.client-secret}' | base64 -d |
kubectl -n keycloak exec -i keycloak-0 -- bash -c '
set -euo pipefail
shopt -s inherit_errexit
IFS= read -r S || [ -n "$S" ]
K=/opt/keycloak/bin/kcadm.sh; C="--config /tmp/sa.cfg"
trap "rm -f /tmp/sa.cfg" EXIT
$K config credentials $C --server http://localhost:8080 --realm master --client keycloak-config-cli --secret "$S" >/dev/null
lookup() { local out; out=$($K get users $C -r master -q username=temp-admin -q exact=true --fields id) || return 1; printf "%s" "$out" | { grep "\"id\"" || true; } | cut -d\" -f4; }
ID=$(lookup)
if [ -z "$ID" ]; then echo "no temp-admin"; exit 0; fi
$K delete "users/$ID" $C -r master
LEFT=$(lookup)
[ -z "$LEFT" ] || { echo "temp-admin still there" >&2; exit 1; }
echo "temp-admin deleted"'
