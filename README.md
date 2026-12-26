# DSM_healthy_check

用于通过 SSH 连接群晖（Synology）NAS、查询硬盘 SMART 信息并给出健康评估的 Windows 桌面工具。适合需要定期检查 NAS 硬盘状态，但不想每次手动 SSH 登录执行 `smartctl` 的场景。

## 功能

- **连接与多配置管理**：通过 IP/域名、SSH 端口、用户名和密码测试并建立连接；支持保存多组群晖配置并在界面中切换。
- **本地加密存储**：勾选“记住密码”后，密码通过 Fernet 对称加密写入本地，加密后的配置数据与密钥文件分开存放，不存储明文密码。
- **磁盘设备枚举**：连接后自动获取磁盘列表，展示型号、序列号、容量以及是否支持 SMART。
- **SMART 采集与进度展示**：支持对单块或全部磁盘执行查询，通过 WebSocket 实时反馈查询进度。
- **属性表格与健康评估**：以表格展示 SMART 属性（ID、中英文名称、`RAW_VALUE`、`VALUE`、`WORST`、`THRESH` 等），依据内置的 SMART 判断规则输出四级健康结论（正常、关注、高风险、严重故障）。
- **主题切换**：支持浅色与深色两种界面主题。

## 使用前置要求

- **开启 SSH**：群晖 NAS 需在「控制面板 -> 终端机和 SNMP」中启用 SSH 服务。
- **账号权限**：登录账号需具备通过 `sudo` 执行 `smartctl` 的权限（通常为管理员组账号），读取硬盘 SMART 数据需要 root 权限。
- **系统范围**：已在群晖 DSM 环境下测试通过。原理上兼容其他可 SSH 登录且安装了 `smartmontools` 的 Linux 系统，但未针对非群晖系统做兼容验证。

## 安装与使用

### 直接使用（普通用户）

从项目的 Release 页面下载 `DSM-Healthy-Check.exe`，双击运行即可，无需安装 Python 或 Node.js 运行环境。

### 从源码运行（开发者）

环境要求：Python 3.11+、Node.js（含 npm）。

1. 克隆仓库并安装依赖：

```powershell
git clone <repository-url>
cd DSM_healthy_check

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd frontend
npm install
cd ..
```

2. 前后端分离调试：

```powershell
# 终端 1：启动后端（默认监听 127.0.0.1:8000）
uvicorn backend.app:app --reload

# 终端 2：启动前端开发服务器（默认监听 5173，已代理 /api 和 /ws 到 8000）
cd frontend
npm run dev
```

3. 以完整桌面窗口运行：

```powershell
# 先构建前端静态产物到 frontend/dist
cd frontend
npm run build
cd ..

# 启动本地服务并打开 pywebview 窗口
python -m backend.desktop
```

### 打包为单文件 exe

确保项目根目录下已创建 `.venv` 并安装了 `requirements.txt` 中的依赖，在项目根目录执行：

```powershell
.\scripts\build.ps1
```

脚本会依次构建前端资源，并调用 PyInstaller（`--onefile --windowed`）将程序打包为单文件可执行程序，产物位于 `dist/DSM-Healthy-Check.exe`。

## 技术栈

- **后端**：Python、FastAPI、Uvicorn、paramiko（SSH）、cryptography（Fernet 加密）
- **桌面外壳**：pywebview（启动本地 HTTP 服务，调用系统 WebView2 控件加载前端，不打包 Chromium）
- **前端**：React、TypeScript、Vite、Mantine、Tabler Icons
- **打包**：PyInstaller

## 已知限制

- 仅支持 Windows（依赖系统自带的 WebView2 控件）。
- 仅支持标准的 `/dev/sdX` 与 `/dev/nvmeXnY` 设备，不支持 RAID 卡等特殊存储控制器直通读取 SMART。
- 目前仅完成基础功能性验证，尚未覆盖多机型、多版本 DSM 的大规模兼容性测试。

## License

开源协议待定。
