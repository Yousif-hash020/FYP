"""Real backend process restart verification script for NeuroProctor.
Tests multi-cycle cold-boot process restarts against persistent SQLite database.
"""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
import urllib.request
import urllib.error

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PYTHON_EXE = str(PROJECT_ROOT / "apps" / "api" / ".venv" / "Scripts" / "python.exe")
API_SRC = str(PROJECT_ROOT / "apps" / "api" / "src")
PORT = 8008
BASE_URL = f"http://127.0.0.1:{PORT}"

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0

def wait_for_server(url: str, timeout: float = 20.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(f"{url}/health/live", method="GET")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False

def http_get(path: str, timeout: float = 30.0) -> dict:
    url = f"{BASE_URL}{path}"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())

def run_restart_cycle(cycle_num: int) -> dict:
    print(f"\n==================================================")
    print(f"--- STARTING RESTART CYCLE {cycle_num} ---")
    print(f"==================================================")

    env = os.environ.copy()
    env["PYTHONPATH"] = API_SRC
    env["NEUROPROCTOR_ENVIRONMENT"] = "development"

    cmd = [
        PYTHON_EXE,
        "-m",
        "uvicorn",
        "neuroproctor.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "--log-level",
        "warning",
    ]

    print(f"[Cycle {cycle_num}] Spawning backend process: {' '.join(cmd)}")
    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    pid = proc.pid
    print(f"[Cycle {cycle_num}] Process spawned with PID: {pid}")

    try:
        # Wait for server ready
        ready = wait_for_server(BASE_URL, timeout=15.0)
        if not ready:
            proc.kill()
            out, err = proc.communicate()
            raise RuntimeError(f"Server failed to start within timeout. Stdout: {out}\nStderr: {err}")

        print(f"[Cycle {cycle_num}] Backend is LIVE and healthy on {BASE_URL} (PID {pid})")

        # 1. Verify entity counts
        stats = http_get("/api/v1/demo/stats", timeout=10.0)
        print(f"[Cycle {cycle_num}] Demo University Stats retrieved: {json.dumps(stats, indent=2)}")

        expected = {
            "students": 50,
            "invigilators": 10,
            "admins": 5,
            "courses": 15,
            "exams": 12,
            "sessions": 60,
            "events": 552,
            "reports": 35,
            "knowledge_docs": 20,
        }

        for key, exp in expected.items():
            act = stats.get(key)
            assert act == exp, f"[Cycle {cycle_num}] Mismatch on {key}: expected {exp}, got {act}"

        print(f"[Cycle {cycle_num}] ALL 9 entity count checks PASSED!")

        # 2. Verify RAG query
        t0 = time.time()
        rag_res = http_get("/api/v1/ai/rag/query?q=cell%20phone%20violation&role=admin", timeout=30.0)
        citations = rag_res.get("citations", [])
        elapsed = time.time() - t0
        print(f"[Cycle {cycle_num}] RAG Query returned {len(citations)} citations in {elapsed:.2f}s")
        assert len(citations) > 0, f"[Cycle {cycle_num}] RAG returned 0 citations after restart!"

        return {
            "cycle": cycle_num,
            "pid": pid,
            "status": "PASSED",
            "verified_counts": stats,
            "rag_citations_count": len(citations),
            "rag_latency_seconds": round(elapsed, 2),
        }
    finally:
        # 3. Terminate backend process
        print(f"[Cycle {cycle_num}] Terminating process PID {pid}...")
        proc.terminate()
        try:
            proc.wait(timeout=8.0)
        except subprocess.TimeoutExpired:
            print(f"[Cycle {cycle_num}] Process didn't exit in 8s, killing forcefully...")
            proc.kill()
            proc.wait(timeout=5.0)

        # 4. Confirm termination
        time.sleep(1.0)
        port_busy = is_port_in_use(PORT)
        print(f"[Cycle {cycle_num}] Confirmed process PID {pid} terminated. Port {PORT} in use: {port_busy}")
        assert not port_busy, f"Port {PORT} still in use after termination!"

def main():
    print("Beginning Real Backend Process Restart Verification (3 complete OS restart cycles)...")
    results = []

    for c in range(1, 4):
        res = run_restart_cycle(c)
        results.append(res)
        time.sleep(1.5)

    print("\n==================================================")
    print("ALL 3 PROCESS RESTARTS COMPLETED SUCCESSFULLY!")
    print("==================================================")
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
