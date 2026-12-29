#!/bin/bash
# Runs on the node (ansible -m script): deletes the operator's temporary admin from realm
# master after a fresh install, signed in as the service account of keycloak-config-cli.
# Does nothing if the user is gone. See docs/runbooks/login.md.
set -euo pipefail
S=$(kubectl -n keycloak get secret keycloak-config-cli-client -o jsonpath='{.data.client-secret}' | base64 -d)
kubectl -n keycloak exec keycloak-0 -- env S="$S" bash -c '
set -euo pipefail
K=/opt/keycloak/bin/kcadm.sh; C="--config /tmp/sa.cfg"
trap "rm -f /tmp/sa.cfg" EXIT
$K config credentials $C --server http://localhost:8080 --realm master --client keycloak-config-cli --secret "$S" >/dev/null
ID=$($K get users $C -r master -q username=temp-admin -q exact=true --fields id | grep "\"id\"" | cut -d\" -f4 || true)
if [ -n "$ID" ]; then $K delete "users/$ID" $C -r master; echo "temp-admin deleted"; else echo "no temp-admin"; fi'
