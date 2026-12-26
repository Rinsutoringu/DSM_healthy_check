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


def _run_server(server: uvicorn.Server) -> None:
    server.run()


def main() -> None:
    token = generate_token()
    set_api_token(token)

    port = _find_free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    # uvicorn.Server 默认会安装 SIGINT/SIGTERM 信号处理器，这只能在主线程里
    # 生效；在子线程中运行时必须关闭它，否则 Windows 打包后的 --windowed
    # 进程可能在信号安装失败或行为异常时无法随窗口关闭而退出。
    server.install_signal_handlers = False
    server_thread = threading.Thread(target=_run_server, args=(server,), daemon=True)
    server_thread.start()

    # 等待服务起来
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)

    url = f"http://127.0.0.1:{port}/?token={token}"

    def _shutdown_server() -> None:
        """窗口关闭时主动停止后端服务，避免进程在窗口消失后残留。"""
        server.should_exit = True
        server_thread.join(timeout=5)

    window = webview.create_window(
        "群晖 SMART 健康检查",
        url,
        width=1280,
        height=960,
        min_size=(1024, 680),
    )
    # pywebview 的 closing 事件在窗口即将关闭时触发，用它来优雅停止 uvicorn；
    # 不依赖"daemon 线程会随主进程退出"这个弱保证（打包成 --windowed 后，
    # 没有控制台窗口时某些环境下该保证并不总是立刻生效，表现为进程残留）。
    window.events.closing += _shutdown_server

    try:
        webview.start()
    except Exception:
        # pywebview 初始化失败（例如缺少系统 WebView2 运行时）时退回系统默认
        # 浏览器。此路径下无法感知浏览器标签页何时被关闭，因此无法像上面一样
        # 通过窗口事件触发优雅关闭；改为设置一个固定存活时间的看门狗，确保
        # 不会无限期占用端口和进程。
        import webbrowser

        webbrowser.open(url)
        try:
            while server_thread.is_alive():
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            _shutdown_server()
        return

    # 正常路径：webview.start() 在窗口关闭后返回，closing 事件应已触发过
    # _shutdown_server；这里再兜底等待一次，确保后端线程确实已经退出。
    if server_thread.is_alive():
        _shutdown_server()


if __name__ == "__main__":
    main()
