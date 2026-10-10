import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("synthetic trusted-session fixture: actual API directory CRUD, import and archive", async ({
  page,
}, info) => {
  const session = process.env.NP_DIRECTORY_ADMIN_SESSION;
  if (!session)
    throw new Error(
      "Trusted synthetic session fixture is required; never skip",
    );
  await page.context().addCookies([
    {
      name: "np_session",
      value: session,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      secure: false,
      sameSite: "Lax",
    },
  ]);
  await page.goto("/app/admin/students");
  await expect(
    page.getByRole("heading", { name: "Student Management" }),
  ).toBeVisible();
  const suffix = randomUUID().slice(0, 8).toUpperCase();
  const name = `Synthetic Browser ${suffix}`;
  await page.getByRole("button", { name: "New Student" }).click();
  await page.getByLabel("Display name", { exact: true }).fill(name);
  await page
    .getByLabel("Student / staff reference", { exact: true })
    .fill(`SYN_${suffix}`);
  await page
    .getByLabel("Approved IdP subject", { exact: true })
    .fill(randomUUID());
  await page.getByRole("button", { name: "Save record" }).click();
  await expect(
    page.getByRole("button", { name: `Edit ${name}`, exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: `Edit ${name}`, exact: true }).click();
  await page
    .getByLabel("Display name", { exact: true })
    .fill(name + " Updated");
  await page.getByRole("button", { name: "Save record" }).click();
  await expect(
    page.getByRole("button", { name: `Edit ${name} Updated`, exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: `Support ${name} Updated`, exact: true })
    .click();
  await page.getByLabel("Supervised alternative", { exact: true }).check();
  await page.getByRole("button", { name: "Save support", exact: true }).click();
  await expect(
    page.getByLabel("Supervised alternative", { exact: true }),
  ).toBeChecked();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByText("Controlled CSV import", { exact: true }).click();
  await page
    .getByLabel("CSV import content")
    .fill(
      `external_subject,kind,display_name,reference\n${randomUUID()},student,Synthetic CSV ${suffix},CSV_${suffix}\n`,
    );
  await page.getByRole("button", { name: "Import CSV", exact: true }).click();
  await expect(
    page.getByText("1 records imported.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Import CSV", exact: true }).click();
  await expect(
    page.getByText("1 records already imported (replay).", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Restricted support preferences" }),
  ).toHaveCount(0);
  await page.locator("main").evaluate((element) => {
    if (element.parentElement) element.parentElement.scrollTop = 0;
  });
  await page.screenshot({
    path: `../../docs/visual-current/sprint-04-students-${info.project.name}.png`,
    fullPage: true,
  });
  page.once("dialog", (dialog) => dialog.accept());
  await page
    .getByRole("button", { name: `Archive ${name} Updated`, exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: `Edit ${name} Updated`, exact: true }),
  ).toBeDisabled();
});

test("actual API institution and roster membership lifecycle", async ({
  page,
}, info) => {
  const session = process.env.NP_DIRECTORY_ADMIN_SESSION;
  const student = process.env.NP_DIRECTORY_STUDENT_ID;
  if (!session || !student)
    throw new Error("Synthetic admin and student fixtures required");
  await page.context().addCookies([
    {
      name: "np_session",
      value: session,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      secure: false,
      sameSite: "Lax",
    },
  ]);
  await page.goto("/app/admin/directory");
  await expect(
    page.getByLabel("Institution code", { exact: true }),
  ).toHaveValue("SYNTHETIC");
  await page
    .getByLabel("Institution name", { exact: true })
    .fill("Synthetic Browser Institution");
  await page
    .getByRole("button", { name: "Save institution", exact: true })
    .click();
  const rosterName = `Synthetic Roster ${randomUUID().slice(0, 8)}`;
  await page.getByLabel("New roster name").fill(rosterName);
  await page
    .getByRole("button", { name: "Create roster", exact: true })
    .click();
  const row = page.locator("div.clip-chamfer").filter({ hasText: rosterName });
  await row.getByRole("button", { name: "Members", exact: true }).click();
  await page.getByLabel("Student internal ID").fill(student);
  await page.getByRole("button", { name: "Add member", exact: true }).click();
  await row.getByRole("button", { name: "Members", exact: true }).click();
  await expect(
    page
      .getByRole("region", { name: "Roster members" })
      .getByText(student, { exact: true }),
  ).toBeVisible();
  await page.locator("main").evaluate((element) => {
    if (element.parentElement) element.parentElement.scrollTop = 0;
  });
  await page.screenshot({
    path: `../../docs/visual-current/sprint-04-rosters-${info.project.name}.png`,
    fullPage: true,
  });
  await page
    .getByRole("button", { name: "Remove member", exact: true })
    .click();
  await row.getByRole("button", { name: "Members", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Remove member", exact: true }),
  ).toHaveCount(0);
  page.once("dialog", (dialog) =>
    dialog.accept("Synthetic Renamed " + rosterName),
  );
  await row.getByRole("button", { name: "Rename", exact: true }).click();
  const renamed = page
    .locator("div.clip-chamfer")
    .filter({ hasText: "Synthetic Renamed " + rosterName });
  await expect(renamed).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await renamed.getByRole("button", { name: "Archive", exact: true }).click();
  await expect(
    renamed.getByRole("button", { name: "Rename", exact: true }),
  ).toBeDisabled();
});

test("actual API denies other-student records and admin UI to student fixture", async ({
  page,
}) => {
  const session = process.env.NP_DIRECTORY_STUDENT_SESSION;
  const foreignStudent = process.env.NP_DIRECTORY_OTHER_STUDENT_ID;
  if (!session || !foreignStudent)
    throw new Error("Synthetic student fixture required");
  await page.context().addCookies([
    {
      name: "np_session",
      value: session,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      secure: false,
      sameSite: "Lax",
    },
  ]);
  await page.goto("/app/admin/students");
  await expect(page).toHaveURL(/\/app\/access$/);
  expect(
    (
      await page.request.get(`/api/v1/directory/people/${foreignStudent}`)
    ).status(),
  ).toBe(403);
  expect((await page.request.get("/api/v1/directory/people")).status()).toBe(
    403,
  );
  await expect(page.getByRole("button", { name: "New Student" })).toHaveCount(
    0,
  );
});
