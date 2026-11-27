# NexusDeploy

NexusDeploy 是运行在中心管理工作站上的 Windows 批量软件部署工具。它通过 SMB 上传 `.exe` 安装包，通过 PsExec 启动远程安装，并记录每台设备的独立用户名、密码、安装结果和日志。

详细参数和操作流程见 `NexusDeploy_软件使用手册.docx`。

## 文档

- [使用说明](docs/使用说明.md)
- [参数设置](docs/参数设置.md)
- [安全与数据迁移](docs/安全与数据迁移.md)
- [Windows 兼容性与打包](docs/兼容性与打包.md)
- [版本记录](CHANGELOG.md)

## 当前能力

- 每台设备单独保存 IP、用户名、密码、盘符和备注，支持不同网段。
- 使用 CSV、TSV 或文本清单批量导入设备，适用于约 500 台终端。
- 上传 EXE 软件包，配置安装参数、等待方式、后置命令和验证条件。
- 为选中的一批设备创建部署任务，按可配置并发数执行。
- 支持 GUI、静默和自定义命令安装方式。
- 支持文件、进程、驱动、命令和多条件验证。
- 支持停止单个任务、失败任务重试，以及 GUI 安装的人工确认。
- 静默安装会等待安装器进程结束，再执行后置处理和结果验证。
- 设备与部署配置密码使用当前 Windows 用户的 DPAPI 加密后存入 SQLite。
- PsExec 控制台日志不再显示明文密码。

## 运行环境

- 中心管理工作站：Windows 10 1809 或更高版本、Windows 11。
- Python 3.13，建议使用项目自带的 `venv`。
- 可访问目标终端的管理员共享 `C$` 和 PsExec 服务端口。
- 中心工作站到各车站网段已有路由，目标 Windows 防火墙允许文件共享和远程管理。
- 项目目录 `tools/PsExec64.exe` 必须存在。

当前发行版使用 Qt 6.11，官方最低要求为 Windows 10 1809。
Windows Server 2016 基于更早的 Windows 10 1607 内核，不在当前构建的官方支持范围内。
兼容 Server 2016 需要另行使用 Qt 5 构建兼容版。

安装依赖：

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

启动：

```powershell
.\venv\Scripts\python.exe main.py
```

## 安装版与打包

构建 Windows 单文件程序和安装包：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build_windows_installer.ps1
```

构建结果：

- `dist\NexusDeploy.exe`：独立运行版。
- `installer\output\NexusDeploy_Setup_1.0.0.exe`：Windows 安装包。

安装版会把数据库、上传软件包和安装基线写入
`%LOCALAPPDATA%\NexusDeploy`。卸载程序不会自动删除该用户数据目录。
如需自定义数据目录，可在启动前设置 `NEXUSDEPLOY_DATA_DIR` 环境变量。

## 设备批量导入

设备管理页面点击“下载导入模板”，使用以下列：

```csv
设备名称,IP地址,用户名,密码,目标盘符,备注
车站-001,10.20.1.11,Administrator,示例密码,C,1号车站
车站-002,10.20.2.12,station-admin,另一密码,C,2号车站
```

导入规则：

- 支持 UTF-8 CSV、TSV，以及使用中文或英文表头。
- IP 必须为 IPv4，文件内重复 IP 会被拒绝。
- 如果表格没有填写用户名或密码，可以在设备页面先填写一组默认凭据再导入。
- 导入时可以选择是否覆盖数据库中已有 IP 的设备凭据。
- 导入文件可能短暂包含明文密码，完成导入后应安全删除。

## 部署流程

1. 在“设备管理”导入并核对目标设备。
2. 在“软件管理”上传 EXE，填写安装参数与验证条件。
3. 在“部署任务”选择软件包和设备。
4. 点击“创建部署任务”，只会创建本轮选中设备的任务。
5. 设置并发数，500 台设备建议先从 5–10 并发开始。
6. 点击“开始部署”，只执行本轮创建的任务。
7. 在任务列表查看汇总、日志和失败原因。
8. 选中失败任务，点击“重试选中失败任务”，再重新开始。

GUI 安装需要人工确认时，选中对应任务后使用人工确认按钮。确认会执行后置命令和最终验证。

## 安装包注意事项

- 安装包文件名不应与目标设备上正在运行的进程重名。
- 静默安装应先在测试车站确认参数，例如 `/S`、`/quiet` 或厂商专用参数。
- NSIS 安装器通常使用 `/S`，例如 Notepad++ 8.8.7。
- Inno Setup 安装器通常使用 `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-`。
- 文件验证建议填写安装后固定存在的 EXE 或配置文件。
- 进程验证用于确认安装后应持续运行的程序。
- 驱动验证应填写 INF 原始文件名，例如 `WorldCup_Device.inf`。

## 安全说明

- 密码以 Windows DPAPI 密文保存，只能由创建数据的 Windows 用户解密。更换运行账号或迁移数据库到另一台电脑前，需要重新录入密码。
- PsExec 调用时密码仍会短暂出现在本机进程命令行中，因此中心管理工作站必须限制本地管理员权限。
- 不要提交 `nexusdeploy.db`、导入清单、日志或安装包到 Git。
- 真实设备测试只从 `NEXUS_TEST_DEVICE_IP`、`NEXUS_TEST_USERNAME`、
  `NEXUS_TEST_PASSWORD` 环境变量读取凭据。

## 测试

默认测试完全离线，不会访问中心数据库或车站设备：

```powershell
.\venv\Scripts\python.exe -m unittest discover -v
```

项目根目录中的历史真实设备脚本默认跳过。只有明确设置
`NEXUS_RUN_LIVE_TESTS=1` 时才会执行，禁止在普通开发或自动检查中设置该变量。
