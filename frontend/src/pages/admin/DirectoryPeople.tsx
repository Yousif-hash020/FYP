import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Search,
  Plus,
  Pencil,
  Archive,
  Accessibility,
  Camera,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import { ViewportModal } from "../../components/ui/ViewportOverlay";
import { apiErrorMessage } from "../../services/httpClient";
import {
  archivePerson,
  createPerson,
  getSupport,
  importPeople,
  listPeople,
  setSupport,
  updatePerson,
  type Person,
  type PersonKind,
  type Support,
} from "../../services/directoryService";
import {
  enrollStudentFace,
  getStudentFaceStatus,
  type StudentFaceProfileStatus,
} from "../../services/groupSessionService";

const inputStyle = "np-input";
const buttonStyle = "np-btn";
const blank = { display_name: "", reference: "", external_subject: "" };

export default function DirectoryPeople({ kind }: { kind: PersonKind }) {
  const [items, setItems] = useState<Person[]>([]);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [formTrigger, setFormTrigger] = useState<HTMLElement | null>(null);
  const [editing, setEditing] = useState<Person | null>(null);
  const [form, setForm] = useState(blank);
  const [support, setSupportState] = useState<Support | null>(null);
  const [supportTrigger, setSupportTrigger] = useState<HTMLElement | null>(null);
  const [csv, setCsv] = useState("");
  const [importResult, setImportResult] = useState("");
  const importKey = useRef<string | null>(null);
  const requestGeneration = useRef(0);

  // Student Face Enrollment Modal State (NP-BUG-13)
  const [faceModalPerson, setFaceModalPerson] = useState<Person | null>(null);
  const [faceModalTrigger, setFaceModalTrigger] = useState<HTMLElement | null>(null);
  const [faceImageBase64, setFaceImageBase64] = useState<string>("");
  const [faceImagePreview, setFaceImagePreview] = useState<string>("");
  const [enrollingFace, setEnrollingFace] = useState<boolean>(false);
  const [enrollSuccessMsg, setEnrollSuccessMsg] = useState<string>("");
  const [enrollErrorMsg, setEnrollErrorMsg] = useState<string>("");
  const [faceProfileStatus, setFaceProfileStatus] = useState<StudentFaceProfileStatus | null>(null);

  const openFaceEnrollment = async (person: Person) => {
    setFaceModalPerson(person);
    setFaceImageBase64("");
    setFaceImagePreview("");
    setEnrollSuccessMsg("");
    setEnrollErrorMsg("");
    setFaceProfileStatus(null);
    try {
      const status = await getStudentFaceStatus(person.reference || person.id);
      setFaceProfileStatus(status);
    } catch {
      // Ignored if student record not yet enrolled
    }
  };

  const handlePhotoSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    setEnrollSuccessMsg("");
    setEnrollErrorMsg("");
    const file = e.target.files?.[0];
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setEnrollErrorMsg("Invalid format. Please select a JPEG or PNG image.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const b64 = reader.result as string;
      setFaceImageBase64(b64);
      setFaceImagePreview(b64);
    };
    reader.readAsDataURL(file);
  };

  const handleEnrollFaceSubmit = async () => {
    if (!faceModalPerson || !faceImageBase64) return;
    try {
      setEnrollingFace(true);
      setEnrollErrorMsg("");
      setEnrollSuccessMsg("");
      const res = await enrollStudentFace(
        faceModalPerson.reference || faceModalPerson.id,
        faceImageBase64
      );
      setEnrollSuccessMsg(
        `Face enrolled successfully! Quality Score: ${(res.face_quality * 100).toFixed(1)}%. Template registered into active proctoring AI memory.`
      );
      setFaceProfileStatus({
        enrolled: true,
        student_id: res.student_id,
        student_number: res.student_number,
        student_name: res.student_name,
        enrolled_at: new Date().toISOString(),
      });
    } catch (err: any) {
      setEnrollErrorMsg(apiErrorMessage(err));
    } finally {
      setEnrollingFace(false);
    }
  };
  const title =
    kind === "student" ? "Student Management" : "Staff / Invigilator Directory";
  const refresh = useCallback(async () => {
    const generation = ++requestGeneration.current;
    setLoading(true);
    setError("");
    setItems([]);
    try {
      const page = await listPeople(kind, query, offset);
      if (generation === requestGeneration.current) setItems(page.items);
    } catch (err) {
      if (generation === requestGeneration.current)
        setError(apiErrorMessage(err));
    } finally {
      if (generation === requestGeneration.current) setLoading(false);
    }
  }, [kind, query, offset]);
  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search);
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);
  useEffect(() => {
    void refresh();
    return () => {
      requestGeneration.current++;
    };
  }, [refresh]);
  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
      await refresh();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  function edit(person: Person | null, triggerEl?: HTMLElement | null) {
    setFormTrigger(triggerEl ?? null);
    setEditing(person);
    setForm(
      person
        ? {
            display_name: person.display_name,
            reference: person.reference,
            external_subject: "",
          }
        : blank,
    );
    setShowForm(true);
  }
  return (
    <div className="space-y-6 flex flex-col w-full">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="np-page-title flex items-center gap-3">
            <Users className="w-7 h-7 text-[#60A5FA]" />
            {title}
          </h1>
          <p className="text-[14px] text-[#B8C4D6] mt-1.5">
            Institution-scoped records. Profiles do not grant roles. No
            passwords are collected.
          </p>
        </div>
        <button
          disabled={busy}
          onClick={(e) => edit(null, e.currentTarget)}
          className="np-btn np-btn-primary"
        >
          <Plus className="w-4 h-4 inline mr-1.5" />
          New {kind === "student" ? "Student" : "Staff"}
        </button>
      </div>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/35 bg-red-500/10 p-3.5 text-[14px] text-[#F87171]"
        >
          {error}
        </p>
      )}
      <div className="np-card p-4 flex gap-3 flex-wrap items-center">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="w-4 h-4 text-[#94A3B8] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            aria-label="Search directory"
            className="np-input pl-10"
            placeholder="Search name or reference"
            maxLength={80}
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
          />
        </div>
        <button
          className={buttonStyle}
          onClick={() => void refresh()}
          disabled={busy}
        >
          Refresh
        </button>
        <Link
          className="text-[14px] font-medium text-[#60A5FA] hover:underline ml-auto"
          to="/app/access"
        >
          Role provisioning
        </Link>
      </div>
      {showForm && (
        <ViewportModal
          title={editing ? "Edit record" : "Create record"}
          ariaLabel={editing ? "Edit record" : "Create record"}
          closeLabel="Close record modal"
          maxWidthClass="max-w-lg"
          returnFocusTo={formTrigger}
          onClose={() => {
            setShowForm(false);
            setFormTrigger(null);
          }}
          footer={({ requestClose }) => (
            <>
              <button
                className={buttonStyle}
                type="button"
                disabled={busy}
                onClick={requestClose}
              >
                Cancel
              </button>
              <button
                className="np-btn np-btn-primary"
                disabled={busy}
                type="submit"
                form="directory-person-form"
              >
                Save record
              </button>
            </>
          )}
        >
          <form
            id="directory-person-form"
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              void act(async () => {
                if (editing)
                  await updatePerson(editing.id, {
                    display_name: form.display_name,
                    reference: form.reference,
                    expected_revision: editing.revision,
                  });
                else await createPerson({ ...form, kind });
                setShowForm(false);
                setFormTrigger(null);
                setForm(blank);
              });
            }}
          >
            <label className="np-label block">
              Display name
              <input
                required
                maxLength={120}
                className={inputStyle + " mt-1.5"}
                value={form.display_name}
                onChange={(e) =>
                  setForm({ ...form, display_name: e.target.value })
                }
              />
            </label>
            <label className="np-label block">
              Student / staff reference
              <input
                required
                maxLength={32}
                pattern="[A-Z0-9][A-Z0-9_-]*"
                className={inputStyle + " mt-1.5"}
                value={form.reference}
                onChange={(e) => setForm({ ...form, reference: e.target.value })}
              />
            </label>
            {!editing && (
              <label className="np-label block">
                Approved IdP subject
                <input
                  required
                  maxLength={255}
                  aria-label="Approved IdP subject"
                  aria-describedby="directory-subject-help"
                  className={inputStyle + " mt-1.5"}
                  value={form.external_subject}
                  onChange={(e) =>
                    setForm({ ...form, external_subject: e.target.value })
                  }
                />
                <span
                  id="directory-subject-help"
                  className="text-[13px] font-normal text-[#94A3B8] mt-1.5 block"
                >
                  Use synthetic IdP subjects in development. Issuer is derived
                  from your signed-in session.
                </span>
              </label>
            )}
          </form>
        </ViewportModal>
      )}
      <section
        className="np-card p-6 space-y-4"
        aria-label="Directory records"
      >
        <div className="flex items-center justify-between gap-2">
          <h2 className="np-section-title">
            Registered {kind === "student" ? "Students" : "Staff"} ({items.length} records shown)
          </h2>
        </div>
        {loading && (
          <p role="status" className="text-[14px] text-[#94A3B8]">
            Loading directory…
          </p>
        )}
        {!loading && !items.length && !error && (
          <p className="text-[14px] text-[#94A3B8]">No records found</p>
        )}
        <div className="space-y-3">
          {items.map((person) => (
            <div
              key={person.id}
              role="row"
              data-testid={kind === "student" ? "student-row" : "staff-row"}
              className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-lg border border-[#303D52] bg-[#101625] hover:bg-[#202C42]/60 transition-colors"
            >
              <div className="min-w-0 space-y-1">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <p className="text-[15px] font-semibold text-[#F1F5F9]">
                    {person.display_name}
                  </p>
                  <span
                    className={`np-badge ${
                      person.status === "active"
                        ? "np-badge-success"
                        : "np-badge-neutral"
                    }`}
                  >
                    {person.status}
                  </span>
                </div>
                <p className="text-[13px] text-[#B8C4D6]">
                  Reference:{" "}
                  <span className="font-mono text-[#F1F5F9]">
                    {person.reference}
                  </span>
                </p>
                <p className="text-[12px] text-[#94A3B8] break-all">
                  Internal ID: <span className="font-mono">{person.id}</span>
                </p>
              </div>
              <div className="flex gap-2 shrink-0 flex-wrap">
                <button
                  aria-label={`Edit ${person.display_name}`}
                  className={buttonStyle}
                  disabled={busy || person.status !== "active"}
                  onClick={(e) => edit(person, e.currentTarget)}
                  title="Edit record"
                >
                  <Pencil className="w-4 h-4" />
                </button>
                <button
                  aria-label={`Archive ${person.display_name}`}
                  className={buttonStyle}
                  disabled={busy || person.status !== "active"}
                  title="Archive record"
                  onClick={() => {
                    if (
                      window.confirm(
                        "Archive this record and disable institutional access? This is not permanent data erasure.",
                      )
                    )
                      void act(() => archivePerson(person));
                  }}
                >
                  <Archive className="w-4 h-4" />
                </button>
                {kind === "student" && (
                  <>
                    <button
                      aria-label={`Enroll Face for ${person.display_name}`}
                      className="np-btn border-emerald-400/35 bg-emerald-500/12 text-[#34D399] hover:bg-emerald-500/20 flex items-center gap-1.5"
                      disabled={busy || person.status !== "active"}
                      onClick={(e) => {
                        setFaceModalTrigger(e.currentTarget);
                        void openFaceEnrollment(person);
                      }}
                      title="Student Face Biometric Enrollment"
                    >
                      <Camera className="w-4 h-4 text-[#34D399]" />
                      <span className="hidden sm:inline">Face Enrollment</span>
                    </button>
                    <button
                      aria-label={`Support ${person.display_name}`}
                      className={buttonStyle}
                      disabled={busy || person.status !== "active"}
                      title="Support preferences"
                      onClick={(e) => {
                        const trigger = e.currentTarget;
                        void act(async () => {
                          setSupportTrigger(trigger);
                          setSupportState(await getSupport(person.id));
                        });
                      }}
                    >
                      <Accessibility className="w-4 h-4" />
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
        <div className="flex gap-3 items-center pt-2">
          <button
            className={buttonStyle}
            disabled={loading || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            Previous
          </button>
          <span className="text-[13px] text-[#94A3B8]">
            Page {offset / 20 + 1}
          </span>
          <button
            className={buttonStyle}
            disabled={loading || items.length < 20 || offset >= 10000}
            onClick={() => setOffset(offset + 20)}
          >
            Next
          </button>
        </div>
      </section>
      {support && (
        <ViewportModal
          title="Restricted support preferences"
          ariaLabel="Restricted support preferences"
          closeLabel="Close support preferences"
          icon={<Accessibility className="w-5 h-5 text-[#60A5FA]" />}
          maxWidthClass="max-w-md"
          returnFocusTo={supportTrigger}
          onClose={() => {
            setSupportState(null);
            setSupportTrigger(null);
          }}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                className={buttonStyle}
                onClick={requestClose}
                disabled={busy}
              >
                Close
              </button>
              <button
                type="button"
                className="np-btn np-btn-primary"
                disabled={busy}
                onClick={() =>
                  void act(async () => {
                    setSupportState(await setSupport(support));
                  })
                }
              >
                Save support
              </button>
            </>
          )}
        >
          <section className="space-y-4" aria-label="Restricted support preferences">
            <p className="text-[13px] text-[#B8C4D6]">
              No diagnoses or medical notes. Access and changes are audited.
            </p>
            <label className="text-[14px] text-[#F1F5F9] flex items-center gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="w-4 h-4 accent-[#2563EB]"
                checked={support.requires_support}
                onChange={(e) =>
                  setSupportState({
                    ...support,
                    requires_support: e.target.checked,
                  })
                }
              />
              Requires support
            </label>
            <label className="text-[14px] text-[#F1F5F9] flex items-center gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="w-4 h-4 accent-[#2563EB]"
                checked={support.supervised_alternative}
                onChange={(e) =>
                  setSupportState({
                    ...support,
                    supervised_alternative: e.target.checked,
                  })
                }
              />
              Supervised alternative
            </label>
          </section>
        </ViewportModal>
      )}
      <details className="np-card p-5">
        <summary className="text-[15px] font-semibold text-[#F1F5F9] cursor-pointer">
          Controlled CSV import
        </summary>
        <p className="text-[13px] text-[#B8C4D6] mt-3">
          Synthetic data only in development. Up to 50 rows; exact header:{" "}
          <span className="font-mono text-[#F1F5F9]">
            external_subject,kind,display_name,reference
          </span>
          . Whole batch rolls back on conflicts. Roles are not imported.
        </p>
        <textarea
          aria-label="CSV import content"
          className="np-textarea mt-3 h-32 font-mono text-[13px]"
          maxLength={48000}
          value={csv}
          onChange={(e) => {
            setCsv(e.target.value);
            importKey.current = null;
            setImportResult("");
          }}
        />
        <button
          className="np-btn np-btn-primary mt-3"
          disabled={busy || !csv}
          onClick={() =>
            void act(async () => {
              importKey.current ??= crypto.randomUUID();
              const result = await importPeople(csv, importKey.current);
              setImportResult(
                `${result.created_count} records ${result.replayed ? "already imported (replay)" : "imported"}.`,
              );
            })
          }
        >
          Import CSV
        </button>
        {importResult && (
          <p role="status" className="text-[14px] text-[#34D399] mt-2">
            {importResult}
          </p>
        )}
      </details>

      {/* Student Face Enrollment Modal (NP-BUG-13) */}
      {faceModalPerson && (
        <ViewportModal
          title="Biometric Face Enrollment"
          subtitle="SCRFD-10G Alignment · ArcFace ResNet-50 512-d Template"
          icon={<Camera className="w-6 h-6 text-[#34D399]" />}
          closeLabel="Close modal"
          maxWidthClass="max-w-lg"
          returnFocusTo={faceModalTrigger}
          onClose={() => {
            setFaceModalPerson(null);
            setFaceModalTrigger(null);
          }}
          footer={({ requestClose }) => (
            <>
              <button
                type="button"
                className={buttonStyle}
                disabled={enrollingFace}
                onClick={requestClose}
              >
                Close
              </button>
              <button
                type="button"
                disabled={enrollingFace || !faceImageBase64}
                onClick={handleEnrollFaceSubmit}
                className="np-btn bg-emerald-600/25 border-emerald-400/50 text-[#34D399] hover:bg-emerald-600/35 flex items-center gap-1.5"
              >
                {enrollingFace ? (
                  <>
                    <span className="animate-spin">⏳</span> Enrolling Face...
                  </>
                ) : (
                  <>
                    <Camera className="w-4 h-4" /> Enroll Face Template
                  </>
                )}
              </button>
            </>
          )}
        >
            {/* Student Info Box */}
            <div className="p-4 bg-[#101625] border border-[#303D52] rounded-lg text-[13px] space-y-2">
              <div className="flex justify-between gap-4">
                <span className="text-[#94A3B8]">Student Name:</span>
                <span className="text-[#F1F5F9] font-semibold">
                  {faceModalPerson.display_name}
                </span>
              </div>
              <div className="flex justify-between gap-4">
                <span className="text-[#94A3B8]">Reference / ID:</span>
                <span className="font-mono text-[#B8C4D6]">
                  {faceModalPerson.reference}
                </span>
              </div>
              <div className="flex justify-between items-center gap-4">
                <span className="text-[#94A3B8]">Current Status:</span>
                {faceProfileStatus?.enrolled ? (
                  <span className="text-[#34D399] font-semibold flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4" /> Enrolled &amp; Active
                  </span>
                ) : (
                  <span className="text-[#FBBF24] font-semibold">
                    Pending Reference Photo
                  </span>
                )}
              </div>
            </div>

            {/* Error or Success alerts */}
            {enrollErrorMsg && (
              <div className="p-3 bg-red-500/15 border border-red-400/40 rounded-lg text-[13px] text-[#F87171] flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-[#F87171] shrink-0 mt-0.5" />
                <span>{enrollErrorMsg}</span>
              </div>
            )}
            {enrollSuccessMsg && (
              <div className="p-3 bg-emerald-500/15 border border-emerald-400/40 rounded-lg text-[13px] text-[#34D399] flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#34D399] shrink-0 mt-0.5" />
                <span>{enrollSuccessMsg}</span>
              </div>
            )}

            {/* File Upload & Preview */}
            <div className="space-y-3">
              <label className="np-label block">
                Upload Student Photograph (JPEG/PNG) *
              </label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handlePhotoSelect}
                className="block w-full text-[13px] text-[#B8C4D6] file:mr-4 file:py-2 file:px-4 file:rounded-md file:border file:border-[#303D52] file:text-[13px] file:font-medium file:bg-[#202C42] file:text-[#F1F5F9] hover:file:bg-[#2a3954] cursor-pointer"
              />
              <p className="text-[12px] text-[#94A3B8]">
                Requirement: Exactly one clear face, front-facing, neutral expression, and unobstructed.
              </p>

              {faceImagePreview && (
                <div className="flex flex-col items-center justify-center p-4 border border-[#303D52] bg-[#0D101B] rounded-lg">
                  <img
                    src={faceImagePreview}
                    alt="Student Face Preview"
                    className="max-h-48 max-w-full object-contain rounded border border-[#303D52] shadow-md"
                  />
                  <span className="text-[12px] text-[#34D399] mt-2 font-medium">
                    ✓ Photo ready for SCRFD face extraction &amp; embedding alignment
                  </span>
                </div>
              )}
            </div>
        </ViewportModal>
      )}
    </div>
  );
}
