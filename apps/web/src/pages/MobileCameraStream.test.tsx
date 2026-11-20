import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import MobileCameraStream from "./MobileCameraStream";
import * as dualCameraService from "../services/dualCameraService";

vi.mock("../services/dualCameraService", () => ({
  verifyPairing: vi.fn(),
  claimPairing: vi.fn(),
  reportMobileMetrics: vi.fn(),
}));

vi.mock("../services/httpClient", () => ({
  apiErrorMessage: vi.fn((err: any) => err?.message || "Invalid or expired pairing code."),
}));

describe("MobileCameraStream Page", () => {
  afterEach(cleanup);
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders mobile pairing form with header and input", () => {
    render(<MobileCameraStream />);
    expect(screen.getByText("NeuroProctor Mobile Cam")).toBeInTheDocument();
    expect(screen.getByText("Pair Phone with Invigilator Station")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("NP-1234")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Verify & Connect/i })).toBeInTheDocument();
  });

  it("verifies pairing code and shows session summary", async () => {
    vi.mocked(dualCameraService.verifyPairing).mockResolvedValueOnce({
      valid: true,
      pairing_id: "pair-123",
      group_session_id: "sess-456",
      exam_id: "exam-789",
      course_code: "CS401",
      session_title: "Final Examination",
      session_code: "NP-SESS-1",
    });

    render(<MobileCameraStream />);
    const input = screen.getByPlaceholderText("NP-1234");
    fireEvent.change(input, { target: { value: "NP-7890" } });

    const btn = screen.getByRole("button", { name: /Verify & Connect/i });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(dualCameraService.verifyPairing).toHaveBeenCalledWith({
        pair_code: "NP-7890",
      });
      expect(screen.getByText("Final Examination")).toBeInTheDocument();
      expect(screen.getByText("CS401")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Start Camera Stream/i })).toBeInTheDocument();
    });
  });

  it("displays error when code verification fails", async () => {
    vi.mocked(dualCameraService.verifyPairing).mockRejectedValueOnce(
      new Error("Invalid or expired pairing code.")
    );

    render(<MobileCameraStream />);
    const input = screen.getByPlaceholderText("NP-1234");
    fireEvent.change(input, { target: { value: "INVALID" } });

    fireEvent.click(screen.getByRole("button", { name: /Verify & Connect/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Invalid or expired pairing code/i)
      ).toBeInTheDocument();
    });
  });
});
