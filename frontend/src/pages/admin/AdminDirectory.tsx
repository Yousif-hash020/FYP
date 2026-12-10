import { useCallback, useEffect, useRef, useState } from "react";
import { AxiosError } from "axios";
import { Building2, Users } from "lucide-react";
import { ViewportDrawer } from "../../components/ui/ViewportOverlay";
import { apiErrorMessage } from "../../services/httpClient";
import {
  archiveRoster,
  changeMember,
  createRoster,
  getInstitution,
  getMembers,
  listRosters,
  saveInstitution,
  updateRoster,
  type Roster,
} from "../../services/directoryService";

const input = "np-input";
const button = "np-btn";

export default function AdminDirectory() {
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [revision, setRevision] = useState<number | null>(null);
  const [rosters, setRosters] = useState<Roster[]>([]);
  const [offset, setOffset] = useState(0);
  const [rosterName, setRosterName] = useState("");
  const [selected, setSelected] = useState<Roster | null>(null);
  const [selectedTrigger, setSelectedTrigger] = useState<HTMLElement | null>(null);
  const [members, setMembers] = useState<string[]>([]);
  const [memberOffset, setMemberOffset] = useState(0);
  const [memberId, setMemberId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const generation = useRef(0);
  useEffect(() => {
    let active = true;
    getInstitution()
      .then((value) => {
        if (active) {
          setCode(value.code);
          setName(value.display_name);
          setRevision(value.revision);
        }
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof AxiosError && err.response?.status === 404)
          setRevision(0);
        else setError(apiErrorMessage(err));
      });
    return () => {
      active = false;
    };
  }, []);
  const refresh = useCallback(async () => {
    const current = ++generation.current;
    setLoading(true);
    setRosters([]);
    try {
      const result = await listRosters(offset);
      if (current === generation.current) setRosters(result);
    } catch (err) {
      if (current === generation.current) setError(apiErrorMessage(err));
    } finally {
      if (current === generation.current) setLoading(false);
    }
  }, [offset]);
  useEffect(() => {
    void refresh();
    return () => {
      generation.current++;
    };
  }, [refresh]);
  useEffect(() => {
    let active = true;
    setMembers([]);
    if (selected)
      getMembers(selected.id, memberOffset)
        .then((result) => {
          if (active) setMembers(result);
        })
        .catch((err) => {
          if (active) setError(apiErrorMessage(err));
        });
    return () => {
      active = false;
    };
  }, [selected, memberOffset]);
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
  return (
    <div className="space-y-6 w-full">
      <div>
        <h1 className="np-page-title flex gap-3 items-center">
          <Building2 className="w-7 h-7 text-[#60A5FA]" />
          Institution &amp; Rosters
        </h1>
        <p className="text-[14px] text-[#B8C4D6] mt-1.5">
          Synthetic development directory. Rosters do not enroll exams or grant
          access.
        </p>
      </div>
      {error && (
        <p
          role="alert"
          className="text-[#F87171] rounded-lg border border-red-400/35 bg-red-500/10 p-3.5 text-[14px]"
        >
          {error}
        </p>
      )}
      <form
        className="np-card p-6 space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (revision !== null)
            void act(async () => {
              const value = await saveInstitution(code, name, revision);
              setRevision(value.revision);
            });
        }}
      >
        <h2 className="np-section-title">Own institution metadata</h2>
        <label className="np-label block">
          Institution code
          <input
            className={input + " mt-1.5"}
            required
            maxLength={32}
            pattern="[A-Z0-9][A-Z0-9_-]*"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
        <label className="np-label block">
          Institution name
          <input
            className={input + " mt-1.5"}
            required
            maxLength={120}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <button
          className="np-btn np-btn-primary"
          disabled={busy || revision === null}
        >
          Save institution
        </button>
      </form>
      <section className="np-card p-6 space-y-4">
        <h2 className="np-section-title flex items-center gap-2.5">
          <Users className="w-5 h-5 text-[#60A5FA]" />
          Student rosters
        </h2>
        <form
          className="flex flex-col sm:flex-row gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void act(async () => {
              await createRoster(rosterName);
              setRosterName("");
            });
          }}
        >
          <input
            aria-label="New roster name"
            className={input}
            required
            maxLength={120}
            placeholder="Enter new roster name"
            value={rosterName}
            onChange={(e) => setRosterName(e.target.value)}
          />
          <button
            className="np-btn np-btn-primary shrink-0"
            disabled={busy}
          >
            Create roster
          </button>
        </form>
        {loading && (
          <p role="status" className="text-[14px] text-[#94A3B8]">
            Loading rosters…
          </p>
        )}
        <div className="space-y-3">
          {rosters.map((roster) => (
            <div
              key={roster.id}
              className="border border-[#303D52] rounded-lg p-4 bg-[#101625] hover:bg-[#202C42]/60 transition-colors flex flex-col md:flex-row md:items-center gap-4 justify-between"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <span className="text-[15px] font-semibold text-[#F1F5F9]">
                    {roster.name}
                  </span>
                  <span
                    className={`np-badge ${
                      roster.status === "active"
                        ? "np-badge-success"
                        : "np-badge-neutral"
                    }`}
                  >
                    {roster.status}
                  </span>
                </div>
                <p className="text-[#94A3B8] text-[12px] font-mono break-all">
                  {roster.id}
                </p>
              </div>
              <div className="flex gap-2 flex-wrap shrink-0">
                <button
                  className={button}
                  disabled={busy}
                  onClick={(e) => {
                    setSelectedTrigger(e.currentTarget);
                    setSelected(roster);
                    setMemberOffset(0);
                  }}
                >
                  Members
                </button>
                <button
                  className={button}
                  disabled={busy || roster.status !== "active"}
                  onClick={() => {
                    const value = window.prompt("Roster name", roster.name);
                    if (value)
                      void act(async () => {
                        await updateRoster(roster, value);
                        setSelected(null);
                      });
                  }}
                >
                  Rename
                </button>
                <button
                  className={button}
                  disabled={busy || roster.status !== "active"}
                  onClick={() => {
                    if (window.confirm("Archive this roster?"))
                      void act(async () => {
                        await archiveRoster(roster);
                        setSelected(null);
                      });
                  }}
                >
                  Archive
                </button>
              </div>
            </div>
          ))}
        </div>
        <div className="flex gap-3 pt-1">
          <button
            className={button}
            disabled={loading || busy || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 20))}
          >
            Previous rosters
          </button>
          <button
            className={button}
            disabled={loading || busy || rosters.length < 20 || offset >= 10000}
            onClick={() => setOffset(offset + 20)}
          >
            Next rosters
          </button>
        </div>
      </section>
      {selected && (
        <ViewportDrawer
          title={`Members: ${selected.name}`}
          ariaLabel="Roster members"
          closeLabel="Close roster members"
          icon={<Users className="w-5 h-5 text-[#60A5FA]" />}
          returnFocusTo={selectedTrigger}
          onClose={() => {
            setSelected(null);
            setSelectedTrigger(null);
          }}
          subtitle={
            <span className="font-mono text-[12px] text-[#94A3B8] break-all">
              {selected.id} · Status: {selected.status}
            </span>
          }
          footer={({ requestClose }) => (
            <button
              type="button"
              onClick={requestClose}
              className="np-btn np-btn-secondary ml-auto"
            >
              Close
            </button>
          )}
        >
          <section className="space-y-4" aria-label="Roster members">
          <form
            className="flex flex-col sm:flex-row gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              void act(async () => {
                await changeMember(selected.id, memberId);
                setMembers(await getMembers(selected.id, memberOffset));
                setMemberId("");
                setSelected(null);
              });
            }}
          >
            <input
              aria-label="Student internal ID"
              className={input}
              required
              value={memberId}
              onChange={(e) => setMemberId(e.target.value)}
              placeholder="Student internal UUID"
            />
            <button
              className="np-btn np-btn-primary shrink-0"
              disabled={busy || selected.status !== "active"}
            >
              Add member
            </button>
          </form>
          <div className="space-y-2.5">
            {members.map((pid) => (
              <div
                key={pid}
                className="flex items-center justify-between gap-3 p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[#B8C4D6]"
              >
                <span className="text-[13px] font-mono break-all text-[#F1F5F9]">
                  {pid}
                </span>
                <button
                  className={button}
                  disabled={busy || selected.status !== "active"}
                  onClick={() =>
                    void act(async () => {
                      await changeMember(selected.id, pid, true);
                      setMembers(await getMembers(selected.id, memberOffset));
                      setSelected(null);
                    })
                  }
                >
                  Remove member
                </button>
              </div>
            ))}
          </div>
          <div className="flex gap-3">
            <button
              className={button}
              disabled={busy || memberOffset === 0}
              onClick={() => setMemberOffset(Math.max(0, memberOffset - 20))}
            >
              Previous members
            </button>
            <button
              className={button}
              disabled={busy || members.length < 20 || memberOffset >= 10000}
              onClick={() => setMemberOffset(memberOffset + 20)}
            >
              Next members
            </button>
          </div>
          </section>
        </ViewportDrawer>
      )}
    </div>
  );
}
