"""SMART 属性 ID 与中英文名称映射。"""

from __future__ import annotations


# Names follow smartmontools' usual names where available.  A few IDs have
# vendor-specific meanings; the name deliberately includes the common variants.
SMART_ATTRIBUTE_NAMES: dict[int, tuple[str, str]] = {
    1: ("Raw_Read_Error_Rate", "原始读取错误率"),
    2: ("Throughput_Performance", "吞吐性能"),
    3: ("Spin_Up_Time", "主轴起转时间"),
    4: ("Start_Stop_Count", "启停次数"),
    5: ("Reallocated_Sector_Ct", "重映射扇区数"),
    7: ("Seek_Error_Rate", "寻道错误率"),
    8: ("Seek_Time_Performance", "寻道性能"),
    9: ("Power_On_Hours", "通电时间"),
    10: ("Spin_Retry_Count", "主轴起转重试次数"),
    11: ("Calibration_Retry_Count", "校准重试次数"),
    12: ("Power_Cycle_Count", "通电次数"),
    13: ("Soft_Read_Error_Rate", "软件读取错误率"),
    18: ("Head_Health", "磁头健康度/稳定性"),
    170: ("Available_Reserved_Space", "可用备用空间/坏块数"),
    171: ("Program_Fail_Count", "闪存写入失败次数"),
    172: ("Erase_Fail_Count", "闪存擦除失败次数"),
    173: ("Wear_Leveling_Count", "磨损均衡计数"),
    174: ("Unexpected_Power_Loss_Count", "非正常断电次数"),
    175: ("Power_Loss_Protection_Failure", "断电保护失败次数"),
    176: ("Erase_Fail_Count", "擦除失败次数"),
    177: ("Wear_Range_Delta", "闪存磨损范围差异"),
    179: ("Used_Reserved_Block_Count_Total", "已使用备用块总数"),
    180: ("Unused_Reserved_Block_Count_Total", "剩余未使用备用块总数"),
    181: ("Program_Fail_Count_Total", "累计写入失败次数"),
    182: ("Erase_Fail_Count", "累计擦除失败次数"),
    183: ("Runtime_Bad_Block", "运行时坏块数/降速错误数"),
    184: ("End-to-End_Error", "端到端数据路径错误数"),
    187: ("Reported_Uncorrect", "已报告不可校正错误数"),
    188: ("Command_Timeout", "命令超时次数"),
    189: ("High_Fly_Writes", "磁头飞行高度异常写入次数"),
    190: ("Airflow_Temperature_Cel", "风道温度"),
    191: ("G-Sense_Error_Rate", "冲击或振动错误率"),
    192: ("Power-Off_Retract_Count", "断电磁头回缩次数"),
    193: ("Load_Cycle_Count", "磁头加载/卸载次数"),
    194: ("Temperature_Celsius", "硬盘温度"),
    195: ("Hardware_ECC_Recovered", "硬件 ECC 恢复次数"),
    196: ("Reallocated_Event_Count", "重映射事件次数"),
    197: ("Current_Pending_Sector", "当前待映射扇区数"),
    198: ("Offline_Uncorrectable", "离线不可修复扇区数"),
    199: ("UDMA_CRC_Error_Count", "UDMA CRC 接口错误数"),
    200: ("Multi-Zone_Error_Rate", "多区域错误率/写入错误率"),
    201: ("Soft_Read_Error_Rate", "软件读取错误率"),
    202: ("Data_Address_Mark_Errors", "数据地址标记错误/已使用寿命"),
    203: ("Run-Out_Cancellation", "运行失稳取消次数"),
    204: ("Thermal_Asperity_Rate", "热粗糙度错误率"),
    205: ("Flying_Height", "磁头飞行高度"),
    206: ("Acoustic_Management", "声学管理"),
    207: ("Spin_High_Current", "主轴高电流次数"),
    208: ("Spin_Buzz", "主轴启动嗡鸣/低电压启动次数"),
    209: ("Offline_Seek_Performance", "离线寻道性能"),
    220: ("Disk_Shift", "磁盘偏移量"),
    221: ("G-Sense_Error_Rate", "冲击感应错误率"),
    222: ("Loaded_Hours", "磁头加载时间"),
    223: ("Load-Unload_Retry_Count", "磁头加载/卸载重试次数"),
    224: ("Load_Friction", "磁头加载摩擦量"),
    225: ("Load-Unload_Cycle_Count", "磁头加载/卸载循环次数"),
    226: ("Load-in_Time", "磁头进入工作区时间"),
    227: ("Torque_Amplification_Count", "主轴启动扭矩增强次数"),
    228: ("Power-Off_Retract_Cycle", "断电回缩循环次数"),
    230: ("GMR_Head_Amplitude", "GMR 磁头振幅/磁头状态"),
    231: ("SSD_Life_Left", "SSD 剩余寿命"),
    232: ("Available_Reserved_Space", "可用备用空间/剩余耐久度"),
    233: ("Media_Wearout_Indicator", "闪存介质磨损指标"),
    234: ("Average_Erase_Count", "平均擦除次数"),
    235: ("Good_Block_Count", "良好块数/上电恢复次数"),
    240: ("Head_Flying_Hours", "磁头飞行时间/传输错误率"),
    241: ("Total_LBAs_Written", "主机累计写入 LBA 数"),
    242: ("Total_LBAs_Read", "主机累计读取 LBA 数"),
    243: ("Total_LBAs_Written_Expanded", "扩展累计写入量"),
    244: ("Total_LBAs_Read_Expanded", "扩展累计读取量"),
    245: ("NAND_Writes", "NAND 累计写入量"),
    246: ("NAND_Reads", "NAND 累计读取量"),
    247: ("Host_Program_Page_Count", "主机写入页数"),
    248: ("FTL_Program_Page_Count", "FTL 写入页数"),
    250: ("Read_Error_Retry_Rate", "读取错误重试率"),
    254: ("Free_Fall_Protection", "自由落体保护事件数"),
}


def get_attribute_name_cn(name_en: str | None = None, attr_id: int | None = None) -> str:
    """按 ID 或英文名取得中文名；未知属性返回可读的兜底文字。"""
    if attr_id is not None and attr_id in SMART_ATTRIBUTE_NAMES:
        return SMART_ATTRIBUTE_NAMES[attr_id][1]
    if name_en:
        needle = name_en.lower().replace(" ", "_")
        for english, chinese in SMART_ATTRIBUTE_NAMES.values():
            if english.lower() == needle:
                return chinese
        return f"未知属性（{name_en}）"
    return "未知属性"


def get_attribute_name(name_en: str | None = None, attr_id: int | None = None) -> tuple[str, str]:
    """返回规范的 (英文名, 中文名)，供解析器同时规范未知名称。"""
    if attr_id is not None and attr_id in SMART_ATTRIBUTE_NAMES:
        return SMART_ATTRIBUTE_NAMES[attr_id]
    return (name_en or "Unknown", get_attribute_name_cn(name_en, attr_id))
