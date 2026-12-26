# HIO4 Model Engine · 开发指南

[中文首页](README.md) · [English](README.en.md) · [联合发布说明](CHANGELOG.md)

请从 HIO4-Model-Engine 仓库根目录执行下方命令。管理器和插件共用版本标签，可以分别构建和测试。修改联动数据格式时，请同时核对管理器的导出和插件的读取。

## 从一个改动开始

| 想改什么 | 直接打开 |
| --- | --- |
| 扫描、归类和证据判定 | [扫描](ModelManager/kernel/unified_scan.py) · [分类](ModelManager/kernel/source_classification.py) · [知识库匹配](ModelManager/kernel/reality_knowledge.py) · [知识库](ModelManager/shared/reality_knowledge.json) |
| 项目存储、切换宿主 | [项目读写](ModelManager/kernel/hio4_core.py) · [三层快照](ModelManager/kernel/project_layers.py) · [宿主映射](ModelManager/kernel/host_links_027f.py) |
| 界面和本地 API | [React](ModelManager/src/App.tsx) · [批量导入](ModelManager/src/Preparation.tsx) · [本地服务](ModelManager/server/index.mjs) · [Python 入口](ModelManager/kernel/hio4_bridge.py) |
| 作品导出和命名 | [导出入口](ModelManager/kernel/mod_export.py) · [F4 编译](ModelManager/kernel/export_027f.py) · [名称](ModelManager/kernel/titles_027f3.py) |
| 游戏插件 | [C++ 入口](ModelPlugin/selector.cpp) · [启用作品与版本](ModelPlugin/workshop.hpp) · [过滤与排序](ModelPlugin/selection.inc) · [构建](ModelPlugin/build.py) |
| 一次安装和还原 | [安装器](PluginTools/ModelPlugin.ps1) · [管理器使用说明](ModelManager/发布说明.md) |

先读 Python 内核只需要文本编辑器。改动知识库或归类规则后用新批次验证，已有项目保存的分类不会自动重算。修改导出时请保留作品身份和加载顺序，特别核对同权重、缺图、未映射三种输入。

## 只运行内核测试

需要 Python 3.12。Windows x64 上在本目录执行以下命令。测试使用临时项目和合成数据，无需游戏或 Node。

```powershell
python -B -X utf8 check.py
```

## 启动管理器开发窗口

使用 Windows x64、Python 3.12 和 Node.js 24。确保 python、node 与 npm 在 PATH 中。在本目录执行以下命令，首次安装按锁文件下载依赖，首次启动时可能还需下载 Electron。保留整棵目录，管理器会读取上一级目录的共享脚本与索引。

```powershell
Set-Location ModelManager
npm.cmd ci
npm.cmd run build
Set-Location ..
.\Start-Dev.cmd
```

开发窗口使用源码目录下的 ModelManager/userdata，项目保存在 projects 子目录。首次进入空工作区点“新建项目”，也可以打开 SQLite 副本。前端热更新在 ModelManager 下运行 npm.cmd run dev。Python 与服务端修改后重启开发窗口。无需安装模型插件即可调试管理器。ModelManager/package_windows.py 为基础组装脚本，正式候选还需独立处理运行时和第三方许可。

在 ModelManager 目录运行 `npm.cmd run desktop -- --smoke-test` 可用临时空白项目检查启动。自测要求页面已有项目标签，请勿同时传入 `--workspace-data`，该选项会从没有标签的欢迎页开始。

## 修改模型插件

在 PATH 中准备 MSYS2 MinGW-w64 x64 的 gcc、g++ 和 zlib 开发库。参考工具链为 GCC 15.2。执行以下命令。

```powershell
python -B -X utf8 ModelPlugin/build.py
```

构建先运行离线流程测试，再编译多作品测试程序和 ModelPlugin/build/hio4_model_plugin.dll。不会安装、启动游戏或覆盖原版插件。test_trace.hpp 只用于离线流程测试。开发版将引擎各阶段处理后的编译输入直接展开，修改本目录的 C++ 文件即可。独立安装工具校验固定版本，修改后的 DLL 不会通过原版校验。请将自定义构建与实机标杆分开管理。

工具目录只提供可编辑脚本，使用已验证版本请下载独立插件工具。HIO4_Dual_Probe、tools 和 tests 下少量文件是管理器导出所需的共享输入，勿随意移除。无须克隆历史工程、打包、复制整套游戏或使用个人数据库。

## 提交改动前

运行 check.py，界面改动再运行 npm.cmd run build。涉及 C++ 时重跑插件构建。记录变更、复现条件和实际通过的测试。请勿提交 userdata、data、密钥、个人路径、构建目录、存档、DLC 或工坊资源。

## Development quick start

Use Python 3.12 on Windows x64. Run python -B -X utf8 check.py for standalone tests. In ModelManager, run npm.cmd ci with Node 24, then npm.cmd run build. Start Start-Dev.cmd from the repository root. With MinGW-w64 GCC 15.2 and zlib available, run python -B -X utf8 ModelPlugin/build.py. The build keeps the internal link name for reproducibility. The output is ModelPlugin/build/hio4_model_plugin.dll. For the optional F5 development reader run python -B -X utf8 ModelPlugin/build.py --f5. The F5 files override four F3 inputs in an isolated build. Output goes to ModelPlugin/build/F5. The standard installer uses F3.1. Build F5.1 for tier-specific filtering.
