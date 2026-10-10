import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/session", async (route) => {
    await route.fulfill({
      status: 401,
      contentType: "application/json",
      body: JSON.stringify({
        code: "SESSION_EXPIRED",
        message: "Session is invalid or expired",
        request_id: "synthetic-e2e-request",
      }),
    });
  });
});

const publicRoutes = [
  { path: "/", heading: /Uncompromised Integrity/i },
  { path: "/login", heading: /NeuroProctor/i },
  { path: "/register", heading: /NeuroProctor/i },
];

for (const route of publicRoutes) {
  test(`${route.path} renders preserved content`, async ({ page }) => {
    await page.goto(route.path);
    await expect(
      page.getByRole("heading", { name: route.heading }).first(),
    ).toBeVisible();
    await expect(page.locator("body")).toHaveCSS(
      "background-color",
      "rgb(0, 0, 0)",
    );
  });
}

test("protected route redirects to login without a session", async ({
  page,
}) => {
  await page.goto("/app/dashboard");
  await expect(page).toHaveURL(/\/login\?reason=session_expired$/);
  await expect(
    page.getByRole("button", { name: /continue with university sso/i }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toContainText(/session expired/i);
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
  await expect(page.locator("body")).not.toContainText(
    "synthetic demo operator",
  );
});

test("login does not place credentials or tokens in browser storage", async ({
  page,
}) => {
  await page.goto("/login");
  await expect(page.locator('input[type="email"]')).toHaveCount(0);
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => localStorage.length)).toBe(0);
});
