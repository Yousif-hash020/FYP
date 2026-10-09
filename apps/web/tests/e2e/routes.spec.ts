import { expect, test } from "@playwright/test";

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
  await expect(page).toHaveURL(/\/login$/);
  await expect(
    page.getByRole("button", { name: /initialize system/i }),
  ).toBeVisible();
});
