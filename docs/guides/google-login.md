# Google sign-in for Keycloak: OAuth client

Realm `homelab` gets "Sign in with Google" as a second way in; the password login stays.
Keycloak links a Google login to the existing user with the same verified email. The
client ID and secret go into the SOPS Secret `keycloak-google-idp` in the private
repository (`gitops/keycloak/keycloak-google-idp.sops.yaml`, placeholders until then).

1. Google Cloud Console (`console.cloud.google.com`), new project `homelab`.
2. Google Auth Platform, Branding: app name `Homelab`, your email as support and developer
   contact. Audience: External, leave it in Testing and add your Google account as test
   user (only test users can sign in; no review by Google needed for the basic scopes).
   Data access: scopes `openid`, `.../auth/userinfo.email`, `.../auth/userinfo.profile`.
3. Clients, Create client, type Web application, name `keycloak`. Authorized redirect URI:

   ```text
   https://<auth host>/realms/homelab/broker/google/endpoint
   ```

   No JavaScript origins. Create, keep the dialog with ID and secret open for step 4.
4. Set both from the private repository, so they never pass through the chat (values via
   stdin, JSON encoded), then commit and push only that file:

   ```bash
   cd ../homelab-private && git pull --ff-only && F=gitops/keycloak/keycloak-google-idp.sops.yaml && for k in GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET; do read -rs "v?$k: " && echo && printf '%s' "$v" | python3 -Ic 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read()))' | ../homelab/tools/wz sops set --value-stdin "$F" "[\"stringData\"][\"$k\"]"; done; unset v && git add "$F" && git commit -m "feat(keycloak): Google OAuth client" -- "$F" && git push
   ```

5. Tell the agent; it enables the identity provider in the realm as code and tests the
   login. A lost secret is rotated in the Google console (Clients, the client, Add secret).
