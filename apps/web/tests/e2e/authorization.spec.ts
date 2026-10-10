import { expect, test, type Page } from "@playwright/test";

const principalId = "b7e329d7-c9b0-46a1-b1fb-8619d935f700";
const institutionId = "072c18d9-6f12-46af-82b9-25c5ad89db64";

async function authenticate(
  page: Page,
  role: "student" | "university_admin" | null,
): Promise<void> {
  await page.route("**/api/v1/auth/session", (route) =>
    route.fulfill({
      json: {
        user: {
          subject: "synthetic-browser-principal",
          display_name: "Synthetic Browser Principal",
          email: null,
          authenticated_at: Math.floor(Date.now() / 1000),
        },
        expires_at: Math.floor(Date.now() / 1000) + 3600,
      },
    }),
  );
  await page.route("**/api/v1/authorization/context", (route) =>
    role
      ? route.fulfill({
          json: {
            schema_version: "1.0",
            principal: {
              id: principalId,
              institution_id: institutionId,
              status: "active",
            },
            assignments: [
              {
                id: "synthetic-assignment",
                principal_id: principalId,
                institution_id: institutionId,
                role,
                scope_type: "institution",
                scope_id: institutionId,
              },
            ],
          },
        })
      : route.fulfill({
          status: 403,
          json: {
            code: "PRINCIPAL_NOT_PROVISIONED",
            message: "Institutional access is not provisioned",
          },
        }),
  );
}

test("unprovisioned identity gets access disclosure instead of a privileged dashboard", async ({
  page,
}) => {
  await authenticate(page, null);
  await page.goto("/app/admin/students");
  await expect(page).toHaveURL(/\/app\/access$/);
  await expect(page.getByRole("status")).toContainText(
    /has not been provisioned/i,
  );
  await expect(page.getByRole("button", { name: "Grant role" })).toHaveCount(0);
  await expect(page.locator("body")).toHaveCSS(
    "background-color",
    "rgb(0, 0, 0)",
  );
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  await page.screenshot({
    path: `../../docs/visual-current/sprint-03-access-${test.info().project.name}.png`,
    fullPage: true,
  });
});

test("student cannot open administration or see role grants", async ({
  page,
}) => {
  await authenticate(page, "student");
  await page.goto("/app/admin");
  await expect(page).toHaveURL(/\/app\/access$/);
  await expect(page.getByRole("status")).toContainText(/access is active/i);
  await expect(page.getByRole("button", { name: "Grant role" })).toHaveCount(0);
});

test("admin form uses strict backend contract and refresh drops removed privileges", async ({
  page,
}) => {
  await authenticate(page, "university_admin");
  await page.route("**/api/v1/auth/csrf", (route) =>
    route.fulfill({ json: { csrf_token: "synthetic-csrf" } }),
  );
  await page.route("**/api/v1/authorization/assignments**", async (route) => {
    if (route.request().method() === "POST") {
      expect(route.request().headers()["x-csrf-token"]).toBe("synthetic-csrf");
      expect(route.request().postDataJSON()).toEqual({
        principal_id: principalId,
        role: "reviewer",
        scope_type: "institution",
        scope_id: institutionId,
      });
      await route.fulfill({ status: 201, json: { id: "synthetic-new-role" } });
    } else await route.fulfill({ json: { items: [], offset: 0, limit: 100 } });
  });
  await page.goto("/app/access");
  await page.getByLabel("Principal ID", { exact: true }).fill(principalId);
  await page.getByLabel("Role", { exact: true }).selectOption("reviewer");
  await page.getByRole("button", { name: "Grant role", exact: true }).click();
  await expect(page.getByRole("alert")).toContainText(/security audit/i);
  await page.route("**/api/v1/authorization/context", (route) =>
    route.fulfill({ status: 503, json: { code: "AUTHORIZATION_UNAVAILABLE" } }),
  );
  await page.getByRole("button", { name: "Refresh access" }).click();
  await expect(page.getByRole("status")).toContainText(
    /temporarily unavailable/i,
  );
  await expect(page.getByRole("button", { name: "Grant role" })).toHaveCount(0);
});
