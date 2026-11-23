#!/usr/bin/env node
import { spawn } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { existsSync } from "node:fs";

const __dirname = dirname(fileURLToPath(import.meta.url));
const collectionPath = resolve(__dirname, "NeuroProctor.postman_collection.json");

const localEnvPath = resolve(__dirname, "NeuroProctor.local.postman_environment.json");
const exampleEnvPath = resolve(__dirname, "NeuroProctor.local.postman_environment.json.example");

const environmentPath = existsSync(localEnvPath) ? localEnvPath : exampleEnvPath;

console.log("================================================================================");
console.log("  NEUROPROCTOR ENTERPRISE API TEST RUNNER (NEWMAN)");
console.log("================================================================================");
console.log(`Collection:  ${collectionPath}`);
console.log(`Environment: ${environmentPath} ${existsSync(localEnvPath) ? "(local, ignored by git)" : "(template example)"}`);
console.log("--------------------------------------------------------------------------------\n");

const args = [
  "newman",
  "run",
  collectionPath,
  "-e",
  environmentPath,
  "--reporters",
  "cli"
];

// Support passing credentials via environment variables if available
const adminPassword = process.env.NP_ADMIN_PASSWORD || process.env.ADMIN_PASSWORD;
if (adminPassword) {
  args.push("--env-var", `admin_password=${adminPassword}`);
}

const invigPassword = process.env.NP_INVIG_PASSWORD || process.env.INVIG_PASSWORD;
if (invigPassword) {
  args.push("--env-var", `invig_password=${invigPassword}`);
}

// Allow passing specific folder e.g.: node run_newman.mjs "01 - Admin Workflows"
const targetFolder = process.argv[2];
if (targetFolder) {
  console.log(`Targeting folder: "${targetFolder}"\n`);
  args.push("--folder", `"${targetFolder}"`);
}

const npxCmd = process.platform === "win32" ? "npx.cmd" : "npx";
const runner = spawn(npxCmd, args, { stdio: "inherit", shell: true });

runner.on("close", (code) => {
  console.log("\n--------------------------------------------------------------------------------");
  if (code === 0) {
    console.log("  ALL TESTS PASSED SUCCESSFULLY! (Code: 0)");
  } else {
    console.error(`  TEST EXECUTION COMPLETED WITH FAILURES (Exit code: ${code})`);
  }
  console.log("================================================================================");
  process.exit(code ?? 1);
});
