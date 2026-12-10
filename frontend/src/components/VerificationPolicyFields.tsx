import type { VerificationSettings } from "../services/verificationService";

const input = "np-input mt-1.5 min-w-0 disabled:opacity-40";
const checkbox = "mt-1 size-4 shrink-0 accent-[#2563EB]";
function localDate(value: string) {
  const at = new Date(value);
  return new Date(at.getTime() - at.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
const initial: VerificationSettings = {
  enabled: false,
  notice_text: "",
  basis_sha256: null,
  approved_until: null,
  cadence_seconds: 300,
  cooldown_seconds: 15,
  max_attempts: 3,
  request_ttl_seconds: 30,
};

export default function VerificationPolicyFields({
  value,
  onChange,
}: {
  value: VerificationSettings | null;
  onChange: (value: VerificationSettings | null) => void;
}) {
  const expired =
    !!value?.approved_until && Date.parse(value.approved_until) <= Date.now();
  function number(
    key:
      | "cadence_seconds"
      | "cooldown_seconds"
      | "max_attempts"
      | "request_ttl_seconds",
    label: string,
    min: number,
    max: number,
    help: string,
  ) {
    if (!value) return null;
    return (
      <label className="np-label min-w-0">
        {label}
        <input
          type="number"
          className={input}
          min={min}
          max={max}
          step={1}
          required
          value={value[key]}
          onChange={(event) =>
            onChange({ ...value, [key]: Number(event.target.value) })
          }
        />
        <span className="mt-1.5 block text-[13px] font-normal leading-5 text-[#94A3B8]">
          {help}
        </span>
      </label>
    );
  }
  return (
    <fieldset className="min-w-0 space-y-5 rounded-lg border border-[#303D52] bg-[#151D2E] p-5">
      <legend className="px-2 text-[15px] font-semibold text-[#F1F5F9]">
        Optional verification policy
      </legend>
      <p className="text-[14px] leading-6 text-[#B8C4D6]">
        This records an institutional declaration. It does not enable capture,
        perform an identity check, or constitute independent legal verification.
        The supervised alternative remains available.
      </p>
      <label className="flex items-start gap-3 text-[14px] leading-6 text-[#F1F5F9] cursor-pointer">
        <input
          className={checkbox}
          type="checkbox"
          checked={value !== null}
          onChange={(event) =>
            onChange(event.target.checked ? { ...initial } : null)
          }
        />
        <span>Include a separate verification notice and settings</span>
      </label>
      {value && (
        <>
          <label className="flex items-start gap-3 text-[14px] leading-6 text-[#F1F5F9] cursor-pointer">
            <input
              className={checkbox}
              type="checkbox"
              checked={value.enabled}
              onChange={(event) =>
                onChange({ ...value, enabled: event.target.checked })
              }
            />
            <span>Enable this verification declaration</span>
          </label>
          {expired && (
            <p
              role="note"
              className="border-l-2 border-[#FBBF24] pl-3.5 text-[14px] leading-6 text-[#FBBF24]"
            >
              The declared approval has expired. Historical settings remain
              visible. Disable this declaration or record a current basis and
              future expiry before saving an enabled policy.
            </p>
          )}
          <label className="np-label block">
            Verification notice
            <textarea
              className="np-textarea mt-1.5 min-h-28"
              required
              minLength={20}
              maxLength={4000}
              value={value.notice_text}
              onChange={(event) =>
                onChange({
                  ...value,
                  notice_text: event.target.value.replace(/[\r\n\t]/g, " "),
                })
              }
            />
            <span className="mt-1.5 block text-[13px] font-normal leading-5 text-[#94A3B8]">
              Single paragraph, 20–4,000 characters. Explain the purpose,
              separate choice and assisted alternative.
            </span>
          </label>
          <div className="grid min-w-0 gap-5 md:grid-cols-2">
            <label className="np-label min-w-0">
              Verification processing-basis SHA-256
              <input
                className={input}
                pattern="[0-9a-f]{64}"
                maxLength={64}
                required={value.enabled}
                value={value.basis_sha256 ?? ""}
                onChange={(event) =>
                  onChange({
                    ...value,
                    basis_sha256: event.target.value || null,
                  })
                }
                autoComplete="off"
              />
              <span className="mt-1.5 block text-[13px] font-normal leading-5 text-[#94A3B8]">
                64 lowercase hexadecimal characters. Required when enabled.
              </span>
            </label>
            <label className="np-label min-w-0">
              Verification approval expiry (local time)
              <input
                type="datetime-local"
                className={input}
                required={value.enabled}
                min={
                  value.enabled
                    ? localDate(new Date().toISOString())
                    : undefined
                }
                value={
                  value.approved_until ? localDate(value.approved_until) : ""
                }
                onChange={(event) =>
                  onChange({
                    ...value,
                    approved_until: event.target.value
                      ? new Date(event.target.value).toISOString()
                      : null,
                  })
                }
              />
              <span className="mt-1.5 block text-[13px] font-normal leading-5 text-[#94A3B8]">
                {Intl.DateTimeFormat().resolvedOptions().timeZone}; stored as an
                explicit UTC timestamp.
              </span>
            </label>
            {number(
              "cadence_seconds",
              "Verification cadence (seconds)",
              30,
              3600,
              "30–3,600 seconds between scheduled availability requests.",
            )}
            {number(
              "cooldown_seconds",
              "Verification cooldown (seconds)",
              1,
              300,
              "1–300 seconds between requests.",
            )}
            {number(
              "max_attempts",
              "Maximum verification attempts",
              1,
              3,
              "1–3 attempts per trigger; this does not enable matching.",
            )}
            {number(
              "request_ttl_seconds",
              "Verification request lifetime (seconds)",
              5,
              60,
              "5–60 seconds. Expired requests cannot perform a check.",
            )}
          </div>
        </>
      )}
    </fieldset>
  );
}
