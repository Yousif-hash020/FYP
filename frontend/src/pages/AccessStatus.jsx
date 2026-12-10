import React, { useContext, useState } from "react";
import { Shield } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import {
  grantRole,
  hasRole,
  listAssignments,
  revokeRole,
  roles,
} from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";

const messages = {
  loading: "Checking institutional access…",
  ready:
    "Institutional access is active. Permissions remain subject to current assignments.",
  not_provisioned:
    "Your identity is signed in, but institutional access has not been provisioned. Contact your university administrator.",
  disabled:
    "Institutional access is disabled. Contact your university administrator.",
  unavailable:
    "Institutional access is temporarily unavailable. Protected actions are disabled.",
};

export default function AccessStatus() {
  const { authorization, accessStatus, refreshAuthorization } =
    useContext(AuthContext);
  const [principalId, setPrincipalId] = useState("");
  const [role, setRole] = useState("student");
  const [assignments, setAssignments] = useState([]);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const admin = hasRole(authorization, ["university_admin"]);

  const operate = async (action) => {
    setBusy(true);
    setNotice("");
    try {
      await action();
      await refreshAuthorization();
    } catch (error) {
      setNotice(apiErrorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-6 w-full max-w-4xl">
      <div className="flex items-center gap-3.5">
        <Shield className="w-7 h-7 text-[#60A5FA]" />
        <h1 className="np-page-title">
          Institutional Access
        </h1>
      </div>
      <div className="np-card p-6 space-y-4">
        <p role="status" className="text-[14px] text-[#F1F5F9]">
          {messages[accessStatus] ?? messages.unavailable}
        </p>
        {authorization && (
          <div className="space-y-2 p-4 rounded-lg bg-[#101625] border border-[#303D52]">
            <p className="text-[13px] text-[#B8C4D6] break-all">
              Principal: <span className="font-mono text-[#F1F5F9]">{authorization.principal.id}</span>
            </p>
            <p className="text-[13px] text-[#B8C4D6] break-all">
              Institution: <span className="font-mono text-[#F1F5F9]">{authorization.principal.institution_id}</span>
            </p>
            <ul className="space-y-2 text-[14px] text-[#F1F5F9] pt-2">
              {authorization.assignments.map((assignment) => (
                <li key={assignment.id}>
                  {assignment.role} — {assignment.scope_type}
                </li>
              ))}
            </ul>
            {authorization.assignments.length === 0 && (
              <p className="text-[14px] text-[#94A3B8]">
                No roles assigned. Protected modules are unavailable.
              </p>
            )}
          </div>
        )}
        <button
          className="np-btn"
          onClick={refreshAuthorization}
        >
          Refresh access
        </button>
      </div>
      {admin && (
        <form
          className="np-card p-6 space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            operate(async () => {
              await grantRole(
                principalId,
                role,
                authorization.principal.institution_id,
              );
              setAssignments(await listAssignments(principalId));
              setNotice("Role assignment recorded in the security audit.");
            });
          }}
        >
          <h2 className="np-section-title">Role administration</h2>
          <p className="text-[13px] text-[#B8C4D6]">
            Only existing active principals in your institution are eligible.
            Exam/attempt-scoped grants become available with their owning
            modules.
          </p>
          <label className="np-label block">
            Principal ID
            <input
              aria-label="Principal ID"
              required
              value={principalId}
              onChange={(event) => {
                setPrincipalId(event.target.value);
                setAssignments([]);
              }}
              className="np-input mt-2"
            />
          </label>
          <label className="np-label block">
            Role
            <select
              aria-label="Role"
              value={role}
              onChange={(event) => setRole(event.target.value)}
              className="np-select mt-2"
            >
              {roles.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <div className="flex gap-3 flex-wrap">
            <button
              disabled={busy}
              className="np-btn np-btn-primary"
            >
              Grant role
            </button>
            <button
              type="button"
              disabled={busy || !principalId}
              onClick={() =>
                operate(async () =>
                  setAssignments(await listAssignments(principalId)),
                )
              }
              className="np-btn"
            >
              Load assignments
            </button>
          </div>
          {assignments.map((assignment) => (
            <div
              key={assignment.id}
              className="flex items-center justify-between p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[14px] text-[#F1F5F9]"
            >
              <span>
                {assignment.role} — {assignment.scope_type}
              </span>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  operate(async () => {
                    await revokeRole(assignment.id);
                    setAssignments(await listAssignments(principalId));
                  })
                }
                className="np-btn np-btn-danger py-1.5 px-3 text-[13px]"
              >
                Revoke {assignment.role}
              </button>
            </div>
          ))}
        </form>
      )}
      {notice && (
        <p role="alert" className="text-[14px] text-[#F1F5F9]">
          {notice}
        </p>
      )}
    </section>
  );
}
