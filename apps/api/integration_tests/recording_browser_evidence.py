"""Owned Vite and agent-browser review probe; session cookies stay in private files."""

import asyncio
import json
import os
import shutil
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx


@asynccontextmanager
async def review_frontend(root: Path, private: Path) -> AsyncIterator[None]:
    node = shutil.which("node")
    assert node is not None
    with (private / "vite.log").open("w", encoding="utf-8") as output:
        process = subprocess.Popen(  # noqa: S603 - fixed local Vite entry and literal arguments
            [
                node,
                str(root / "apps/web/node_modules/vite/bin/vite.js"),
                "--host",
                "127.0.0.1",
                "--port",
                "4175",
                "--strictPort",
            ],
            cwd=root / "apps/web",
            env={
                **os.environ,
                "NP_TEST_API_PROXY": "http://127.0.0.1:8010",
                "NP_TEST_EVIDENCE_PROXY": "http://127.0.0.1:8011",
            },
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            async with httpx.AsyncClient(timeout=1, trust_env=False) as client, asyncio.timeout(30):
                while True:
                    assert process.poll() is None, "Owned Vite fixture failed startup"
                    try:
                        if (await client.get("http://127.0.0.1:4175")).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.1)
            yield
        finally:
            process.terminate()
            await asyncio.to_thread(process.wait, timeout=10)


async def review_in_browser(
    root: Path, private: Path, session: str, recording_id: UUID, *, attempt_id: UUID | None = None
) -> object:
    executable = next(
        (Path(os.environ["LOCALAPPDATA"]) / "npm-cache/_npx").glob(
            "*/node_modules/agent-browser/bin/agent-browser-win32-x64.exe"
        )
    )
    state = private / "review-state.json"
    state.write_text(
        json.dumps(
            {
                "cookies": [
                    {
                        "name": "np_session",
                        "value": session,
                        "domain": "127.0.0.1",
                        "path": "/",
                        "expires": -1,
                        "httpOnly": True,
                        "secure": False,
                        "sameSite": "Lax",
                    }
                ],
                "origins": [],
            }
        ),
        encoding="utf-8",
    )
    environment = {**os.environ, "AGENT_BROWSER_SESSION": "np-record-review-" + uuid4().hex[:12]}

    async def browser(*args: str) -> dict[str, Any]:
        result = await asyncio.to_thread(
            subprocess.run,
            [str(executable), "--json", *args],
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
        )
        details = (result.stdout + result.stderr).replace(session, "[REDACTED_SESSION]")[:1500]
        assert result.returncode == 0, "Owned agent-browser operation failed: " + details
        payload = json.loads(result.stdout)
        assert payload.get("success"), "Owned browser did not complete operation"
        data = payload.get("data", {})
        assert isinstance(data, dict), "Owned browser returned invalid JSON data"
        return data

    async def evaluate(expression: str) -> Any:
        result = await browser("eval", expression)
        return result.get("result")

    async def wait(expression: str) -> Any:
        async with asyncio.timeout(15):
            while True:
                result = await evaluate(expression)
                if result:
                    return result
                await asyncio.sleep(0.1)

    try:
        path = (
            f"/tests/sprint25/index.html?attempt={attempt_id}&role=invigilator"
            if attempt_id is not None
            else f"/app/evidence?recording={recording_id}"
        )
        await browser(
            "--executable-path",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "--state",
            str(state),
            "open",
            "http://127.0.0.1:4175" + path,
        )
        if attempt_id is not None:
            await wait("document.body.innerText.includes('Stored AI observation')")
            observed = await evaluate(
                "document.querySelector('[aria-label=\"AI observations\"]').innerText"
            )
            assert "Unknown" in observed and "analysis unavailable" in observed
            await browser(
                "screenshot", str(root / "artifacts/test-results/sprint25-real-observations.png")
            )
            return {"stored_observation_displayed": True, "analysis": "NOT_ANALYZED"}
        snapshot = await browser("snapshot", "-i")
        (root / "artifacts/test-results/sprint25-evidence-review-initial.json").write_text(
            json.dumps(snapshot).replace(session, "[REDACTED_SESSION]"), encoding="utf-8"
        )
        await wait(
            "Array.from(document.querySelectorAll('button'))"
            ".some(b=>b.textContent.trim()==='Load evidence')"
        )
        await browser("find", "role", "button", "click", "--name", "Load evidence", "--exact")
        await wait(
            "document.querySelector('[aria-label=\"Recording detail\"]')"
            "?.textContent.includes('COMPLETE')"
        )
        await browser(
            "find", "role", "button", "click", "--name", "Load playable segments", "--exact"
        )
        await wait(
            "Array.from(document.querySelectorAll('button'))"
            ".some(b=>b.textContent.includes('Play verified segment'))"
        )
        await browser(
            "find", "role", "button", "click", "--name", "Play verified segment", "--exact"
        )
        await wait(
            "document.querySelector('video')?.getVideoPlaybackQuality().totalVideoFrames > 0"
        )
        decoded = await evaluate("""(() => {
          const video = document.querySelector('video');
          const canvas = document.createElement('canvas'); canvas.width=1; canvas.height=1;
          const context = canvas.getContext('2d'); context.drawImage(video,0,0,1,1);
          return {width:video.videoWidth,height:video.videoHeight,
            frames:video.getVideoPlaybackQuality().totalVideoFrames,
            pixel:Array.from(context.getImageData(0,0,1,1).data)};
        })()""")
        assert decoded["width"] == 320 and decoded["height"] == 240 and decoded["frames"] > 0
        assert decoded["pixel"][0] > 150 and max(decoded["pixel"][1:3]) < 80
        await browser(
            "screenshot",
            str(root / "artifacts/test-results/sprint25-real-evidence-review.png"),
            "--full",
        )
        await browser("find", "role", "button", "click", "--name", "Stop replay", "--exact")
        await wait("!document.querySelector('video')")
        return decoded
    finally:
        await browser("close")
        state.unlink(missing_ok=True)
