# HIO4 Model Engine — Model Manager Pro & Model Plugin

**Create and use model mods for Hearts of Iron IV on Windows x64.** Authors use HIO4 Model Manager Pro to organize models and export mods. Players can install HIO4 Model Plugin once to link models, icons and names across compatible mods.

Both tools share the `HIO4-Model-Engine` repository and the `v0.9.27` release. Install either tool independently. When the release notes say the plugin is unchanged, players with a compatible version can keep it. The source tree includes neither DLLs nor model packs, game files or personal projects.

## Changes in this revision

**Manager revision 242 and plugin engine revision 37** are available as source. F3.1 and the optional F5.1 development build read hoi4 first and support older hio4 folders. This update includes no new binaries.

- Select individual entities in batch imports and resume saved drafts. Drag models between roles, edit families, export a gallery and save custom icons and designer blueprints.
- Updated role mappings for five hosts, project identity and asset naming. Back up existing mods and replace each complete export to avoid mixing old and new files.
- Trace registrations to physical assets. Keep distinct paint schemes, attachments and foreign users. Patch exports reference dependency files, while standalone exports carry their own assets. Both regenerate definitions.
- Use export presets, save drafts and preview equipment names and filters. Use braces for fields, as in `[{year}] {name}`. One switch controls gap filling for all countries. Each country draws only on its own models.
- In Review & export, add projects for the same host and compare the selected order with its reverse. Inspect default models, production names, icon content, filters and resource conflicts without changing the playset.
- Run `python -B -X utf8 ModelPlugin/build.py --f5` to build and test F5.1. F3.1 can load these works and retains candidates when it encounters tier-specific filters. See [Development](CONTRIBUTING.md).

## Authors

1. Clone or download the complete repository. Follow [Run the manager from source](#run-the-manager-from-source) below. Choose English in Settings (设置) under Interface language (界面语言).
2. Choose the base game or the mod whose technology tree you are targeting. Open Batch import and select a source folder or ZIP. The source can differ from the target.
3. Review unclassified entries, country assignments and real-world roles. Confirm the host's equipment and technology mappings before exporting. Missing icons can leave a model usable without its icon link.
4. Use Mod export to choose native or enhanced output. For shared plugin support, select the F4 option. Set the default model policy and review the export report. Register the local mod for testing, then enable it in the launcher. Removing local registration keeps the exported files.
5. Closing the last tab returns to the project screen. Open Project scans `userdata/project_files` and one level of groups. The folder button takes you there. Existing working projects remain in `userdata/projects`. The book button opens read-only model knowledge and local game references. Save As creates a separate project file. Select a listed working copy to resume editing. A loose SQLite file opens as a copy with its original identity. Use a new project from a template for a separate mod identity.
6. Back up the entire userdata folder and external assets before updating. Old projects in %APPDATA%\HIO4 Model Manager Pro\data stay in place. Use Save As in the old application to transfer a SQLite copy. Share only the mod folder containing descriptor.mod and only if you have permission to distribute the assets.

## Run the manager from source

Use the complete repository on Windows x64 with Python 3.12 and Node.js 24 available on PATH. Run the following commands from the root of the `HIO4-Model-Engine` repository in PowerShell.

```powershell
Set-Location ModelManager
npm.cmd ci
npm.cmd run desktop
```

The first install and first Electron launch need network access or a populated cache. After setup, you can also use Start-Dev.cmd at the repository root. The desktop command builds the UI when needed. The optional in-game integration requires compiled DLLs.

## Automatic weights

Star a model to make it the default. Each country, equipment and decade has its own ranking. Models and icons share a score. Three families start at .99, .89 and .79, with variants at .98, .88 and .78. More than ten families or ten models in any family triggers consecutive scores in family order. The limit is 100 models per decade for each equipment and recipient. Legacy overrides are ignored. Check the export to review the final assignments.

## Players

For basic models in national pools, enable the work and its host. The repository contains plugin source and setup scripts. To enable the extra features, use compiled DLLs and a compatible loader. If you have the separate **HIO4 Model Plugin** ZIP, extract it outside the game folder. Close the game, check the supported executable digest and run **Install.cmd**. Each game folder needs only one copy. Enable the host before its patches in the launcher.

Later eligible works win for matching country, equipment and role, even at equal weights. An add-on that only contributes options leaves the default to other works. Uninstalling the plugin does not disable mods. Their native assets and translations may still appear.

Use **Uninstall.cmd** to restore the previous installation. Keep the original Windows account and `%LOCALAPPDATA%\HIO4ModelPlugin` backups. Do not combine old and new plugin filenames or overwrite an unknown loader. The binaries are unsigned. Full commands and supported executable digest are in the plugin package.

See [development instructions](CONTRIBUTING.md), [中文首页](README.md), [plans](ROADMAP.md) and [third-party licenses](THIRD_PARTY.md).

The [manager](ModelManager/), [plugin](ModelPlugin/) and [installation scripts](PluginTools/) are maintained together. Keep the full checkout to build either component. See the [joint release notes](CHANGELOG.md) for both tools.
