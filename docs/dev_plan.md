# 开发计划：群晖 SMART 查询 GUI 工具

## 技术选型

参考 `/path/to/reference-project` 的成熟架构（同样是桌面 GUI + Python 后端），复用同一套技术栈：

- **桌面壳**：Python + `pywebview`（本地起 FastAPI 服务，原生窗口加载前端页面），比 Electron 轻、比纯 tkinter 美观，且和后端 SSH 逻辑共用一个 Python 进程，无需跨进程通信。
- **后端**：FastAPI + Uvicorn + `paramiko`（SSH 连接 + sudo 提权执行 smartctl）。
- **通信**：REST 做一次性操作（连接、查询），WebSocket 做查询过程中的进度/日志推送（枚举磁盘中…/正在读取 sdp…）。
- **前端**：React + TypeScript + Vite + **Mantine** 组件库 + Tabler 图标。
- **打包**：PyInstaller `--onefile --windowed`，产物为单文件 Windows exe。

## 视觉风格（复刻参考项目）

- 浅色模式：背景 `#f4f6f8`，卡片 `#ffffff`，边框 `#e3e7ec`，主文字 `#1d2430`，次级文字 `#5b6472`。
- 深色模式：背景 `#121418`，卡片 `#1c2026`，边框 `#2d333c`，主文字 `#e6e9ee`，次级文字 `#9aa4b2`。
- 主色为绿色（Mantine 色阶 `#e8f9f1` ~ `#0d6647`，浅色模式用第 8 阶，深色用第 7 阶）。
- 状态色：等待=浅蓝，忙碌=黄，成功=绿，失败=红；健康结论可仿照参考项目"大字号 OK/NG 色块"的呈现方式，做成"正常/关注/高风险/严重故障"四色大徽章。
- 字体：界面用系统无衬线字体（`system-ui`/`Segoe UI`/`PingFang SC`/`Microsoft YaHei`），技术字段（型号/序列号/RAW_VALUE等）用等宽字体（`JetBrains Mono`/`Consolas`）。
- 布局：顶部栏（产品名+连接状态）+ 主体区（左侧磁盘列表/右侧 SMART 表格详情，或上下结构：连接表单→磁盘选择→表格+结论）。
- 窗口默认 1280×960，最小 1024×680（本工具功能较简单，实际可能用不到这么大，由实现时视内容量调整，但先按此基线做）。

## 功能需求（来自交接文档 + 用户确认）

1. 连接表单：IP/域名、SSH 用户名、密码（掩码）、端口（默认22）。
2. **"记住密码"复选框**：勾选后将连接信息（含密码）加密保存到 `config/cfg.json`；不勾选则仅本次会话使用，不落盘。
3. **支持保存多个群晖连接配置**，可在界面上切换/管理（新增、编辑、删除、选择已保存的配置快速连接）。
4. 连接后自动枚举磁盘（`ls /dev/sd? /dev/nvme?n1`），每个设备跑 `smartctl -i` 取型号/序列号做展示名。
5. 磁盘可单选/全部查看。
6. SMART 表格：类 Excel 展示，列为 ID/中文名/英文名/RAW_VALUE/VALUE/WORST/THRESH/TYPE；不支持 SMART 的盘给出文字提示而非空表格或报错。
7. 健康结论：基于 `docs/smart_reference.md` 中的分级规则（正常/关注/高风险/严重故障）+ 具体提示文案（如"存在重映射扇区，需关注"）。
8. 优先尝试 `smartctl -A -j`（JSON），解析失败或不支持时回退正则解析文本表格。
9. 安全：sudo 交互式密码输入（`-S -p ''` + `get_pty=True`），且必须**过滤 stdout 中可能回显的明文密码**，不得写入日志或在 UI 异常信息中展示。

## 并行任务拆分

项目当前是空目录（只有 README 和交接文档），没有历史代码负担，适合从一开始就并行建设。拆分原则：**先用一个任务把项目骨架和前后端"接口契约"定下来，再让其余任务基于契约完全并行**。

| 任务 | 范围 | 负责文件 | 依赖 |
|---|---|---|---|
| **T0 项目骨架** | 创建 venv、`pyproject.toml`/`requirements.txt`、FastAPI app 骨架、pywebview 桌面入口、REST/WS 路由占位（返回 mock 数据）、定义 Pydantic 数据模型（连接请求、磁盘信息、SMART属性行、健康结论） | `backend/app.py`、`backend/desktop.py`、`backend/models.py`、`backend/server.py` | 无（最先做，产出接口契约文档） |
| **T1 SSH/采集模块** | paramiko 连接、sudo 提权执行、磁盘枚举、smartctl 调用（`-i`/`-H`/`-A -j` 优先+文本回退）、密码回显过滤 | `backend/ssh_client.py`、`backend/collector.py` | T0 的数据模型定好后可并行开始写 |
| **T2 SMART解析+健康分析** | 固定宽度文本正则解析（含括号RAW_VALUE处理）、JSON输出解析、完整中文名映射表（来自 `docs/smart_reference.md`）、健康规则引擎（4级结论+具体提示文案） | `backend/smart_parser.py`、`backend/smart_names.py`、`backend/health_rules.py` | 与 T1 并行，不依赖 T1（只依赖 T0 的数据模型 + smart_reference.md） |
| **T3 配置存储** | 多连接配置管理、加密保存密码到 `config/cfg.json`（本机密钥加密，不明文落盘）、增删改查 API | `backend/config_store.py` | 与 T1/T2 并行，依赖 T0 数据模型 |
| **T4 前端** | React+Mantine 页面：连接表单+配置管理、磁盘列表、SMART 表格、健康结论徽章、深浅色主题、复刻参考项目视觉风格 | `frontend/` 整个目录 | 依赖 T0 的 REST/WS 接口契约（用 mock 数据先行开发，不必等 T1/T2/T3 真实实现完成） |
| **T5 打包脚本** | `scripts/build.ps1`、PyInstaller spec、图标 | `scripts/build.ps1` | 最后收尾，依赖其余任务基本完成 |

T0 做完后，T1/T2/T3/T4 **四个任务可以同时并行派发给 4 个 `gpt-6.1-sol` 子代理**。T4 前端不需要等后端真实逻辑完成，只要 T0 的接口字段定好、T4 对着 mock 数据开发即可；最后由我统一对接联调（把 T1/T2/T3 的真实实现接入 T0 占位的路由，替换掉 T4 用的 mock），再跑 T5 打包。

## 执行方式

- T0 由我直接完成（接口契约是后续并行的基础，需要一次定对，不适合拆给子代理试错）。
- T0 完成后，T1/T2/T3/T4 四个任务**并行派发给 4 个 `newapi-work/gpt-6.1-sol` 子代理**同时开工。
- 全部并行任务完成后，我负责联调对接、替换 mock 数据、处理密码过滤等安全细节、做轻量验证（人工跑一遍 SSH 到真实测试环境 `192.168.1.100` 验证）。
- 最后跑 T5 打包验证单文件 exe 可运行。

---
*本计划由 AI 生成于 2026-12-27，供用户和后续实现 Agent 参考。*
