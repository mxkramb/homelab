// Global config of the self-hosted Renovate (ADR 0012). Repository rules live in
// renovate.json5 of each repository.
const fs = require("fs");

module.exports = {
  platform: "github",
  // A one-hour installation token, written by the init container
  token: fs.readFileSync("/token/token", "utf8").trim(),
  // Every repository the GitHub App is installed on, nothing else
  autodiscover: true,
  // Repositories without their own renovate.json5 are left alone
  onboarding: false,
  requireConfig: "required",
  // Commits through the GitHub API: signed and shown as the app's bot
  platformCommit: "enabled",
  // Tools come with the image; nothing is downloaded at run time
  binarySource: "global",
  cacheDir: "/cache",
  repositoryCache: "enabled",
};
