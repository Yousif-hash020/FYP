import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  SeverityBadge,
  SourceBadge,
  StatusBadge,
} from "./AlertBadge";
import { AlertEvidenceViewer } from "./AlertEvidenceViewer";
import { AlertHistoryTimeline } from "./AlertHistoryTimeline";
import { ManualAlertModal } from "./ManualAlertModal";
import { AlertActionModal } from "./AlertActionModal";
import type { AlertAuditLogEntry, AlertEvidence, InvigilatorAlert } from "../../services/alertsService";

const mockAlert: InvigilatorAlert = {
  id: "alert-test-1",
  institution_id: "inst-1",
  exam_id: "exam-1",
  attempt_id: "attempt-1",
  student_id: "student-1",
  student_number: "STD-2026-0001",
  severity: "HIGH",
  alert_type: "PHONE_DETECTED",
  source: "AI",
  title: "Unauthorized device in workspace",
  message: "Mobile phone observed with 0.92 confidence.",
  status: "NEW",
  requires_action: true,
  occurrence_count: 2,
};

describe("Alert UI Badges", () => {
  afterEach(cleanup);

  it("renders severity badges accurately", () => {
    const { rerender } = render(<SeverityBadge severity="CRITICAL" />);
    expect(screen.getByTestId("badge-severity-critical")).toHaveTextContent("CRITICAL");

    rerender(<SeverityBadge severity="LOW" />);
    expect(screen.getByTestId("badge-severity-low")).toHaveTextContent("LOW");
  });

  it("renders status badges accurately", () => {
    const { rerender } = render(<StatusBadge status="UNDER_REVIEW" />);
    expect(screen.getByTestId("badge-status-under_review")).toHaveTextContent("UNDER REVIEW");

    rerender(<StatusBadge status="RESOLVED" />);
    expect(screen.getByTestId("badge-status-resolved")).toHaveTextContent("RESOLVED");
  });

  it("renders source badges accurately", () => {
    const { rerender } = render(<SourceBadge source="AI" />);
    expect(screen.getByTestId("badge-source-ai")).toHaveTextContent("Face AI Telemetry");

    rerender(<SourceBadge source="MANUAL" />);
    expect(screen.getByTestId("badge-source-manual")).toHaveTextContent("Proctor Manual");
  });
});

describe("AlertHistoryTimeline", () => {
  afterEach(cleanup);

  it("renders audit entries in chronological order", () => {
    const history: AlertAuditLogEntry[] = [
      {
        id: "h1",
        alert_id: "alert-1",
        previous_status: null,
        new_status: "NEW",
        actor_name: "AI_FACE_PIPELINE",
        actor_role: "system",
        notes: "Alert generated.",
        created_at: "2026-11-19T10:00:00Z",
      },
      {
        id: "h2",
        alert_id: "alert-1",
        previous_status: "NEW",
        new_status: "ACKNOWLEDGED",
        actor_name: "Proctor Jane",
        actor_role: "invigilator",
        notes: "Acknowledged by proctor.",
        created_at: "2026-11-19T10:05:00Z",
      },
    ];

    render(<AlertHistoryTimeline history={history} />);
    expect(screen.getByText("Immutable Audit Trail")).toBeInTheDocument();
    expect(screen.getByText("AI_FACE_PIPELINE")).toBeInTheDocument();
    expect(screen.getByText("Proctor Jane")).toBeInTheDocument();
    expect(screen.getByText("Acknowledged by proctor.")).toBeInTheDocument();
  });
});

describe("AlertEvidenceViewer", () => {
  afterEach(cleanup);

  it("displays authorized evidence records", () => {
    const evidenceList: AlertEvidence[] = [
      {
        id: "ev-1",
        alert_id: "alert-1",
        evidence_type: "FRAME",
        storage_ref: "storage://evidence/frame1.jpg",
        confidence: 0.95,
        media_url: "/api/v1/alerts/alert-1/evidence/ev-1?token=xyz",
        metadata: { sensor: "camera_front" },
        captured_at: "2026-11-19T10:00:00Z",
      },
    ];

    const onClose = vi.fn();
    render(<AlertEvidenceViewer evidenceList={evidenceList} onClose={onClose} />);

    expect(screen.getByText(/Authorized Evidence Records/)).toBeInTheDocument();
    expect(screen.getByText("Ref: storage://evidence/frame1.jpg")).toBeInTheDocument();
    expect(screen.getByText("95.0%")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledOnce();
  });
});

describe("ManualAlertModal", () => {
  afterEach(cleanup);

  it("validates input and dispatches manual alert", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(<ManualAlertModal examId="exam-1" onSubmit={onSubmit} onClose={onClose} />);

    fireEvent.change(screen.getByLabelText(/Student ID/), {
      target: { value: "00000000-0000-0000-0000-000000000001" },
    });
    fireEvent.change(screen.getByLabelText(/Alert Headline/), {
      target: { value: "Student communicating" },
    });
    fireEvent.change(screen.getByLabelText(/Observation Description/), {
      target: { value: "Observed whispering during exam." },
    });

    fireEvent.click(screen.getByRole("button", { name: "Dispatch Alert" }));

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        exam_id: "exam-1",
        student_id: "00000000-0000-0000-0000-000000000001",
        title: "Student communicating",
        message: "Observed whispering during exam.",
      }),
    );
  });
});

describe("AlertActionModal", () => {
  afterEach(cleanup);

  it("submits resolution findings", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(
      <AlertActionModal
        alert={mockAlert}
        actionType="RESOLVE"
        onConfirm={onConfirm}
        onClose={onClose}
      />,
    );

    fireEvent.change(screen.getByLabelText(/Documented Resolution Reason/), {
      target: { value: "Verified harmless item on desk." },
    });

    fireEvent.click(screen.getByRole("button", { name: "Resolve Alert" }));

    expect(onConfirm).toHaveBeenCalledWith("Verified harmless item on desk.", undefined);
  });
});
