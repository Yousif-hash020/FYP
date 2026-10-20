import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import type {
  EnrollmentPolicy,
  EnrollmentView,
} from "../../src/services/enrollmentService";

// Synthetic layout fixture only: all API requests are intercepted. No capture,
// enrollment model result, biometric reference, or real identity is supplied.
for (const role of ["student", "university_admin"] as const) {
  const label = role === "student" ? "student" : "admin";
  test(`synthetic ${label} enrollment layout and keyboard controls`, async ({
    page,
  }, info) => {
    const institution = "00000000-0000-4000-8000-000000000001";
    const principal = "00000000-0000-4000-8000-000000000002";
    const student = "00000000-0000-4000-8000-000000000003";
    const policy: EnrollmentPolicy = {
      version: 1,
      notice_version: 1,
      notice_text:
        "Synthetic enrollment layout fixture — metadata only.\n\nYour institution offers an optional identity reference for supervised checks. A non-biometric alternative can be arranged through student support. Your choice is valid for one day. Any retained reference expires after seven days. You can withdraw your choice and remove retained references from this page.\n\nBiometric capture is unavailable in this fixture. No images, camera access, model results or identity verification are provided.",
      notice_sha256: "a".repeat(64),
      enabled: true,
      approved_until: "2099-01-01T00:00:00Z",
      choice_valid_seconds: 86400,
      reference_valid_seconds: 604800,
      processing_basis_recorded: true,
      approval_status: "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION",
    };
    const enrollment: EnrollmentView = {
      student_id: principal,
      revision: 0,
      policy,
      choice: null,
      choice_expires_at: null,
      withdrawn_at: null,
      assistance_state: "NONE",
      assistance_reason: null,
      eligibility: {
        biometric_capture_eligible: false,
        assisted_alternative_available: true,
        quality: "NOT_ANALYZED",
        reason: "MODEL_NOT_CONFIGURED",
      },
      references: [],
      capture_available: false,
    };
    await page.route("**/api/v1/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      let body: unknown;
      let status = 200;
      if (route.request().method() !== "GET") {
        status = 403;
        body = {
          code: "SYNTHETIC_LAYOUT_READ_ONLY",
          message: "This synthetic layout fixture does not record changes.",
          request_id: "synthetic",
        };
      } else if (path.endsWith("/auth/session"))
        body = {
          user: {
            subject: principal,
            display_name: `Synthetic ${label} fixture`,
            authenticated_at: Date.now() / 1000,
          },
          expires_at: Date.now() / 1000 + 3600,
        };
      else if (path.endsWith("/authorization/context"))
        body = {
          schema_version: "1.0",
          principal: {
            id: principal,
            institution_id: institution,
            status: "active",
          },
          assignments: [
            {
              id: "00000000-0000-4000-8000-000000000004",
              principal_id: principal,
              institution_id: institution,
              role,
              scope_type: "institution",
              scope_id: institution,
            },
          ],
        };
      else if (path.endsWith("/enrollment/me") && role === "student")
        body = enrollment;
      else if (
        path.endsWith("/enrollment/policy") &&
        role === "university_admin"
      )
        body = policy;
      else if (
        path.endsWith("/enrollment/assistance") &&
        role === "university_admin"
      )
        body = {
          items: [
            {
              student_id: student,
              revision: 1,
              state: "REQUESTED",
              requested_at: "2026-10-20T09:00:00Z",
            },
          ],
          offset: 0,
          limit: 20,
        };
      else {
        status = 403;
        body = {
          code: "SYNTHETIC_LAYOUT_ONLY",
          message: "No real service is used by the synthetic layout fixture.",
          request_id: "synthetic",
        };
      }
      await route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    });
    await page.goto("/app/enrollment");
    await expect(
      page.getByRole("heading", {
        name:
          role === "student"
            ? "Your enrollment choice"
            : "Institution enrollment",
        exact: true,
      }),
    ).toBeVisible();
    await expect(
      page
        .getByRole("region", { name: "Enrollment notice", exact: true })
        .getByText(/Synthetic enrollment layout fixture/),
    ).toBeVisible();
    if (role === "student") {
      await expect(page.getByRole("checkbox")).not.toBeChecked();
      await expect(
        page.getByRole("button", {
          name: "Record biometric choice",
          exact: true,
        }),
      ).toBeDisabled();
      await expect(
        page.getByRole("button", { name: "Decline biometrics", exact: true }),
      ).toBeEnabled();
      await expect(
        page.getByRole("button", { name: "Request assistance", exact: true }),
      ).toBeEnabled();
      await expect(
        page.getByRole("heading", {
          name: "Biometric capture is unavailable",
          exact: true,
        }),
      ).toBeVisible();
    } else {
      await expect(
        page.getByLabel("Notice text", { exact: false }),
      ).toBeVisible();
      await expect(page.getByRole("checkbox")).not.toBeChecked();
      await expect(
        page.getByRole("button", { name: "Approve assistance", exact: true }),
      ).toBeEnabled();
      await expect(
        page.getByRole("button", {
          name: "Record biometric choice",
          exact: true,
        }),
      ).toHaveCount(0);
    }
    await expect(
      page.getByRole("button", { name: /capture|camera/i }),
    ).toHaveCount(0);
    expect(
      await page
        .locator("main")
        .evaluate((main) => main.scrollWidth <= main.clientWidth + 1),
    ).toBe(true);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBe(true);
    await page.getByRole("button", { name: "Refresh", exact: true }).focus();
    await page.keyboard.press("Tab");
    expect(
      await page.evaluate(() => document.activeElement !== document.body),
    ).toBe(true);
    await mkdir("../../docs/visual-current", { recursive: true });
    const viewport = page.viewportSize()!;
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
      path: `../../docs/visual-current/sprint-12-enrollment-${label}-${info.project.name}.png`,
      fullPage: true,
      animations: "disabled",
    });
  });
}
