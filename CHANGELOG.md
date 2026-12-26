# HIO4 Model Engine v0.9.27

**HIO4 Model Manager Pro 与 HIO4 Model Plugin**

`HIO4-Model-Engine` 使用统一版本标签 `v0.9.27`。管理器和插件可以分别更新。后续版本会分别说明管理器变化、插件变化和兼容要求。只有管理器更新且现有插件兼容时，玩家可以继续使用已安装的插件。

## English release notes

**Manager revision 242 and plugin engine revision 37** are available as source. F3.1 and the optional F5.1 development build read hoi4 first and support older hio4 folders. Tier-specific filtering needs F5.1. This update includes no new binaries.

- Select individual entities in batch imports and resume saved drafts. Drag models between roles, edit families, export a gallery and save custom icons and designer blueprints.
- Updated role mappings for five hosts, project identity and asset naming. Back up existing mods and replace each complete export to avoid mixing old and new files.
- Trace registrations to physical assets. Keep distinct paint schemes, attachments and foreign users. Patch exports reference dependency files, while standalone exports carry their own assets. Both regenerate definitions.
- Use export presets, save drafts and preview equipment names and filters. Use braces for fields, as in `[{year}] {name}`. One switch controls gap filling for all countries. Each country draws only on its own models.
- In Review & export, add projects for the same host and compare the selected order with its reverse. Inspect default models, production names, icon content, filters and resource conflicts without changing the playset.
- Run `python -B -X utf8 ModelPlugin/build.py --f5` to build and test F5.1. F3.1 can load these works and retains candidates when it encounters tier-specific filters. See [Development](CONTRIBUTING.md).

### Previous update

**Manager revision 133** includes the following changes since revision 128. **Plugin revision 31** is unchanged. No plugin reinstall is needed.

- Edit the source country of one model or a whole family without changing recipients. The picker keeps the search field, country comparison and scope controls visible while the list scrolls.
- Confirm removal of a model or family, undo edits and review unsaved projects individually on exit.
- View development countries and reference years when available. Preserve spelling for designations such as F9F and A109CM in bilingual catalogs.
- Use UTT infantry tiers 0–8 and check rifle animation references during independent exports. Previously saved tiers stay in place.

HIO4 Model Manager Pro and HIO4 Model Plugin share this release. Authors can map one catalog to different technology trees, rank model families automatically and export native or enhanced mods. The plugin reads enabled works in load order. The last eligible work sets the default for a matching country, item and role. Without the plugin, native model pools remain available.

Use the complete repository for source development. If Windows downloads are provided, choose `HIO4-Model-Manager-Pro-0.9.27-win64.zip` for authoring or `HIO4-Model-Plugin-0.9.27-win64.zip` for game integration. Back up userdata and external assets before upgrading. Close the game before changing the plugin. Keep the installation records for rollback. A manager-only update does not require reinstalling a compatible plugin.

## 中文发布说明

**管理器 242 · 插件引擎 37**　当前更新为联合源码。F3.1 与开发版 F5.1 优先读取 hoi4，兼容旧 hio4。分档屏蔽需要 F5.1。未提供新的安装包。

- 批量导入可先选取实体并保存草稿。模型管理支持按定位拖动型号、调整家族和导出型号长图。手选图标和设计器蓝图可随项目保存。
- 五套宿主的定位映射、作品身份和资源命名已更新。更新旧作品请先备份，再整份替换，避免新旧文件混用。
- 从物理文件追溯登记，按外观合并重复项，保留不同涂装、挂接组合和跨国使用关系。补丁引用依赖的物理文件，独立作品携带资源，两种方式都重新生成定义。
- 在 Mod 导出中管理预设、保存草稿、预览实际装备名称和屏蔽结果。名称字段使用花括号，例 `[{year}] {name}`。所有国家共用补缺开关，只从本国来源的型号补缺。
- 在“检查与导出”中添加同宿主项目，比较正序与倒序下的默认型号、生产名称、图标内容、筛选和资源冲突。检查不会修改播放集。
- 开发者可运行 `python -B -X utf8 ModelPlugin/build.py --f5` 构建并测试 F5.1。F3.1 可继续读取作品，遇到分档规则会保留候选。详见[开发指南](CONTRIBUTING.md)。

### 上一轮更新

**管理器 133**　自 128 以来的变更如下。

- 支持单独修改一个型号或整族的来源国家，保留使用国家设置。国家列表独立滚动，顶部对照新旧国家，修复国别代码与名称重叠。
- 清除型号和删除家族前需确认。标签显示未保存状态，退出时可逐项保存、放弃或取消。
- 有资料时显示研制国和参考年份。双语型号保留 F9F、A109CM 等编号的原有拼写。
- UTT 步兵装备支持第 0 至 8 档，保留已保存档位。独立导出检查步枪动作编号，静态持枪预览仍需结合游戏内动作验证。

**插件引擎 31**　此次未变更，已安装该版本的玩家无需重新安装。

**管理器自动排序**　选择默认型号后模型与图标共用权重。按年代与型号族分段，超过十族或一族超过十款时改用连续权重。旧的手填值不再生效。原生公共池沿用游戏默认值。

作者可以复用同一批模型资料，为不同科技树分别制作作品。玩家只需在每个游戏目录安装一次插件，多个增强作品就能共用它。

## 选择使用方式

仓库可以直接运行管理器源码。下表中的 Windows 程序包和独立插件工具仅在另外提供时适用。

| 你的用途 | 文件 | 使用方法 |
| --- | --- | --- |
| 制作作品 | `HIO4-Model-Manager-Pro-0.9.27-win64.zip` | 完整解压，运行 `HIO4 Model Manager Pro.exe`。在设置中切换简体中文和英语 |
| 在游戏中启用联动 | `HIO4-Model-Plugin-0.9.27-win64.zip` | 退出游戏，在游戏目录外解压，运行安装脚本。请先核对游戏版本 |
| 阅读、运行或修改源码 | 完整仓库或另附的 `HIO4-Model-Engine-0.9.27-source.zip` | 从 README 和 CONTRIBUTING 进入管理器内核、前端、模型插件与安装脚本 |

不含示例作品、作者项目库、游戏和工坊资源。只安装工具不会增加任何型号。

## 作者可以做什么

- **批量导入和分类**。从目录或 ZIP 读取资源，检查重复记录、来源国家、现实用途和未分类项。缺少图标时尽量保留可用模型，另行列出异常。
- **切换宿主**。把模型本身、现实用途到游戏装备的对应关系、导出设置分开保存。换宿主后可复用分类，再检查装备和科技年份。
- **安排同一型号的不同用法**。按国家、国家组或其他条件共享，给不同装备设置默认型号，在缺少新型号时补齐空档，或让高阶科技保留低阶选项。
- **分别设置名称**。科研名、空底盘生产卡标题和细分装备名称支持独立格式。默认示例为“现代坦克 [1980]”。手动名称优先。
- **导出和本地测试**。选择原生或插件增强模式，检查结果并注册本地 Mod。卸载注册保留作品文件。

## 玩家能看到什么

没有插件时，作品写入国家模型池的外观仍可用，原生图形和本地化也可能生效。有插件时，支持的作品可以联动型号、图标和名称，在设计器与单位编成中过滤旧模型，并合并继承副本。

插件按启用顺序读取作品。同一国家、装备和定位有多个有效默认值时，后加载的有效作品优先，即使权重相同。只补充候选型号的作品不会抢占默认位置。

## 升级与回退

1. 关闭管理器，备份程序目录下的 userdata 与外部素材。新版解压到新的可写目录，可复制完整 userdata。旧版 %APPDATA%\HIO4 Model Manager Pro\data 不自动搬迁，建议先将项目另存为 SQLite，再用新版打开。回退请保留新版数据，恢复旧程序和升级前的备份。
2. 退出游戏。原账户下使用独立工具升级。模型插件现在叫 `plugins\hio4_model_plugin.dll`。工具会识别已知旧文件 `hio4_names.dll`，两种名称同时存在时停止。不要手工叠放两个 DLL。
3. 保留 `%LOCALAPPDATA%\HIO4ModelPlugin` 安装记录。卸载会还原安装前状态，可能恢复旧插件。第三方加载器及其他插件受保护。

## 支持范围

Windows x64，程序和 DLL 未签名。安装工具仅接受下列游戏主程序 SHA-256。版本更新后若不匹配，请等待适配。

```text
d4584fdaf6593ca08696715c8fb773a87bde28727c92b6b7f796c9b01aab16fe
```

F4 是作品配置标记。插件沿用实测 F3 内核。界面语言、国家名称语言及作品内的名称和翻译分别设置。高级配置的语法、源文件片段及用户输入保留原文。不同宿主的自动匹配需要作者复核。

源码已在本地完成管理器启动、界面和插件构建检查。尚未验证全新 Windows 联网安装或完整工坊订阅更新流程。源码仓库不含加载器二进制文件。独立插件工具如随附加载器，应一并提供相应源码、许可和构建说明。
