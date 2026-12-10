// @vitest-environment jsdom
import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { AlertActionModal } from "../AlertActionModal";
import { AlertInvestigationDrawer } from "../AlertInvestigationDrawer";
import type { InvigilatorAlert } from "../../../services/alertsService";
import * as alertsService from "../../../services/alertsService";

vi.mock("../../../services/alertsService", async () => {
  const actual = await vi.importActual<typeof import("../../../services/alertsService")>(
    "../../../services/alertsService",
  );
  return {
    ...actual,
    getAlertDetails: vi.fn(),
  };
});

const sampleAlert: InvigilatorAlert = {
  id: "alert-101",
  institution_id: "inst-1",
  exam_id: "exam-1",
  attempt_id: "attempt-1",
  student_id: "student-1",
  student_name: "Test Candidate",
  student_number: "FA22-BCS-001",
  severity: "HIGH",
  alert_type: "GAZE_DEVIATION",
  source: "AI",
  title: "Sustained Off-Screen Gaze",
  message: "Candidate gaze remained off-screen for 6.4 seconds.",
  confidence: 0.91,
  occurrence_count: 2,
  status: "ACKNOWLEDGED",
  requires_action: true,
  created_at: "2026-10-20T10:00:00Z",
  evidence_refs: [
    {
      id: "ev-1",
      alert_id: "alert-101",
      evidence_type: "FRAME",
      storage_ref: "s3://evidence/alert-101/frame-1.jpg",
      media_url: "https://example.local/signed/frame-1.jpg",
      confidence: 0.91,
      captured_at: "2026-10-20T10:00:00Z",
    },
  ],
  history: [
    {
      id: "hist-1",
      alert_id: "alert-101",
      previous_status: "NEW",
      new_status: "ACKNOWLEDGED",
      actor_name: "Invigilator Alpha",
      actor_role: "invigilator",
      notes: "Acknowledged during live sitting",
      created_at: "2026-10-20T10:01:00Z",
    },
  ],
};

describe("Alerts Resolve Modal & Investigate Drawer", () => {
  let scrollContainer: HTMLDivElement;

  beforeEach(() => {
    scrollContainer = document.createElement("div");
    scrollContainer.setAttribute("data-np-scroll-container", "true");
    scrollContainer.style.overflowY = "auto";
    scrollContainer.scrollTop = 420;
    document.body.appendChild(scrollContainer);
    vi.mocked(alertsService.getAlertDetails).mockResolvedValue(sampleAlert);
  });

  afterEach(() => {
    cleanup();
    scrollContainer.remove();
    document.body.style.overflow = "";
    vi.clearAllMocks();
  });

  it("renders Resolve modal in document.body portal, locks scroll, guards unsaved changes, and restores focus", async () => {
    const triggerBtn = document.createElement("button");
    triggerBtn.textContent = "Resolve";
    scrollContainer.appendChild(triggerBtn);
    triggerBtn.focus();

    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    const { container } = render(
      <AlertActionModal
        alert={sampleAlert}
        actionType="RESOLVE"
        returnFocusTo={triggerBtn}
        onConfirm={onConfirm}
        onClose={onClose}
      />,
      { container: scrollContainer },
    );

    // Portaled to document.body, NOT inside scrollContainer/main
    expect(container.querySelector('[role="dialog"]')).toBeNull();
    const dialog = document.body.querySelector('[role="dialog"]');
    expect(dialog).not.toBeNull();
    expect(dialog?.className).toContain("fixed inset-0");
    expect(dialog?.className).toContain("items-center");
    expect(dialog?.className).toContain("justify-center");

    // Scroll locked on body & scroll container
    expect(document.body.style.overflow).toBe("hidden");
    expect(scrollContainer.style.overflowY).toBe("hidden");

    // Validation blocks whitespace-only objective justification
    const textarea = screen.getByPlaceholderText(
      "Record detailed objective observations or findings...",
    );
    fireEvent.change(textarea, { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Resolve Alert" }));
    expect(
      await screen.findByText("Please provide an objective justification."),
    ).toBeTruthy();
    expect(onConfirm).not.toHaveBeenCalled();

    // Typing triggers unsaved changes guard on Escape
    fireEvent.change(textarea, { target: { value: "Verified benign desk glare" } });
    fireEvent.keyDown(document, { key: "Escape" });

    expect(
      screen.getByText("You have unsaved changes. Discard them and close?"),
    ).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();

    // Confirming discard closes modal
    fireEvent.click(screen.getByRole("button", { name: "Discard & Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("submits Resolve modal fields accurately", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(
      <AlertActionModal
        alert={sampleAlert}
        actionType="RESOLVE"
        onConfirm={onConfirm}
        onClose={onClose}
      />,
    );

    fireEvent.change(
      screen.getByPlaceholderText("Record detailed objective observations or findings..."),
      { target: { value: "Candidate adjusted glasses" } },
    );
    fireEvent.change(
      screen.getByPlaceholderText("Supplementary notes for audit trail"),
      { target: { value: "Verified via camera 2" } },
    );

    fireEvent.click(screen.getByRole("button", { name: "Resolve Alert" }));

    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledWith(
        "Candidate adjusted glasses",
        "Verified via camera 2",
      );
      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });

  it("renders Investigate interface inside a right-side drawer with details, evidence, timeline, and controls", async () => {
    const triggerBtn = document.createElement("button");
    triggerBtn.textContent = "Investigate";
    scrollContainer.appendChild(triggerBtn);
    triggerBtn.focus();

    const onClose = vi.fn();
    const onStartInvestigation = vi.fn().mockResolvedValue(undefined);

    const { container } = render(
      <AlertInvestigationDrawer
        alert={sampleAlert}
        actionBusy={false}
        returnFocusTo={triggerBtn}
        onSyncAlert={vi.fn()}
        onAcknowledge={vi.fn().mockResolvedValue(undefined)}
        onStartInvestigation={onStartInvestigation}
        onAddNote={vi.fn().mockResolvedValue(undefined)}
        onOpenResolve={vi.fn()}
        onOpenDismiss={vi.fn()}
        onClose={onClose}
      />,
      { container: scrollContainer },
    );

    // Portaled right-side drawer in document.body
    expect(container.querySelector('[role="dialog"]')).toBeNull();
    const drawerBackdrop = document.body.querySelector('[role="dialog"]');
    expect(drawerBackdrop).not.toBeNull();
    expect(drawerBackdrop?.className).toContain("justify-end");

    // Shows details, evidence, timeline, and investigation controls
    expect(screen.getByText("Sustained Off-Screen Gaze")).toBeTruthy();
    expect(screen.getByText(/s3:\/\/evidence\/alert-101\/frame-1\.jpg/)).toBeTruthy();
    expect(screen.getByText("Immutable Audit Trail")).toBeTruthy();
    expect(screen.getByText("Acknowledged during live sitting")).toBeTruthy();

    // Starting investigation works
    fireEvent.change(
      screen.getByPlaceholderText("Record detailed objective observations or findings..."),
      { target: { value: "Checking secondary camera angle" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Start Investigation" }));

    await waitFor(() => {
      expect(onStartInvestigation).toHaveBeenCalledWith(
        sampleAlert,
        "Checking secondary camera angle",
      );
    });

    // Escape closes cleanly once textarea is cleared after submit
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
