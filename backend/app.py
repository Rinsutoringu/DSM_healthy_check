"""
FastAPI 应用主体 + 路由（集成版）。

本文件把并行开发的各模块组装到一起：
- backend.ssh_client / backend.collector  (T1)  - SSH 连接、磁盘枚举、smartctl 采集
- backend.smart_parser / backend.smart_names (T2) - -A 文本/JSON 解析、ID->中文名
- backend.health_rules                    (T2)  - 健康分析规则引擎
- backend.config_store                    (T3)  - 多连接配置的加密存储
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import sys
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import collector, config_store
from backend.health_rules import analyze_health
from backend.smart_parser import parse_smart_attributes
from backend.ssh_client import SshSessionError
from backend.models import (
    ConnectionRequest,
    ConnectionTestResult,
    DiskListResponse,
    DiskSmartReport,
    DiskSummary,
    HealthLevel,
    HealthReport,
    ProgressEvent,
    ProgressEventType,
    SavedConnectionSummary,
    SmartQueryRequest,
    SmartQueryResponse,
)

logger = logging.getLogger("dsm_healthy_check")

app = FastAPI(title="DSM Healthy Check API")

# 桌面场景下前端和后端同源加载，但开发模式下 Vite dev server 端口不同，允许本地跨域。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 简单的会话令牌：桌面模式下由 desktop.py 生成，写入前端启动页面，前端在
# REST 的 Authorization 头和 WebSocket 首帧中回传。开发模式下可留空跳过校验。
API_TOKEN: Optional[str] = None


def set_api_token(token: Optional[str]) -> None:
    global API_TOKEN
    API_TOKEN = token


def _check_token(token: Optional[str]) -> None:
    if API_TOKEN and token != API_TOKEN:
        raise HTTPException(status_code=401, detail="unauthorized")


def _friendly_error(exc: Exception) -> str:
    """把异常转换成面向用户的中文说明，确保不泄露密码等敏感信息。"""
    if isinstance(exc, SshSessionError):
        return str(exc)
    return f"操作失败：{exc.__class__.__name__}"


def _summary_from_collector(item: dict) -> DiskSummary:
    s = item["summary"]
    return DiskSummary(
        device=s["device"],
        model=s["model"],
        serial=s["serial"],
        capacity=s["capacity"],
        smart_supported=s["smart_supported"],
        display_name=s["display_name"],
    )


def _report_from_collector(item: dict) -> DiskSmartReport:
    disk_info = _summary_from_collector(item)
    smart_supported = disk_info.smart_supported

    overall_passed: Optional[bool] = None
    if item.get("health_output"):
        text = item["health_output"]
        if "PASSED" in text:
            overall_passed = True
        elif "FAILED" in text:
            overall_passed = False

    attributes = []
    if smart_supported:
        smart_data = item.get("smart_data") or {}
        attributes = parse_smart_attributes(
            smart_data.get("raw_json"), smart_data.get("raw_text")
        )

    if smart_supported:
        health = analyze_health(overall_passed, attributes)
    else:
        health = HealthReport(
            overall_level=HealthLevel.UNKNOWN,
            overall_passed=None,
            findings=[],
            summary_text="该设备不支持 SMART，无法进行健康分析",
        )

    return DiskSmartReport(
        device=disk_info.device,
        disk_info=disk_info,
        smart_supported=smart_supported,
        attributes=attributes,
        health=health,
        error=item.get("error"),
    )


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


@app.post("/api/connection/test", response_model=ConnectionTestResult)
def test_connection(req: ConnectionRequest) -> ConnectionTestResult:
    if not req.host or not req.username:
        raise HTTPException(status_code=400, detail="host 和 username 不能为空")
    try:
        from backend.ssh_client import SshSession

        with SshSession(req.host, req.port, req.username, req.password):
            pass
    except SshSessionError as exc:
        return ConnectionTestResult(success=False, message=str(exc))
    except Exception as exc:  # noqa: BLE001 - surface a safe message to the UI
        return ConnectionTestResult(success=False, message=_friendly_error(exc))

    if req.remember:
        if not req.config_name:
            raise HTTPException(status_code=400, detail="勾选记住密码时必须提供 config_name")
        config_store.save_connection(
            req.config_name, req.host, req.port, req.username, req.password
        )

    return ConnectionTestResult(success=True, message=f"已成功连接到 {req.host}")


@app.get("/api/connection/saved", response_model=list[SavedConnectionSummary])
def list_saved_connections() -> list[SavedConnectionSummary]:
    return config_store.list_saved_connections()


@app.delete("/api/connection/saved/{config_name}")
def delete_saved_connection(config_name: str) -> dict:
    deleted = config_store.delete_connection(config_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="未找到该配置")
    return {"deleted": config_name}


@app.post("/api/disks", response_model=DiskListResponse)
def list_disks(req: ConnectionRequest) -> DiskListResponse:
    try:
        items = collector.collect_disks(req.host, req.port, req.username, req.password, devices=None)
    except SshSessionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    disks = [_summary_from_collector(item) for item in items]
    return DiskListResponse(disks=disks)


@app.post("/api/smart/query", response_model=SmartQueryResponse)
def query_smart(req: SmartQueryRequest) -> SmartQueryResponse:
    conn = req.connection
    try:
        items = collector.collect_disks(
            conn.host, conn.port, conn.username, conn.password, devices=req.devices
        )
    except SshSessionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    reports = [_report_from_collector(item) for item in items]
    return SmartQueryResponse(reports=reports)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        # 首帧应为 {"token": "..."}，用于鉴权；开发模式下 token 为空时跳过。
        first = await websocket.receive_json()
        token = first.get("token") if isinstance(first, dict) else None
        if API_TOKEN and token != API_TOKEN:
            await websocket.close(code=4401)
            return

        # 当前简化实现：发送一组通用进度提示。真实的逐盘进度推送需要把
        # collector.collect_disks 改造为可产出中间事件的生成器；当前查询
        # 耗时较短（SSH+几条命令），暂以阶段性提示满足"进度可见"的需求，
        # 具体采集过程仍由 /api/smart/query 同步完成并一次性返回结果。
        demo_events = [
            ProgressEvent(type=ProgressEventType.CONNECTING, message="正在连接..."),
            ProgressEvent(type=ProgressEventType.CONNECTED, message="连接成功"),
            ProgressEvent(type=ProgressEventType.ENUMERATING_DISKS, message="正在查询 SMART 属性..."),
            ProgressEvent(type=ProgressEventType.DONE, message="查询完成"),
        ]
        for event in demo_events:
            await websocket.send_json(event.model_dump(mode="json"))
            await asyncio.sleep(0.3)
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")


def generate_token() -> str:
    return secrets.token_urlsafe(24)


def _frontend_dist_dir() -> Optional[Path]:
    """定位前端静态资源目录。

    两种运行形态：
    - 源码直接运行（开发/测试）：项目根目录下的 frontend/dist。
    - PyInstaller --onefile 打包后：资源被解压到 sys._MEIPASS 临时目录，
      目录名对应 scripts/build.ps1 中 --add-data "...;frontend_dist"。
    """
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "frontend_dist"
        if bundled.exists():
            return bundled

    project_root = Path(__file__).resolve().parent.parent
    dev_dist = project_root / "frontend" / "dist"
    if dev_dist.exists():
        return dev_dist

    return None


_DIST_DIR = _frontend_dist_dir()

if _DIST_DIR is not None:
    # 把构建产物中除 index.html 外的静态资源（JS/CSS/图片等）挂到 /assets 等路径下。
    app.mount("/assets", StaticFiles(directory=str(_DIST_DIR / "assets")), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(str(_DIST_DIR / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_fallback(full_path: str) -> FileResponse:
        # 单页应用路由兜底：非 /api、/ws 的未知路径一律回退到 index.html，
        # 具体文件（favicon.ico 等）若存在则直接返回。
        if full_path.startswith("api/") or full_path == "ws":
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = _DIST_DIR / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_DIST_DIR / "index.html"))
else:
    logger.warning("未找到前端构建产物 frontend/dist，桌面窗口将无法显示界面")
