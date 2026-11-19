import { test, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";

test("mocked monitoring layout has labelled controls and fits desktop/mobile", async ({
  page,
}, info) => {
  const id = "c04d3ad0-0896-4bce-9977-b5a9ecbf144d";
  const tenant = "e3bf33aa-4abd-479a-9c32-d8d7373f0ab8";
  const now = new Date().toISOString();
  const exam = {
    id,
    institution_id: tenant,
    title: "Synthetic monitoring layout",
    course: "SYN101",
    start_at: now,
    end_at: new Date(Date.now() + 3600000).toISOString(),
    status: "published",
    revision: 1,
    policy_version: 1,
    policy: {
      camera_required: true,
      screen_required: true,

      supervised_alternative: true,
      allowed_tools: [],
      coverage_notice: "Synthetic layout only",
      live_requests_allowed: true,
    },
  };
  const attempt = {
    id: "e0038e08-ec67-424d-b82c-5b294b6ee512",
    student_id: "066b8cee-2e19-4a58-9b1c-7a6ce153387e",
    institution_id: tenant,
    exam_id: id,
    exam,
    state: "ACTIVE",
    effective_state: "ACTIVE",
    acknowledgement_current: true,
    lease_generation: 1,
    revision: 1,
    path: "standard",
    current_policy_version: 1,
    acknowledged_policy_version: 1,
    server_time: now,
    created_at: now,
    started_at: now,
    ended_at: null,
    last_seen_at: now,
    alternative_approved: false,
  };
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    let body: unknown;
    let status = 200;
    if (path.endsWith("/auth/session"))
      body = {
        user: {
          subject: "synthetic-staff",
          display_name: "Synthetic Invigilator",
          authenticated_at: Date.now() / 1000,
        },
        expires_at: Date.now() / 1000 + 3600,
      };
    else if (path.endsWith("/authorization/context"))
      body = {
        principal: {
          id: "synthetic-staff",
          institution_id: tenant,
          status: "active",
        },
        assignments: [
          {
            id: "scope",
            role: "invigilator",
            scope_type: "exam",
            scope_id: id,
            institution_id: tenant,
            principal_id: "synthetic-staff",
          },
        ],
      };
    else if (path.endsWith("/auth/csrf"))
      body = { csrf_token: "synthetic-layout-only" };
    else if (path.endsWith("/exams"))
      body = { items: [exam], offset: 0, limit: 20 };
    else if (path.endsWith("/attempts"))
      body = { items: [attempt], offset: 0, limit: 20 };
    else if (path.endsWith("/live-requests"))
      body = { items: [], offset: 0, limit: 20 };
    else {
      status = 403;
      body = {
        code: "AUTHORIZATION_DENIED",
        message: "Synthetic denied viewer for layout inspection",
        request_id: "synthetic",
      };
    }
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
  await page.goto("/app/live-monitoring");
  await page.getByLabel("Assigned exam").selectOption(id);
  await page.getByRole("button", { name: "View live", exact: true }).click();
  const tile = page.getByRole("region", {
    name: `Live attempt ${attempt.id}`,
    exact: true,
  });
  await expect(
    tile.getByRole("status", { name: "Media connection" }),
  ).toHaveText("DENIED");
  for (const name of ["Camera", "Screen", "Full screen", "Close viewer"]) {
    await expect(tile.getByRole("button", { name, exact: true })).toBeVisible();
  }
  await expect(tile.getByLabel("Message or reason")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 1,
    ),
  ).toBe(true);
  expect(
    await tile
      .getByRole("button", { name: "Camera", exact: true })
      .evaluate((element) => parseFloat(getComputedStyle(element).fontSize)),
  ).toBeGreaterThanOrEqual(12);
  await page.keyboard.press("Tab");
  expect(
    await page.evaluate(() => document.activeElement !== document.body),
  ).toBe(true);
  await mkdir("../../docs/visual-current", { recursive: true });
  const viewport = page.viewportSize()!;
  // Export the full app content from its nested scroll container at the same
  // tested width. A page fullPage screenshot alone captures only its viewport.
  const height = await page
    .locator("main")
    .evaluate((main) => main.scrollHeight + 160);
  await page.setViewportSize({
    width: viewport.width,
    height: Math.max(viewport.height, height),
  });
  await page.locator("main").evaluate((main) => {
    main.parentElement!.scrollTop = 0;
  });
  await page.screenshot({
    path: `../../docs/visual-current/sprint-09-monitoring-${info.project.name}.png`,
    fullPage: true,
  });
});
