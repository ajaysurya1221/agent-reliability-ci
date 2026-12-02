"""Exploratory probe: start a fresh `ollama serve` N times; in each session replay the stored task-2 third requests.

Each session: start the server with default settings, wait for /api/version, run replay_third.py with 2 repeats,
stop the server. Only the local server is contacted. Output: one block per session.
"""

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
N = int(sys.argv[1])
START = int(sys.argv[2]) if len(sys.argv) > 2 else 3
for i in range(START, START + N):
    log = open(HERE / f"ollama-serve-{i}.log", "w")
    server = subprocess.Popen(["ollama", "serve"], stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2).read()
                break
            except OSError:
                time.sleep(0.5)
        out = subprocess.run([sys.executable, "-I", "-B", str(HERE / "replay_third.py"), "2"],
                             capture_output=True, text=True, check=True).stdout
        print(f"== session {i}\n{out}", flush=True)
    finally:
        server.terminate()
        server.wait(timeout=60)
        log.close()
        time.sleep(2)
