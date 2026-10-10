import { expect, test } from "@playwright/test";
import process from "node:process";

test("real Keycloak PKCE login, Redis session, CSRF denial, logout and revocation", async ({
  page,
  context,
}) => {
  const username = process.env.NP_SYNTHETIC_USERNAME;
  const password = process.env.NP_SYNTHETIC_PASSWORD;
  if (!username || !password)
    throw new Error("Use scripts/identity_integration.py for fixtures");

  await page.goto("/login");
  await page
    .getByRole("button", { name: /continue with university sso/i })
    .click();
  await expect(page).toHaveURL(/localhost:8081\/realms\/neuroproctor/);
  await page.locator("#username").fill(username);
  await page.locator("#password").fill(password);
  await page.locator("#kc-login").click();
  await expect(page).toHaveURL(/localhost:5173\/app\/access/);
  await expect(page.getByRole("status")).toContainText(
    /has not been provisioned/i,
  );
  const institutional = await context.request.get(
    "/api/v1/authorization/context",
  );
  expect(institutional.status()).toBe(403);
  expect((await institutional.json()).code).toBe("PRINCIPAL_NOT_PROVISIONED");

  const session = await context.request.get("/api/v1/auth/session");
  expect(session.status()).toBe(200);
  const user = (await session.json()).user;
  expect(user.display_name).toBe("Synthetic Integration");
  expect(user.email).toBe("synthetic@example.invalid");
  const cookie = (await context.cookies()).find(
    (item) => item.name === "np_session",
  );
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe("Lax");
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
  expect(await page.evaluate(() => document.cookie)).not.toContain(
    "np_session",
  );

  const denied = await page.evaluate(async () => {
    const response = await fetch("/api/v1/auth/logout", {
      method: "POST",
      credentials: "same-origin",
    });
    return response.status;
  });
  expect(denied).toBe(403);
  const current = await context.request.get("/api/v1/auth/session");
  expect(current.status()).toBe(200);

  const loggedOut = await page.evaluate(async () => {
    const csrf = await fetch("/api/v1/auth/csrf").then((response) =>
      response.json(),
    );
    const response = await fetch("/api/v1/auth/logout", {
      method: "POST",
      headers: { "X-CSRF-Token": csrf.csrf_token },
    });
    return response.status;
  });
  expect(loggedOut).toBe(204);
  expect((await context.request.get("/api/v1/auth/session")).status()).toBe(
    401,
  );
  await page.reload();
  await expect(page).toHaveURL(/login\?reason=session_expired/);
  await expect(page.getByRole("alert")).toContainText(/session expired/i);
});
