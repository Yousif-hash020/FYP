import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, expect, it } from "vitest";
import VerificationPolicyFields from "../../src/components/VerificationPolicyFields";
import type { VerificationSettings } from "../../src/services/verificationService";

afterEach(cleanup);
it("keeps optional settings disabled by default, enforces bounded declarations and preserves expired settings when disabled", () => {
  const historical: VerificationSettings = {
    enabled: true,
    notice_text:
      "Synthetic institution notice. A supervised alternative is available.",
    basis_sha256: "a".repeat(64),
    approved_until: "2020-01-01T00:00:00Z",
    cadence_seconds: 600,
    cooldown_seconds: 30,
    max_attempts: 2,
    request_ttl_seconds: 45,
  };
  function Editor({ initial }: { initial: VerificationSettings | null }) {
    const [policy, setPolicy] = useState({
      camera_required: false,
      verification: initial,
    });
    return (
      <form>
        <label>
          <input
            type="checkbox"
            checked={policy.camera_required}
            onChange={(event) =>
              setPolicy({ ...policy, camera_required: event.target.checked })
            }
          />
          Camera policy
        </label>
        <VerificationPolicyFields
          value={policy.verification}
          onChange={(verification) => setPolicy({ ...policy, verification })}
        />
        <output aria-label="policy value">
          {JSON.stringify(policy.verification)}
        </output>
      </form>
    );
  }
  const page = render(<Editor initial={null} />);
  expect(
    screen.getByRole("checkbox", { name: /Include a separate/ }),
  ).not.toBeChecked();
  expect(screen.getByLabelText("policy value")).toHaveTextContent("null");
  fireEvent.click(screen.getByRole("checkbox", { name: /Include a separate/ }));
  expect(
    screen.getByRole("checkbox", {
      name: "Enable this verification declaration",
    }),
  ).not.toBeChecked();
  const cadence = screen.getByRole("spinbutton", {
    name: /Verification cadence/,
  });
  expect(cadence).toHaveAttribute("min", "30");
  expect(cadence).toHaveAttribute("max", "3600");
  fireEvent.change(cadence, { target: { value: "29" } });
  expect(cadence).toBeInvalid();
  expect(
    screen.getByRole("spinbutton", { name: /Maximum verification attempts/ }),
  ).toHaveAttribute("max", "3");
  expect(
    screen.getByRole("spinbutton", { name: /Verification request lifetime/ }),
  ).toHaveAttribute("max", "60");
  page.unmount();
  render(<Editor initial={historical} />);
  expect(screen.getByText(/The declared approval has expired/)).toBeVisible();
  fireEvent.click(screen.getByRole("checkbox", { name: "Camera policy" }));
  expect(
    JSON.parse(screen.getByLabelText("policy value").textContent!),
  ).toEqual(historical);
  fireEvent.click(
    screen.getByRole("checkbox", {
      name: "Enable this verification declaration",
    }),
  );
  expect(
    JSON.parse(screen.getByLabelText("policy value").textContent!),
  ).toEqual({ ...historical, enabled: false });
  expect(
    screen.getByRole("textbox", { name: /Verification notice/ }),
  ).toHaveAttribute("minlength", "20");
  expect(
    screen.getByRole("textbox", { name: /Verification processing-basis/ }),
  ).toHaveAttribute("pattern", "[0-9a-f]{64}");
});
