import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { isAxiosError } from "axios";
import {
  ArrowRight,
  FileText,
  HandHelping,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import {
  hasRole,
  type AuthorizationContext,
} from "../services/authorizationService";
import { apiErrorMessage } from "../services/httpClient";
import {
  chooseEnrollment,
  createEnrollmentPolicy,
  decideEnrollmentAssistance,
  deleteEnrollmentReference,
  listEnrollmentAssistance,
  readEnrollment,
  readEnrollmentPolicy,
  requestEnrollmentAssistance,
  withdrawEnrollment,
  type AssistanceDecision,
  type AssistancePage,
  type ChoiceCommand,
  type EnrollmentPolicy,
  type EnrollmentView,
  type PolicyCreate,
} from "../services/enrollmentService";

const button = "np-btn disabled:cursor-not-allowed disabled:opacity-40";
const input = "np-input mt-1.5 disabled:opacity-40";
const eyebrow = "text-[12px] font-semibold uppercase tracking-wider text-[#94A3B8]";
const date = (value: string | null) =>
  value ? new Date(value).toLocaleString() : "Not set";
const duration = (seconds: number) =>
  seconds % 86400 === 0
    ? `${seconds / 86400} day(s)`
    : seconds % 3600 === 0
      ? `${seconds / 3600} hour(s)`
      : seconds % 60 === 0
        ? `${seconds / 60} minutes`
        : `${seconds} seconds`;
const choiceLabel = {
  BIOMETRIC: "Biometric option selected",
  ASSISTED: "Assisted alternative selected",
  DECLINED: "Biometric option declined",
};
const assistanceLabel = {
  NONE: "No assistance requested",
  REQUESTED: "Assistance requested",
  APPROVED: "Assistance approved",
  DECLINED: "Assistance declined",
};
const reasons = {
  IN_PERSON_CHECK: "In-person check",
  APPROVED_ALTERNATIVE: "Approved alternative",
  CONTACT_SUPPORT: "Contact support",
};

export default function Enrollment() {
  const { authorization } = useContext(AuthContext);
  const context = authorization as AuthorizationContext | null;
  const admin =
    hasRole(context, ["university_admin"]) &&
    context!.assignments.some(
      (assignment) =>
        assignment.role === "university_admin" &&
        assignment.principal_id === context!.principal.id &&
        assignment.institution_id === context!.principal.institution_id &&
        assignment.scope_type === "institution" &&
        assignment.scope_id === context!.principal.institution_id,
    );
  if (!context || (!admin && !hasRole(context, ["student"]))) {
    return (
      <p role="alert">
        Enrollment is available to students and institution administrators with
        current access.
      </p>
    );
  }
  return (
    <EnrollmentWorkspace
      key={`${context.principal.id}:${context.principal.institution_id}:${admin}`}
      admin={admin}
    />
  );
}

function EnrollmentWorkspace({ admin }: { admin: boolean }) {
  const [view, setView] = useState<EnrollmentView | null>(null);
  const [policy, setPolicy] = useState<EnrollmentPolicy | null>(null);
  const [queue, setQueue] = useState<AssistancePage | null>(null);
  const [offset, setOffset] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [confirmWithdrawal, setConfirmWithdrawal] = useState(false);
  const generation = useRef(0);
  const busyRef = useRef(false);

  const clear = useCallback(() => {
    setView(null);
    setPolicy(null);
    setQueue(null);
    setLoaded(false);
    setAcknowledged(false);
    setConfirmWithdrawal(false);
  }, []);

  const load = useCallback(async () => {
    const active = ++generation.current;
    setAcknowledged(false);
    try {
      if (admin) {
        const [nextPolicy, nextQueue] = await Promise.all([
          readEnrollmentPolicy(),
          listEnrollmentAssistance(offset),
        ]);
        if (active !== generation.current) return false;
        setPolicy(nextPolicy);
        setQueue(nextQueue);
      } else {
        const next = await readEnrollment();
        if (active !== generation.current) return false;
        setView(next);
        setPolicy(next.policy);
      }
      setLoaded(true);
      return true;
    } catch (failure) {
      if (active === generation.current) {
        clear();
        setStatus("");
        setError(apiErrorMessage(failure));
      }
      return false;
    }
  }, [admin, offset, clear]);

  useEffect(() => {
    let active = true;
    busyRef.current = true;
    setBusy(true);
    setError("");
    setStatus("");
    clear();
    void load().finally(() => {
      if (!active) return;
      busyRef.current = false;
      setBusy(false);
    });
    return () => {
      active = false;
      generation.current += 1;
    };
  }, [load, clear]);

  async function refresh() {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError("");
    setStatus("");
    await load();
    busyRef.current = false;
    setBusy(false);
  }

  async function mutate(operation: () => Promise<unknown>, message: string) {
    if (busyRef.current) return;
    busyRef.current = true;
    generation.current += 1;
    setBusy(true);
    setError("");
    setStatus("");
    setAcknowledged(false);
    setConfirmWithdrawal(false);
    try {
      await operation();
      if (await load()) setStatus(message);
    } catch (failure) {
      if (
        isAxiosError(failure) &&
        [401, 403].includes(failure.response?.status ?? 0)
      ) {
        clear();
      }
      if (
        isAxiosError(failure) &&
        failure.response?.status === 409 &&
        ["ENROLLMENT_REVISION_CONFLICT", "ENROLLMENT_NOTICE_CHANGED"].includes(
          failure.response?.data?.code,
        )
      ) {
        await load();
        setError(
          "Your enrollment details or notice changed. Review the refreshed notice and choice before trying again.",
        );
      } else {
        setError(apiErrorMessage(failure));
      }
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  function choose(choice: ChoiceCommand["choice"]) {
    if (!view || (choice === "BIOMETRIC" && !acknowledged)) return;
    const body: ChoiceCommand = {
      command_id: crypto.randomUUID(),
      expected_revision: view.revision,
      choice,
      ...(policy
        ? {
            policy_version: policy.version,
            notice_version: policy.notice_version,
            notice_sha256: policy.notice_sha256,
          }
        : {}),
    };
    void mutate(
      () => chooseEnrollment(body),
      "Your choice has been recorded. The current status is shown below.",
    );
  }
  const command = () => ({
    command_id: crypto.randomUUID(),
    expected_revision: view!.revision,
  });

  return (
    <div className="w-full space-y-6 pb-8">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-[#303D52] pb-6">
        <div className="max-w-2xl">
          <p className={eyebrow}>Enrollment &amp; assistance</p>
          <h1 className="np-page-title mt-2">
            {admin ? "Institution enrollment" : "Your enrollment choice"}
          </h1>
          <p className="mt-2 text-[14px] leading-6 text-[#B8C4D6]">
            {admin
              ? "Manage your institution’s notice and arrange supervised alternatives for students."
              : "Review the notice, record your preference, or ask for a supervised alternative. You can change your choice."}
          </p>
        </div>
        <button
          type="button"
          className={button}
          disabled={busy}
          onClick={() => void refresh()}
        >
          <RefreshCw size={16} aria-hidden="true" />
          Refresh
        </button>
      </header>
      <div aria-live="polite" aria-atomic="true">
        {busy && (
          <p role="status" className="text-[14px] text-[#94A3B8]">
            {loaded ? "Updating enrollment…" : "Loading enrollment…"}
          </p>
        )}
        {status && (
          <p
            role="status"
            className="rounded-lg border-l-4 border-[#60A5FA] bg-[#151D2E] border border-[#303D52] px-4 py-3 text-[14px] text-[#F1F5F9]"
          >
            {status}
          </p>
        )}
      </div>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-400/35 bg-red-500/10 p-4 text-[14px] leading-6 text-[#F87171]"
        >
          {error}
        </p>
      )}
      {!busy && !loaded && (
        <div className="np-card p-6">
          <h2 className="text-[18px] font-semibold text-[#F1F5F9]">
            Enrollment could not be loaded
          </h2>
          <p className="mt-2 text-[14px] text-[#B8C4D6]">
            Refresh to load your current access and enrollment details.
          </p>
        </div>
      )}
      {loaded &&
        (admin ? (
          <div className="space-y-6">
            <Notice policy={policy} admin />
            <PolicyForm
              key={policy?.version ?? 0}
              policy={policy}
              busy={busy}
              save={(body) =>
                void mutate(
                  () => createEnrollmentPolicy(body),
                  "The institution policy has been recorded. Capture remains unavailable.",
                )
              }
            />
            <section
              className="np-card p-6"
              aria-labelledby="assistance-queue-title"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className={eyebrow}>Supervised alternatives</p>
                  <h2
                    id="assistance-queue-title"
                    className="np-section-title mt-1.5"
                  >
                    Assistance requests
                  </h2>
                </div>
                <HandHelping
                  size={22}
                  className="text-[#60A5FA]"
                  aria-hidden="true"
                />
              </div>
              <p className="mt-3 max-w-3xl text-[14px] leading-6 text-[#B8C4D6]">
                Approval records an assistance arrangement. It does not
                establish identity or confirm exam readiness. Contact the
                student to arrange the next step.
              </p>
              {!queue?.items.length && (
                <p className="mt-6 border-t border-[#303D52] pt-5 text-[14px] text-[#94A3B8]">
                  No assistance requests on this page.
                </p>
              )}
              <div className="mt-5 divide-y divide-[#303D52]">
                {queue?.items.map((item) => (
                  <AssistanceRow
                    key={`${item.student_id}:${item.revision}`}
                    item={item}
                    busy={busy}
                    decide={(decision, reason) =>
                      void mutate(
                        () =>
                          decideEnrollmentAssistance(item.student_id, {
                            command_id: crypto.randomUUID(),
                            expected_revision: item.revision,
                            decision,
                            reason,
                          }),
                        "The assistance decision has been recorded.",
                      )
                    }
                  />
                ))}
              </div>
              <div className="mt-5 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  className={button}
                  disabled={busy || offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - 20))}
                >
                  Previous
                </button>
                <span className="text-[13px] text-[#94A3B8]">
                  Page {Math.floor(offset / 20) + 1}
                </span>
                <button
                  type="button"
                  className={button}
                  disabled={
                    busy || offset >= 10000 || (queue?.items.length ?? 0) < 20
                  }
                  onClick={() => setOffset(offset + 20)}
                >
                  Next
                </button>
              </div>
            </section>
          </div>
        ) : (
          view && (
            <>
              <section
                aria-labelledby="choice-status-title"
                className="np-card border-l-4 border-l-[#60A5FA] p-6"
              >
                <div className="flex items-start gap-4">
                  <ShieldCheck
                    size={26}
                    className="mt-1 shrink-0 text-[#60A5FA]"
                    aria-hidden="true"
                  />
                  <div className="min-w-0 flex-1">
                    <p className={eyebrow}>Current choice</p>
                    <h2
                      id="choice-status-title"
                      className="mt-1.5 text-[22px] font-semibold text-[#F1F5F9]"
                    >
                      {view.withdrawn_at
                        ? "Choice withdrawn"
                        : view.choice
                          ? choiceLabel[view.choice]
                          : "No choice recorded"}
                    </h2>
                    <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-[14px] text-[#B8C4D6]">
                      <p>{assistanceLabel[view.assistance_state]}</p>
                      {view.choice_expires_at && (
                        <p>
                          Choice{" "}
                          {Date.parse(view.choice_expires_at) <= Date.now()
                            ? "expired"
                            : "valid until"}{" "}
                          {date(view.choice_expires_at)}
                        </p>
                      )}
                    </div>
                    {view.assistance_reason && (
                      <p className="mt-2 text-[14px] text-[#B8C4D6]">
                        Next step:{" "}
                        {reasons[
                          view.assistance_reason as keyof typeof reasons
                        ] ?? "Contact your institution for assistance."}
                      </p>
                    )}
                    {view.withdrawn_at && (
                      <p className="mt-2 text-[14px] text-[#B8C4D6]">
                        Withdrawn {date(view.withdrawn_at)}.{" "}
                        {view.references.some(
                          (reference) => reference.state === "ACTIVE",
                        )
                          ? "Encrypted reference payload removal is not yet confirmed for every reference; check the reference list below."
                          : view.references.length
                            ? "Reference removal confirmed: encrypted payloads have been removed. Historical status metadata remains below."
                            : "Reference removal confirmed: no encrypted reference payloads are retained."}
                      </p>
                    )}
                  </div>
                </div>
              </section>
              <div className="grid min-w-0 items-start gap-6 lg:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
                <div className="min-w-0 space-y-6">
                  <Notice policy={policy} />
                  <section
                    aria-labelledby="record-choice-title"
                    className="np-card p-6"
                  >
                    <p className={eyebrow}>Your decision</p>
                    <h2
                      id="record-choice-title"
                      className="np-section-title mt-1.5"
                    >
                      Record a choice
                    </h2>
                    <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                      Choosing an assisted alternative or declining biometrics
                      is available independently of biometric enrollment. A
                      recorded choice does not confirm identity or exam
                      readiness.
                    </p>
                    <label className="mt-5 flex cursor-pointer items-start gap-3 text-[14px] leading-6 text-[#F1F5F9]">
                      <input
                        type="checkbox"
                        className="mt-1 size-4 shrink-0 accent-[#2563EB]"
                        checked={acknowledged}
                        disabled={busy || !policy}
                        onChange={(event) =>
                          setAcknowledged(event.target.checked)
                        }
                      />
                      <span>
                        I have read the current notice and understand the
                        purpose, retention period, and assisted alternative.
                      </span>
                    </label>
                    <div className="mt-5 flex flex-wrap gap-3">
                      <button
                        type="button"
                        className="np-btn np-btn-primary"
                        disabled={
                          busy ||
                          !acknowledged ||
                          !policy?.enabled ||
                          !policy.processing_basis_recorded ||
                          !policy.approved_until ||
                          Date.parse(policy.approved_until) <= Date.now()
                        }
                        onClick={() => choose("BIOMETRIC")}
                      >
                        Record biometric choice
                      </button>
                      <button
                        type="button"
                        className={button}
                        disabled={busy}
                        onClick={() => choose("ASSISTED")}
                      >
                        Choose assisted alternative
                      </button>
                      <button
                        type="button"
                        className={button}
                        disabled={busy}
                        onClick={() => choose("DECLINED")}
                      >
                        Decline biometrics
                      </button>
                    </div>
                    {(!policy?.enabled ||
                      !policy.processing_basis_recorded ||
                      !policy.approved_until ||
                      Date.parse(policy.approved_until) <= Date.now()) && (
                      <p className="mt-4 text-[14px] leading-6 text-[#94A3B8]">
                        The biometric choice is currently unavailable under your
                        institution’s notice. You can choose an assisted
                        alternative or decline.
                      </p>
                    )}
                    {view.choice && !view.withdrawn_at && (
                      <div className="mt-6 border-t border-[#303D52] pt-5">
                        {confirmWithdrawal ? (
                          <div role="group" aria-label="Confirm withdrawal">
                            <p className="text-[14px] leading-6 text-[#F1F5F9]">
                              Withdraw your current choice and request removal
                              of retained references? You can still request
                              assistance.
                            </p>
                            <div className="mt-3 flex flex-wrap gap-3">
                              <button
                                type="button"
                                className="np-btn np-btn-danger"
                                disabled={busy}
                                onClick={() => {
                                  const body = command();
                                  void mutate(
                                    () => withdrawEnrollment(body),
                                    "Your choice has been withdrawn. Review the reference removal status below.",
                                  );
                                }}
                              >
                                Confirm withdrawal
                              </button>
                              <button
                                type="button"
                                className={button}
                                disabled={busy}
                                onClick={() => setConfirmWithdrawal(false)}
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <button
                            type="button"
                            className={button}
                            disabled={busy}
                            onClick={() => setConfirmWithdrawal(true)}
                          >
                            Withdraw current choice
                          </button>
                        )}
                      </div>
                    )}
                  </section>
                </div>
                <aside
                  className="min-w-0 space-y-6"
                  aria-label="Enrollment support"
                >
                  <section className="np-card p-6">
                    <HandHelping
                      size={24}
                      className="text-[#60A5FA]"
                      aria-hidden="true"
                    />
                    <h2 className="np-section-title mt-4">
                      A supervised alternative
                    </h2>
                    <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                      Ask your institution to arrange a non-biometric check or
                      another approved alternative. You can ask regardless of
                      your current choice.
                    </p>
                    <button
                      type="button"
                      className={`${button} mt-5 w-full`}
                      disabled={busy || view.assistance_state === "REQUESTED"}
                      onClick={() => {
                        const body = command();
                        void mutate(
                          () => requestEnrollmentAssistance(body),
                          "Your assistance request has been recorded. Contact your institution to arrange the next step.",
                        );
                      }}
                    >
                      {view.assistance_state === "REQUESTED"
                        ? "Assistance request pending"
                        : "Request assistance"}
                      <ArrowRight size={15} aria-hidden="true" />
                    </button>
                    {view.assistance_state === "APPROVED" && (
                      <p className="mt-3 text-[14px] leading-6 text-[#34D399]">
                        Your arrangement is approved. Contact your institution
                        for instructions; this is not an identity check or an
                        exam readiness confirmation.
                      </p>
                    )}
                  </section>
                  <section className="np-card p-6">
                    <h2 className="text-[16px] font-semibold text-[#F1F5F9]">
                      Biometric capture is unavailable
                    </h2>
                    <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                      The required biometric service is not available. No camera
                      access or image collection takes place on this page.
                      Request assistance for an arranged alternative.
                    </p>
                  </section>
                </aside>
              </div>
              <section
                aria-labelledby="reference-title"
                className="np-card p-6"
              >
                <p className={eyebrow}>Retention &amp; control</p>
                <h2 id="reference-title" className="np-section-title mt-1.5">
                  Your references
                </h2>
                <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                  Only reference status and retention information appear here.
                </p>
                {!view.references.length ? (
                  <p className="mt-5 border-t border-[#303D52] pt-5 text-[14px] text-[#94A3B8]">
                    No references are retained for your enrollment.
                  </p>
                ) : (
                  <ul className="mt-5 divide-y divide-[#303D52]">
                    {view.references.map((reference) => (
                      <li
                        key={reference.id}
                        className="flex flex-wrap items-center justify-between gap-4 py-4"
                      >
                        <div className="min-w-0">
                          <p className="text-[14px] font-semibold text-[#F1F5F9]">
                            Reference version {reference.version}{" "}
                            <span className="ml-2 text-[13px] font-normal text-[#94A3B8]">
                              {reference.state.toLowerCase()}
                            </span>
                          </p>
                          <p className="mt-1 text-[14px] text-[#B8C4D6]">
                            {reference.state === "ACTIVE"
                              ? "Retention ends"
                              : "Recorded expiry"}{" "}
                            {date(reference.expires_at)}
                          </p>
                          {reference.state !== "ACTIVE" && (
                            <p className="mt-1 text-[13px] text-[#94A3B8]">
                              Encrypted payload removed. Historical status
                              metadata retained.
                            </p>
                          )}
                        </div>
                        {reference.state === "ACTIVE" && (
                          <button
                            type="button"
                            className="np-btn np-btn-danger"
                            disabled={busy}
                            onClick={() => {
                              const body = command();
                              void mutate(
                                () =>
                                  deleteEnrollmentReference(reference.id, body),
                                "The reference removal request was processed. Review its current status below.",
                              );
                            }}
                          >
                            Delete reference
                          </button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </>
          )
        ))}
    </div>
  );
}

function Notice({
  policy,
  admin = false,
}: {
  policy: EnrollmentPolicy | null;
  admin?: boolean;
}) {
  return (
    <section className="np-card p-6" aria-labelledby="notice-title">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className={eyebrow}>
            {admin ? "Current institution policy" : "Read before choosing"}
          </p>
          <h2 id="notice-title" className="np-section-title mt-1.5">
            Enrollment notice
          </h2>
        </div>
        <FileText
          size={22}
          className="shrink-0 text-[#60A5FA]"
          aria-hidden="true"
        />
      </div>
      {policy ? (
        <>
          <p className="mt-3 text-[13px] text-[#94A3B8]">
            Policy {policy.version} · Notice {policy.notice_version} ·{" "}
            {policy.enabled ? "Enabled" : "Disabled"}
          </p>
          <p className="mt-4 whitespace-pre-wrap break-words text-[14px] leading-7 text-[#F1F5F9]">
            {policy.notice_text}
          </p>
          <dl className="mt-6 grid gap-4 border-t border-[#303D52] pt-5 text-[14px] sm:grid-cols-2">
            <div>
              <dt className="text-[#94A3B8]">Purpose</dt>
              <dd className="mt-1 leading-6 text-[#F1F5F9]">
                Create an identity reference for institution-managed checks.
              </dd>
            </div>
            <div>
              <dt className="text-[#94A3B8]">Reference retention</dt>
              <dd className="mt-1 leading-6 text-[#F1F5F9]">
                Up to {duration(policy.reference_valid_seconds)}; each reference
                lists its expiry.
              </dd>
            </div>
            <div>
              <dt className="text-[#94A3B8]">Choice validity</dt>
              <dd className="mt-1 text-[#F1F5F9]">{duration(policy.choice_valid_seconds)}</dd>
            </div>
            <div>
              <dt className="text-[#94A3B8]">Declared approval until</dt>
              <dd className="mt-1 text-[#F1F5F9]">
                {date(policy.approved_until)}
                {policy.approved_until &&
                Date.parse(policy.approved_until) <= Date.now()
                  ? " (expired)"
                  : ""}
              </dd>
            </div>
          </dl>
        </>
      ) : (
        <p className="mt-5 text-[14px] leading-6 text-[#B8C4D6]">
          No current enrollment notice is available.{" "}
          {admin
            ? "Record a policy below to make a notice available to students."
            : "You can still choose an assisted alternative, decline biometrics, or request assistance."}
        </p>
      )}
    </section>
  );
}

function PolicyForm({
  policy,
  busy,
  save,
}: {
  policy: EnrollmentPolicy | null;
  busy: boolean;
  save: (body: PolicyCreate) => void;
}) {
  const [enabled, setEnabled] = useState(false);
  return (
    <section
      className="np-card p-6"
      aria-labelledby="policy-form-title"
    >
      <p className={eyebrow}>Institution declaration</p>
      <h2 id="policy-form-title" className="np-section-title mt-1.5">
        Record a policy revision
      </h2>
      <p className="mt-3 max-w-3xl text-[14px] leading-6 text-[#B8C4D6]">
        This records your institution’s declaration of a processing basis. It is
        not legal verification. Enabling a policy does not enable biometric
        capture.
      </p>
      <form
        className="mt-6 space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const until = String(data.get("approved_until") ?? "");
          save({
            command_id: crypto.randomUUID(),
            expected_version: policy?.version ?? 0,
            notice_text: String(data.get("notice_text") ?? ""),
            enabled,
            processing_basis_approval_sha256:
              String(data.get("processing_basis_approval_sha256") ?? "") ||
              null,
            approved_until: until ? new Date(until).toISOString() : null,
            choice_valid_seconds: Number(data.get("choice_valid_seconds")),
            reference_valid_seconds: Number(
              data.get("reference_valid_seconds"),
            ),
          });
        }}
      >
        <label className="np-label block">
          Notice text
          <textarea
            name="notice_text"
            className="np-textarea mt-1.5 min-h-36"
            required
            minLength={20}
            maxLength={4000}
            defaultValue={policy?.notice_text ?? ""}
            disabled={busy}
          />
          <span className="mt-1.5 block text-[13px] font-normal text-[#94A3B8]">
            20–4,000 characters. Include the purpose, retention and assisted
            alternative.
          </span>
        </label>
        <div className="grid min-w-0 gap-5 md:grid-cols-2">
          <label className="np-label min-w-0">
            Processing-basis document SHA-256
            <input
              name="processing_basis_approval_sha256"
              className={input}
              pattern="[0-9a-f]{64}"
              maxLength={64}
              required={enabled}
              disabled={busy}
              autoComplete="off"
            />
            <span className="mt-1.5 block text-[13px] font-normal text-[#94A3B8]">
              64 lowercase hexadecimal characters.
            </span>
          </label>
          <label className="np-label min-w-0">
            Declared approval until
            <input
              name="approved_until"
              type="datetime-local"
              className={input}
              required={enabled}
              disabled={busy}
            />
          </label>
          <label className="np-label">
            Choice validity (seconds)
            <input
              name="choice_valid_seconds"
              type="number"
              className={input}
              min={60}
              max={2592000}
              step={1}
              required
              defaultValue={policy?.choice_valid_seconds ?? 86400}
              disabled={busy}
            />
          </label>
          <label className="np-label">
            Reference retention (seconds)
            <input
              name="reference_valid_seconds"
              type="number"
              className={input}
              min={60}
              max={2592000}
              step={1}
              required
              defaultValue={policy?.reference_valid_seconds ?? 604800}
              disabled={busy}
            />
          </label>
        </div>
        <p className="text-[13px] text-[#94A3B8]">
          Validity and retention must be between 60 and 2,592,000 seconds (30
          days).
        </p>
        <label className="flex items-start gap-3 text-[14px] leading-6 text-[#F1F5F9] cursor-pointer">
          <input
            type="checkbox"
            name="enabled"
            className="mt-1 size-4 shrink-0 accent-[#2563EB]"
            checked={enabled}
            onChange={(event) => setEnabled(event.target.checked)}
            disabled={busy}
          />
          <span>
            Enable this policy declaration. A current processing-basis document
            and approval expiry are required.
          </span>
        </label>
        <button type="submit" className="np-btn np-btn-primary" disabled={busy}>
          Record policy revision
        </button>
      </form>
    </section>
  );
}

function AssistanceRow({
  item,
  busy,
  decide,
}: {
  item: AssistancePage["items"][number];
  busy: boolean;
  decide: (
    decision: AssistanceDecision["decision"],
    reason: AssistanceDecision["reason"],
  ) => void;
}) {
  const [reason, setReason] =
    useState<AssistanceDecision["reason"]>("CONTACT_SUPPORT");
  return (
    <article className="space-y-4 py-5">
      <div className="flex flex-wrap justify-between gap-3">
        <div className="min-w-0">
          <h3 className="break-all text-[15px] font-semibold text-[#F1F5F9]">
            Student <span className="font-mono">{item.student_id}</span>
          </h3>
          <p className="mt-1 text-[13px] text-[#94A3B8]">
            Requested {date(item.requested_at)}
          </p>
        </div>
        <span className="np-badge np-badge-info">{assistanceLabel[item.state]}</span>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="np-label min-w-0 basis-full sm:basis-48 sm:flex-1">
          Arrangement or next step
          <select
            className="np-select mt-1.5"
            value={reason}
            onChange={(event) =>
              setReason(event.target.value as AssistanceDecision["reason"])
            }
            disabled={busy}
          >
            {Object.entries(reasons).map(([value, label]) => (
              <option value={value} key={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="np-btn np-btn-primary"
          disabled={busy || item.state !== "REQUESTED"}
          onClick={() => decide("APPROVED", reason)}
        >
          Approve assistance
        </button>
        <button
          type="button"
          className="np-btn np-btn-danger"
          disabled={busy || item.state !== "REQUESTED"}
          onClick={() => decide("DECLINED", reason)}
        >
          Decline assistance
        </button>
      </div>
    </article>
  );
}
