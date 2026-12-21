// Trades the GitHub App key for an installation token (valid one hour) and writes it to
// /token/token. Runs as the init container of the Renovate CronJob, with Node from the
// Renovate image; no extra image, no dependencies.
// https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation
import { createSign } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const API = process.env.GITHUB_API ?? "https://api.github.com";
const appId = readFileSync(process.env.APP_ID_FILE ?? "/app/app-id", "utf8").trim();
const key = readFileSync(process.env.APP_KEY_FILE ?? "/app/private-key.pem", "utf8");
const out = process.env.TOKEN_FILE ?? "/token/token";

const b64url = (data) => Buffer.from(data).toString("base64url");

function appJwt(id, pem, now = Math.floor(Date.now() / 1000)) {
  // Issued a minute in the past against clock drift, valid for nine minutes (limit: ten)
  const header = b64url(JSON.stringify({ alg: "RS256", typ: "JWT" }));
  const payload = b64url(JSON.stringify({ iat: now - 60, exp: now + 540, iss: id }));
  const signature = createSign("RSA-SHA256").update(`${header}.${payload}`).sign(pem, "base64url");
  return `${header}.${payload}.${signature}`;
}

async function call(method, path, jwt) {
  const response = await fetch(API + path, {
    method,
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${jwt}`,
      "X-GitHub-Api-Version": "2022-11-28",
    },
  });
  if (!response.ok) {
    throw new Error(`${method} ${path}: HTTP ${response.status}`);
  }
  return response.json();
}

const jwt = appJwt(appId, key);
const installations = await call("GET", "/app/installations", jwt);
// One installation (the owner's account); more would mean the app went somewhere else
if (installations.length !== 1) {
  throw new Error(`expected 1 installation, found ${installations.length}`);
}
const { token, expires_at: expires } = await call(
  "POST",
  `/app/installations/${installations[0].id}/access_tokens`,
  jwt,
);
writeFileSync(out, token, { mode: 0o600 });
console.log(`installation token written, expires ${expires}`);
