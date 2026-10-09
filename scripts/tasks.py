"""Cross-platform project task runner; Makefile targets delegate here."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
API = ROOT / "apps" / "api"
COMPOSE = ROOT / "infrastructure" / "compose" / "compose.yml"
RESULTS = ROOT / "artifacts" / "test-results"


class TaskFailure(RuntimeError):
    pass


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print(f"+ ({cwd.relative_to(ROOT) if cwd != ROOT else '.'}) {' '.join(command)}", flush=True)
    completed = subprocess.run(command, cwd=cwd, check=False)  # noqa: S603
    if completed.returncode != 0:
        raise TaskFailure(f"command exited {completed.returncode}: {' '.join(command)}")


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
    return [tool("docker"), "compose", "--env-file", str(ROOT / ".env"), "-f", str(COMPOSE), *args]


def write_result(task: str, status: str, detail: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = {
        "task": task,
        "status": status,
        "detail": detail,
        "timestamp": datetime.now(UTC).isoformat(),
    }
    (RESULTS / f"{task}.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def bootstrap() -> None:
    run([tool("uv"), "sync", "--project", str(API), "--frozen"])
    run(npm("ci"), cwd=WEB)
    run([str(WEB / "node_modules" / ".bin" / "playwright.cmd"), "install", "chromium"], cwd=WEB)


def fmt() -> None:
    run(uv("ruff", "format", "--check", "src", "tests"), cwd=API)
    run(
        npm(
            "exec",
            "--",
            "prettier",
            "--check",
            "src/services",
            "src/test",
            "tests",
            "playwright.config.ts",
            "vitest.config.ts",
        ),
        cwd=WEB,
    )


def lint() -> None:
    run(uv("ruff", "check", "src", "tests"), cwd=API)
    run(npm("run", "lint"), cwd=WEB)


def build_all() -> None:
    build_output = ROOT / "artifacts" / "build"
    build_output.mkdir(parents=True, exist_ok=True)
    run([tool("uv"), "build", "--project", str(API), "--out-dir", str(build_output)])
    run(npm("run", "build"), cwd=WEB)


def typecheck() -> None:
    run(uv("mypy", "src", "tests"), cwd=API)
    run(npm("run", "typecheck"), cwd=WEB)


def test_unit() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(uv("pytest", "tests"), cwd=API)
    run(npm("test"), cwd=WEB)


def test_contract() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(uv("pytest", "tests/test_health.py", "-k", "openapi"), cwd=API)
    run([sys.executable, str(ROOT / "scripts" / "verify_source_boundary.py")])


def test_security() -> None:
    run(uv("bandit", "-c", "pyproject.toml", "-r", "src"), cwd=API)
    run(uv("pip-audit"), cwd=API)
    run(npm("audit", "--audit-level=high"), cwd=WEB)
    run([sys.executable, str(ROOT / "scripts" / "security_scan.py")])


def test_e2e() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    run(npm("run", "test:e2e"), cwd=WEB)


def smoke() -> None:
    tool("docker")
    if not (ROOT / ".env").exists():
        raise TaskFailure(".env is required for Compose smoke; copy .env.example and use disposable secrets")
    run(docker_compose("--profile", "infra", "--profile", "app", "config", "--quiet"))
    run(docker_compose("--profile", "infra", "--profile", "app", "build"))
    run(docker_compose("--profile", "infra", "--profile", "app", "up", "-d", "--wait"))
    try:
        run(uv("python", "-c", "import httpx; assert httpx.get('http://127.0.0.1:8000/health/ready').status_code == 200"), cwd=API)
    finally:
        run(docker_compose("--profile", "infra", "--profile", "app", "down"))


def not_applicable(task_name: str, detail: str) -> None:
    print(f"{task_name}: NOT_APPLICABLE - {detail}")
    write_result(task_name, "NOT_APPLICABLE", detail)


def test_all() -> None:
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
    ):
        action()


def verify_sprint(sprint: str | None) -> None:
    if sprint != "01":
        raise TaskFailure(f"Sprint {sprint or '<missing>'} has no verifier yet")
    test_all()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "task",
        choices=[
            "bootstrap", "dev", "fmt", "lint", "build", "typecheck", "test-unit",
            "test-integration", "test-contract", "test-security", "test-e2e",
            "test-ai", "test-load", "test-all", "smoke", "migrate-up",
            "backup-test", "verify-sprint", "model-status", "test-model-contracts",
            "model-verify", "model-smoke",
        ],
    )
    parser.add_argument("--sprint")
    parser.add_argument("--bundle")
    parser.add_argument("--task", dest="model_task")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    actions = {
        "bootstrap": bootstrap,
        "dev": lambda: run(docker_compose("--profile", "infra", "--profile", "app", "up", "--build")),
        "fmt": fmt,
        "lint": lint,
        "build": build_all,
        "typecheck": typecheck,
        "test-unit": test_unit,
        "test-integration": test_unit,
        "test-contract": test_contract,
        "test-security": test_security,
        "test-e2e": test_e2e,
        "test-all": test_all,
        "smoke": smoke,
        "verify-sprint": lambda: verify_sprint(args.sprint),
    }
    try:
        if args.task in actions:
            actions[args.task]()
        elif args.task in {"test-ai", "test-load", "migrate-up", "backup-test"}:
            not_applicable(args.task, "No applicable Sprint 01 component exists")
        else:
            raise TaskFailure(f"{args.task} becomes available in Sprint 11; no model operation was performed")
        write_result(args.task, "PASS", "task completed")
        return 0
    except TaskFailure as exc:
        write_result(args.task, "FAILED", str(exc))
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

