"""SMART 属性健康分析规则。"""

from __future__ import annotations

from .models import HealthFinding, HealthLevel, HealthReport, SmartAttributeRow
from .smart_parser import extract_raw_number


_RANK = {HealthLevel.NORMAL: 0, HealthLevel.WATCH: 1, HealthLevel.AT_RISK: 2, HealthLevel.CRITICAL: 3}


def _number(row: SmartAttributeRow) -> float | None:
    return extract_raw_number(row.raw_value)


def analyze_health(overall_passed: bool | None, attributes: list[SmartAttributeRow]) -> HealthReport:
    """根据 smartctl 总体结论和属性行生成面向用户的健康报告。"""
    findings: list[HealthFinding] = []
    by_id = {row.attr_id: row for row in attributes}
    if overall_passed is False:
        findings.append(HealthFinding(level=HealthLevel.CRITICAL, related_attr_id=None,
                                      message="SMART 固件总体检测失败，存在严重故障风险，请立即备份数据并检查硬盘"))
    elif overall_passed is None and not attributes:
        return HealthReport(overall_level=HealthLevel.UNKNOWN, overall_passed=None, findings=[],
                            summary_text="无法读取 SMART 数据，暂时无法判断硬盘健康状态")

    strong_rules = {
        5: (HealthLevel.WATCH, "存在重映射扇区，说明硬盘曾替换坏扇区，请关注其是否持续增加"),
        187: (HealthLevel.AT_RISK, "存在读取不可纠正错误，可能有数据损坏风险，建议尽快备份"),
        188: (HealthLevel.WATCH, "检测到命令超时，建议关注硬盘和连接状态"),
        197: (HealthLevel.AT_RISK, "存在待映射扇区，可能有坏道风险，建议尽快备份并检查硬盘"),
        198: (HealthLevel.AT_RISK, "发现离线不可修复扇区，存在数据损坏风险，建议尽快更换或检查硬盘"),
    }
    for attr_id, (level, message) in strong_rules.items():
        row = by_id.get(attr_id)
        if row is not None and (_number(row) or 0) > 0:
            findings.append(HealthFinding(level=level, message=message, related_attr_id=attr_id))

    crc = by_id.get(199)
    if crc is not None and (_number(crc) or 0) > 0:
        level = HealthLevel.AT_RISK if by_id.get(188) and (_number(by_id[188]) or 0) > 0 else HealthLevel.WATCH
        findings.append(HealthFinding(level=level, related_attr_id=199,
                                      message="检测到 SATA 接口 CRC 错误，建议检查数据线、背板和接口"))

    for attr_id in (194, 190):
        row = by_id.get(attr_id)
        temp = _number(row) if row else None
        if temp is None:
            continue
        if temp < 10:
            level, message = HealthLevel.WATCH, "硬盘温度过低，可能是环境或温度传感器异常"
        elif temp < 45:
            break
        elif temp < 50:
            level, message = HealthLevel.WATCH, f"硬盘温度为 {temp:g}°C，偏高，请改善散热"
        elif temp < 55:
            level, message = HealthLevel.AT_RISK, f"硬盘温度为 {temp:g}°C，属于高温，请尽快改善散热"
        else:
            level, message = HealthLevel.CRITICAL, f"硬盘温度为 {temp:g}°C，属于严重高温，请立即检查散热"
        findings.append(HealthFinding(level=level, message=message, related_attr_id=attr_id))
        break

    # 231/232/233 are vendor-dependent. Apply the documented percentage rule
    # only when the value is clearly a percentage (0..100); direction may vary.
    for attr_id in (231, 232, 233):
        row = by_id.get(attr_id)
        value = _number(row) if row else None
        if value is None or not 0 <= value <= 100:
            continue
        if value <= 0:
            findings.append(HealthFinding(level=HealthLevel.CRITICAL, related_attr_id=attr_id,
                                          message="SSD 剩余寿命指标已为 0%，建议立即更换硬盘"))
        elif value < 10:
            findings.append(HealthFinding(level=HealthLevel.AT_RISK, related_attr_id=attr_id,
                                          message=f"SSD 剩余寿命约为 {value:g}%，建议尽快规划更换"))
        elif value <= 20:
            findings.append(HealthFinding(level=HealthLevel.WATCH, related_attr_id=attr_id,
                                          message=f"SSD 剩余寿命约为 {value:g}%，建议规划更换"))
        break

    for row in attributes:
        if row.value is not None and row.thresh is not None and row.value <= row.thresh:
            if row.attr_type.value == "Pre-fail":
                findings.append(HealthFinding(level=HealthLevel.CRITICAL, related_attr_id=row.attr_id,
                                              message=f"{row.name_cn} 已达到厂商故障阈值，请立即备份并检查硬盘"))
        if row.worst is not None and row.thresh is not None and row.worst <= row.thresh:
            findings.append(HealthFinding(level=HealthLevel.WATCH, related_attr_id=row.attr_id,
                                          message=f"{row.name_cn} 历史归一化值曾触及厂商阈值，请关注后续变化"))

    highest = max((_RANK[f.level] for f in findings), default=0)
    overall = next((level for level, rank in _RANK.items() if rank == highest), HealthLevel.NORMAL)
    if overall_passed is None and not findings:
        overall = HealthLevel.UNKNOWN
    if overall == HealthLevel.NORMAL:
        summary = "该盘状态正常，各项指标均在安全范围内"
    elif overall == HealthLevel.WATCH:
        summary = "检测到需要关注的指标，建议继续观察并保持数据备份"
    elif overall == HealthLevel.AT_RISK:
        summary = "检测到较高风险指标，建议尽快备份数据并检查或更换硬盘"
    else:
        summary = "检测到严重健康问题，建议立即备份数据并停止依赖该硬盘"
    return HealthReport(overall_level=overall, overall_passed=overall_passed,
                        findings=findings, summary_text=summary)


# Descriptive alias for callers that prefer a verb phrase.
analyze_smart_health = analyze_health
