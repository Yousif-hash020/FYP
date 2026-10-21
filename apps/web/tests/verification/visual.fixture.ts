import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import type { Attempt } from "../../src/services/attemptService";
import type { Exam } from "../../src/services/examService";
import type { VerificationView } from "../../src/services/verificationService";

// Synthetic intercepted metadata only. This fixture provides no real lease,
// camera access, biometric payload, executable model or successful identity result.
for (const role of ["student", "university_admin"] as const) {
  const label = role === "student" ? "student" : "admin";
  test(`synthetic ${label} verification interface fits desktop and mobile`, async ({
    page,
  }, info) => {
    const institution = "00000000-0000-4000-8000-000000000001";
    const principal = "00000000-0000-4000-8000-000000000002";
    const examId = "00000000-0000-4000-8000-000000000003";
    const attemptId = "00000000-0000-4000-8000-000000000004";
    const notice =
      "Synthetic verification layout fixture. Identity checks during this exam require a separate participant choice. An assisted non-biometric alternative can be arranged through your institution. You may decline or withdraw this verification choice. Enrollment reference retention and camera permission are managed separately. No image collection, model execution or identity decision is provided by this fixture.";
    const exam: Exam = {
      id: examId,
      institution_id: institution,
      title: "Synthetic verification exam",
      course: "SYN101",
      start_at: "2099-01-01T09:00:00Z",
      end_at: "2099-01-01T11:00:00Z",
      status: role === "student" ? "published" : "draft",
      revision: 2,
      policy_version: 3,
      policy: {
        schema_version: "1.0",
        camera_required: false,
        microphone_required: false,
        screen_required: false,
        supervised_alternative: true,
        live_requests_allowed: false,
        recording_allowed: false,
        recording_retention_days: 7,
        allowed_tools: [],
        coverage_notice:
          "Synthetic layout only. Workflow readiness is not verified identity.",
        verification: {
          enabled: true,
          notice_text: notice,
          basis_sha256: "a".repeat(64),
          approved_until: "2099-01-02T00:00:00Z",
          cadence_seconds: 300,
          cooldown_seconds: 15,
          max_attempts: 3,
          request_ttl_seconds: 30,
        },
      },
    };
    const attempt: Attempt = {
      id: attemptId,
      institution_id: institution,
      exam_id: examId,
      student_id: principal,
      state: "READY",
      effective_state: "READY",
      revision: 5,
      lease_generation: 1,
      acknowledgement_current: true,
      acknowledged_policy_version: 3,
      current_policy_version: 3,
      path: "standard",
      alternative_approved: false,
      server_time: "2026-10-21T12:00:00Z",
      created_at: "2026-10-21T12:00:00Z",
      started_at: null,
      ended_at: null,
      last_seen_at: "2026-10-21T12:00:00Z",
      coverage: "NOT_ANALYZED",
      identity_verification: "NOT_IMPLEMENTED",
      media_capture: "NOT_IMPLEMENTED",
      exam,
    };
    const view: VerificationView = {
      attempt_id: attemptId,
      revision: 2,
      choice: "BIOMETRIC",
      choice_policy_version: 3,
      withdrawn_at: null,
      policy: {
        version: 3,
        notice_text: notice,
        notice_sha256: "a".repeat(64),
        enabled: true,
        approved_until: "2099-01-02T00:00:00Z",
        processing_basis_recorded: true,
        purpose: "continuous_face_verification",
        approval_status: "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION",
      },
      reason: "MODEL_NOT_CONFIGURED",
      dispatch_count: 1,
      recent_checks: [
        {
          id: "00000000-0000-4000-8000-000000000005",
          kind: "PRE_EXAM",
          reason: "MODEL_NOT_CONFIGURED",
          created_at: "2026-10-21T12:00:00Z",
          status: "NOT_ANALYZED",
        },
      ],
      status: "NOT_ANALYZED",
      capture_available: false,
      assisted_alternative_available: true,
      automatic_action: "NONE",
    };
    const mutations: string[] = [];
    await page.route("**/api/v1/**", async (route) => {
      const path = new URL(route.request().url()).pathname;
      let status = 200;
      let body: unknown;
      if (route.request().method() !== "GET") {
        mutations.push(path);
        status = 403;
        body = {
          code: "SYNTHETIC_READ_ONLY",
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
              id: "scope",
              principal_id: principal,
              institution_id: institution,
              role,
              scope_type: "institution",
              scope_id: institution,
            },
          ],
        };
      else if (
        role === "student" &&
        path === `/api/v1/verification/attempts/${attemptId}`
      )
        body = view;
      else if (role === "student" && path.endsWith("/attempts/eligible-exams"))
        body = { items: [], offset: 0, limit: 20 };
      else if (role === "student" && path.endsWith("/attempts"))
        body = { items: [attempt], offset: 0, limit: 20 };
      else if (role === "student" && path === `/api/v1/attempts/${attemptId}`)
        body = attempt;
      else if (
        role === "student" &&
        path === `/api/v1/attempts/${attemptId}/history`
      )
        body = { items: [], offset: 0, limit: 20 };
      else if (role === "university_admin" && path.endsWith("/exams"))
        body = { items: [exam], offset: 0, limit: 20 };
      else if (
        role === "university_admin" &&
        path === `/api/v1/exams/${examId}`
      )
        body = exam;
      else if (
        role === "university_admin" &&
        path === `/api/v1/exams/${examId}/policies`
      )
        body = {
          items: [
            {
              version: 3,
              policy: exam.policy,
              created_at: "2026-10-21T12:00:00Z",
            },
          ],
          offset: 0,
          limit: 20,
        };
      else if (
        role === "university_admin" &&
        (path === `/api/v1/exams/${examId}/enrollments` ||
          path === `/api/v1/exams/${examId}/invigilators`)
      )
        body = { principal_ids: [], offset: 0, limit: 20 };
      else {
        status = 403;
        body = {
          code: "SYNTHETIC_LAYOUT_ONLY",
          message:
            "Unknown APIs are denied by this synthetic metadata fixture.",
          request_id: "synthetic",
        };
      }
      await route.fulfill({
        status,
        contentType: "application/json",
        body: JSON.stringify(body),
      });
    });
    await page.goto(role === "student" ? "/app/attempts" : "/app/sessions");
    if (role === "student") {
      await page
        .getByRole("button", { name: /Synthetic verification exam.*READY/ })
        .click();
      const panel = page.getByRole("region", {
        name: "Your verification choice",
        exact: true,
      });
      await expect(panel).toBeVisible();
      await expect(panel.getByRole("checkbox")).not.toBeChecked();
      await expect(
        panel.getByRole("heading", { name: "NOT_ANALYZED" }),
      ).toBeVisible();
      await expect(
        panel.getByRole("button", { name: "Check availability", exact: true }),
      ).toBeDisabled();
      await expect(
        panel.getByRole("button", { name: /capture|camera/i }),
      ).toHaveCount(0);
      await panel
        .getByRole("button", {
          name: "Refresh verification metadata",
          exact: true,
        })
        .focus();
    } else {
      await page
        .getByRole("button", { name: `Open ${exam.title}`, exact: true })
        .click();
      await expect(
        page.getByRole("textbox", { name: /Verification notice/ }),
      ).toBeVisible();
      await expect(page.getByText(/does not enable capture/)).toBeVisible();
      await page.getByRole("textbox", { name: /Verification notice/ }).focus();
    }
    await page.keyboard.press("Tab");
    expect(
      await page.evaluate(() => document.activeElement !== document.body),
    ).toBe(true);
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
    expect(mutations).toEqual([]);
    await mkdir("../../docs/visual-current", { recursive: true });
    const focal =
      role === "student"
        ? page.getByRole("region", {
            name: "Your verification choice",
            exact: true,
          })
        : page.getByRole("group", {
            name: "Optional verification policy",
            exact: true,
          });
    // Keep the actual viewport and dashboard scroll container. Stretching the
    // viewport changes the composited layout and can clip or duplicate content.
    await focal.evaluate((element) => {
      const scroller = element.closest("main")!.parentElement!;
      const topbar = scroller
        .querySelector("header")!
        .getBoundingClientRect().height;
      scroller.scrollTop +=
        element.getBoundingClientRect().top -
        scroller.getBoundingClientRect().top -
        topbar -
        20;
    });
    const focus =
      role === "student"
        ? focal.getByRole("button", {
            name: "Refresh verification metadata",
            exact: true,
          })
        : focal.getByRole("textbox", { name: /Verification notice/ });
    await focus.evaluate((element) =>
      (element as HTMLElement).focus({ preventScroll: true }),
    );
    await page.evaluate(
      () =>
        new Promise<void>((resolve) => {
          requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
        }),
    );
    await page.screenshot({
      path: `../../docs/visual-current/sprint-13-verification-${label}-${info.project.name}.png`,
      fullPage: false,
      animations: "disabled",
    });
  });
}
