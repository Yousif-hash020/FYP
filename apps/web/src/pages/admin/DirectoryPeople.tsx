import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Users,
  Search,
  Plus,
  Pencil,
  Archive,
  Accessibility,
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
    </div>
  );
}
