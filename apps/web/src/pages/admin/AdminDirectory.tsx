import { useCallback, useEffect, useRef, useState } from "react";
import { AxiosError } from "axios";
import { Building2, Users } from "lucide-react";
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

const input =
  "bg-black border border-white/20 px-3 py-2 text-white text-sm w-full focus:outline-none focus:border-white/60";
const button =
  "glass-button px-4 py-2 text-xs uppercase tracking-widest border border-white/20 text-white";

export default function AdminDirectory() {
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [revision, setRevision] = useState<number | null>(null);
  const [rosters, setRosters] = useState<Roster[]>([]);
  const [offset, setOffset] = useState(0);
  const [rosterName, setRosterName] = useState("");
  const [selected, setSelected] = useState<Roster | null>(null);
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
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-white uppercase tracking-widest flex gap-3 items-center">
        <Building2 />
        Institution &amp; Rosters
      </h1>
      <p className="text-sm text-white/50">
        Synthetic development directory. Rosters do not enroll exams or grant
        access.
      </p>
      {error && (
        <p role="alert" className="text-red-300 border border-red-500/30 p-3">
          {error}
        </p>
      )}
      <form
        className="glass-panel border border-white/10 p-4 space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (revision !== null)
            void act(async () => {
              const value = await saveInstitution(code, name, revision);
              setRevision(value.revision);
            });
        }}
      >
        <h2 className="text-white">Own institution metadata</h2>
        <label className="text-white/70 text-sm block">
          Institution code
          <input
            className={input}
            required
            maxLength={32}
            pattern="[A-Z0-9][A-Z0-9_-]*"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
        </label>
        <label className="text-white/70 text-sm block">
          Institution name
          <input
            className={input}
            required
            maxLength={120}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <button className={button} disabled={busy || revision === null}>
          Save institution
        </button>
      </form>
      <section className="glass-panel border border-white/10 p-4 space-y-3">
        <h2 className="text-white flex items-center gap-2">
          <Users className="w-4 h-4" />
          Student rosters
        </h2>
        <form
          className="flex gap-3"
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
            value={rosterName}
            onChange={(e) => setRosterName(e.target.value)}
          />
          <button className={button} disabled={busy}>
            Create roster
          </button>
        </form>
        {loading && (
          <p role="status" className="text-white/50">
            Loading rosters…
          </p>
        )}
        {rosters.map((roster) => (
          <div
            key={roster.id}
            className="border border-white/10 p-3 bg-white/5 clip-chamfer flex flex-col md:flex-row gap-3 justify-between"
          >
            <div className="text-white text-sm">
              {roster.name}
              <span className="text-white/40 ml-2">{roster.status}</span>
              <p className="text-white/40 text-xs font-mono break-all">
                {roster.id}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                className={button}
                disabled={busy}
                onClick={() => {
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
        <div className="flex gap-3">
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
        <section
          className="glass-panel border border-white/10 p-4 space-y-3"
          aria-label="Roster members"
        >
          <h2 className="text-white">Members: {selected.name}</h2>
          <form
            className="flex gap-3"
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
              className={button}
              disabled={busy || selected.status !== "active"}
            >
              Add member
            </button>
          </form>
          {members.map((pid) => (
            <div key={pid} className="flex justify-between gap-3 text-white/70">
              <span className="text-xs font-mono break-all">{pid}</span>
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
      )}
    </div>
  );
}
