// Tests for github-app-token.mjs against a local stand-in for the GitHub API.
// Run with Node from the Renovate image (see README.md in this folder):
//   node --test github-app-token.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { generateKeyPairSync, verify } from "node:crypto";
import { execFile } from "node:child_process";
import { mkdtempSync, writeFileSync, readFileSync, existsSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const SCRIPT = new URL("./github-app-token.mjs", import.meta.url).pathname;
const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });

function jwtValid(header, appId) {
  const [h, p, s] = (header ?? "").replace(/^Bearer /, "").split(".");
  if (!s) return false;
  const signed = verify("RSA-SHA256", Buffer.from(`${h}.${p}`), publicKey, Buffer.from(s, "base64url"));
  const claims = JSON.parse(Buffer.from(p, "base64url").toString());
  const now = Math.floor(Date.now() / 1000);
  return signed && claims.iss === appId && claims.iat <= now && claims.exp > now && claims.exp - claims.iat <= 600;
}

async function run(installations, { appId = "12345", status = 200 } = {}) {
  const calls = [];
  const server = createServer((req, res) => {
    calls.push(`${req.method} ${req.url}`);
    if (status !== 200 || !jwtValid(req.headers.authorization, appId)) {
      res.writeHead(status === 200 ? 401 : status).end("{}");
    } else if (req.method === "GET" && req.url === "/app/installations") {
      res.writeHead(200).end(JSON.stringify(installations));
    } else if (req.method === "POST" && req.url === "/app/installations/7/access_tokens") {
      res.writeHead(201).end(JSON.stringify({ token: "ghs_test", expires_at: "2099-01-01T00:00:00Z" }));
    } else {
      res.writeHead(404).end("{}");
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  const dir = mkdtempSync(join(tmpdir(), "app-token-"));
  writeFileSync(join(dir, "app-id"), "12345\n");
  writeFileSync(join(dir, "key.pem"), privateKey.export({ type: "pkcs1", format: "pem" }));
  const env = {
    ...process.env,
    GITHUB_API: `http://127.0.0.1:${server.address().port}`,
    APP_ID_FILE: join(dir, "app-id"),
    APP_KEY_FILE: join(dir, "key.pem"),
    TOKEN_FILE: join(dir, "token"),
  };
  const code = await new Promise((resolve) => execFile("node", [SCRIPT], { env }, (err) => resolve(err ? err.code : 0)));
  server.close();
  return { code, calls, tokenFile: env.TOKEN_FILE };
}

test("writes the installation token, readable by the owner only", async () => {
  const { code, calls, tokenFile } = await run([{ id: 7 }]);
  assert.equal(code, 0);
  assert.deepEqual(calls, ["GET /app/installations", "POST /app/installations/7/access_tokens"]);
  assert.equal(readFileSync(tokenFile, "utf8"), "ghs_test");
  assert.equal(statSync(tokenFile).mode & 0o777, 0o600);
});

test("refuses when the app is installed more than once", async () => {
  const { code, calls, tokenFile } = await run([{ id: 7 }, { id: 8 }]);
  assert.notEqual(code, 0);
  assert.deepEqual(calls, ["GET /app/installations"]);
  assert.equal(existsSync(tokenFile), false);
});

test("fails without a token when GitHub rejects the app", async () => {
  const { code, tokenFile } = await run([{ id: 7 }], { appId: "99999" });
  assert.notEqual(code, 0);
  assert.equal(existsSync(tokenFile), false);
});

test("fails without a token when the API is down", async () => {
  const { code, tokenFile } = await run([{ id: 7 }], { status: 503 });
  assert.notEqual(code, 0);
  assert.equal(existsSync(tokenFile), false);
});
