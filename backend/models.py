"""
数据模型（接口契约）
====================
这是前后端通信的唯一真相来源。T1/T2/T3/T4 的并行开发都必须严格遵守这里定义的字段，
不得自行增删字段名或改变类型；如需变更，先在这个文件里改，再通知其它任务同步。

命名约定：所有字段使用 snake_case，前端 TS 侧通过 openapi 类型生成或手写同名 camelCase
映射（T4 任务自行决定，但 JSON line-level 字段名必须与此一致，不接受 camelCase 原样传输）。
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 连接 / 配置
# ---------------------------------------------------------------------------

class ConnectionRequest(BaseModel):
    """发起一次 SSH 连接查询时提交的表单。"""

    host: str = Field(..., description="群晖 IP 或域名")
    port: int = Field(22, description="SSH 端口，默认 22")
    username: str = Field(..., description="SSH 用户名")
    password: str = Field(..., description="SSH 密码（仅在请求体中传输，不回显、不默认落盘）")
    remember: bool = Field(False, description="是否加密保存这组连接信息到本地配置")
    config_name: Optional[str] = Field(
        None, description="保存为配置时使用的名称；remember=True 时必填"
    )


class SavedConnectionSummary(BaseModel):
    """配置列表中展示的一条已保存连接（绝不包含明文密码）。"""

    config_name: str
    host: str
    port: int
    username: str
    has_saved_password: bool = Field(..., description="是否保存了加密密码，用于前端决定是否仍要求输入密码")


class ConnectionTestResult(BaseModel):
    success: bool
    message: str = Field(..., description="成功或失败的说明文字，已过滤任何敏感信息")


# ---------------------------------------------------------------------------
# 磁盘枚举
# ---------------------------------------------------------------------------

class DiskSummary(BaseModel):
    """`ls /dev/sd? /dev/nvme?n1` + `smartctl -i` 得到的单块磁盘概要。"""

    device: str = Field(..., description="设备路径，例如 /dev/sdp")
    model: Optional[str] = Field(None, description="型号，例如 EXAMPLE-MODEL-1234")
    serial: Optional[str] = Field(None, description="序列号")
    capacity: Optional[str] = Field(None, description="容量描述，例如 4.00 TB")
    smart_supported: bool = Field(..., description="该盘是否支持 SMART")
    display_name: str = Field(
        ..., description="展示名，例如 'sdp - EXAMPLE-MODEL-1234 (EXAMPLE1234)'"
    )


class DiskListResponse(BaseModel):
    disks: list[DiskSummary]


# ---------------------------------------------------------------------------
# SMART 属性表
# ---------------------------------------------------------------------------

class SmartAttributeType(str, Enum):
    PRE_FAIL = "Pre-fail"
    OLD_AGE = "Old_age"
    UNKNOWN = "Unknown"


class SmartAttributeRow(BaseModel):
    """-A 输出里的一行，对应表格的一行。"""

    attr_id: int = Field(..., alias="id")
    name_en: str = Field(..., description="原始英文属性名，例如 Reallocated_Sector_Ct")
    name_cn: str = Field(..., description="中文可读名称，例如 重映射扇区数")
    flag: Optional[str] = None
    value: Optional[int] = None
    worst: Optional[int] = None
    thresh: Optional[int] = None
    attr_type: SmartAttributeType = SmartAttributeType.UNKNOWN
    updated: Optional[str] = None
    when_failed: Optional[str] = None
    raw_value: str = Field(..., description="原始值的字符串形式，保留括号附加信息，例如 '26 (Min/Max 25/32)'")

    class Config:
        populate_by_name = True


class HealthLevel(str, Enum):
    NORMAL = "normal"        # 正常
    WATCH = "watch"          # 关注
    AT_RISK = "at_risk"      # 高风险
    CRITICAL = "critical"    # 严重故障
    UNKNOWN = "unknown"      # 无法判断（如该盘不支持SMART）


class HealthFinding(BaseModel):
    """健康分析引擎给出的单条提示。"""

    level: HealthLevel
    message: str = Field(..., description="面向用户的中文提示文字，例如 '存在待映射扇区，可能有坏道风险'")
    related_attr_id: Optional[int] = None


class HealthReport(BaseModel):
    overall_level: HealthLevel
    overall_passed: Optional[bool] = Field(None, description="smartctl -H 的 PASSED/FAILED，None 表示不支持SMART")
    findings: list[HealthFinding] = Field(default_factory=list)
    summary_text: str = Field(..., description="一段简短的总体结论文字，供界面顶部展示")


class DiskSmartReport(BaseModel):
    """针对单块磁盘的完整查询结果——T2 的主要输出，也是 T4 表格渲染的主要输入。"""

    device: str
    disk_info: DiskSummary
    smart_supported: bool
    attributes: list[SmartAttributeRow] = Field(default_factory=list)
    health: HealthReport
    error: Optional[str] = Field(None, description="该盘查询出错时的说明（已脱敏），不代表整个会话失败")


class SmartQueryResponse(BaseModel):
    reports: list[DiskSmartReport]


class SmartQueryRequest(BaseModel):
    """POST /api/smart/query 的请求体：连接信息 + 要查询的设备列表。"""

    connection: ConnectionRequest
    devices: Optional[list[str]] = Field(
        None, description="要查询的设备路径列表；为空/None 表示查询全部支持SMART的盘"
    )


# ---------------------------------------------------------------------------
# WebSocket 事件（进度/日志推送）
# ---------------------------------------------------------------------------

class ProgressEventType(str, Enum):
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ENUMERATING_DISKS = "enumerating_disks"
    QUERYING_DISK = "querying_disk"
    DISK_DONE = "disk_done"
    DONE = "done"
    ERROR = "error"


class ProgressEvent(BaseModel):
    type: ProgressEventType
    message: str = Field(..., description="已过滤敏感信息的人类可读进度文字")
    device: Optional[str] = Field(None, description="当前正在处理的磁盘设备，若适用")
