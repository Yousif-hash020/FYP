import React, { useCallback, useEffect, useState } from "react";
import {
  Calendar,
  CheckCircle,
  Clock,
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
} from "lucide-react";
import { ViewportModal } from "../../components/ui/ViewportOverlay";
import {
  createInvigilator,
  getAssignedSessions,
  listInvigilators,
  setInvigilatorStatus,
  updateInvigilator,
} from "../../services/invigilatorService";
import { apiErrorMessage } from "../../services/httpClient";

const inputStyle = "np-input";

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
    password: "",
    confirm_password: "",
  });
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
    setError("");
    if (!createForm.password || createForm.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (createForm.password !== createForm.confirm_password) {
      setError("Password and Confirm Password do not match.");
      return;
    }
    setCreating(true);
    try {
      const res = await createInvigilator({
        full_name: createForm.full_name.trim(),
        email: createForm.email.trim(),
        staff_number: createForm.staff_number.trim() || undefined,
        department: createForm.department.trim() || undefined,
        password: createForm.password,
      });
      setSuccessMsg(`Invigilator account for ${res.profile.email} created successfully. They can now log in immediately.`);
      setShowCreateModal(false);
      setCreateForm({
        full_name: "",
        email: "",
        staff_number: "",
        department: "",
        password: "",
        confirm_password: "",
      });
      fetchInvigilators();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCreating(false);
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

  const statusBadge = (status) => {
    switch (status) {
      case "ACTIVE":
        return (
          <span className="np-badge np-badge-success">
            <CheckCircle className="w-3.5 h-3.5" /> Active
          </span>
        );
      case "INVITED":
        return (
          <span className="np-badge np-badge-warning">
            <Mail className="w-3.5 h-3.5" /> Invited
          </span>
        );
      case "PENDING_ACTIVATION":
        return (
          <span className="np-badge np-badge-info">
            <Clock className="w-3.5 h-3.5" /> Pending
          </span>
        );
      case "DISABLED":
      case "SUSPENDED":
        return (
          <span className="np-badge np-badge-error">
            <ShieldAlert className="w-3.5 h-3.5" /> Disabled
          </span>
        );
      default:
        return (
          <span className="np-badge np-badge-neutral">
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
          <h1 className="np-page-title flex items-center gap-3">
            <ShieldCheck className="w-7 h-7 text-[#60A5FA]" />
            Invigilator Account Management
          </h1>
          <p className="text-sm text-[#B8C4D6] mt-1">
            Institutional proctor onboarding, security lifecycle &amp; assignment control
          </p>
        </div>

        <button
          onClick={() => {
            setShowCreateModal(true);
          }}
          className="np-btn np-btn-primary font-semibold self-start sm:self-auto"
        >
          <Plus className="w-4 h-4" />
          Add Invigilator Account
        </button>
      </div>

      {/* Alert Banners */}
      {error && (
        <div className="p-3.5 rounded-xl bg-[#F87171]/15 border border-[#F87171]/45 text-[#F87171] text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")} className="hover:text-[#F1F5F9]">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
      {successMsg && (
        <div className="p-3.5 rounded-xl bg-[#34D399]/15 border border-[#34D399]/45 text-[#34D399] text-sm flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")} className="hover:text-[#F1F5F9]">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Search Toolbar */}
      <div className="np-card p-4 flex flex-col sm:flex-row items-center gap-3">
        <form onSubmit={handleSearchSubmit} className="flex-1 flex gap-2.5 w-full">
          <div className="relative flex-1">
            <Search className="w-4 h-4 absolute left-3.5 top-3.5 text-[#94A3B8]" />
            <input
              type="text"
              placeholder="Search by name, email, staff number, department..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="np-input pl-10"
            />
          </div>
          <button
            type="submit"
            className="np-btn np-btn-secondary np-btn-lg"
          >
            Filter
          </button>
        </form>

        <button
          onClick={fetchInvigilators}
          title="Refresh table"
          className="np-btn np-btn-secondary np-btn-lg"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* Directory Table */}
      <div className="np-table-wrap">
        <table className="np-table">
          <thead>
            <tr>
              <th>Invigilator</th>
              <th>Staff Number</th>
              <th>Department</th>
              <th>Status</th>
              <th>Assigned Sessions</th>
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} className="p-10 text-center text-[#94A3B8] animate-pulse">
                  Loading invigilator records...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={6} className="p-10 text-center text-[#94A3B8]">
                  No invigilators found in institutional directory.
                </td>
              </tr>
            ) : (
              items.map((invig) => (
                <tr key={invig.id}>
                  <td>
                    <div className="font-semibold text-[#F1F5F9]">{invig.full_name}</div>
                    <div className="text-[13px] text-[#94A3B8] flex items-center gap-1.5 mt-0.5">
                      <Mail className="w-3.5 h-3.5" />
                      {invig.email}
                    </div>
                  </td>
                  <td className="font-mono text-[#F1F5F9]">{invig.staff_number}</td>
                  <td className="text-[#B8C4D6]">{invig.department || "General"}</td>
                  <td>{statusBadge(invig.status)}</td>
                  <td>
                    <button
                      onClick={() => openDetailsModal(invig)}
                      className="text-[#60A5FA] hover:text-[#93C5FD] font-medium flex items-center gap-1.5"
                    >
                      <Calendar className="w-4 h-4" />
                      <span>{invig.assigned_sessions_count} session{invig.assigned_sessions_count !== 1 ? "s" : ""}</span>
                    </button>
                  </td>
                  <td className="text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        onClick={() => openDetailsModal(invig)}
                        title="View Details & Sessions"
                        className="p-2 border border-[#303D52] bg-[#101625] hover:bg-[#202C42] text-[#B8C4D6] hover:text-[#F1F5F9] rounded-lg"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => openEditModal(invig)}
                        title="Edit Profile"
                        className="p-2 border border-[#303D52] bg-[#101625] hover:bg-[#202C42] text-[#B8C4D6] hover:text-[#F1F5F9] rounded-lg"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleToggleStatus(invig)}
                        title={invig.status === "ACTIVE" ? "Deactivate Account" : "Activate Account"}
                        className={`np-btn np-btn-sm ${
                          invig.status === "ACTIVE"
                            ? "np-btn-danger"
                            : "bg-[#34D399]/15 border border-[#34D399]/45 text-[#34D399] hover:bg-[#34D399]/25"
                        }`}
                      >
                        {invig.status === "ACTIVE" ? (
                          <>
                            <UserX className="w-3.5 h-3.5" /> Disable
                          </>
                        ) : (
                          <>
                            <UserCheck className="w-3.5 h-3.5" /> Activate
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

        {/* Footer pagination */}
        <div className="p-4 bg-[#101625] border-t border-[#303D52] flex items-center justify-between text-[13px] text-[#B8C4D6]">
          <span>Total Invigilators: <strong className="text-[#F1F5F9]">{total}</strong></span>
          <div className="flex gap-2">
            <button
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - 50))}
              className="np-btn np-btn-sm np-btn-secondary"
            >
              Previous
            </button>
            <button
              disabled={offset + 50 >= total}
              onClick={() => setOffset(offset + 50)}
              className="np-btn np-btn-sm np-btn-secondary"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* CREATE INVIGILATOR ACCOUNT MODAL */}
      {showCreateModal && (
        <ViewportModal
          title="Add Invigilator Account"
          ariaLabel="Add Invigilator Account"
          closeLabel="Close add invigilator modal"
          icon={<UserCheck className="w-5 h-5 text-[#34D399]" />}
          maxWidthClass="max-w-lg"
          onClose={() => setShowCreateModal(false)}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                onClick={requestClose}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="submit"
                form="admin-create-invigilator-form"
                disabled={creating}
                className="np-btn bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
              >
                {creating && <RefreshCw className="w-4 h-4 animate-spin" />}
                {creating ? "Creating Account..." : "Create Account"}
              </button>
            </>
          )}
        >
            <form id="admin-create-invigilator-form" onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="np-label">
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

              <div>
                <label className="np-label">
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

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label className="np-label">
                    Staff ID / Number
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. STF-2026-005 (auto if blank)"
                    value={createForm.staff_number}
                    onChange={(e) => setCreateForm({ ...createForm, staff_number: e.target.value })}
                    className={inputStyle}
                  />
                </div>

                <div>
                  <label className="np-label">
                    Department
                  </label>
                  <input
                    type="text"
                    placeholder="e.g. Computer Science"
                    value={createForm.department}
                    onChange={(e) => setCreateForm({ ...createForm, department: e.target.value })}
                    className={inputStyle}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 pt-2 border-t border-[#303D52]">
                <div>
                  <label className="np-label">
                    Initial Password *
                  </label>
                  <input
                    type="password"
                    required
                    placeholder="At least 8 characters"
                    value={createForm.password}
                    onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                    className={inputStyle}
                  />
                </div>

                <div>
                  <label className="np-label">
                    Confirm Password *
                  </label>
                  <input
                    type="password"
                    required
                    placeholder="Repeat password"
                    value={createForm.confirm_password}
                    onChange={(e) => setCreateForm({ ...createForm, confirm_password: e.target.value })}
                    className={inputStyle}
                  />
                </div>
              </div>

              <p className="text-[13px] text-[#94A3B8] leading-relaxed">
                Directly provisions an active invigilator account with assigned institutional authority. The invigilator will be able to log in immediately with these credentials.
              </p>
            </form>
        </ViewportModal>
      )}

      {/* EDIT MODAL */}
      {editingItem && (
        <ViewportModal
          title="Edit Invigilator Profile"
          ariaLabel="Edit Invigilator Profile"
          closeLabel="Close edit invigilator modal"
          icon={<Edit2 className="w-5 h-5 text-[#60A5FA]" />}
          maxWidthClass="max-w-md"
          onClose={() => setEditingItem(null)}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                onClick={requestClose}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="submit"
                form="admin-edit-invigilator-form"
                disabled={updating}
                className="np-btn np-btn-primary font-semibold"
              >
                {updating ? "Saving..." : "Save Changes"}
              </button>
            </>
          )}
        >
            <form id="admin-edit-invigilator-form" onSubmit={handleUpdate} className="space-y-4">
              <div>
                <label className="np-label">
                  Email (Immutable)
                </label>
                <input
                  type="text"
                  disabled
                  value={editingItem.email}
                  className="np-input"
                />
              </div>

              <div>
                <label className="np-label">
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

              <div>
                <label className="np-label">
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

              <div>
                <label className="np-label">
                  Department
                </label>
                <input
                  type="text"
                  value={editForm.department}
                  onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                  className={inputStyle}
                />
              </div>
            </form>
        </ViewportModal>
      )}

      {/* DETAILS & ASSIGNED SESSIONS MODAL */}
      {detailsItem && (
        <ViewportModal
          title={detailsItem.full_name}
          subtitle={`${detailsItem.email} • Staff ID: ${detailsItem.staff_number} • Dept: ${detailsItem.department || "General"}`}
          ariaLabel={`Invigilator details for ${detailsItem.full_name}`}
          closeLabel="Close invigilator details modal"
          icon={<User className="w-5 h-5 text-[#60A5FA]" />}
          maxWidthClass="max-w-2xl"
          onClose={() => setDetailsItem(null)}
          footer={({ requestClose }) => (
            <button
              type="button"
              onClick={requestClose}
              className="np-btn np-btn-secondary"
            >
              Close
            </button>
          )}
        >
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="np-card-title flex items-center gap-2">
                  <Calendar className="w-4 h-4 text-[#60A5FA]" />
                  Assigned Examination Sessions ({assignedSessions.length})
                </h3>
                {statusBadge(detailsItem.status)}
              </div>

              {loadingSessions ? (
                <div className="p-8 text-center text-sm text-[#94A3B8] animate-pulse">
                  Querying assigned sessions...
                </div>
              ) : assignedSessions.length === 0 ? (
                <div className="p-8 text-center border border-[#303D52] rounded-lg bg-[#101625]">
                  <p className="text-sm text-[#B8C4D6]">
                    No examination sessions currently assigned to this invigilator.
                  </p>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {assignedSessions.map((sess) => (
                    <div
                      key={sess.id}
                      className="p-3.5 bg-[#101625] border border-[#303D52] rounded-lg flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-sm"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono font-semibold text-[#F1F5F9]">{sess.session_code}</span>
                          <span className="np-badge np-badge-neutral">
                            {sess.type}
                          </span>
                          <span className="text-[13px] text-[#94A3B8]">
                            {sess.course_code}
                          </span>
                        </div>
                        <div className="text-[#F1F5F9]">{sess.exam_title || sess.title}</div>
                        {sess.student_name && (
                          <div className="text-[#B8C4D6] text-[13px]">
                            Student: {sess.student_name} ({sess.student_number})
                          </div>
                        )}
                      </div>

                      <div className="sm:text-right text-[13px] text-[#B8C4D6] space-y-1">
                        <div className="flex items-center gap-1.5 sm:justify-end">
                          <Clock className="w-3.5 h-3.5 text-[#94A3B8]" />
                          <span>{sess.duration_minutes} mins</span>
                        </div>
                        <div className="text-xs font-semibold text-[#94A3B8]">
                          Status: <span className="text-[#F1F5F9]">{sess.status}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
        </ViewportModal>
      )}
    </div>
  );
}
