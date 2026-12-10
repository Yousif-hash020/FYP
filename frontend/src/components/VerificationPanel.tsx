import { useContext, useEffect, useId, useRef, useState } from "react";
import { isAxiosError } from "axios";
import { FileText, Info, RefreshCw } from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import {
  hasRole,
  type AuthorizationContext,
} from "../services/authorizationService";
import type { Attempt } from "../services/attemptService";
import { apiErrorMessage } from "../services/httpClient";
import {
  readVerification,
  verificationCommand,
  type VerificationCommand,
  type VerificationView,
} from "../services/verificationService";

const button = "np-btn disabled:cursor-not-allowed disabled:opacity-40";
const eyebrow = "text-[12px] font-semibold uppercase tracking-wider text-[#94A3B8]";
const choices = {
  BIOMETRIC: "Biometric verification selected",
  ASSISTED: "Assisted alternative selected",
  DECLINED: "Biometric verification declined",
};
const triggers: Record<string, string> = {
  PRE_EXAM: "Before the exam",
  CADENCE: "Scheduled availability",
  RECONNECT: "After reconnection",
  STAFF_REQUEST: "Staff request",
};
const explanations: Record<string, string> = {
  POLICY_DISABLED:
    "Your institution has not enabled a verification policy. You can still choose an assisted alternative or decline.",
  PROCESSING_NOT_AUTHORIZED:
    "The institution’s declared processing basis is unavailable or expired. Assistance remains available.",
  CHOICE_REQUIRED:
    "Review the current notice and record a verification choice before checking availability.",
  ASSISTED_OR_DECLINED:
    "Your preference does not authorize biometric verification. Arrange an assisted alternative through your institution.",
  ENROLLMENT_REQUIRED:
    "A current enrollment reference choice is also required. Review your separate enrollment choice or arrange assistance.",
  MODEL_NOT_CONFIGURED:
    "No accepted verification model is configured. Request an assisted alternative; no identity check has been performed.",
  MODEL_RUNTIME_UNAVAILABLE:
    "The verification service is unavailable. An accepted model record does not perform an identity check.",
  VERIFICATION_NOT_IMPLEMENTED:
    "Identity checking is unavailable. The recorded metadata is not an identity result.",
  REFERENCE_UNAVAILABLE:
    "A current authorized enrollment reference is unavailable. Review enrollment or request assistance.",
  NOT_CHECKED:
    "No availability check has been requested. No identity check has been performed.",
  REQUEST_EXPIRED:
    "The availability request expired. Refresh the current attempt before trying again.",
  AUTHORIZATION_CHANGED:
    "Your authorization changed during the request. Refresh the current attempt and review your choice.",
  SCOPE_DENIED:
    "This attempt is not currently eligible for an availability check. Refresh or contact assigned staff.",
  SCOPE_CHANGED:
    "The current attempt details changed. Refresh before requesting availability again.",
  PRIVATE_PORT_UNAVAILABLE:
    "The verification service could not be reached. No identity check has been performed.",
  CLOCK_INVALID:
    "Server timing could not be confirmed. Refresh or contact assigned staff.",
  HISTORY_LIMIT:
    "The availability-check limit has been reached. Contact your institution to arrange assistance.",
  COOLDOWN:
    "An availability request was made recently. Wait before requesting another check.",
  NOT_DUE: "Another scheduled availability request is not due yet.",
  DUPLICATE:
    "This availability request is already recorded. Refresh to review its metadata.",
  REQUEST_IN_FLIGHT:
    "An availability request is already pending. Refresh to review its metadata.",
  RETRY_LIMIT:
    "The retry limit has been reached. Contact your institution for an assisted alternative.",
  TERMINAL:
    "This attempt is closed for availability checks. You can still manage your verification choice.",
  TRIGGER_INVALID:
    "An availability request is not currently due for this attempt. Refresh or contact assigned staff.",
};
const explain = (reason: string) =>
  explanations[reason] ??
  "Verification is unavailable. Refresh or contact your institution for assistance.";
const date = (value: string) => new Date(value).toLocaleString();

type Props = {
  attempt: Attempt;
  deviceId: string;
  ownedLease: boolean;
  parentBusy?: boolean;
};

export default function VerificationPanel(props: Props) {
  const { authorization } = useContext(AuthContext);
  const context = authorization as AuthorizationContext | null;
  if (
    !context ||
    !hasRole(context, ["student"]) ||
    context.principal.id !== props.attempt.student_id ||
    context.principal.institution_id !== props.attempt.institution_id
  )
    return null;
  return (
    <ParticipantVerification
      key={`${context.principal.id}:${context.principal.institution_id}:${props.attempt.id}`}
      {...props}
    />
  );
}

function ParticipantVerification({
  attempt,
  deviceId,
  ownedLease,
  parentBusy = false,
}: Props) {
  const titleId = useId();
  const [view, setView] = useState<VerificationView | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [withdrawal, setWithdrawal] = useState(false);
  const [retryable, setRetryable] = useState(false);
  const generation = useRef(0);
  const writing = useRef(false);
  const pending = useRef<VerificationCommand | null>(null);

  function clearPrivate() {
    setView(null);
    setAcknowledged(false);
    setWithdrawal(false);
    setStatus("");
  }

  useEffect(() => {
    const stamp = ++generation.current;
    writing.current = true;
    pending.current = null;
    setRetryable(false);
    setView(null);
    setAcknowledged(false);
    setWithdrawal(false);
    setError("");
    setStatus("");
    setBusy(true);
    void readVerification(attempt.id)
      .then((data) => {
        if (stamp === generation.current) setView(data);
      })
      .catch((failure) => {
        if (stamp === generation.current) setError(apiErrorMessage(failure));
      })
      .finally(() => {
        if (stamp === generation.current) {
          writing.current = false;
          setBusy(false);
        }
      });
    return () => {
      generation.current += 1;
      pending.current = null;
    };
  }, [
    attempt.id,
    attempt.current_policy_version,
    attempt.lease_generation,
    attempt.path,
    attempt.effective_state,
    attempt.acknowledgement_current,
    deviceId,
    ownedLease,
  ]);

  async function refresh() {
    if (writing.current) return;
    const stamp = ++generation.current;
    writing.current = true;
    setBusy(true);
    clearPrivate();
    setError("");
    try {
      const data = await readVerification(attempt.id);
      if (stamp === generation.current) setView(data);
    } catch (failure) {
      if (stamp === generation.current) {
        if (
          isAxiosError(failure) &&
          [401, 403].includes(failure.response?.status ?? 0)
        ) {
          pending.current = null;
          setRetryable(false);
        }
        setError(apiErrorMessage(failure));
      }
    } finally {
      if (stamp === generation.current) {
        writing.current = false;
        setBusy(false);
      }
    }
  }

  const notice = view?.policy;
  const closed =
    ["SUBMITTED", "ENDED"].includes(attempt.effective_state) ||
    Date.parse(attempt.exam.end_at) <= Date.now();
  const currentNotice =
    !!notice?.enabled &&
    notice.processing_basis_recorded &&
    !!notice.approved_until &&
    Date.parse(notice.approved_until) > Date.now() &&
    !closed;
  const eligibleAttempt =
    ownedLease &&
    attempt.path === "standard" &&
    attempt.acknowledgement_current &&
    ["CHECK_IN", "READY", "ACTIVE"].includes(attempt.effective_state) &&
    !closed;
  const canCheck =
    eligibleAttempt &&
    currentNotice &&
    view?.choice === "BIOMETRIC" &&
    !view.withdrawn_at &&
    view.choice_policy_version === notice?.version;

  async function submit(body: VerificationCommand) {
    if (writing.current) return;
    const stamp = ++generation.current;
    writing.current = true;
    pending.current = body;
    setBusy(true);
    setError("");
    setStatus("");
    setAcknowledged(false);
    setWithdrawal(false);
    setRetryable(false);
    let saved = false;
    try {
      await verificationCommand(attempt.id, body);
      saved = true;
      if (stamp !== generation.current) return;
      pending.current = null;
      const data = await readVerification(attempt.id);
      if (stamp !== generation.current) return;
      setView(data);
      setStatus(
        body.action === "WITHDRAW"
          ? "Verification choice withdrawn. Enrollment references are managed separately."
          : body.action === "CHECK"
            ? "Availability metadata refreshed. No identity check was performed."
            : "Verification preference recorded. This is not an identity result.",
      );
    } catch (failure) {
      if (stamp !== generation.current) return;
      clearPrivate();
      const uncertain = !saved && (!isAxiosError(failure) || !failure.response);
      if (uncertain) setRetryable(true);
      else pending.current = null;
      if (
        isAxiosError(failure) &&
        [
          "VERIFICATION_REVISION_CONFLICT",
          "VERIFICATION_NOTICE_CHANGED",
        ].includes(failure.response?.data?.code)
      ) {
        try {
          const data = await readVerification(attempt.id);
          if (stamp !== generation.current) return;
          setView(data);
          setError(
            "Your verification details or notice changed. Review the refreshed notice before trying again.",
          );
        } catch (refreshFailure) {
          if (stamp === generation.current)
            setError(apiErrorMessage(refreshFailure));
        }
      } else
        setError(
          uncertain
            ? "The last request could not be confirmed. Retry it using the same request, or refresh the metadata."
            : apiErrorMessage(failure),
        );
    } finally {
      if (stamp === generation.current) {
        writing.current = false;
        setBusy(false);
      }
    }
  }

  function command(action: VerificationCommand["action"]) {
    if (
      !view ||
      retryable ||
      (action === "CHOOSE_BIOMETRIC" && (!acknowledged || !currentNotice)) ||
      (action === "CHECK" && (!canCheck || parentBusy))
    )
      return;
    const body: VerificationCommand = {
      command_id: crypto.randomUUID(),
      expected_revision: view.revision,
      action,
      ...(action === "CHOOSE_BIOMETRIC" && notice
        ? {
            policy_version: notice.version,
            notice_sha256: notice.notice_sha256,
          }
        : {}),
      ...(action === "CHECK"
        ? { device_id: deviceId, lease_generation: attempt.lease_generation }
        : {}),
    };
    void submit(body);
  }

  return (
    <section
      aria-labelledby={titleId}
      className="min-w-0 rounded-lg border border-[#303D52] bg-[#101625] p-6"
    >
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className={eyebrow}>Separate participant choice</p>
          <h3
            id={titleId}
            className="np-section-title mt-1.5"
          >
            Your verification choice
          </h3>
          <p className="mt-2 max-w-3xl text-[14px] leading-6 text-[#B8C4D6]">
            This choice covers identity checks during this exam. It is separate
            from enrollment reference storage and permission to use your camera.
          </p>
        </div>
        <button
          type="button"
          className={button}
          disabled={busy}
          onClick={() => void refresh()}
        >
          <RefreshCw size={15} aria-hidden="true" />
          Refresh verification metadata
        </button>
      </header>
      <div aria-live="polite" aria-atomic="true" className="mt-4">
        {busy && (
          <p role="status" className="text-[14px] text-[#94A3B8]">
            Loading verification metadata…
          </p>
        )}
        {status && (
          <p
            role="status"
            className="border-l-4 border-[#60A5FA] bg-[#151D2E] py-2.5 pl-3.5 text-[14px] leading-6 text-[#F1F5F9]"
          >
            {status}
          </p>
        )}
      </div>
      {error && (
        <p
          role="alert"
          className="mt-4 rounded-lg border border-red-400/35 bg-red-500/10 p-4 text-[14px] leading-6 text-[#F87171]"
        >
          {error}
        </p>
      )}
      {retryable && (
        <div className="mt-4 rounded-lg border border-[#303D52] bg-[#151D2E] p-4">
          <p className="text-[14px] leading-6 text-[#B8C4D6]">
            Retrying preserves the original request and does not record a second
            choice.
          </p>
          <button
            type="button"
            className={`${button} mt-3`}
            disabled={
              busy ||
              (pending.current?.action === "CHECK" &&
                (!eligibleAttempt || parentBusy))
            }
            onClick={() => {
              if (pending.current) void submit(pending.current);
            }}
          >
            Retry last request
          </button>
        </div>
      )}
      {view ? (
        <>
          <div className="mt-5 grid min-w-0 items-start gap-6 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
            <section aria-label="Verification notice" className="min-w-0">
              <div className="flex items-center gap-2">
                <FileText
                  size={18}
                  className="text-[#60A5FA]"
                  aria-hidden="true"
                />
                <h4 className="text-[16px] font-semibold text-[#F1F5F9]">Verification notice</h4>
              </div>
              {notice ? (
                <>
                  <p className="mt-2 text-[13px] text-[#94A3B8]">
                    Policy version {notice.version} ·{" "}
                    {notice.enabled ? "Enabled" : "Disabled"}
                  </p>
                  <p className="mt-4 whitespace-pre-wrap break-words text-[14px] leading-7 text-[#F1F5F9]">
                    {notice.notice_text}
                  </p>
                  <dl className="mt-4 space-y-3 border-t border-[#303D52] pt-4 text-[14px]">
                    <div>
                      <dt className="text-[#94A3B8]">Purpose</dt>
                      <dd className="mt-1 leading-6 text-[#F1F5F9]">
                        Identity checks during the exam.
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[#94A3B8]">
                        Declared approval expiry
                      </dt>
                      <dd className="mt-1 text-[#F1F5F9]">
                        {notice.approved_until
                          ? `${date(notice.approved_until)}${Date.parse(notice.approved_until) <= Date.now() ? " (expired)" : ""}`
                          : "No current expiry declared"}
                      </dd>
                    </div>
                  </dl>
                </>
              ) : (
                <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                  No verification notice is available for this exam. You can
                  still choose an assisted alternative or decline.
                </p>
              )}
            </section>
            <section
              aria-label="Record verification preference"
              className="min-w-0 border-t border-[#303D52] pt-5 xl:border-l xl:border-t-0 xl:pl-6 xl:pt-0"
            >
              <p className={eyebrow}>Current preference</p>
              <p className="mt-2 text-[18px] font-semibold text-[#F1F5F9]">
                {view.withdrawn_at
                  ? "Verification choice withdrawn"
                  : view.choice
                    ? choices[view.choice]
                    : "No verification choice recorded"}
              </p>
              {view.withdrawn_at && (
                <p className="mt-2 text-[13px] leading-5 text-[#94A3B8]">
                  Withdrawn {date(view.withdrawn_at)}. Choice and check-status
                  metadata remains available as history.
                </p>
              )}
              <label className="mt-4 flex cursor-pointer items-start gap-3 text-[14px] leading-6 text-[#F1F5F9]">
                <input
                  type="checkbox"
                  checked={acknowledged}
                  disabled={busy || retryable || !currentNotice}
                  className="mt-1 size-4 shrink-0 accent-[#2563EB]"
                  onChange={(event) => setAcknowledged(event.target.checked)}
                />
                <span>
                  I have read the current verification notice and understand its
                  purpose and assisted alternative.
                </span>
              </label>
              <div className="mt-4 flex flex-wrap gap-3">
                <button
                  type="button"
                  className="np-btn np-btn-primary"
                  disabled={
                    busy || retryable || !acknowledged || !currentNotice
                  }
                  onClick={() => command("CHOOSE_BIOMETRIC")}
                >
                  Choose biometric verification
                </button>
                <button
                  type="button"
                  className={button}
                  disabled={busy || retryable}
                  onClick={() => command("CHOOSE_ASSISTED")}
                >
                  Choose assisted alternative
                </button>
                <button
                  type="button"
                  className={button}
                  disabled={busy || retryable}
                  onClick={() => command("DECLINE")}
                >
                  Decline verification
                </button>
              </div>
              <p className="mt-3 text-[14px] leading-6 text-[#B8C4D6]">
                An assisted choice records a preference. Contact your
                institution to arrange support; it does not approve or verify
                identity.
              </p>
              {view.choice && !view.withdrawn_at && (
                <div className="mt-4 border-t border-[#303D52] pt-4">
                  {withdrawal ? (
                    <div
                      role="group"
                      aria-label="Confirm verification withdrawal"
                    >
                      <p className="text-[14px] leading-6 text-[#F1F5F9]">
                        Withdraw your verification choice? Any separately
                        retained enrollment reference is managed on the
                        enrollment page.
                      </p>
                      <div className="mt-3 flex flex-wrap gap-3">
                        <button
                          type="button"
                          className="np-btn np-btn-danger"
                          disabled={busy || retryable}
                          onClick={() => command("WITHDRAW")}
                        >
                          Confirm verification withdrawal
                        </button>
                        <button
                          type="button"
                          className={button}
                          disabled={busy}
                          onClick={() => setWithdrawal(false)}
                        >
                          Cancel withdrawal
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button"
                      className={button}
                      disabled={busy || retryable}
                      onClick={() => setWithdrawal(true)}
                    >
                      Withdraw verification choice
                    </button>
                  )}
                </div>
              )}
            </section>
          </div>
          <section
            aria-label="Verification availability"
            className="mt-6 rounded-lg border-l-4 border-l-[#60A5FA] border border-[#303D52] bg-[#151D2E] p-5"
          >
            <div className="flex items-start gap-3">
              <Info size={21} className="mt-1 shrink-0 text-[#60A5FA]" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className={eyebrow}>Identity check status</p>
                <h4 className="mt-1.5 text-[18px] font-semibold text-[#F1F5F9]">
                  NOT_ANALYZED
                </h4>
                <p className="mt-2 text-[14px] leading-6 text-[#F1F5F9]">{explain(view.reason)}</p>
                <p className="mt-2 text-[14px] leading-6 text-[#B8C4D6]">
                  No capture or identity decision is available. Refreshing
                  metadata does not request a check.
                </p>
                <button
                  type="button"
                  className={`${button} mt-4`}
                  disabled={busy || retryable || parentBusy || !canCheck}
                  onClick={() => command("CHECK")}
                >
                  Check availability
                </button>
                {!eligibleAttempt && (
                  <p className="mt-3 text-[13px] leading-6 text-[#94A3B8]">
                    An availability request needs this page’s existing device
                    lease, current exam acknowledgement and an eligible standard
                    check-in or active attempt. Closed attempts can still manage
                    their choice.
                  </p>
                )}
              </div>
            </div>
          </section>
          <section aria-label="Recent verification requests" className="mt-5">
            <h4 className="text-[15px] font-semibold text-[#F1F5F9]">
              Recent availability requests
            </h4>
            {view.recent_checks.length ? (
              <ul className="mt-3 divide-y divide-[#303D52]">
                {view.recent_checks.slice(0, 5).map((check) => (
                  <li key={check.id} className="py-3 text-[14px]">
                    <div className="flex flex-wrap justify-between gap-2">
                      <span className="font-medium text-[#F1F5F9]">
                        {triggers[check.kind] ?? "Availability request"}
                      </span>
                      <time
                        dateTime={check.created_at}
                        className="text-[13px] text-[#94A3B8]"
                      >
                        {date(check.created_at)}
                      </time>
                    </div>
                    <p className="mt-1 leading-6 text-[#B8C4D6]">
                      {explain(check.reason)}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-[14px] leading-6 text-[#94A3B8]">
                No availability requests are recorded.
              </p>
            )}
          </section>
        </>
      ) : (
        !busy &&
        !retryable && (
          <p className="mt-4 text-[14px] leading-6 text-[#B8C4D6]">
            Refresh to load current verification metadata before making a
            choice.
          </p>
        )
      )}
      {!view && (
        <section
          aria-label="Verification availability"
          className="mt-6 rounded-lg border-l-4 border-l-[#60A5FA] border border-[#303D52] bg-[#151D2E] p-5"
        >
          <p className={eyebrow}>Identity check status</p>
          <h4 className="mt-1.5 text-[18px] font-semibold text-[#F1F5F9]">
            NOT_ANALYZED
          </h4>
          <p className="mt-2 text-[14px] leading-6 text-[#B8C4D6]">
            {busy
              ? "Current metadata is loading."
              : "Current verification metadata is unavailable."}{" "}
            No capture or identity decision is available. Refresh metadata to
            review your choice.
          </p>
        </section>
      )}
      <a
        href="/app/enrollment"
        className="mt-5 inline-block min-h-11 py-3 text-[14px] font-medium text-[#60A5FA] underline decoration-[#60A5FA]/50 underline-offset-4 hover:decoration-[#60A5FA]"
      >
        Enrollment, reference removal &amp; assistance
      </a>
    </section>
  );
}
