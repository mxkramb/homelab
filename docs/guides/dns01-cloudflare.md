# DNS-01 at Cloudflare: zone token

cert-manager gets the wildcard certificate for Gateway `main` by DNS-01: it writes a TXT
record `_acme-challenge` into the zone, nothing has to be reachable from the internet. The
issuers are `gitops/platform/cert-manager-issuers`, the certificate (it names the domain)
is in the private repository.

1. Cloudflare, My Profile, API Tokens, Create Token, Custom token. Name
   `homelab-cert-manager-dns01`. Permissions `Zone / DNS / Edit` and `Zone / Zone / Read`.
   Zone Resources: `Include / Specific zone / <the zone>`. No IP filter (the home address
   changes). Create it right before step 2; it needs no copy elsewhere, a lost token is
   rolled in Cloudflare.
2. Set it from this repository, so it never passes through the chat (value via stdin, JSON
   encoded):

   ```bash
   read -rs "t?Cloudflare token: " && printf '%s' "$t" | python3 -Ic 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read()))' | tools/wz sops set --value-stdin gitops/platform/cert-manager-issuers/cloudflare-api-token.sops.yaml '["stringData"]["api-token"]'; unset t
   ```

3. Tell the agent; it commits, pushes and checks the certificate (staging first).
4. In the home network's DNS, rewrite `*.<service zone>` to the node's address. No public
   records are needed.
