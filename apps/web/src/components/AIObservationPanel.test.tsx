import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  latestObservation,
  type FrameObservation,
} from "../services/observationService";
import AIObservationPanel from "./AIObservationPanel";

vi.mock("../services/observationService", () => ({
  latestObservation: vi.fn(),
}));
afterEach(cleanup);
beforeEach(() => vi.clearAllMocks());

it("shows missing inference as unknown instead of zero people or phone-free", async () => {
  vi.mocked(latestObservation).mockResolvedValue(null);
  render(<AIObservationPanel attemptId="attempt-1" />);
  await screen.findByText("No AI observations received");
  expect(screen.getAllByText("Unknown · analysis unavailable")).toHaveLength(2);
  expect(screen.queryByText("0 observed")).toBeNull();
});

it("displays actual phone observation while keeping unavailable person analysis unknown", async () => {
  vi.mocked(latestObservation).mockResolvedValue({
    status: "OBSERVED",
    pts: 1000,
    timebase_num: 1,
    timebase_den: 1000,
    frame_sha256: "a".repeat(64),
    segment_id: "00000000-0000-4000-8000-000000000001",
    person_count: 0,
    persons: [],
    uncertainty: 0.1,
    objects: [
      {
        label: "phone",
        confidence: 0.9,
        bbox: { xmin: 0.1, ymin: 0.1, xmax: 0.4, ymax: 0.5 },
      },
    ],
    capabilities: { phone: "OBSERVED", person: "NOT_ANALYZED" },
  } satisfies FrameObservation);
  render(<AIObservationPanel attemptId="attempt-1" />);
  await screen.findByText("Phone observed · ownership unknown");
  expect(screen.getByText("Unknown · analysis unavailable")).toBeTruthy();
  expect(screen.queryByText("0 observed")).toBeNull();
});

it("clears prior student's observations on attempt change and aborts pending request", async () => {
  vi.mocked(latestObservation).mockResolvedValue(null);
  const { rerender } = render(<AIObservationPanel attemptId="first" />);
  await screen.findByText("No AI observations received");
  const signal = vi.mocked(latestObservation).mock.calls[0][1];
  vi.mocked(latestObservation).mockRejectedValue(new Error("forbidden"));
  rerender(<AIObservationPanel attemptId="second" />);
  await waitFor(() => expect(signal.aborted).toBe(true));
  await screen.findByText("AI observations unavailable");
});
