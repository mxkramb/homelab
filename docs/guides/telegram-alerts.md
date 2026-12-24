# Telegram bot for Alertmanager

Alertmanager sends every alert but Watchdog to one Telegram chat
(`gitops/platform/monitoring/values.yaml`). Token and chat id are in the SOPS Secret
`gitops/platform/monitoring/secrets/alertmanager-telegram.sops.yaml`.

1. In Telegram, open `@BotFather`, send `/newbot`. Name `Homelab Alerts`; user name ending
   in `bot`, globally unique, without the domain. BotFather answers with the token. It
   needs no copy elsewhere: `/revoke` in BotFather issues a new one.
2. Open the new bot and send `/start`.
3. From this repository, set the token and read the chat id in one go (the token is asked
   for hidden and only goes to Telegram and into SOPS):

   ```bash
   read -rs "t?Bot token: " && id=$(curl -s "https://api.telegram.org/bot$t/getUpdates" | python3 -Ic 'import json,sys; print([u["message"]["chat"]["id"] for u in json.load(sys.stdin)["result"] if "message" in u][-1])') && printf '%s' "$t" | python3 -Ic 'import json,sys; sys.stdout.write(json.dumps(sys.stdin.read()))' | tools/wz sops set --value-stdin gitops/platform/monitoring/secrets/alertmanager-telegram.sops.yaml '["stringData"]["bot-token"]' && tools/wz sops set gitops/platform/monitoring/secrets/alertmanager-telegram.sops.yaml '["stringData"]["chat-id"]' "\"$id\"" && echo "chat id set"; unset t id
   ```

4. Tell the agent; it commits, pushes and sends a test alert.
