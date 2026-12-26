"""
桌面入口：启动本地 FastAPI 服务 + pywebview 原生窗口。

打包后由 PyInstaller 的 --onefile --windowed 生成的 exe 直接运行本模块（见
scripts/build.ps1 中的 entry point 配置）。
"""
from __future__ import annotations

import socket
import threading
import time

import uvicorn
import webview

from backend.app import app, generate_token, set_api_token


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _run_server(port: int) -> None:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    server.run()


def main() -> None:
    token = generate_token()
    set_api_token(token)

    port = _find_free_port()
    server_thread = threading.Thread(target=_run_server, args=(port,), daemon=True)
    server_thread.start()

    # 等待服务起来
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)

    url = f"http://127.0.0.1:{port}/?token={token}"

    window = webview.create_window(
        "群晖 SMART 健康检查",
        url,
        width=1280,
        height=960,
        min_size=(1024, 680),
    )
    try:
        webview.start()
    except Exception:
        import webbrowser

        webbrowser.open(url)


if __name__ == "__main__":
    main()
