#!/usr/bin/env node
import { spawn } from "node:child_process";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const collectionPath = resolve(__dirname, "NeuroProctor.postman_collection.json");
const environmentPath = resolve(__dirname, "NeuroProctor.local.postman_environment.json");

console.log("================================================================================");
console.log("  NEUROPROCTOR ENTERPRISE API TEST RUNNER (NEWMAN)");
console.log("================================================================================");
console.log(`Collection:  ${collectionPath}`);
console.log(`Environment: ${environmentPath}`);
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

// Allow passing specific folder e.g.: node run_newman.mjs "01 - Admin Workflows"
const targetFolder = process.argv[2];
if (targetFolder) {
  console.log(`Targeting folder: "${targetFolder}"\n`);
  args.push("--folder", targetFolder);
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
