"""Start the bundled ProgTrack dashboard on a local port and open the browser."""
import socket
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
import uvicorn

def open_when_ready(url):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(.3)

if __name__ == "__main__":
    if not Path("frontend/dist/index.html").exists():
        raise SystemExit("Missing frontend build. Run npm ci and npm run build in frontend.")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 8000))
        except OSError:
            sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        print("Open", url, "in your browser. Press Ctrl+C to stop.", flush=True)
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
        uvicorn.Server(uvicorn.Config("backend.server:app")).run(sockets=[sock])
