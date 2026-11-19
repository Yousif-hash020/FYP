import React, { useCallback, useEffect, useState } from "react";
import {
  Calendar,
  CheckCircle,
  Clock,
  Copy,
  Edit2,
  Eye,
  KeyRound,
  Mail,
  Plus,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  User,
  UserCheck,
  UserX,
  X,
} from "lucide-react";
import {
  createInvigilator,
  getAssignedSessions,
  listInvigilators,
  reinviteInvigilator,
  setInvigilatorStatus,
  updateInvigilator,
} from "../../services/invigilatorService";
import { apiErrorMessage } from "../../services/httpClient";

const inputStyle =
  "bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono w-full focus:outline-none focus:border-white/60";

export default function AdminInvigilators() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Modals state
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createForm, setCreateForm] = useState({
    full_name: "",
    email: "",
    staff_number: "",
    department: "",
  });
  const [createResult, setCreateResult] = useState(null);
  const [creating, setCreating] = useState(false);

  const [editingItem, setEditingItem] = useState(null);
  const [editForm, setEditForm] = useState({
    full_name: "",
    department: "",
    staff_number: "",
  });
  const [updating, setUpdating] = useState(false);

  const [detailsItem, setDetailsItem] = useState(null);
  const [assignedSessions, setAssignedSessions] = useState([]);
  const [loadingSessions, setLoadingSessions] = useState(false);

  const [copiedToken, setCopiedToken] = useState(false);

  const fetchInvigilators = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const page = await listInvigilators(offset, 50, query);
      setItems(page.items);
      setTotal(page.total);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [offset, query]);

  useEffect(() => {
    fetchInvigilators();
  }, [fetchInvigilators]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setOffset(0);
    setQuery(search);
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError("");
    try {
      const res = await createInvigilator(createForm);
      setCreateResult(res);
      setSuccessMsg(`Invitation issued to ${res.profile.email}`);
      setCreateForm({ full_name: "", email: "", staff_number: "", department: "" });
      fetchInvigilators();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const handleReinvite = async (invigilatorId) => {
    setError("");
    setSuccessMsg("");
    try {
      const res = await reinviteInvigilator(invigilatorId);
      setSuccessMsg(`Fresh invitation token sent to ${res.profile.email}.`);
      if (res.invitation_token) {
        setCreateResult(res);
        setShowCreateModal(true);
      }
      fetchInvigilators();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const handleToggleStatus = async (item) => {
    const newStatus = item.status === "ACTIVE" ? "DISABLED" : "ACTIVE";
    setError("");
    setSuccessMsg("");
    try {
      await setInvigilatorStatus(item.id, newStatus);
      setSuccessMsg(`Invigilator ${item.full_name} status updated to ${newStatus}.`);
      fetchInvigilators();
    } catch (err) {
      setError(apiErrorMessage(err));
    }
  };

  const openEditModal = (item) => {
    setEditingItem(item);
    setEditForm({
      full_name: item.full_name,
      department: item.department || "",
      staff_number: item.staff_number,
    });
  };

  const handleUpdate = async (e) => {
    e.preventDefault();
    if (!editingItem) return;
    setUpdating(true);
    setError("");
    try {
      await updateInvigilator(editingItem.id, editForm);
      setSuccessMsg(`Invigilator profile updated successfully.`);
      setEditingItem(null);
      fetchInvigilators();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setUpdating(false);
    }
  };

  const openDetailsModal = async (item) => {
    setDetailsItem(item);
    setAssignedSessions([]);
    setLoadingSessions(true);
    try {
      const sessions = await getAssignedSessions(item.id);
      setAssignedSessions(sessions);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoadingSessions(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopiedToken(true);
    setTimeout(() => setCopiedToken(false), 2500);
  };

  const statusBadge = (status) => {
    switch (status) {
      case "ACTIVE":
        return (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <CheckCircle className="w-3 h-3" /> Active
          </span>
        );
      case "INVITED":
        return (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-amber-500/10 border border-amber-500/30 text-amber-400">
            <Mail className="w-3 h-3" /> Invited
          </span>
        );
      case "PENDING_ACTIVATION":
        return (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-blue-500/10 border border-blue-500/30 text-blue-400">
            <Clock className="w-3 h-3" /> Pending
          </span>
        );
      case "DISABLED":
      case "SUSPENDED":
        return (
          <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-red-500/10 border border-red-500/30 text-red-400">
            <ShieldAlert className="w-3 h-3" /> Disabled
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono uppercase bg-white/10 text-white/60">
            {status}
          </span>
        );
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Title & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1
            className="text-2xl font-bold tracking-widest uppercase text-white flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <ShieldCheck className="w-6 h-6 text-white/70" />
            Invigilator Account Management
          </h1>
          <p className="text-xs text-white/50 tracking-[0.2em] uppercase mt-1">
            Institutional Proctor Onboarding, Security Lifecycle & Assignment Control
          </p>
        </div>

        <button
          onClick={() => {
            setCreateResult(null);
            setShowCreateModal(true);
          }}
          className="glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white flex items-center gap-2 hover:bg-white/10 self-start sm:self-auto"
        >
          <Plus className="w-4 h-4" />
          Invite Invigilator
        </button>
      </div>

      {/* Alert Banners */}
      {error && (
        <div className="p-3 bg-red-950/40 border border-red-500/30 text-red-300 text-xs font-mono flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
      {successMsg && (
        <div className="p-3 bg-emerald-950/40 border border-emerald-500/30 text-emerald-300 text-xs font-mono flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Search Toolbar */}
      <div className="glass-panel p-4 border-white/10 flex flex-col sm:flex-row items-center gap-3">
        <form onSubmit={handleSearchSubmit} className="flex-1 flex gap-2 w-full">
          <div className="relative flex-1">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-white/40" />
            <input
              type="text"
              placeholder="Search by name, email, staff number, department..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-black border border-white/20 pl-9 pr-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-white/60"
            />
          </div>
          <button
            type="submit"
            className="glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white hover:bg-white/10"
          >
            Filter
          </button>
        </form>

        <button
          onClick={fetchInvigilators}
          title="Refresh table"
          className="glass-button px-3 py-2 text-xs border border-white/20 text-white/70 hover:text-white"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* Directory Table */}
      <div className="glass-panel border-white/10 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-white/5 border-b border-white/10 text-[10px] uppercase tracking-wider text-white/50">
              <tr>
                <th className="p-3.5">Invigilator</th>
                <th className="p-3.5">Staff Number</th>
                <th className="p-3.5">Department</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Assigned Sessions</th>
                <th className="p-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-white/40 animate-pulse tracking-widest uppercase">
                    Loading invigilator records...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-white/40 tracking-widest uppercase">
                    No invigilators found in institutional directory.
                  </td>
                </tr>
              ) : (
                items.map((invig) => (
                  <tr key={invig.id} className="hover:bg-white/[0.02] transition-colors">
                    <td className="p-3.5">
                      <div className="font-semibold text-white">{invig.full_name}</div>
                      <div className="text-[11px] text-white/50 flex items-center gap-1.5 mt-0.5">
                        <Mail className="w-3 h-3" />
                        {invig.email}
                      </div>
                    </td>
                    <td className="p-3.5 text-white/80">{invig.staff_number}</td>
                    <td className="p-3.5 text-white/60">{invig.department || "General"}</td>
                    <td className="p-3.5">{statusBadge(invig.status)}</td>
                    <td className="p-3.5">
                      <button
                        onClick={() => openDetailsModal(invig)}
                        className="text-white hover:underline flex items-center gap-1.5"
                      >
                        <Calendar className="w-3 h-3 text-white/50" />
                        <span>{invig.assigned_sessions_count} session{invig.assigned_sessions_count !== 1 ? "s" : ""}</span>
                      </button>
                    </td>
                    <td className="p-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          onClick={() => openDetailsModal(invig)}
                          title="View Details & Sessions"
                          className="p-1.5 border border-white/10 hover:border-white/30 text-white/70 hover:text-white rounded"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => openEditModal(invig)}
                          title="Edit Profile"
                          className="p-1.5 border border-white/10 hover:border-white/30 text-white/70 hover:text-white rounded"
                        >
                          <Edit2 className="w-3.5 h-3.5" />
                        </button>
                        {invig.status !== "ACTIVE" && (
                          <button
                            onClick={() => handleReinvite(invig.id)}
                            title="Re-send Invitation Email"
                            className="p-1.5 border border-amber-500/30 text-amber-400 hover:bg-amber-500/10 rounded text-[10px] tracking-wider uppercase flex items-center gap-1"
                          >
                            <Mail className="w-3 h-3" />
                            Invite
                          </button>
                        )}
                        <button
                          onClick={() => handleToggleStatus(invig)}
                          title={invig.status === "ACTIVE" ? "Deactivate Account" : "Activate Account"}
                          className={`p-1.5 border rounded text-[10px] tracking-wider uppercase flex items-center gap-1 ${
                            invig.status === "ACTIVE"
                              ? "border-red-500/30 text-red-400 hover:bg-red-500/10"
                              : "border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/10"
                          }`}
                        >
                          {invig.status === "ACTIVE" ? (
                            <>
                              <UserX className="w-3 h-3" /> Disable
                            </>
                          ) : (
                            <>
                              <UserCheck className="w-3 h-3" /> Activate
                            </>
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Footer pagination */}
        <div className="p-3 bg-white/5 border-t border-white/10 flex items-center justify-between text-[11px] font-mono text-white/50">
          <span>Total Invigilators: {total}</span>
          <div className="flex gap-2">
            <button
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - 50))}
              className="px-2 py-1 border border-white/10 text-white disabled:opacity-30 rounded hover:border-white/30"
            >
              Previous
            </button>
            <button
              disabled={offset + 50 >= total}
              onClick={() => setOffset(offset + 50)}
              className="px-2 py-1 border border-white/10 text-white disabled:opacity-30 rounded hover:border-white/30"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* CREATE / INVITE MODAL */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="glass-panel border-white/20 w-full max-w-lg p-6 space-y-5 bg-black">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <h2 className="text-sm font-bold uppercase tracking-widest text-white flex items-center gap-2">
                <Mail className="w-4 h-4 text-white/70" />
                Invite Invigilator
              </h2>
              <button
                onClick={() => {
                  setShowCreateModal(false);
                  setCreateResult(null);
                }}
                className="text-white/40 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {createResult ? (
              <div className="space-y-4 py-2">
                <div className="p-4 bg-emerald-950/30 border border-emerald-500/30 rounded space-y-2">
                  <div className="flex items-center gap-2 text-emerald-400 font-semibold text-xs uppercase tracking-wider">
                    <CheckCircle className="w-4 h-4" />
                    Invitation Dispatched
                  </div>
                  <p className="text-xs text-white/70 font-mono">
                    {createResult.message}
                  </p>
                </div>

                {createResult.invitation_token && (
                  <div className="space-y-2">
                    <label className="text-[10px] uppercase font-bold tracking-widest text-white/50 block">
                      Activation URL (Development / Direct Onboarding)
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        readOnly
                        value={`${window.location.origin}/accept-invitation?token=${createResult.invitation_token}`}
                        className="bg-black/60 border border-white/20 p-2 text-xs font-mono text-white/80 flex-1 truncate"
                      />
                      <button
                        onClick={() =>
                          copyToClipboard(
                            `${window.location.origin}/accept-invitation?token=${createResult.invitation_token}`
                          )
                        }
                        className="glass-button px-3 py-2 text-xs border border-white/20 text-white flex items-center gap-1.5"
                      >
                        <Copy className="w-3.5 h-3.5" />
                        {copiedToken ? "Copied" : "Copy"}
                      </button>
                    </div>
                  </div>
                )}

                <div className="pt-2">
                  <button
                    onClick={() => {
                      setShowCreateModal(false);
                      setCreateResult(null);
                    }}
                    className="w-full glass-button py-2 text-xs uppercase tracking-widest border border-white/20 text-white"
                  >
                    Done
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleCreate} className="space-y-4">
                <div className="space-y-1">
                  <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                    Full Legal Name *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Dr. Ayesha Siddiqui"
                    value={createForm.full_name}
                    onChange={(e) => setCreateForm({ ...createForm, full_name: e.target.value })}
                    className={inputStyle}
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                    Institutional Email Address *
                  </label>
                  <input
                    type="email"
                    required
                    placeholder="invigilator@university.edu"
                    value={createForm.email}
                    onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                    className={inputStyle}
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                      Staff ID / Number *
                    </label>
                    <input
                      type="text"
                      required
                      placeholder="STF-2026-001"
                      value={createForm.staff_number}
                      onChange={(e) => setCreateForm({ ...createForm, staff_number: e.target.value })}
                      className={inputStyle}
                    />
                  </div>

                  <div className="space-y-1">
                    <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                      Department
                    </label>
                    <input
                      type="text"
                      placeholder="Computer Science"
                      value={createForm.department}
                      onChange={(e) => setCreateForm({ ...createForm, department: e.target.value })}
                      className={inputStyle}
                    />
                  </div>
                </div>

                <p className="text-[10px] text-white/40 font-mono leading-relaxed">
                  An email invitation containing a cryptographically secure 24-hour single-use token will be issued. The invigilator will configure their password upon accepting.
                </p>

                <div className="flex justify-end gap-3 pt-3 border-t border-white/10">
                  <button
                    type="button"
                    onClick={() => setShowCreateModal(false)}
                    className="glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white/70"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={creating}
                    className="glass-button px-5 py-2 text-xs uppercase tracking-widest border border-white/20 bg-white text-black font-semibold hover:bg-white/90 disabled:opacity-50"
                  >
                    {creating ? "Issuing..." : "Send Invitation"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* EDIT MODAL */}
      {editingItem && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="glass-panel border-white/20 w-full max-w-md p-6 space-y-5 bg-black">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <h2 className="text-sm font-bold uppercase tracking-widest text-white flex items-center gap-2">
                <Edit2 className="w-4 h-4 text-white/70" />
                Edit Invigilator Profile
              </h2>
              <button onClick={() => setEditingItem(null)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleUpdate} className="space-y-4">
              <div className="space-y-1">
                <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                  Email (Immutable)
                </label>
                <input
                  type="text"
                  disabled
                  value={editingItem.email}
                  className="bg-black/50 border border-white/10 px-3 py-2 text-xs font-mono text-white/40 w-full cursor-not-allowed"
                />
              </div>

              <div className="space-y-1">
                <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  className={inputStyle}
                />
              </div>

              <div className="space-y-1">
                <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                  Staff Number
                </label>
                <input
                  type="text"
                  required
                  value={editForm.staff_number}
                  onChange={(e) => setEditForm({ ...editForm, staff_number: e.target.value })}
                  className={inputStyle}
                />
              </div>

              <div className="space-y-1">
                <label className="text-[10px] uppercase font-bold tracking-widest text-white/60 block">
                  Department
                </label>
                <input
                  type="text"
                  value={editForm.department}
                  onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                  className={inputStyle}
                />
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setEditingItem(null)}
                  className="glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white/70"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={updating}
                  className="glass-button px-5 py-2 text-xs uppercase tracking-widest border border-white/20 bg-white text-black font-semibold hover:bg-white/90 disabled:opacity-50"
                >
                  {updating ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DETAILS & ASSIGNED SESSIONS MODAL */}
      {detailsItem && (
        <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="glass-panel border-white/20 w-full max-w-2xl p-6 space-y-5 bg-black max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div>
                <h2 className="text-sm font-bold uppercase tracking-widest text-white flex items-center gap-2">
                  <User className="w-4 h-4 text-white/70" />
                  {detailsItem.full_name}
                </h2>
                <p className="text-xs text-white/50 font-mono mt-0.5">
                  {detailsItem.email} • Staff ID: {detailsItem.staff_number} • Dept: {detailsItem.department || "General"}
                </p>
              </div>
              <button onClick={() => setDetailsItem(null)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs uppercase font-bold tracking-widest text-white/70 flex items-center gap-2">
                  <Calendar className="w-3.5 h-3.5 text-white/50" />
                  Assigned Examination Sessions ({assignedSessions.length})
                </h3>
                {statusBadge(detailsItem.status)}
              </div>

              {loadingSessions ? (
                <div className="p-8 text-center text-xs text-white/40 font-mono uppercase tracking-widest animate-pulse">
                  Querying assigned sessions...
                </div>
              ) : assignedSessions.length === 0 ? (
                <div className="p-8 text-center border border-white/10 rounded bg-white/[0.01]">
                  <p className="text-xs text-white/50 font-mono">
                    No examination sessions currently assigned to this invigilator.
                  </p>
                </div>
              ) : (
                <div className="space-y-2">
                  {assignedSessions.map((sess) => (
                    <div
                      key={sess.id}
                      className="p-3 bg-white/5 border border-white/10 rounded flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 font-mono text-xs"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-white">{sess.session_code}</span>
                          <span className="text-[10px] px-1.5 py-0.2 rounded uppercase bg-white/10 text-white/60">
                            {sess.type}
                          </span>
                          <span className="text-[10px] text-white/40">
                            {sess.course_code}
                          </span>
                        </div>
                        <div className="text-white/70 text-[11px]">{sess.exam_title || sess.title}</div>
                        {sess.student_name && (
                          <div className="text-white/40 text-[10px]">
                            Student: {sess.student_name} ({sess.student_number})
                          </div>
                        )}
                      </div>

                      <div className="text-right text-[11px] text-white/50 space-y-0.5">
                        <div className="flex items-center gap-1 sm:justify-end">
                          <Clock className="w-3 h-3 text-white/40" />
                          <span>{sess.duration_minutes} mins</span>
                        </div>
                        <div className="text-[10px] uppercase text-white/40">
                          Status: {sess.status}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-end pt-3 border-t border-white/10">
              <button
                onClick={() => setDetailsItem(null)}
                className="glass-button px-5 py-2 text-xs uppercase tracking-widest border border-white/20 text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
