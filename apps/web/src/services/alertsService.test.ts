import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { httpClient } from "./httpClient";
import {
  acknowledgeAlert,
  listAlerts,
  subscribeToAlerts,
  type InvigilatorAlert,
} from "./alertsService";

const alert: InvigilatorAlert = {
  id: "alert-1",
  institution_id: "institution-1",
  exam_id: "exam-1",
  attempt_id: "attempt-1",
  student_id: "student-1",
  severity: "HIGH",
  alert_type: "CONTINUITY_GAP",
  title: "Connection lost",
  message: "The attempt disconnected.",
  status: "UNACKNOWLEDGED",
  requires_action: true,
};

class FakeEventSource extends EventTarget {
  static instance: FakeEventSource | undefined;
  onopen: ((event: Event) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  closed = false;
  readonly url: URL;
  readonly withCredentials: boolean;

  constructor(url: string | URL, options?: EventSourceInit) {
    super();
    this.url = new URL(url);
    this.withCredentials = Boolean(options?.withCredentials);
    FakeEventSource.instance = this;
  }

  close() {
    this.closed = true;
  }

  emit(data: string) {
    this.dispatchEvent(new MessageEvent("alert", { data }));
  }
}

describe("invigilator alert API adapter", () => {
  beforeEach(() => vi.restoreAllMocks());
  afterEach(() => vi.unstubAllGlobals());

  it("lists only through the same-origin cookie API with bounded filters", async () => {
    const get = vi.spyOn(httpClient, "get").mockResolvedValue({ data: [alert] });
    await expect(
      listAlerts("exam/one", { status: "UNACKNOWLEDGED", severity: "HIGH", limit: 200 }),
    ).resolves.toEqual([alert]);
    expect(get).toHaveBeenCalledWith("/alerts/exams/exam%2Fone", {
      params: { status: "UNACKNOWLEDGED", severity: "HIGH", limit: 200 },
    });
    expect(localStorage.length).toBe(0);
  });

  it.each([
    [false, "ACKNOWLEDGED"],
    [true, "DISMISSED"],
  ] as const)("submits %s disposition with CSRF and returns server state", async (dismiss, result) => {
    const updated = { ...alert, status: result };
    const get = vi.spyOn(httpClient, "get").mockResolvedValue({ data: { csrf_token: "csrf-test" } });
    const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: updated });
    await expect(acknowledgeAlert("alert/one", dismiss)).resolves.toEqual(updated);
    expect(get).toHaveBeenCalledWith("/auth/csrf");
    expect(post).toHaveBeenCalledWith(
      "/alerts/alert%2Fone/acknowledge",
      { dismiss },
      { headers: { "X-CSRF-Token": "csrf-test" } },
    );
  });

  it("opens a same-origin cookie event stream, parses alerts, and releases it", () => {
    vi.stubGlobal("EventSource", FakeEventSource);
    const received: InvigilatorAlert[] = [];
    const errors = vi.fn();
    const opened = vi.fn();
    const close = subscribeToAlerts("exam/one", (item) => received.push(item), errors, opened);
    const source = FakeEventSource.instance;
    expect(source?.url.pathname).toBe("/api/v1/alerts/exams/exam%2Fone/stream");
    expect(source?.withCredentials).toBe(true);
    source?.onopen?.(new Event("open"));
    expect(opened).toHaveBeenCalledOnce();
    source?.emit(JSON.stringify(alert));
    expect(received).toEqual([alert]);
    source?.emit("not-json");
    expect(errors).toHaveBeenCalledOnce();
    close();
    expect(source?.closed).toBe(true);
  });
});
