# 任务交接：群晖 SMART 查询 GUI 工具

## 背景与目标

需要做一个桌面 GUI 工具，输入群晖的 **IP/域名 + SSH 账户名 + 密码**，一键查询该群晖上
所有硬盘的 SMART 信息，并以类似 Excel 表格的形式展示：

- 每一行是一个 SMART 属性（ID）
- 列包含：raw 原始值、属性的**中文可读名称**、以及其它关键列（VALUE/WORST/THRESH 等）
- 表格下方或旁边给出一段**简单的健康分析**（文字结论，例如"健康"/"存在坏道风险"等）

GUI 技术栈、框架不限，由实现者自行决定（建议轻量、跨平台优先，Python
tkinter/PySide 或 Electron/Web 均可，看实现者擅长什么）。

## 已验证可行的技术方案（上一个会话中实测）

### 连接方式

群晖没有开放 Web API 的直连测试（DSM REST API 未验证，实测走的是 **SSH**）。

- 用 `paramiko` 库通过 SSH 连接群晖，账号密码直接传入即可，示例：

```python
import paramiko

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(
    HOST, port=22, username=USER, password=[REDACTED_PASSWORD]
    timeout=10, look_for_keys=False, allow_agent=False,
)
```

- 本机（RinChord 的 Windows 开发机）全局 Python 环境**没有装 paramiko**，上次是在临时
  venv 里装的。新项目请在项目目录下自建 venv 再装依赖，不要装到全局环境。

### 找硬盘设备列表

```bash
ls /dev/sd? /dev/nvme?n1 2>/dev/null
```

群晖上出现的盘符不一定连续（例如实测环境是 `/dev/sda` 和 `/dev/sdp`，中间跳过了很多
盘符，应该是内部虚拟磁盘/容器盘占用了部分盘符），不能假设是 `/dev/sda,sdb,sdc...`
连续命名，要按实际 `ls` 结果来。

### smartctl 路径与调用

群晖自带 `smartctl`，路径在 `/usr/bin/smartctl`（已验证存在，不需要额外安装）。

### 权限问题（重要坑点）

**直接跑 `smartctl` 会报 `Permission denied`**，必须 `sudo` 提权。而 `sudo -n`
（免密模式）会报 `sudo: a password is required`，所以普通用户的 sudo 不是免密的，
必须交互式输入密码。

解决方法：用 `paramiko` 的 `exec_command` 时打开 `get_pty=True`，再把密码写入 stdin：

```python
def run_sudo(ssh, cmd, password, timeout=30):
    full_cmd = f"sudo -S -p '' {cmd}"
    stdin, stdout, stderr = ssh.exec_command(full_cmd, timeout=timeout, get_pty=True)
    stdin.write(password + "\n")
    stdin.flush()
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    code = stdout.channel.recv_exit_status()
    return code, out, err
```

- `-S` 让 sudo 从 stdin 读密码，`-p ''` 去掉提示符文字（避免密码提示混进 stdout）。
- 必须 `get_pty=True`，否则 sudo 可能拒绝从非 tty 的 stdin 读密码。
- 如果担心密码泄露进输出流，注意 `stdout` 里**有时会混入密码回显**（上次实测
  `stdout` 开头确实打印出了明文密码字符串），GUI 显示/日志时要注意过滤掉，不要
  原样展示给用户或写进日志文件。

### 实际会用到的 smartctl 命令

对每个找到的磁盘设备（如 `/dev/sda`）依次跑：

```bash
sudo -S -p '' smartctl -i {dev}   # 基本信息：型号、序列号、容量、是否支持SMART
sudo -S -p '' smartctl -H {dev}   # 健康自检总体结论：PASSED / FAILED
sudo -S -p '' smartctl -A {dev}   # 详细SMART属性表（表格形式输出，含ID/VALUE/WORST/THRESH/RAW_VALUE）
```

- 注意有些盘（例如虚拟盘 QEMU HARDDISK）`SMART support is: Unavailable`，这种盘
  `-A` 不会有属性表输出，GUI 需要处理这种"该盘不支持SMART"的情况，不能当成错误崩溃，
  应该在界面上正常提示。

### `-A` 输出格式示例（需要解析的文本结构）

```
ID# ATTRIBUTE_NAME                                                   FLAG     VALUE WORST THRESH TYPE      UPDATED  WHEN_FAILED RAW_VALUE
  1 Raw_Read_Error_Rate                                              0x000f   073   064   044    Pre-fail  Always       -       18927851
  3 Spin_Up_Time                                                     0x0003   095   093   000    Pre-fail  Always       -       0
  4 Start_Stop_Count                                                 0x0032   100   100   020    Old_age   Always       -       894
  5 Reallocated_Sector_Ct                                            0x0033   100   100   010    Pre-fail  Always       -       0
  9 Power_On_Hours                                                   0x0032   082   082   000    Old_age   Always       -       15997
190 Airflow_Temperature_Cel                                          0x0022   074   052   040    Old_age   Always       -       26 (Min/Max 25/32)
194 Temperature_Celsius                                              0x0022   026   048   000    Old_age   Always       -       26 (0 17 0 0 0)
197 Current_Pending_Sector                                           0x0012   100   100   000    Old_age   Always       -       0
199 UDMA_CRC_Error_Count                                             0x003e   200   200   000    Old_age   Always       -       0
```

是固定宽度的文本表格（列之间空格数不固定，建议用正则按空白分词解析，而不是按固定
列宽切），字段依次是：`ID# / ATTRIBUTE_NAME / FLAG / VALUE / WORST / THRESH / TYPE
/ UPDATED / WHEN_FAILED / RAW_VALUE`。注意 `RAW_VALUE` 有时带括号附加信息（如温度
的 `26 (Min/Max 25/32)`），解析时要把这种情况考虑进去，不要简单取最后一个空格分隔
的 token。

也可以考虑用 `smartctl -A -j {dev}`（`-j` 输出 JSON）看看群晖这个 smartctl 6.5
版本是否支持 JSON 输出，如果支持会比解析文本表格更稳。**这个没有实测过，需要在新
任务里验证一下**，如果支持就优先用 JSON，避免手搓文本解析的坑。

## GUI 功能需求细化

1. **登录/连接表单**：IP 或域名、SSH 用户名、密码（密码输入框建议用掩码）、
   端口（默认 22，可选）。
2. **连接后自动枚举磁盘**：跑 `ls /dev/sd? /dev/nvme?n1` 之类命令拿到设备列表，
   对每个设备跑 `smartctl -i` 拿型号/序列号作为显示名（例如 "sdp - ST4000VX000
   (EXAMPLE1234)"），用户可以选择查看某一块或全部。
3. **SMART 表格展示**（核心需求）：
   - 做成类似 Excel 的表格控件（见下方"中文可读名称映射表"）。
   - 每行：属性 ID、**中文名称**、原始英文属性名、RAW_VALUE、VALUE/WORST/THRESH、
     TYPE（Pre-fail/Old_age）。
   - 对不支持 SMART 的盘（虚拟盘等）给出提示文字而非空表格。
4. **简单分析结论**：
   - 总体结论来自 `smartctl -H` 的 `PASSED`/`FAILED`。
   - 额外规则建议（可在分析逻辑里硬编码阈值，常见经验规则）：
     - `Reallocated_Sector_Ct`（5）> 0 → 提示"存在重映射扇区，需关注"
     - `Current_Pending_Sector`（197）> 0 → 提示"存在待映射扇区，可能有坏道风险"
     - `Offline_Uncorrectable`（198）> 0 → 提示"存在无法修复扇区，建议检查"
     - `UDMA_CRC_Error_Count`（199）> 0 → 提示"数据线/接口可能有问题"
     - `Reported_Uncorrect`（187）> 0 → 提示"存在读取不可纠正错误"
     - 温度（190/194）超过约 50°C → 提示"温度偏高"
     - 这些规则不是必须完全照搬，可以让实现的 Agent 自行调研补充更专业的判断规则，
       上面只是起点参考。
5. **中文可读名称映射表**（实现时需要维护一份 ID→中文名 的字典，覆盖常见
   SMART 属性，以下是上次实测环境中出现过的属性，新项目应扩充成更完整的通用表）：

   | ID | 英文属性名 | 建议中文名称 |
   |----|-----------|-------------|
   | 1 | Raw_Read_Error_Rate | 读取错误率 |
   | 3 | Spin_Up_Time | 主轴启动时间 |
   | 4 | Start_Stop_Count | 启停次数 |
   | 5 | Reallocated_Sector_Ct | 重映射扇区数 |
   | 7 | Seek_Error_Rate | 寻道错误率 |
   | 9 | Power_On_Hours | 通电时长 |
   | 10 | Spin_Retry_Count | 主轴重试次数 |
   | 12 | Power_Cycle_Count | 开机次数 |
   | 184 | End-to-End_Error | 端到端错误 |
   | 187 | Reported_Uncorrect | 无法纠正错误数 |
   | 188 | Command_Timeout | 命令超时次数 |
   | 189 | High_Fly_Writes | 磁头飞高异常写入 |
   | 190 | Airflow_Temperature_Cel | 风道温度 |
   | 191 | G-Sense_Error_Rate | 震动错误率 |
   | 192 | Power-Off_Retract_Count | 异常断电磁头收回次数 |
   | 193 | Load_Cycle_Count | 磁头加载/卸载次数 |
   | 194 | Temperature_Celsius | 硬盘温度 |
   | 197 | Current_Pending_Sector | 当前待映射扇区数 |
   | 198 | Offline_Uncorrectable | 离线不可修复扇区数 |
   | 199 | UDMA_CRC_Error_Count | 接口CRC错误数 |
   | 240 | Head_Flying_Hours | 磁头飞行时间 |
   | 241 | Total_LBAs_Written | 总写入量 |
   | 242 | Total_LBAs_Read | 总读取量 |

   （还有很多常见 SMART ID 未在本次实测覆盖，如 2/8/11/13/196 等，实现时建议网上
   查一份通用 SMART 属性对照表补全，网上有很多现成的中英文对照资料可以参考。）

## 环境与依赖提醒

- 目标 Agent 应在**自己的新项目目录**下建立独立的 Python venv（或其他语言的隔离
  环境），不要装到全局环境。
- SSH 库：`paramiko`（已验证可用）。如果改用其他语言/框架实现 GUI，需要找对应
  语言的 SSH 客户端库（如 Node 的 `ssh2`、Rust 的 `russh` 等），功能等价即可。
- 密码等敏感信息在代码/日志中要注意不要明文落盘或打印（上次 sudo 交互时发现
  stdout 会回显密码，这个坑需要在新实现里处理掉，不要重复踩）。

## 本次会话中使用的真实测试环境信息（仅供本次联调参考，正式工具不要硬编码）

- 群晖 IP：192.168.1.100
- SSH 账号：admin
- 实测磁盘：`/dev/sda`（QEMU 虚拟盘，不支持SMART）、`/dev/sdp`
  （Seagate EXAMPLE-MODEL-1234 4TB，支持SMART，上次检测结果健康：PASSED，
  无坏道、无待映射扇区、温度26°C正常）

## 待实现 Agent 需要确认/决策的点

1. GUI 框架选型（Python tkinter/PySide6/Qt，还是 Web 技术如 Electron/Tauri），
   建议征求用户（RinChord）意见后再动手，别自己瞎定。
2. 是否需要支持保存多个群晖连接配置（方便切换），用户未明确要求，可以先不做，
   做成单次连接查询的简单工具即可，按 MVP 来，别过度设计。
3. `smartctl -A -j`（JSON 输出）是否可用需要先验证一次，如果可用优先用 JSON
   解析方式，更稳。

---

## 集成阶段补充验证记录（2026-12-27）

- 已用真实测试环境 `192.168.1.100`（账号 `admin`）跑通完整链路：连接测试 →
  磁盘枚举 → SMART 查询 → 健康分析，结果与本文档此前记录的预期一致
  （`/dev/sda` 不支持SMART、`/dev/sdp` 健康正常，23 条属性解析成功）。
- **`smartctl -A -j` 在这台群晖上不产出可解析的 JSON**（`-j` 参数被忽略或输出不是预期结构），
  实际采集路径回退到了文本表格解析（`-A` 纯文本），文本解析器工作正常。
  因此 JSON 优先、文本兜底的双路径设计是必要的，不能假设目标群晖都支持 JSON 输出。
- 已验证 sudo 密码不会出现在采集返回的任何字段中（`ssh_client._redact` 生效）。

