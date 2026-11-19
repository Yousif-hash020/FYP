import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthContext } from "../context/AuthContext";
import { recording, recordingCommand, type Recording } from "../services/evidenceService";
import EvidenceReview from "./EvidenceReview";

vi.mock("../services/evidenceService", () => ({
  recording: vi.fn(),
  recordingCommand: vi.fn(),
  evidenceSegments: vi.fn(),
  replaySegment: vi.fn(),
}));

const record = {
  id: "11111111-1111-4111-8111-111111111111",
  exam_id: "22222222-2222-4222-8222-222222222222",
  attempt_id: "33333333-3333-4333-8333-333333333333",
  source: "camera",
  state: "COMPLETE",
  segment_count: 1,
  retention_until: "2020-01-01T00:00:00Z",
  legal_hold: false,
} as unknown as Recording;

function renderPage() {
  const authorization = {
    principal: { id: "admin", institution_id: "institution-1", status: "active" },
    assignments: [{
      id: "assignment-1",
      principal_id: "admin",
      institution_id: "institution-1",
      role: "university_admin",
      scope_type: "institution",
      scope_id: "institution-1",
    }],
  };
  return render(<AuthContext.Provider value={{ authorization } as never}><EvidenceReview /></AuthContext.Provider>);
}

describe("evidence deletion safeguards", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });
  beforeEach(() => {
    vi.mocked(recording).mockResolvedValue(record);
    vi.mocked(recordingCommand).mockResolvedValue({ ...record, state: "DELETED" } as Recording);
  });

  it("does not call the delete API when an administrator cancels confirmation", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(false);
    renderPage();
    fireEvent.change(screen.getByLabelText("Recording ID"), { target: { value: record.id } });
    fireEvent.click(screen.getByRole("button", { name: "Load evidence" }));
    await screen.findByRole("region", { name: "Recording detail" });
    fireEvent.click(screen.getByRole("button", { name: "Delete expired evidence" }));
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining("cannot be undone"));
    expect(recordingCommand).not.toHaveBeenCalled();
  });

  it("deletes only after explicit confirmation and displays the server state", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    renderPage();
    fireEvent.change(screen.getByLabelText("Recording ID"), { target: { value: record.id } });
    fireEvent.click(screen.getByRole("button", { name: "Load evidence" }));
    await screen.findByRole("region", { name: "Recording detail" });
    fireEvent.click(screen.getByRole("button", { name: "Delete expired evidence" }));
    expect(await screen.findByText(/DELETED/)).toBeInTheDocument();
    expect(recordingCommand).toHaveBeenCalledWith(record, "delete", true);
  });
});
