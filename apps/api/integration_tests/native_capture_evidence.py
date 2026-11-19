"""Reject stale, partial or failed browser evidence before accepting the matrix."""

GROUP_CASES = {
    "deadline": {"L05-video-deadline"},
    "permissions": {"C01-video-allow", "C02-video-block", "C07-stale-camera"},
    "screen": {"S02-video-only-screen"},
    "screen-cancel": {"S01-picker-rejected"},
    "recovery": {"L04-video-renewal"},
    "navigation": {"L02-navigation"},
    "submit": {"L03-submit"},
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
        cases.update(expected)
    if len(versions) != 1 or len(cases) != 10:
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
        "capture_mode": "VIDEO_ONLY_NO_AUDIO",
        "permission_decisions": "AUTOMATED_CHROMIUM_OVERRIDE",
        "native_permission_ui": "NOT_ATTESTED",
        "acceptance_authority": "docs/specifications/SPRINT_08_AUTOMATION_OVERRIDE.md",
        "sprint_acceptance": False,
        "note": "Matrix PASS only; full source-bound software/security gates are also required.",
    }
