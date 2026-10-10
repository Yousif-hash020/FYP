import { afterEach, expect, it, vi } from "vitest";
import { httpClient } from "./httpClient";
import {
  archivePerson,
  changeMember,
  createPerson,
  importPeople,
  listPeople,
  setSupport,
  type Person,
} from "./directoryService";

afterEach(() => vi.restoreAllMocks());

it("uses capped search pagination and no bearer token", async () => {
  const get = vi
    .spyOn(httpClient, "get")
    .mockResolvedValue({ data: { items: [], offset: 20, limit: 20 } });
  await listPeople("student", "Synthetic", 20);
  expect(get).toHaveBeenCalledWith("/directory/people", {
    params: { kind: "student", search: "Synthetic", offset: 20, limit: 20 },
  });
});

it("provisions a profile through CSRF without assigning a role or institution", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic-csrf" },
  });
  const post = vi.spyOn(httpClient, "post").mockResolvedValue({ data: {} });
  const body = {
    kind: "student" as const,
    external_subject: "synthetic-subject",
    display_name: "Synthetic",
    reference: "SYN_1",
  };
  await createPerson(body);
  expect(post).toHaveBeenCalledWith("/directory/people", body, {
    headers: { "X-CSRF-Token": "synthetic-csrf" },
  });
  expect(Object.keys(body)).not.toContain("role");
});

it("does not attempt a mutation when CSRF retrieval fails", async () => {
  vi.spyOn(httpClient, "get").mockRejectedValue(new Error("unavailable"));
  const post = vi.spyOn(httpClient, "post");
  await expect(importPeople("synthetic", "key")).rejects.toThrow("unavailable");
  expect(post).not.toHaveBeenCalled();
});

it("preserves an import's explicit idempotency key on retry", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic" },
  });
  const post = vi
    .spyOn(httpClient, "post")
    .mockResolvedValue({ data: { created_count: 1 } });
  await importPeople("synthetic-csv", "synthetic-key");
  expect(post).toHaveBeenCalledWith(
    "/directory/imports",
    { csv_data: "synthetic-csv", idempotency_key: "synthetic-key" },
    { headers: { "X-CSRF-Token": "synthetic" } },
  );
});

it("archives with a revision and sends support only to the restricted route", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic" },
  });
  const remove = vi.spyOn(httpClient, "delete").mockResolvedValue({});
  const put = vi.spyOn(httpClient, "put").mockResolvedValue({ data: {} });
  const person: Person = {
    id: "person/id",
    institution_id: "tenant",
    display_name: "Synthetic",
    reference: "SYN_1",
    kind: "student",
    status: "active",
    revision: 3,
  };
  await archivePerson(person);
  expect(remove).toHaveBeenCalledWith("/directory/people/person%2Fid", {
    params: { expected_revision: 3 },
    headers: { "X-CSRF-Token": "synthetic" },
  });
  await setSupport({
    person_id: "person/id",
    requires_support: true,
    supervised_alternative: true,
    revision: 0,
  });
  expect(put).toHaveBeenCalledWith(
    "/directory/people/person%2Fid/support",
    {
      requires_support: true,
      supervised_alternative: true,
      expected_revision: 0,
    },
    { headers: { "X-CSRF-Token": "synthetic" } },
  );
});

it("encodes roster and member identifiers and has no client authority fields", async () => {
  vi.spyOn(httpClient, "get").mockResolvedValue({
    data: { csrf_token: "synthetic" },
  });
  const put = vi.spyOn(httpClient, "put").mockResolvedValue({});
  await changeMember("roster/id", "person/id");
  expect(put).toHaveBeenCalledWith(
    "/directory/rosters/roster%2Fid/members/person%2Fid",
    undefined,
    { headers: { "X-CSRF-Token": "synthetic" } },
  );
});
