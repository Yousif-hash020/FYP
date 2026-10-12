"""Cross-platform project task runner; Makefile targets delegate here."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

for output_stream in (sys.stdout, sys.stderr):
    # Windows/uv can default to cp1252, while Docker/pip/build tools emit Unicode.
    # Preserve real output and command evidence instead of crashing mid-process.
    if hasattr(output_stream, "reconfigure"):
        output_stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
API = ROOT / "apps" / "api"
COMPOSE = ROOT / "infrastructure" / "compose" / "compose.yml"
RESULTS = ROOT / "artifacts" / "test-results"


class TaskFailure(RuntimeError):
    pass


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print(
        f"+ ({cwd.relative_to(ROOT) if cwd != ROOT else '.'}) {' '.join(command)}",
        flush=True,
    )
    RESULTS.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC)
    sha = subprocess.run(
        [tool("git"), "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    artifact = RESULTS / f"command-{started.strftime('%Y%m%dT%H%M%S%f')}.log"
    with artifact.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )  # noqa: S603
        if process.stdout is not None:
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
        exit_code = process.wait()
    with (RESULTS / "commands.jsonl").open("a", encoding="utf-8") as journal:
        journal.write(
            json.dumps(
                {
                    "command": command,
                    "cwd": str(cwd),
                    "exit_code": exit_code,
                    "started_at": started.isoformat(),
                    "finished_at": datetime.now(UTC).isoformat(),
                    "commit_sha": sha,
                    "platform": sys.platform,
                    "output_artifact": str(artifact.relative_to(ROOT)),
                }
            )
            + "\n"
        )
    if exit_code != 0:
        raise TaskFailure(f"command exited {exit_code}: {' '.join(command)}")


def tool(name: str) -> str:
    resolved = shutil.which(name)
    if not resolved:
        raise TaskFailure(f"required tool is unavailable: {name}")
    return resolved


def uv(*args: str) -> list[str]:
    return [tool("uv"), "run", "--project", str(API), *args]


def npm(*args: str) -> list[str]:
    return [tool("npm"), *args]


def docker_compose(*args: str) -> list[str]:
    return [
        tool("docker"),
        "compose",
        "--env-file",
        str(ROOT / ".env"),
        "-f",
        str(COMPOSE),
        "-f",
        str(ROOT / "infrastructure" / "compose" / "media.yml"),
        *args,
    ]


def write_result(
    task: str, status: str, detail: str, *, sprint: str | None = None
) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": task,
        "status": status,
        "detail": detail,
        "timestamp": datetime.now(UTC).isoformat(),
        "sprint": sprint,
        "commit_sha": subprocess.run(
            [tool("git"), "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip(),
    }
    if task == "verify-sprint" and sprint == "08":
        payload.update(
            scope="AUTOMATED_LOCAL_SOFTWARE_WITH_CONTROLLED_NATIVE_MEDIA",
            acceptance_authority="docs/specifications/SPRINT_08_AUTOMATION_OVERRIDE.md",
            human_native_permission_matrix="HISTORICAL_PARTIAL_NOT_REQUIRED_BY_LATEST_USER_INSTRUCTION",
            automated_capture_matrix="artifacts/test-results/capture-native-auto-matrix.json",
            physical_hardware_and_os_indicators="UNVERIFIED",
            sprint_acceptance=status == "PASS",
        )
    (RESULTS / f"{task}.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def bootstrap() -> None:
    run([tool("uv"), "sync", "--project", str(API), "--frozen"])
    run(npm("ci"), cwd=WEB)
    run(npm("exec", "--", "playwright", "install", "chromium"), cwd=WEB)


def fmt() -> None:
    run(
        uv("ruff", "format", "--check", "src", "tests", "integration_tests", "alembic"),
        cwd=API,
    )
    run(uv("ruff", "format", "--check", str(ROOT / "scripts")))
    run(
        npm(
            "exec",
            "--",
            "prettier",
            "--check",
            "src/services",
            "src/test",
            "src/context/AuthContext.jsx",
            "src/components/ProtectedRoute.jsx",
            "src/components/Sidebar.jsx",
            "src/components/Topbar.jsx",
            "src/components/StudentCapturePanel.tsx",
            "src/pages/Login.jsx",
            "src/pages/Register.jsx",
            "src/pages/Profile.jsx",
            "src/pages/AccessStatus.jsx",
            "src/pages/ExamManagement.tsx",
            "src/pages/AttemptManagement.tsx",
            "src/pages/SessionManagement.jsx",
            "src/pages/admin/DirectoryPeople.tsx",
            "src/pages/admin/AdminDirectory.tsx",
            "src/pages/admin/AdminStudents.jsx",
            "src/pages/admin/AdminInvigilators.jsx",
            "src/App.jsx",
            "src/main.jsx",
            "tests",
            "vite.config.js",
            "playwright.config.ts",
            "playwright.identity.config.ts",
            "playwright.directory.config.ts",
            "playwright.exams.config.ts",
            "playwright.attempts.config.ts",
            "playwright.media.config.ts",
            "playwright.capture.config.ts",
            "playwright.capture-native.config.ts",
            "build",
            "vitest.config.ts",
        ),
        cwd=WEB,
    )


def lint() -> None:
    run(uv("ruff", "check", "src", "tests", "integration_tests", "alembic"), cwd=API)
    run(uv("ruff", "check", str(ROOT / "scripts")))
    run(npm("run", "lint"), cwd=WEB)


def build_all() -> None:
    build_output = ROOT / "artifacts" / "build"
    build_output.mkdir(parents=True, exist_ok=True)
    run([tool("uv"), "build", "--project", str(API), "--out-dir", str(build_output)])
    run(npm("run", "build"), cwd=WEB)


def typecheck() -> None:
    run(uv("mypy", "src", "tests", "integration_tests"), cwd=API)
    run(npm("run", "typecheck"), cwd=WEB)


def test_unit() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(uv("pytest", "tests"), cwd=API)
    run(npm("test"), cwd=WEB)
    run(npm("run", "test:media-sdk"), cwd=WEB)


def test_contract() -> None:
    run(
        uv(
            "pytest",
            "tests/media/test_security.py",
            "-k",
            "jwt_schema",
            "--junitxml=../../artifacts/test-results/api-media-contract.xml",
        ),
        cwd=API,
    )
    run(
        uv(
            "pytest",
            "tests/attempts/test_contracts.py",
            "-k",
            "openapi_contract",
            "--junitxml=../../artifacts/test-results/api-attempts-contract.xml",
        ),
        cwd=API,
    )
    run(
        uv(
            "pytest",
            "tests/exams/test_contracts.py",
            "-k",
            "openapi_contract",
            "--junitxml=../../artifacts/test-results/api-exams-contract.xml",
        ),
        cwd=API,
    )
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(
        uv(
            "pytest",
            "tests/test_health.py",
            "-k",
            "openapi",
            "--junitxml=../../artifacts/test-results/api-health-contract.xml",
        ),
        cwd=API,
    )
    run(
        uv(
            "pytest",
            "tests/identity/test_routes.py",
            "-k",
            "openapi_contract",
            "--junitxml=../../artifacts/test-results/api-identity-contract.xml",
        ),
        cwd=API,
    )
    run([sys.executable, str(ROOT / "scripts" / "verify_source_boundary.py")])
    run(
        uv(
            "pytest",
            "tests/authorization/test_routes.py",
            "-k",
            "openapi_contract",
            "--junitxml=../../artifacts/test-results/api-authorization-contract.xml",
        ),
        cwd=API,
    )
    run(uv("python", str(ROOT / "scripts" / "generate_contracts.py"), "--check"))
    run(
        uv(
            "pytest",
            "tests/directory/test_contracts.py",
            "-k",
            "openapi_contract",
            "--junitxml=../../artifacts/test-results/api-directory-contract.xml",
        ),
        cwd=API,
    )


def verify_bandit_report(path: Path) -> None:
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("errors"), list):
        raise TaskFailure("Bandit did not return a complete scanner report")
    if report["errors"]:
        raise TaskFailure(
            "Bandit skipped files due to scanner errors; security gate is incomplete"
        )
    metrics = report.get("metrics")
    totals = metrics.get("_totals") if isinstance(metrics, dict) else None
    lines = totals.get("loc") if isinstance(totals, dict) else None
    if not isinstance(lines, int) or lines <= 0:
        raise TaskFailure(
            "Bandit did not scan any source lines; security gate is incomplete"
        )


def test_security() -> None:
    report = RESULTS / "bandit.json"
    run(
        uv(
            "bandit",
            "-c",
            "pyproject.toml",
            "-r",
            "src",
            "-f",
            "json",
            "-o",
            str(report),
        ),
        cwd=API,
    )
    verify_bandit_report(report)
    run(uv("pip-audit"), cwd=API)
    run(npm("audit", "--audit-level=high"), cwd=WEB)
    run([sys.executable, str(ROOT / "scripts" / "security_scan.py")])
    run(uv("python", str(ROOT / "scripts" / "license_inventory.py")))


def test_e2e() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(npm("run", "test:e2e"), cwd=WEB)


def test_images() -> None:
    scanner = shutil.which("trivy")
    if not scanner:
        candidate = (
            ROOT
            / "artifacts"
            / "tools"
            / "trivy"
            / "bin"
            / ("trivy.exe" if sys.platform == "win32" else "trivy")
        )
        if candidate.is_file():
            scanner = str(candidate)
    if not scanner:
        raise TaskFailure(
            "Install checksum-verified Trivy 0.75.0; container security gate cannot be skipped"
        )
    cache = ROOT / "artifacts" / "trivy-cache"
    run(
        [
            tool("docker"),
            "build",
            "--target",
            "build",
            "--tag",
            "neuroproctor-enterprise-web-build:development",
            str(WEB),
        ]
    )
    images = {
        "livekit": "neuroproctor-enterprise-livekit:development",
        "livekit-build": "neuroproctor-enterprise-livekit-build:development",
        "api": "neuroproctor-enterprise-api:latest",
        "web": "neuroproctor-enterprise-web:latest",
        "web-build": "neuroproctor-enterprise-web-build:development",
        "keycloak": "neuroproctor-enterprise-keycloak:development",
        "redis": "mirror.gcr.io/library/redis:8-alpine@sha256:3811787313eba226a2ef38658c6ccb91cd5e110edc89c37767de373120a0e5a0",
        "postgres": "neuroproctor-enterprise-postgres:development",
        "rabbitmq": "mirror.gcr.io/library/rabbitmq:4-management-alpine@sha256:3ef7f7e89fed709a78f79b8b5f4e30e1312a1d4089da752e23595566d9d61a95",
    }
    run(
        [
            tool("docker"),
            "build",
            "--target",
            "build",
            "--tag",
            "neuroproctor-enterprise-livekit-build:development",
            str(ROOT / "infrastructure" / "media" / "livekit"),
        ]
    )
    for name, image in images.items():
        run(
            [
                scanner,
                "image",
                "--quiet",
                "--cache-dir",
                str(cache),
                "--scanners",
                "vuln",
                "--severity",
                "HIGH,CRITICAL",
                "--exit-code",
                "1",
                "--format",
                "json",
                "--output",
                str(RESULTS / f"{name}-trivy.json"),
                image,
            ]
        )
    for name, directory in (
        ("infrastructure", ROOT / "infrastructure"),
        ("api", API),
        ("web", WEB),
    ):
        run(
            [
                scanner,
                "config",
                "--quiet",
                "--cache-dir",
                str(cache),
                "--severity",
                "HIGH,CRITICAL",
                "--exit-code",
                "1",
                "--skip-dirs",
                ".venv,node_modules",
                "--format",
                "json",
                "--output",
                str(RESULTS / f"{name}-iac-trivy.json"),
                str(directory),
            ]
        )


def smoke() -> None:
    tool("docker")
    if not (ROOT / ".env").exists():
        raise TaskFailure(
            ".env is required for Compose smoke; copy .env.example and use disposable secrets"
        )
    profiles = (
        "--profile",
        "infra",
        "--profile",
        "identity",
        "--profile",
        "app",
        "--profile",
        "media",
    )
    run(docker_compose(*profiles, "config", "--quiet"))
    run(docker_compose(*profiles, "build"))
    try:
        run(docker_compose(*profiles, "up", "-d", "--wait", "postgres", "livekit"))
        run(uv("python", str(ROOT / "scripts" / "database_setup.py")))
        run(uv("python", str(ROOT / "scripts" / "authorization_integration.py")))
        run(
            docker_compose(
                *profiles,
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "300",
                "redis",
                "media-guard",
                "keycloak",
                "api",
                "web",
            )
        )
        run(
            uv(
                "python",
                "-c",
                (
                    "import httpx; "
                    "assert httpx.get('http://127.0.0.1:8000/health/ready').status_code == 200; "
                    "d=httpx.get('http://127.0.0.1:8081/realms/neuroproctor/.well-known/openid-configuration').json(); "
                    "assert d['issuer']=='http://localhost:8081/realms/neuroproctor'; "
                    "r=httpx.get('http://127.0.0.1:8000/api/v1/auth/login', follow_redirects=False); "
                    "assert r.status_code==302 and 'code_challenge_method=S256' in r.headers['location']"
                ),
            ),
            cwd=API,
        )
        run(uv("python", str(ROOT / "scripts" / "identity_integration.py")))
        run(uv("python", str(ROOT / "scripts" / "media_proxy_smoke.py")))
        # Leave nginx running while API is replaced: catch stale upstream DNS.
        run(
            docker_compose(
                *profiles,
                "up",
                "-d",
                "--no-deps",
                "--force-recreate",
                "--wait",
                "--wait-timeout",
                "60",
                "api",
            )
        )
        run(uv("python", str(ROOT / "scripts" / "identity_resilience.py")))
    finally:
        run(docker_compose(*profiles, "down"))


def dev() -> None:
    profiles = (
        "--profile",
        "infra",
        "--profile",
        "identity",
        "--profile",
        "app",
        "--profile",
        "media",
    )
    run(docker_compose(*profiles, "up", "-d", "--build", "--wait", "postgres"))
    run(uv("python", str(ROOT / "scripts" / "database_setup.py")))
    run(
        docker_compose(
            *profiles,
            "up",
            "-d",
            "--build",
            "--wait",
            "--wait-timeout",
            "300",
            "postgres",
            "redis",
            "keycloak",
            "api",
            "web",
        )
    )


def test_load() -> None:
    run(docker_compose("--profile", "infra", "up", "-d", "--wait", "postgres"))
    run(
        uv(
            "python",
            str(ROOT / "scripts" / "authorization_integration.py"),
            "--mode",
            "load",
        )
    )


def not_applicable(task_name: str, detail: str) -> None:
    print(f"{task_name}: NOT_APPLICABLE - {detail}")
    write_result(task_name, "NOT_APPLICABLE", detail)


def test_all() -> None:
    if os.environ.get("NP_CAPTURE_MANUAL") == "true":
        raise TaskFailure("Automated full verification refuses human-session mode")
    if os.environ.get("NP_NATIVE_SCENARIOS"):
        raise TaskFailure("Full verification refuses a partial native scenario selection")
    for action in (
        fmt,
        lint,
        typecheck,
        build_all,
        test_unit,
        test_contract,
        test_security,
        test_e2e,
        smoke,
        test_images,
    ):
        action()


def verify_sprint(sprint: str | None) -> None:
    if sprint not in {"01", "02", "03", "04", "05", "06", "07", "08"}:
        raise TaskFailure(f"Sprint {sprint or '<missing>'} has no verifier yet")
    verification_started = datetime.now(UTC).timestamp()
    tracked = [
        "apps",
        "services",
        "scripts",
        "packages",
        "infrastructure",
        ".github",
        "tests",
        "ml-training",
        "model_registry",
        ".env.example",
        ".gitattributes",
        "Makefile",
        "docs/specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md",
        "docs/specifications/SPRINT_08_AUTOMATION_OVERRIDE.md",
    ]
    revision = subprocess.run(
        [tool("git"), "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    def code_changes() -> str:
        return subprocess.run(
            [
                tool("git"),
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                *tracked,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    if code_changes():
        raise TaskFailure(
            "Commit implementation changes before binding the full verifier to a revision"
        )
    test_all()
    if sprint == "08":
        matrix_path = RESULTS / "capture-native-auto-matrix.json"
        try:
            matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
            expected = {
                *(f"C{i:02d}" for i in range(1, 7)),
                *(f"M{i:02d}" for i in range(1, 5)),
                *(f"S{i:02d}" for i in range(1, 4)),
                *(f"L{i:02d}" for i in range(1, 7)),
            }
            current_matrix = (
                matrix["status"] == "PASS"
                and matrix["source_commit"] == revision
                and matrix["case_count"] == 19
                and matrix["scenario_count"] == 8
                and set(matrix["passed_cases"]) == expected
                and matrix_path.stat().st_mtime >= verification_started
            )
        except (OSError, ValueError, KeyError, TypeError):
            current_matrix = False
        if not current_matrix:
            raise TaskFailure(
                "Sprint08 requires a fresh complete source-bound automated capture matrix"
            )
    completed_revision = subprocess.run(
        [tool("git"), "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if completed_revision != revision or code_changes():
        raise TaskFailure(
            "Code/revision changed while the verifier ran; rerun the full gate on a stable committed revision"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "task",
        choices=[
            "bootstrap",
            "dev",
            "fmt",
            "lint",
            "build",
            "typecheck",
            "test-unit",
            "test-integration",
            "test-contract",
            "test-security",
            "test-images",
            "test-e2e",
            "test-ai",
            "test-load",
            "test-all",
            "smoke",
            "migrate-up",
            "backup-test",
            "verify-sprint",
            "model-status",
            "test-model-contracts",
            "model-verify",
            "model-smoke",
        ],
    )
    parser.add_argument("--sprint")
    parser.add_argument("--bundle")
    parser.add_argument("--task", dest="model_task")
    return parser.parse_args()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args()
    actions = {
        "bootstrap": bootstrap,
        "dev": dev,
        "fmt": fmt,
        "lint": lint,
        "build": build_all,
        "typecheck": typecheck,
        "test-unit": test_unit,
        "test-integration": smoke,
        "test-contract": test_contract,
        "test-security": test_security,
        "test-images": test_images,
        "test-e2e": test_e2e,
        "test-all": test_all,
        "smoke": smoke,
        "verify-sprint": lambda: verify_sprint(args.sprint),
        "migrate-up": lambda: run(
            uv("python", str(ROOT / "scripts" / "database_setup.py"))
        ),
    }
    try:
        if args.task in actions:
            actions[args.task]()
        elif args.task == "test-load":
            test_load()
        elif args.task in {"test-ai", "backup-test"}:
            detail = (
                "AI contract platform is scheduled for Sprint 11; no models tested"
                if args.task == "test-ai"
                else "Backup/restore engineering is scheduled for Sprint 24; migration rehearsal is not a restore test"
            )
            not_applicable(args.task, detail)
            return 0
        else:
            raise TaskFailure(
                f"{args.task} becomes available in Sprint 11; no model operation was performed"
            )
        write_result(args.task, "PASS", "task completed", sprint=args.sprint)
        return 0
    except TaskFailure as exc:
        write_result(args.task, "FAILED", str(exc), sprint=args.sprint)
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
