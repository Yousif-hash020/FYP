"""Reject stale, partial or failed browser evidence before accepting the matrix."""

GROUP_CASES = {
    "deadline": {"L05"},
    "permissions": {"C01", "C02", "C03", "C04", "C05", "C06", "M01", "M02", "M04"},
    "screen": {"S02", "S03", "L01"},
    "screen-cancel": {"S01"},
    "recovery": {"M03", "L03", "L04"},
    "navigation": {"L02"},
    "submit": {"L06-submit"},
    "logout": {"L06-logout"},
}
SCOPE = "AUTOMATED_CHROMIUM_NATIVE_APIS_CONTROLLED_DEVICES_REAL_API_POSTGRESQL_SFU"


def validate_matrix(
    records: dict[str, dict[str, object]], run_id: str, source_commit: str
) -> dict[str, object]:
    if set(records) != set(GROUP_CASES):
        raise ValueError("Native matrix has missing or unexpected scenario reports")
    versions: set[str] = set()
    cases: set[str] = set()
    for group, expected in GROUP_CASES.items():
        row = records[group]
        completed = row.get("completedCases")
        if (
            row.get("status") != "passed"
            or row.get("expectedStatus") != "passed"
            or row.get("runId") != run_id
            or row.get("sourceCommit") != source_commit
            or row.get("scope") != SCOPE
            or not isinstance(completed, list)
            or not all(isinstance(case, str) for case in completed)
            or set(completed) != expected
        ):
            raise ValueError(f"Native matrix scenario is failed, stale or incomplete: {group}")
        version = row.get("browserVersion")
        if not isinstance(version, str) or not version:
            raise ValueError("Native matrix browser version is missing")
        versions.add(version)
        if group == "permissions":
            native_ui = row.get("nativePermissionUi")
            if (
                not isinstance(native_ui, list)
                or len(native_ui) != 2
                or not all(
                    isinstance(action, dict)
                    and action.get("status") == "INVOKED_NATIVE_ALLOW"
                    and action.get("scope") == "EXACT_DISPOSABLE_CHROMIUM_WINDOW"
                    and isinstance(action.get("label"), str)
                    for action in native_ui
                )
            ):
                raise ValueError("Native pending-permission UI evidence is missing")
        cases.update("L06" if case.startswith("L06-") else case for case in expected)
    if len(versions) != 1 or len(cases) != 19:
        raise ValueError("Native matrix version or case coverage is inconsistent")
    return {
        "status": "PASS",
        "scope": SCOPE,
        "run_id": run_id,
        "source_commit": source_commit,
        "browser_version": next(iter(versions)),
        "scenario_count": len(records),
        "case_count": len(cases),
        "passed_cases": sorted(cases),
        "physical_hardware_and_os_indicators": "NOT_ATTESTED",
        "acceptance_authority": "docs/specifications/SPRINT_08_AUTOMATION_OVERRIDE.md",
        "sprint_acceptance": False,
        "note": "Matrix PASS only; full source-bound software/security gates are also required.",
    }
