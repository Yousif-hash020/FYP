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
  X,
} from "lucide-react";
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

const inputStyle =
  "bg-black border border-white/20 px-3 py-2 text-white text-sm w-full focus:outline-none focus:border-white/60";
const buttonStyle =
  "glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white";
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
  const [editing, setEditing] = useState<Person | null>(null);
  const [form, setForm] = useState(blank);
  const [support, setSupportState] = useState<Support | null>(null);
  const [csv, setCsv] = useState("");
  const [importResult, setImportResult] = useState("");
  const importKey = useRef<string | null>(null);
  const requestGeneration = useRef(0);

  // Student Face Enrollment Modal State (NP-BUG-13)
  const [faceModalPerson, setFaceModalPerson] = useState<Person | null>(null);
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
  function edit(person: Person | null) {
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
    <div className="space-y-6 flex flex-col">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1
            className="text-2xl font-bold text-white tracking-widest uppercase flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <Users className="w-6 h-6 text-white/70" />
            {title}
          </h1>
          <p className="text-xs text-gray-400 tracking-widest mt-2">
            Institution-scoped records. Profiles do not grant roles. No
            passwords are collected.
          </p>
        </div>
        <button
          disabled={busy}
          onClick={() => edit(null)}
          className={buttonStyle}
        >
          <Plus className="w-4 h-4 inline mr-2" />
          New {kind === "student" ? "Student" : "Staff"}
        </button>
      </div>
      {error && (
        <p role="alert" className="border border-red-500/30 p-3 text-red-300">
          {error}
        </p>
      )}
      <div className="flex gap-3 flex-wrap items-center">
        <Search className="w-4 h-4 text-white/50" />
        <input
          aria-label="Search directory"
          className={inputStyle + " max-w-xs"}
          placeholder="Search name or reference"
          maxLength={80}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setOffset(0);
          }}
        />
        <button
          className={buttonStyle}
          onClick={() => void refresh()}
          disabled={busy}
        >
          Refresh
        </button>
        <Link className="text-sm text-white/60 underline" to="/app/access">
          Role provisioning
        </Link>
      </div>
      {showForm && (
        <form
          className="glass-panel border border-white/10 p-4 space-y-3"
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
              setForm(blank);
            });
          }}
        >
          <h2 className="text-white font-bold">
            {editing ? "Edit record" : "Create record"}
          </h2>
          <label className="text-white/70 text-sm block">
            Display name
            <input
              required
              maxLength={120}
              className={inputStyle}
              value={form.display_name}
              onChange={(e) =>
                setForm({ ...form, display_name: e.target.value })
              }
            />
          </label>
          <label className="text-white/70 text-sm block">
            Student / staff reference
            <input
              required
              maxLength={32}
              pattern="[A-Z0-9][A-Z0-9_-]*"
              className={inputStyle}
              value={form.reference}
              onChange={(e) => setForm({ ...form, reference: e.target.value })}
            />
          </label>
          {!editing && (
            <label className="text-white/70 text-sm block">
              Approved IdP subject
              <input
                required
                maxLength={255}
                aria-label="Approved IdP subject"
                aria-describedby="directory-subject-help"
                className={inputStyle}
                value={form.external_subject}
                onChange={(e) =>
                  setForm({ ...form, external_subject: e.target.value })
                }
              />
              <span id="directory-subject-help" className="text-xs">
                Use synthetic IdP subjects in development. Issuer is derived
                from your signed-in session.
              </span>
            </label>
          )}
          <button className={buttonStyle} disabled={busy} type="submit">
            Save record
          </button>
          <button
            className={buttonStyle + " ml-3"}
            type="button"
            disabled={busy}
            onClick={() => setShowForm(false)}
          >
            Cancel
          </button>
        </form>
      )}
      <section
        className="glass-panel border border-white/10 p-4 space-y-3"
        aria-label="Directory records"
      >
        <h2 className="text-xs font-bold tracking-widest uppercase text-white/70">
          Registered {kind === "student" ? "Students" : "Staff"} ({items.length} records shown)
        </h2>
        {loading && (
          <p role="status" className="text-white/50">
            Loading directory…
          </p>
        )}
        {!loading && !items.length && !error && (
          <p className="text-white/40">No records found</p>
        )}
        {items.map((person) => (
          <div
            key={person.id}
            role="row"
            data-testid={kind === "student" ? "student-row" : "staff-row"}
            className="flex flex-col md:flex-row justify-between gap-3 p-4 border border-white/10 bg-white/5 clip-chamfer"
          >
            <div className="min-w-0">
              <p className="text-sm font-bold text-white">
                {person.display_name}{" "}
                <span className="text-xs text-white/40 ml-2">
                  {person.status}
                </span>
              </p>
              <p className="text-xs font-mono text-white/60 mt-2">
                Reference: {person.reference}
              </p>
              <p className="text-xs font-mono text-white/40 break-all">
                Internal ID: {person.id}
              </p>
            </div>
            <div className="flex gap-2 shrink-0">
              <button
                aria-label={`Edit ${person.display_name}`}
                className={buttonStyle}
                disabled={busy || person.status !== "active"}
                onClick={() => edit(person)}
              >
                <Pencil className="w-4 h-4" />
              </button>
              <button
                aria-label={`Archive ${person.display_name}`}
                className={buttonStyle}
                disabled={busy || person.status !== "active"}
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
                    className={`${buttonStyle} flex items-center gap-1 border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10`}
                    disabled={busy || person.status !== "active"}
                    onClick={() => openFaceEnrollment(person)}
                    title="Student Face Biometric Enrollment"
                  >
                    <Camera className="w-3.5 h-3.5 text-emerald-400" />
                    <span className="hidden sm:inline">Face Enrollment</span>
                  </button>
                  <button
                    aria-label={`Support ${person.display_name}`}
                    className={buttonStyle}
                    disabled={busy || person.status !== "active"}
                    onClick={() =>
                      void act(async () => {
                        setSupportState(await getSupport(person.id));
                      })
                    }
                  >
                    <Accessibility className="w-4 h-4" />
                  </button>
                </>
              )}
            </div>
          </div>
        ))}
        <div className="flex gap-3 items-center">
          <button
            className={buttonStyle}
            disabled={loading || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            Previous
          </button>
          <span className="text-xs text-white/40">Page {offset / 20 + 1}</span>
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
        <section
          className="glass-panel border border-white/10 p-4 space-y-3"
          aria-label="Restricted support preferences"
        >
          <h2 className="text-white">Restricted support preferences</h2>
          <p className="text-xs text-white/50">
            No diagnoses or medical notes. Access and changes are audited.
          </p>
          <label className="text-white/70 block">
            <input
              type="checkbox"
              checked={support.requires_support}
              onChange={(e) =>
                setSupportState({
                  ...support,
                  requires_support: e.target.checked,
                })
              }
            />{" "}
            Requires support
          </label>
          <label className="text-white/70 block">
            <input
              type="checkbox"
              checked={support.supervised_alternative}
              onChange={(e) =>
                setSupportState({
                  ...support,
                  supervised_alternative: e.target.checked,
                })
              }
            />{" "}
            Supervised alternative
          </label>
          <button
            className={buttonStyle}
            disabled={busy}
            onClick={() =>
              void act(async () => {
                setSupportState(await setSupport(support));
              })
            }
          >
            Save support
          </button>
          <button
            className={buttonStyle + " ml-3"}
            onClick={() => setSupportState(null)}
            disabled={busy}
          >
            Close
          </button>
        </section>
      )}
      <details className="glass-panel border border-white/10 p-4">
        <summary className="text-white cursor-pointer">
          Controlled CSV import
        </summary>
        <p className="text-xs text-white/50 mt-3">
          Synthetic data only in development. Up to 50 rows; exact header:
          external_subject,kind,display_name,reference. Whole batch rolls back
          on conflicts. Roles are not imported.
        </p>
        <textarea
          aria-label="CSV import content"
          className={inputStyle + " mt-3 h-32 font-mono"}
          maxLength={48000}
          value={csv}
          onChange={(e) => {
            setCsv(e.target.value);
            importKey.current = null;
            setImportResult("");
          }}
        />
        <button
          className={buttonStyle + " mt-3"}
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
          <p role="status" className="text-white/70 mt-2">
            {importResult}
          </p>
        )}
      </details>

      {/* Student Face Enrollment Modal (NP-BUG-13) */}
      {faceModalPerson && (
        <div
          role="dialog"
          aria-labelledby="face-enroll-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm"
        >
          <div className="glass-panel border border-white/20 p-6 max-w-lg w-full space-y-4 relative shadow-2xl">
            <button
              onClick={() => setFaceModalPerson(null)}
              className="absolute top-4 right-4 text-white/50 hover:text-white"
            >
              <X className="w-5 h-5" />
            </button>

            <div className="flex items-center gap-3 border-b border-white/10 pb-3">
              <Camera className="w-6 h-6 text-emerald-400" />
              <div>
                <h2 id="face-enroll-title" className="text-base font-bold text-white uppercase tracking-wider">
                  Biometric Face Enrollment
                </h2>
                <p className="text-xs text-white/50 font-mono">
                  SCRFD-10G Alignment · ArcFace ResNet-50 512-d Template
                </p>
              </div>
            </div>

            {/* Student Info Box */}
            <div className="p-3 bg-white/5 border border-white/10 rounded text-xs font-mono space-y-1">
              <div className="flex justify-between">
                <span className="text-white/40">Student Name:</span>
                <span className="text-white font-bold">{faceModalPerson.display_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Reference / ID:</span>
                <span className="text-white/80">{faceModalPerson.reference}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Current Status:</span>
                {faceProfileStatus?.enrolled ? (
                  <span className="text-emerald-400 font-bold flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> ENROLLED & ACTIVE
                  </span>
                ) : (
                  <span className="text-amber-400 font-bold">PENDING REFERENCE PHOTO</span>
                )}
              </div>
            </div>

            {/* Error or Success alerts */}
            {enrollErrorMsg && (
              <div className="p-3 bg-red-500/20 border border-red-500 text-xs text-red-200 font-mono flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
                <span>{enrollErrorMsg}</span>
              </div>
            )}
            {enrollSuccessMsg && (
              <div className="p-3 bg-emerald-500/20 border border-emerald-500 text-xs text-emerald-200 font-mono flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{enrollSuccessMsg}</span>
              </div>
            )}

            {/* File Upload & Preview */}
            <div className="space-y-3">
              <label className="block text-xs font-mono uppercase tracking-wider text-white/70">
                Upload Student Photograph (JPEG/PNG) *
              </label>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handlePhotoSelect}
                className="block w-full text-xs text-white/70 file:mr-4 file:py-2 file:px-4 file:border file:border-white/20 file:text-xs file:font-mono file:bg-white/10 file:text-white hover:file:bg-white/20 cursor-pointer"
              />
              <p className="text-[10px] text-white/40 font-mono">
                Requirement: Exactly one clear face, front-facing, neutral expression, and unobstructed.
              </p>

              {faceImagePreview && (
                <div className="flex flex-col items-center justify-center p-3 border border-white/10 bg-black/40 rounded">
                  <img
                    src={faceImagePreview}
                    alt="Student Face Preview"
                    className="max-h-48 max-w-full object-contain rounded border border-white/20 shadow-md"
                  />
                  <span className="text-[10px] text-emerald-400 mt-2 font-mono">
                    ✓ Photo ready for SCRFD face extraction & embedding alignment
                  </span>
                </div>
              )}
            </div>

            {/* Actions */}
            <div className="flex justify-end gap-3 pt-3 border-t border-white/10">
              <button
                type="button"
                className={buttonStyle}
                disabled={enrollingFace}
                onClick={() => setFaceModalPerson(null)}
              >
                Close
              </button>
              <button
                type="button"
                disabled={enrollingFace || !faceImageBase64}
                onClick={handleEnrollFaceSubmit}
                className={`${buttonStyle} bg-emerald-600/30 border-emerald-500 text-emerald-200 hover:bg-emerald-600/50 flex items-center gap-1.5`}
              >
                {enrollingFace ? (
                  <>
                    <span className="animate-spin">⏳</span> Enrolling Face...
                  </>
                ) : (
                  <>
                    <Camera className="w-3.5 h-3.5" /> Enroll Face Template
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
