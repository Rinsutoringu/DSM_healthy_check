# SMART 属性参考资料与健康判断规则

> 本资料用于指导 `backend/health_rules.py`（健康分析模块）与 `backend/smart_names.py`
> （ID→中文名映射表）的实现。来源见文末参考链接。

本资料面向"群晖 NAS SMART 健康检查 GUI 工具"的规则设计。SMART 属性由 ATA 标准、硬盘厂商固件和具体型号共同决定，属性 ID 相同并不保证 RAW_VALUE 含义完全相同。

## 使用前提

- `VALUE`：厂商归一化值，通常越高越好。
- `WORST`：历史最低归一化值。
- `THRESH`：厂商定义的失败阈值。
- 对带有 Pre-fail 标志的属性，通常只有 `VALUE <= THRESH` 才代表固件判定失败。
- `RAW_VALUE`：实际计数、温度、时间或厂商编码值，必须结合型号解释。
- `RAW_VALUE` 很大的 ID 1、7、195 在部分 Seagate 硬盘上是正常现象，不能直接判故障。
- "Pre-fail"和"Old_age"是属性状态分类，不是"当前已经故障"和"当前健康"的直接结论。
- 本工具不做"型号数据库"级别的精细匹配（那是 smartmontools drivedb.h 的工作），
  采用下文"推荐的健康等级"中给出的保守通用规则，避免对 Seagate/SSD 产生大量误报。

---

## SMART 属性 ID 对照表

### 通用 ATA/SATA 属性

| ID | 英文标准名称 | 中文名称 | 常见类型 | 主要设备 |
|---:|---|---|---|---|
| 1 | Raw Read Error Rate | 原始读取错误率 | Pre-fail | HDD、部分 SSD |
| 2 | Throughput Performance | 吞吐性能 | Pre-fail | HDD |
| 3 | Spin-Up Time | 主轴起转时间 | Pre-fail | HDD |
| 4 | Start/Stop Count | 启停次数 | Old_age | HDD |
| 5 | Reallocated Sector Count | 重映射扇区数 | Pre-fail | HDD、部分 SSD |
| 7 | Seek Error Rate | 寻道错误率 | Pre-fail 或 Old_age | HDD |
| 8 | Seek Time Performance | 寻道性能 | Pre-fail | HDD |
| 9 | Power-On Hours | 通电时间 | Old_age | HDD、SSD |
| 10 | Spin Retry Count | 主轴起转重试次数 | Old_age | HDD |
| 11 | Calibration Retry Count | 校准重试次数 | Old_age | HDD |
| 12 | Power Cycle Count | 通电次数 | Old_age | HDD、SSD |
| 13 | Soft Read Error Rate | 软件读取错误率 | Old_age 或厂商自定义 | HDD |
| 18 | Head Health / Head Stability | 磁头健康度 / 稳定性 | Pre-fail | HDD，主要见于 Seagate |
| 170 | Available Reserved Space / Bad Block Count | 可用备用空间 / 坏块数 | Pre-fail 或厂商自定义 | SSD |
| 171 | Program Fail Count | 闪存写入失败次数 | Old_age 或 Pre-fail | SSD |
| 172 | Erase Fail Count | 闪存擦除失败次数 | Old_age 或 Pre-fail | SSD |
| 173 | Wear Leveling Count | 磨损均衡计数 | Old_age | SSD |
| 174 | Unexpected Power Loss Count | 非正常断电次数 | Old_age | SSD、部分 HDD |
| 175 | Power Loss Protection Failure | 断电保护失败次数 | Pre-fail | SSD，部分型号 |
| 176 | Erase Fail Count | 擦除失败次数 | Old_age | SSD，厂商自定义 |
| 177 | Wear Range Delta | 闪存磨损范围差异 | Old_age | SSD |
| 179 | Used Reserved Block Count Total | 已使用备用块总数 | Pre-fail 或 Old_age | SSD |
| 180 | Unused Reserved Block Count Total | 剩余未使用备用块总数 | Old_age | SSD |
| 181 | Program Fail Count Total | 累计写入失败次数 | Pre-fail 或 Old_age | SSD |
| 182 | Erase Fail Count | 累计擦除失败次数 | Pre-fail 或 Old_age | SSD |
| 183 | Runtime Bad Block / SATA Downshift Error Count | 运行时坏块数 / SATA 降速错误数 | Pre-fail 或 Old_age | SSD、部分 HDD |
| 184 | End-to-End Error | 端到端数据路径错误数 | Pre-fail | HDD、SSD |
| 187 | Reported Uncorrectable Errors | 已报告不可校正错误数 | Pre-fail 或 Old_age | HDD、SSD |
| 188 | Command Timeout | 命令超时次数 | Old_age | HDD、SSD |
| 189 | High Fly Writes | 磁头飞行高度异常写入次数 | Old_age | HDD |
| 190 | Airflow Temperature | 气流温度 / 外壳温度 | Old_age | HDD、SSD |
| 191 | G-Sense Error Rate | 冲击或振动错误率 | Old_age | HDD |
| 192 | Power-Off Retract Count | 断电磁头回缩次数 | Old_age | HDD |
| 193 | Load/Unload Cycle Count | 磁头加载/卸载次数 | Old_age | HDD |
| 194 | Temperature Celsius | 当前温度 | Old_age | HDD、SSD |
| 195 | Hardware ECC Recovered | 硬件 ECC 恢复次数 | Old_age 或厂商自定义 | HDD、SSD |
| 196 | Reallocation Event Count | 重映射事件次数 | Old_age | HDD、SSD |
| 197 | Current Pending Sector Count | 当前待处理扇区数 | Old_age | HDD、部分 SSD |
| 198 | Offline Uncorrectable | 离线扫描不可校正扇区数 | Old_age | HDD、SSD |
| 199 | UDMA CRC Error Count | UDMA CRC 接口错误数 | Old_age | HDD、SSD |
| 200 | Multi-Zone Error Rate / Write Error Rate | 多区域错误率 / 写入错误率 | Old_age 或厂商自定义 | HDD |
| 201 | Soft Read Error Rate | 软件读取错误率 | Old_age 或厂商自定义 | HDD、部分 SSD |
| 202 | Data Address Mark Errors / Percent Lifetime Used | 数据地址标记错误 / 已使用寿命百分比 | Pre-fail 或 Old_age | SSD、部分 HDD |
| 203 | Run-Out Cancellation | 运行失稳取消次数 | Old_age | HDD，少见 |
| 204 | Thermal Asperity Rate | 热粗糙度错误率 | Old_age | HDD，少见 |
| 205 | Flying Height | 磁头飞行高度 | Old_age | HDD，少见 |
| 206 | Acoustic Management | 声学管理 | Old_age | HDD，少见 |
| 207 | Spin High Current | 主轴高电流次数 | Old_age | HDD，少见 |
| 208 | Spin Buzz | 主轴启动嗡鸣 / 低电压启动次数 | Old_age | HDD，少见 |
| 209 | Offline Seek Performance | 离线寻道性能 | Old_age | HDD，少见 |
| 220 | Disk Shift | 磁盘偏移量 | Old_age | HDD |
| 221 | G-Sense Error Rate | 冲击感应错误率 | Old_age | HDD |
| 222 | Loaded Hours | 磁头处于加载状态的时间 | Old_age | HDD |
| 223 | Load/Unload Retry Count | 磁头加载/卸载重试次数 | Old_age | HDD |
| 224 | Load Friction | 磁头加载摩擦量 | Old_age | HDD |
| 225 | Load/Unload Cycle Count | 磁头加载/卸载循环次数 | Old_age | HDD |
| 226 | Load-in Time | 磁头进入工作区的时间 | Old_age | HDD |
| 227 | Torque Amplification Count | 主轴启动扭矩增强次数 | Old_age | HDD |
| 228 | Power-Off Retract Cycle | 断电回缩循环次数 | Old_age | HDD |
| 230 | GMR Head Amplitude | GMR 磁头振幅 / 磁头状态 | Pre-fail 或厂商自定义 | HDD |
| 231 | SSD Life Left / Life Left | SSD 剩余寿命 | Pre-fail 或 Old_age | SSD |
| 232 | Available Reserved Space / Endurance Remaining | 可用备用空间 / 剩余耐久度 | Pre-fail 或 Old_age | SSD |
| 233 | Media Wearout Indicator | 闪存介质磨损指标 | Old_age | SSD |
| 234 | Average Erase Count | 平均擦除次数 | Old_age | SSD，厂商自定义 |
| 235 | Good Block Count / POR Recovery Count | 良好块数 / 上电恢复次数 | Old_age | SSD，厂商自定义 |
| 240 | Head Flying Hours / Transfer Error Rate | 磁头飞行时间 / 传输错误率 | Old_age | HDD、部分 SSD |
| 241 | Total LBAs Written | 主机累计写入 LBA 数 | Old_age | SSD、部分 HDD |
| 242 | Total LBAs Read | 主机累计读取 LBA 数 | Old_age | SSD、部分 HDD |
| 243 | Total LBAs Written Expanded | 扩展累计写入量 | Old_age | SSD，少见 |
| 244 | Total LBAs Read Expanded | 扩展累计读取量 | Old_age | SSD，少见 |
| 245 | NAND Writes | NAND 累计写入量 | Old_age | SSD，厂商自定义 |
| 246 | NAND Reads | NAND 累计读取量 | Old_age | SSD，厂商自定义 |
| 247 | Host Program Page Count | 主机写入页数 | Old_age | SSD，厂商自定义 |
| 248 | FTL Program Page Count | FTL 写入页数 | Old_age | SSD，厂商自定义 |
| 250 | Read Error Retry Rate | 读取错误重试率 | Old_age | HDD、SSD，少见 |
| 254 | Free Fall Protection | 自由落体保护事件数 | Old_age | HDD、SSD，少见 |

### 厂商属性名称差异（注意，不要硬编码成"唯一真相"）

- ID 1 / 7：Seagate 的 RAW_VALUE 可能是内部编码，数值很大不一定异常。
- ID 190 / 194：都可能表示温度，RAW_VALUE 有时打包了历史最高/最低温度。
- ID 195：可能是 ECC 恢复次数，也可能打包多个统计值。
- ID 202 / 231 / 232 / 233：可能表示寿命、剩余备用空间或磨损百分比，方向（越大越好还是越小越好）因厂商而异。
- ID 241 / 242：单位可能是 512 字节 LBA、32MiB 块、GiB 或厂商自定义单位——界面展示时注明"原始计数"而不是强行换算成字节。

---

## 健康判断规则建议

### 第一层：固件总体结论（最高优先级）

- 直接读取 `smartctl -H` 的 `PASSED` / `FAILED`。
- `FAILED` → 直接标记"严重故障"。
- `PASSED` 只表示未触发厂商阈值，不代表绝对健康，仍需看下面几层。

### 第二层：HDD 强预警属性（Backblaze 研究结论）

| ID | 属性 | RAW_VALUE > 0 的含义 | 建议等级 |
|---:|---|---|---|
| 5 | Reallocated_Sector_Ct | 已有扇区被替换 | 关注；持续增长→严重 |
| 187 | Reported_Uncorrect | 读取错误无法被 ECC 校正 | 严重 |
| 188 | Command_Timeout | 命令超时 | 关注→严重（看趋势） |
| 197 | Current_Pending_Sector | 存在待处理扇区 | 严重 |
| 198 | Offline_Uncorrectable | 离线扫描发现不可校正扇区 | 严重 |

### 第三层：机械系统预警

ID 10/11（主轴重试/校准重试持续增加）、189（磁头飞行异常）、191/221（振动）、192（异常断电回缩）、193（磁头加卸载次数，寿命指标非立即故障）、196（与 ID5 配合看，新重映射事件）。

### 第四层：接口/线缆问题

ID 199 (UDMA_CRC_Error_Count)：主要反映 SATA 链路传输问题而非盘片坏道。持续增长 → 建议检查数据线/背板/接口；若同时伴随 188 增长则提高告警等级。

### 第五层：VALUE/WORST/THRESH

- `VALUE <= THRESH` → 固件阈值失败。
- `WORST <= THRESH` → 历史上曾经触底，需关注。
- 不要用"RAW_VALUE > 0 就是故障"或"VALUE < 100 就是故障"这种一刀切规则，会对 Seagate/SSD 产生大量误报。

---

## SSD 专属规则

- 关键字段：`Percentage Used`、`Available Spare`、`Media Wearout Indicator` / `SSD Life Left`（ID 231/232/233，注意方向可能相反）、`Total_LBAs_Written`（ID 241）。
- 剩余寿命分级：
  | 剩余寿命 | 状态 |
  |---:|---|
  | > 20% | 正常 |
  | 10%~20% | 关注，建议规划更换 |
  | 1%~10% | 高风险 |
  | 0% 或触发厂商阈值 | 严重 |
- 失败计数类属性（171/172/181/182/183/184/187）应保持为 0 或不再增长；持续增长且伴随备用空间下降 → 严重。
- ID 174（非正常断电次数）非零只说明发生过断电，不直接等于介质故障。

## 温度规则

| 当前温度 | 状态 |
|---:|---|
| < 10°C | 关注（环境或传感器异常） |
| 10°C~44°C | 正常 |
| 45°C~49°C | 温度警告 |
| 50°C~54°C | 高温警告 |
| 55°C~59°C | 严重高温 |
| ≥ 厂商最高工作温度 | 严重 |

温度本身不单独作为"故障"判定，作为风险加权因素，用于驱动颜色/图标提示。

## 推荐的最终健康等级（4级，供 UI 展示用）

- **正常**：PASSED 且第二层属性均为 0，无持续增长，温度 < 45°C。
- **关注**：轻微历史计数但不增长、温度 45~49°C、SSD 寿命 10~20%。
- **高风险**：197/198/187 > 0，或 5/196 持续增长，SSD 寿命 < 10%，温度 50~54°C。
- **严重故障**：总体 FAILED，或 Pre-fail 属性 VALUE<=THRESH，或温度 ≥ 厂商上限。

---

## 参考来源

- [smartmontools 官方网站](https://www.smartmontools.org/)
- [smartmontools FAQ：RAW_VALUE 的厂商差异](https://www.smartmontools.org/wiki/FAQ)
- [Backblaze: Hard Drive SMART Stats](https://www.backblaze.com/blog/hard-drive-smart-stats/)
- [Backblaze: What SMART Stats Tell Us About Hard Drive Failures](https://www.backblaze.com/blog/what-smart-stats-indicate-hard-drive-failures/)
- [Backblaze: Making Sense of SSD SMART Stats and Attributes](https://www.backblaze.com/blog/making-sense-of-ssd-smart-stats/)
- [Backblaze: Hard Drive Temperature—Does It Matter?](https://www.backblaze.com/blog/hard-drive-temperature-does-it-matter/)
- [Western Digital: S.M.A.R.T. Attributes Supported by WD SATA Hard Drives](https://support-en.wd.com/app/answers/detail/a_id/4192)
- [Seagate: How do I interpret SMART diagnostic utilities results?](https://www.seagate.com/support/kb/how-do-i-interpret-smart-diagnostic-utilities-results-203971en/)
- [Seagate openSeaChest: Drive Health and SMART](https://github.com/Seagate/openSeaChest/wiki/Drive-Health-and-SMART)
