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
    <section className="space-y-6 max-w-4xl">
      <div className="flex items-center gap-4">
        <Shield className="w-8 h-8 text-white/70" />
        <h1 className="text-2xl font-bold text-white tracking-wide">
          Institutional Access
        </h1>
      </div>
      <div className="glass-panel p-6 space-y-4">
        <p role="status" className="text-sm text-white/70">
          {messages[accessStatus] ?? messages.unavailable}
        </p>
        {authorization && (
          <>
            <p className="text-xs text-white/50 break-all">
              Principal: {authorization.principal.id}
            </p>
            <p className="text-xs text-white/50 break-all">
              Institution: {authorization.principal.institution_id}
            </p>
            <ul className="space-y-2 text-sm text-white/70">
              {authorization.assignments.map((assignment) => (
                <li key={assignment.id}>
                  {assignment.role} — {assignment.scope_type}
                </li>
              ))}
            </ul>
            {authorization.assignments.length === 0 && (
              <p className="text-sm text-white/60">
                No roles assigned. Protected modules are unavailable.
              </p>
            )}
          </>
        )}
        <button
          className="px-4 py-2 bg-white/10 text-white text-sm clip-chamfer"
          onClick={refreshAuthorization}
        >
          Refresh access
        </button>
      </div>
      {admin && (
        <form
          className="glass-panel p-6 space-y-4"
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
          <h2 className="text-lg text-white">Role administration</h2>
          <p className="text-xs text-white/60">
            Only existing active principals in your institution are eligible.
            Exam/attempt-scoped grants become available with their owning
            modules.
          </p>
          <label className="block text-sm text-white/70">
            Principal ID
            <input
              aria-label="Principal ID"
              required
              value={principalId}
              onChange={(event) => {
                setPrincipalId(event.target.value);
                setAssignments([]);
              }}
              className="block w-full mt-2 bg-black/50 border border-white/20 p-3 text-white"
            />
          </label>
          <label className="block text-sm text-white/70">
            Role
            <select
              aria-label="Role"
              value={role}
              onChange={(event) => setRole(event.target.value)}
              className="block w-full mt-2 bg-black border border-white/20 p-3 text-white"
            >
              {roles.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <div className="flex gap-3">
            <button
              disabled={busy}
              className="px-4 py-2 bg-white text-black clip-chamfer"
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
              className="px-4 py-2 bg-white/10 text-white clip-chamfer"
            >
              Load assignments
            </button>
          </div>
          {assignments.map((assignment) => (
            <div
              key={assignment.id}
              className="flex items-center justify-between text-sm text-white/70"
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
                className="px-3 py-2 text-red-300"
              >
                Revoke {assignment.role}
              </button>
            </div>
          ))}
        </form>
      )}
      {notice && (
        <p role="alert" className="text-sm text-white/70">
          {notice}
        </p>
      )}
    </section>
  );
}
