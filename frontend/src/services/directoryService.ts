import { httpClient } from "./httpClient";
import type { components } from "./generated/api";

export type Person = components["schemas"]["Person"];
export type PersonKind = components["schemas"]["PersonKind"];
export type Support = components["schemas"]["Support"];
export type Institution = components["schemas"]["Institution"];
export type Roster = components["schemas"]["Roster"];
type PersonCreate = components["schemas"]["PersonCreate"];
type PersonUpdate = components["schemas"]["PersonUpdate"];
type PersonPage = components["schemas"]["PersonPage"];
type ImportResult = components["schemas"]["ImportResult"];
const id = encodeURIComponent;

async function csrf() {
  const { data } = await httpClient.get<{ csrf_token: string }>("/auth/csrf");
  return { "X-CSRF-Token": data.csrf_token };
}

export async function listPeople(
  kind: PersonKind,
  search = "",
  offset = 0,
): Promise<PersonPage> {
  return (
    await httpClient.get<PersonPage>("/directory/people", {
      params: { kind, search, offset, limit: 20 },
    })
  ).data;
}
export async function createPerson(body: PersonCreate): Promise<Person> {
  return (
    await httpClient.post<Person>("/directory/people", body, {
      headers: await csrf(),
    })
  ).data;
}
export async function updatePerson(
  personId: string,
  body: PersonUpdate,
): Promise<Person> {
  return (
    await httpClient.patch<Person>(`/directory/people/${id(personId)}`, body, {
      headers: await csrf(),
    })
  ).data;
}
export async function archivePerson(person: Person): Promise<void> {
  await httpClient.delete(`/directory/people/${id(person.id)}`, {
    params: { expected_revision: person.revision },
    headers: await csrf(),
  });
}
export async function getSupport(personId: string): Promise<Support> {
  return (
    await httpClient.get<Support>(`/directory/people/${id(personId)}/support`)
  ).data;
}
export async function setSupport(body: Support): Promise<Support> {
  return (
    await httpClient.put<Support>(
      `/directory/people/${id(body.person_id)}/support`,
      {
        requires_support: body.requires_support,
        supervised_alternative: body.supervised_alternative,
        expected_revision: body.revision,
      },
      { headers: await csrf() },
    )
  ).data;
}
export async function importPeople(
  csvData: string,
  key: string,
): Promise<ImportResult> {
  return (
    await httpClient.post<ImportResult>(
      "/directory/imports",
      { csv_data: csvData, idempotency_key: key },
      { headers: await csrf() },
    )
  ).data;
}
export async function getInstitution(): Promise<Institution> {
  return (await httpClient.get<Institution>("/directory/institution")).data;
}
export async function saveInstitution(
  code: string,
  displayName: string,
  revision: number,
): Promise<Institution> {
  return (
    await httpClient.put<Institution>(
      "/directory/institution",
      { code, display_name: displayName, expected_revision: revision },
      { headers: await csrf() },
    )
  ).data;
}
export async function listRosters(offset = 0): Promise<Roster[]> {
  return (
    await httpClient.get<components["schemas"]["RosterPage"]>(
      "/directory/rosters",
      { params: { offset, limit: 20 } },
    )
  ).data.items;
}
export async function createRoster(name: string): Promise<Roster> {
  return (
    await httpClient.post<Roster>(
      "/directory/rosters",
      { name },
      { headers: await csrf() },
    )
  ).data;
}
export async function updateRoster(
  roster: Roster,
  name: string,
): Promise<Roster> {
  return (
    await httpClient.patch<Roster>(
      `/directory/rosters/${id(roster.id)}`,
      { name, expected_revision: roster.revision },
      { headers: await csrf() },
    )
  ).data;
}
export async function archiveRoster(roster: Roster): Promise<void> {
  await httpClient.delete(`/directory/rosters/${id(roster.id)}`, {
    params: { expected_revision: roster.revision },
    headers: await csrf(),
  });
}
export async function getMembers(
  rosterId: string,
  offset = 0,
): Promise<string[]> {
  return (
    await httpClient.get<components["schemas"]["MemberPage"]>(
      `/directory/rosters/${id(rosterId)}/members`,
      { params: { offset, limit: 20 } },
    )
  ).data.person_ids;
}
export async function changeMember(
  rosterId: string,
  personId: string,
  remove = false,
): Promise<void> {
  const url = `/directory/rosters/${id(rosterId)}/members/${id(personId)}`;
  if (remove) await httpClient.delete(url, { headers: await csrf() });
  else await httpClient.put(url, undefined, { headers: await csrf() });
}
