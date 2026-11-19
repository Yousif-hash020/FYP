import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type ExamSummaryReport = components["schemas"]["ExamSummaryReport"];

export async function getExamSummary(examId: string): Promise<ExamSummaryReport> {
  return (
    await httpClient.get<ExamSummaryReport>(
      `/reports/exams/${encodeURIComponent(examId)}`,
    )
  ).data;
}
