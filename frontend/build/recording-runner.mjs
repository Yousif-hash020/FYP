import { chromium } from "@playwright/test";

// One warm private browser, at most two isolated contexts. Job capabilities
// arrive over stdin; no credentials in URLs, arguments, profiles or logs.
const browser = await chromium.launch({
  headless: true,
  timeout: 30000,
  args: ["--disable-gpu"],
});
const pending = new Set();
const report = (value) => process.stdout.write(`${JSON.stringify(value)}\n`);
report({ ready: true });
async function record(job) {
  let context;
  let phase = "RUNNER";
  let fault = "NONE";
  try {
    const origin = new URL(job.origin);
    if (
      !["http:", "https:"].includes(origin.protocol) ||
      origin.username ||
      origin.password ||
      origin.pathname !== "/" ||
      origin.search ||
      origin.hash ||
      !/^[0-9a-f-]{36}$/.test(job.id) ||
      !/^[A-Za-z0-9_-]{64}$/.test(job.cookie)
    ) {
      throw new Error("Private worker envelope invalid");
    }
    context = await browser.newContext({ permissions: [] });
    await context.addCookies([
      {
        name: "np_recorder",
        value: job.cookie,
        domain: origin.hostname,
        path: `/jobs/${job.id}`,
        httpOnly: true,
        secure: origin.protocol === "https:",
        sameSite: "Strict",
      },
    ]);
    const page = await context.newPage();
    page.on("pageerror", (error) => {
      fault = ["ReferenceError", "TypeError", "SecurityError", "SyntaxError"].includes(error.name)
        ? error.name : "PAGE_ERROR";
    });
    const response = await page.goto(`${origin.origin}/jobs/${job.id}`, { timeout: 10000 });
    if (response?.status() !== 200) return { id: job.id, outcome: "FAILED", phase: "PLAN" };
    await page.waitForFunction(() => window.recordingOutcome !== undefined, undefined, {
      timeout: 65000,
    });
    const result = await page.evaluate(() => ({
      outcome: window.recordingOutcome,
      phase: window.recordingPhase,
    }));
    phase = result.phase;
    return { id: job.id, ...result };
  } catch {
    return { id: job.id, outcome: "FAILED", phase, fault };
  } finally {
    await context?.close();
  }
}
let buffer = "";
try {
  for await (const chunk of process.stdin) {
    buffer += chunk;
    if (buffer.length > 16384) throw new Error("Private worker input limit");
    while (buffer.includes("\n")) {
      const index = buffer.indexOf("\n");
      const line = buffer.slice(0, index);
      buffer = buffer.slice(index + 1);
      const job = JSON.parse(line);
      if (job.action === "shutdown") {
        await browser.close();
        process.stdin.destroy();
        break;
      }
      if (pending.size >= 2)
        report({ id: job.id, outcome: "FAILED", phase: "RUNNER" });
      else {
        const task = record(job)
          .then(report)
          .finally(() => pending.delete(task));
        pending.add(task);
      }
    }
  }
} finally {
  await browser.close();
  await Promise.allSettled(pending);
}
