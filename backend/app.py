"""
FastAPI 应用主体 + 路由。

当前文件里的路由实现是**占位 mock**，用于让前端（T4）可以在后端真实逻辑完成前
就开始对接开发。T1/T2/T3 完成后，由集成阶段把下面标注 "# TODO(integrate)" 的
地方换成真实调用，不应改变函数签名和返回的 Pydantic 模型类型。

真实实现应该调用的模块（尚未创建，由并行任务产出）：
- backend.ssh_client   (T1)  - paramiko 连接、sudo 提权执行命令
- backend.collector    (T1)  - 磁盘枚举 + smartctl 调用编排
- backend.smart_parser (T2)  - -A 文本/JSON 解析
- backend.smart_names  (T2)  - ID -> 中文名映射
- backend.health_rules (T2)  - 健康分析规则引擎
- backend.config_store (T3)  - 多连接配置的加密存储
"""
from __future__ import annotations

import asyncio
import logging
import secrets
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.models import (
    ConnectionRequest,
    ConnectionTestResult,
    DiskListResponse,
    DiskSmartReport,
    DiskSummary,
    HealthFinding,
    HealthLevel,
    HealthReport,
    ProgressEvent,
    ProgressEventType,
    SavedConnectionSummary,
    SmartAttributeRow,
    SmartAttributeType,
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


@app.get("/api/ping")
def ping() -> dict:
    return {"status": "ok"}


@app.post("/api/connection/test", response_model=ConnectionTestResult)
def test_connection(req: ConnectionRequest) -> ConnectionTestResult:
    # TODO(integrate): 调用 backend.ssh_client 做真实连接测试
    if not req.host or not req.username:
        raise HTTPException(status_code=400, detail="host 和 username 不能为空")
    return ConnectionTestResult(success=True, message=f"（占位）已模拟连接到 {req.host}")


@app.get("/api/connection/saved", response_model=list[SavedConnectionSummary])
def list_saved_connections() -> list[SavedConnectionSummary]:
    # TODO(integrate): 调用 backend.config_store 读取 config/cfg.json
    return []


@app.delete("/api/connection/saved/{config_name}")
def delete_saved_connection(config_name: str) -> dict:
    # TODO(integrate): 调用 backend.config_store 删除指定配置
    return {"deleted": config_name}


@app.post("/api/disks", response_model=DiskListResponse)
def list_disks(req: ConnectionRequest) -> DiskListResponse:
    # TODO(integrate): 调用 backend.collector 枚举磁盘
    mock_disks = [
        DiskSummary(
            device="/dev/sda",
            model="QEMU HARDDISK",
            serial=None,
            capacity=None,
            smart_supported=False,
            display_name="sda - QEMU HARDDISK（不支持SMART）",
        ),
        DiskSummary(
            device="/dev/sdp",
            model="EXAMPLE-MODEL-1234",
            serial="EXAMPLE1234",
            capacity="4.00 TB",
            smart_supported=True,
            display_name="sdp - EXAMPLE-MODEL-1234 (EXAMPLE1234)",
        ),
    ]
    return DiskListResponse(disks=mock_disks)


@app.post("/api/smart/query", response_model=SmartQueryResponse)
def query_smart(req: SmartQueryRequest) -> SmartQueryResponse:
    # TODO(integrate): 调用 backend.collector + smart_parser + health_rules
    mock_attr = SmartAttributeRow(
        id=5,
        name_en="Reallocated_Sector_Ct",
        name_cn="重映射扇区数",
        flag="0x0033",
        value=100,
        worst=100,
        thresh=10,
        attr_type=SmartAttributeType.PRE_FAIL,
        updated="Always",
        when_failed="-",
        raw_value="0",
    )
    mock_report = DiskSmartReport(
        device="/dev/sdp",
        disk_info=DiskSummary(
            device="/dev/sdp",
            model="EXAMPLE-MODEL-1234",
            serial="EXAMPLE1234",
            capacity="4.00 TB",
            smart_supported=True,
            display_name="sdp - EXAMPLE-MODEL-1234 (EXAMPLE1234)",
        ),
        smart_supported=True,
        attributes=[mock_attr],
        health=HealthReport(
            overall_level=HealthLevel.NORMAL,
            overall_passed=True,
            findings=[
                HealthFinding(level=HealthLevel.NORMAL, message="（占位）健康，无坏道、无待映射扇区", related_attr_id=None)
            ],
            summary_text="（占位）该盘状态正常",
        ),
        error=None,
    )
    return SmartQueryResponse(reports=[mock_report])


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

        # TODO(integrate): 真实查询时，应在 collector 执行过程中通过此连接
        # 推送 ProgressEvent，而不是在这里发固定序列。
        demo_events = [
            ProgressEvent(type=ProgressEventType.CONNECTING, message="正在连接..."),
            ProgressEvent(type=ProgressEventType.CONNECTED, message="连接成功"),
            ProgressEvent(type=ProgressEventType.ENUMERATING_DISKS, message="正在枚举磁盘..."),
            ProgressEvent(type=ProgressEventType.DONE, message="查询完成"),
        ]
        for event in demo_events:
            await websocket.send_json(event.model_dump(mode="json"))
            await asyncio.sleep(0.2)
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")


def generate_token() -> str:
    return secrets.token_urlsafe(24)
