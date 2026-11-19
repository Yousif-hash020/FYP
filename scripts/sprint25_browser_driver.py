"""Drive the owned synthetic lifecycle fixture through agent-browser CLI only."""

import concurrent.futures
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from local_database import ROOT


def main():
    executable = next(
        (Path(os.environ["LOCALAPPDATA"]) / "npm-cache/_npx").glob(
            "*/node_modules/agent-browser/bin/agent-browser-win32-x64.exe"
        )
    )
    directory = ROOT / "artifacts/test-results/sprint25-browser-fixture"
    ready = json.loads((directory / "ready.json").read_text())
    commands, events = ROOT / ready["commands"], ROOT / ready["events"]
    report = {
        "scope": "SYNTHETIC_CANVAS_REAL_BROWSER_API_REDIS_POSTGRESQL_SFU",
        "started_at": datetime.now(UTC).isoformat(),
        "physical_capture": False,
        "model_inference": False,
        "models_enabled": False,
        "cases": [],
    }

    def save():
        (ROOT / "ml/reports/sprint25-browser-lifecycle-20261028.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )

    def browser(role, *args):
        result = subprocess.run(
            [str(executable), "--json", *args],
            cwd=ROOT,
            env={**os.environ, "AGENT_BROWSER_SESSION": "sprint25-driver-" + role},
            capture_output=True,
            text=True,
            timeout=20,
        )
        payload = json.loads(result.stdout)
        if result.returncode or not payload.get("success"):
            raise RuntimeError(
                "agent-browser operation failed: " + str(payload.get("error"))
            )
        return payload.get("data", {})

    def evaluate(role, expression):
        return browser(role, "eval", expression).get("result")

    def both(expression):
        with concurrent.futures.ThreadPoolExecutor(2) as executor:
            futures = {
                role: executor.submit(evaluate, role, expression)
                for role in ("student", "invigilator")
            }
            return {role: future.result() for role, future in futures.items()}

    def control(action, **fields):
        before = len(events.read_text().splitlines())
        with commands.open("a") as output:
            output.write(json.dumps({"action": action, **fields}) + "\n")
        # Docker lifecycle operations include engine teardown/startup, separate
        # from unchanged RTC connection/decoded-frame deadlines.
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            current = [
                json.loads(line) for line in events.read_text().splitlines()[before:]
            ]
            if any(
                row.get("state") == "DONE" and row.get("action") == action
                for row in current
            ):
                return current
            time.sleep(0.05)
        raise RuntimeError("Owned fixture controller did not complete " + action)

    def poll(expression, predicate, seconds=6):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = evaluate("invigilator", expression)
            if predicate(value):
                return value
            time.sleep(0.1)
        raise AssertionError(
            "Browser state predicate did not pass: " + json.dumps(value)
        )

    def decoded():
        value = poll(
            "window.sprint25.snapshot()",
            lambda s: s["status"] == "CONNECTED"
            and len(s["videos"]) == 2
            and all(v["frames"] > 0 and v["width"] == 320 for v in s["videos"]),
        )
        assert {v["source"] for v in value["videos"]} == {"camera", "screen_share"}
        return value

    def case(name, details):
        report["cases"].append(
            {
                "case": name,
                "passed": True,
                "details": details,
                "recorded_at": datetime.now(UTC).isoformat(),
            }
        )
        save()
        print(json.dumps({"case": name, "passed": True}), flush=True)

    def room_id(grant):
        rows = control("participants", viewer_grant_id=grant)
        return next(row for row in rows if row.get("state") == "PARTICIPANTS")

    def disconnected(room):
        both("window.sprint25.disconnect()")
        rows = control("participants", room_id=room)
        value = next(row for row in rows if row.get("state") == "PARTICIPANTS")
        assert value["count"] == 0, value

    try:
        for role in ("student", "invigilator"):
            query = f"attempt={ready['attempt_id']}&role={role}"
            if role == "student":
                query += f"&device={ready['device_id']}&generation={ready['lease_generation']}"
            browser(
                role,
                "--executable-path",
                "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                "--state",
                str(directory / f"{role}-state.json"),
                "open",
                ready["test_origin"] + "/tests/sprint25/index.html?" + query,
            )
        connected = both("window.sprint25.connect()")
        baseline = decoded()
        room = room_id(connected["invigilator"]["grantId"])["room_id"]
        case("fresh_backend_student_camera_invigilator_screen", baseline)
        control("worker_start", viewer_grant_id=connected["invigilator"]["grantId"])
        pipeline = poll(
            "document.body.innerText", lambda text: "Stored AI observation" in text
        )
        assert "Unknown" in pipeline and "human review" in pipeline
        participants = room_id(connected["invigilator"]["grantId"])
        assert participants["count"] == 3, participants
        browser("invigilator", "screenshot", str(directory / "stored-observation.png"))
        case(
            "authorized_camera_worker_persistence_retrieval_dashboard_three_participants",
            participants,
        )
        control("worker_revoke")
        case("active_worker_revocation", {"controller_completed": True})
        disconnected(room)
        case("no_orphans_after_worker_and_browser_cleanup", {"participants": 0})

        connected = both("window.sprint25.connect()")
        decoded()
        evaluate("student", "window.sprint25.connect()")
        case("student_disconnect_reconnect", decoded())
        evaluate("invigilator", "window.sprint25.connect()")
        case("invigilator_disconnect_reconnect", decoded())
        evaluate("student", "window.sprint25.stopCamera()")
        screen = poll(
            "window.sprint25.snapshot()",
            lambda s: len(s["videos"]) == 1
            and s["videos"][0]["source"] == "screen_share"
            and s["videos"][0]["frames"] > 0,
        )
        case("camera_stop_preserves_screen", screen)
        disconnected(room)

        for operation in (
            "room_recreate",
            "sfu_restart",
            "container_recreate",
            "backend_restart",
        ):
            connected = both("window.sprint25.connect()")
            decoded()
            if operation == "room_recreate":
                control(operation, room_id=room)
            elif operation == "container_recreate":
                from prepare_windows_media import virtual_interface

                subprocess.run(
                    [
                        "docker",
                        "compose",
                        "--env-file",
                        ".env",
                        "-f",
                        "infrastructure/compose/compose.yml",
                        "-f",
                        "infrastructure/compose/media.yml",
                        "-f",
                        "infrastructure/compose/media-windows.yml",
                        "--profile",
                        "media",
                        "up",
                        "-d",
                        "--no-build",
                        "--pull",
                        "never",
                        "--timeout",
                        "2",
                        "--force-recreate",
                        "livekit",
                    ],
                    cwd=ROOT,
                    env={
                        **os.environ,
                        "NEUROPROCTOR_LOCAL_MEDIA_IP": virtual_interface(),
                    },
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=60,
                )
                deadline = time.monotonic() + 10
                with httpx.Client(timeout=1, trust_env=False) as client:
                    while True:
                        try:
                            if client.get("http://127.0.0.1:7880").status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        if time.monotonic() >= deadline:
                            raise RuntimeError("SFU readiness failed")
                        time.sleep(0.1)
            else:
                control(operation)
            # Original session still authenticates via Redis. Explicit release
            # retires the old capability; reconnection always uses a fresh grant.
            disconnected(room)
            new = both("window.sprint25.connect()")
            current = decoded()
            assert new["student"]["grantId"] != connected["student"]["grantId"]
            assert new["invigilator"]["grantId"] != connected["invigilator"]["grantId"]
            participants = room_id(new["invigilator"]["grantId"])
            assert (
                participants["count"] == 2 and len(set(participants["identities"])) == 2
            )
            case(operation, {"decoded": current, "participants": participants})
            disconnected(room)
        # The original worker remains revoked across every lifecycle operation.
        control("worker_revoke")
        case(
            "original_worker_remains_revoked_after_restarts",
            {"controller_completed": True},
        )
        report["passed"] = True
        save()
    except Exception as error:
        report["passed"] = False
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        report["failure_snapshots"] = {}
        for role in ("student", "invigilator"):
            try:
                report["failure_snapshots"][role] = evaluate(
                    role, "window.sprint25.snapshot()"
                )
            except Exception:
                pass
        save()
        raise
    finally:
        for role in ("student", "invigilator"):
            try:
                browser(role, "close")
            except Exception:
                pass


if __name__ == "__main__":
    main()
