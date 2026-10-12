from copy import deepcopy

import pytest

from integration_tests.native_capture_evidence import GROUP_CASES, SCOPE, validate_matrix


def records() -> dict[str, dict[str, object]]:
    return {
        group: {
            "status": "passed",
            "expectedStatus": "passed",
            "runId": "current-run",
            "sourceCommit": "current-source",
            "scope": SCOPE,
            "completedCases": sorted(cases),
            "browserVersion": "156.0.8078.4",
            "nativePermissionUi": [
                {
                    "status": "INVOKED_NATIVE_ALLOW",
                    "scope": "EXACT_DISPOSABLE_CHROMIUM_WINDOW",
                    "label": "Allow while visiting the site",
                }
                for _ in range(2)
            ]
            if group == "permissions"
            else [],
        }
        for group, cases in GROUP_CASES.items()
    }


def test_complete_source_bound_matrix_requires_both_terminal_actions() -> None:
    result = validate_matrix(records(), "current-run", "current-source")
    assert result["case_count"] == 19
    assert result["scenario_count"] == 8
    assert result["sprint_acceptance"] is False


@pytest.mark.parametrize(
    "damage",
    [
        "missing-group",
        "stale-run",
        "wrong-source",
        "failed",
        "missing-case",
        "version",
        "scope",
        "expected-failure",
        "native-ui",
    ],
)
def test_invalid_matrix_never_accepts_prior_or_partial_results(damage: str) -> None:
    rows = deepcopy(records())
    if damage == "missing-group":
        del rows["logout"]
    elif damage == "native-ui":
        rows["permissions"]["nativePermissionUi"] = []
    else:
        field, value = {
            "stale-run": ("runId", "old-run"),
            "wrong-source": ("sourceCommit", "old-source"),
            "failed": ("status", "failed"),
            "missing-case": ("completedCases", []),
            "version": ("browserVersion", "different-version"),
            "scope": ("scope", "javascript-media-mocks"),
            "expected-failure": ("expectedStatus", "failed"),
        }[damage]
        rows["logout"][field] = value
    with pytest.raises(ValueError):
        validate_matrix(rows, "current-run", "current-source")
