import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "./httpClient";
import {
  createExam,
  enrollRoster,
  listExams,
  participants,
  policyHistory,
  setParticipant,
  setPolicy,
  transitionExam,
  type Exam,
} from "./examService";

afterEach(() => vi.restoreAllMocks());
const exam = {
  id: "opaque/id",
  revision: 3,
  policy: { coverage_notice: "Synthetic only" },
} as Exam;
function csrf() {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
}

it("caps list, policy and membership pages and encodes opaque IDs", async () => {
  const get = vi
    .spyOn(httpClient, "get")
    .mockResolvedValue({ data: { items: [] } });
  await listExams(20);
  await participants(exam.id, "enrollments", 40);
  await policyHistory(exam.id, 20);
  expect(get).toHaveBeenCalledWith("/exams", {
    params: { offset: 20, limit: 20 },
  });
  expect(get).toHaveBeenCalledWith("/exams/opaque%2Fid/enrollments", {
    params: { offset: 40, limit: 20 },
  });
  expect(get).toHaveBeenCalledWith("/exams/opaque%2Fid/policies", {
    params: { offset: 20, limit: 20 },
  });
});
it("publication requests transition with expected revision, not trusted status", async () => {
  csrf();
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: exam });
  await transitionExam(exam, "publish");
  expect(post).toHaveBeenCalledWith(
    "/exams/opaque%2Fid/publish",
    { expected_revision: 3 },
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
});
it("removes assignment with CSRF and bounded revision body", async () => {
  csrf();
  const remove = vi
    .spyOn(httpClient, "delete")
    .mockResolvedValue({ data: exam });
  await setParticipant(exam, "invigilators", "staff/id", true);
  expect(remove).toHaveBeenCalledWith(
    "/exams/opaque%2Fid/invigilators/staff%2Fid",
    {
      data: { expected_revision: 3 },
      headers: { "X-CSRF-Token": "synthetic-csrf" },
    },
  );
});
it("versions policies without client authority over version", async () => {
  csrf();
  const put = vi.spyOn(httpClient, "put").mockResolvedValue({ data: exam });
  await setPolicy(exam, exam.policy);
  expect(put).toHaveBeenCalledWith(
    "/exams/opaque%2Fid/policy",
    { policy: exam.policy, expected_revision: 3 },
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
});
it("imports roster identity only and never a client trusted tenant", async () => {
  csrf();
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: exam });
  await enrollRoster(exam, "opaque-roster");
  expect(post).toHaveBeenCalledWith(
    "/exams/opaque%2Fid/roster-enrollment",
    { roster_id: "opaque-roster", expected_revision: 3 },
    { headers: { "X-CSRF-Token": "synthetic-csrf" } },
  );
});
it("never mutates if CSRF retrieval fails", async () => {
  vi.spyOn(httpClient, "get").mockRejectedValue(new Error("unavailable"));
  const post = vi.spyOn(httpClient, "post");
  await expect(
    createExam({
      title: "Synthetic",
      course: "SYN",
      start_at: "2030-01-01T10:00:00Z",
      end_at: "2030-01-01T11:00:00Z",
      policy: exam.policy,
    }),
  ).rejects.toThrow("unavailable");
  expect(post).not.toHaveBeenCalled();
});
