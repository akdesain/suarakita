import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
import webview

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import app as fastapi_app  # noqa: E402


def find_port(preferred: int = 7860) -> int:
    for port in [preferred, 7861, 7862, 7865, 0]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 7860


def wait_for_server(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def main() -> None:
    port = find_port(7860)
    config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    base_url = f"http://127.0.0.1:{port}"
    wait_for_server(f"{base_url}/api/status", timeout=25.0)

    webview.settings["ALLOW_DOWNLOADS"] = True

    window = webview.create_window(
        title="SuaraKita — Studio Suara Human-Interest",
        url=base_url,
        width=1280,
        height=840,
        min_size=(420, 640),
        background_color="#FAF8F5",
    )

    def on_closed() -> None:
        server.should_exit = True
        os._exit(0)

    window.events.closed += on_closed
    webview.start(gui="edgechromium", debug=False)


if __name__ == "__main__":
    main()
