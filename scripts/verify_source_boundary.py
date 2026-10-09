"""Verify the Sprint 01 old-backend exclusion boundary."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = [ROOT / "backend", ROOT / "ai_service"]


def main() -> int:
    present = [str(path.relative_to(ROOT)) for path in FORBIDDEN if path.exists()]
    if present:
        print(f"Forbidden legacy source paths are present: {present}")
        return 1
    web = ROOT / "apps" / "web"
    if not (web / "package.json").is_file() or not (web / "src").is_dir():
        print("Extracted frontend is incomplete")
        return 1
    print("Source boundary passed: frontend present; legacy backend/ai_service absent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

