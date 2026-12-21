# HIO4 Model Engine — Model Manager Pro & Model Plugin

**Create and use model mods for Hearts of Iron IV on Windows x64.** Authors use HIO4 Model Manager Pro to organize models and export mods. Players can install HIO4 Model Plugin once to link models, icons and names across compatible mods.

Both tools share the `HIO4-Model-Engine` repository and the `v0.9.27` release. Install either tool independently. When the release notes say the plugin is unchanged, players with a compatible version can keep it. The source tree includes neither DLLs nor model packs, game files or personal projects.

## Changes in this revision

**Manager revision 133 · Plugin revision 31**. Players who already use plugin revision 31 can keep their installation.

- **Edit a source country.** In a model’s details, select Edit next to the source country. Search by name or tag. Compare the original and selected countries above the scrolling list. For a family with several models, choose whether to split off this model or move the entire family. Apply the change and save the model. Recipient countries keep their settings.
- **Save a project.** Removing a model or family requires confirmation. A dot on the tab marks unsaved changes. Press Ctrl+S to save the project. When closing multiple tabs, review each pending change before saving or discarding it.
- **Check model details.** When supplied by the project, development countries and reference years appear as read-only data. The source country describes the model or paint scheme. Recipients specify who can use it in game.
- **Review infantry.** UTT supports equipment tiers 0 through 8. Independent exports check rifle animation references. The right-hand weapon preview is static. Check hand changes, weapons on the back and firing animations in game.

## Authors

1. Clone or download the complete repository. Follow [Run the manager from source](#run-the-manager-from-source) below. Choose English in Settings (设置) under Interface language (界面语言).
2. Choose the base game or the mod whose technology tree you are targeting. Open Batch import and select a source folder or ZIP. The source can differ from the target.
3. Review unclassified entries, country assignments and real-world roles. Confirm the host's equipment and technology mappings before exporting. Missing icons can leave a model usable without its icon link.
4. Use Mod export to choose native or enhanced output. For shared plugin support, select the F4 option. Set the default model policy and review the export report. Register the local mod for testing, then enable it in the launcher. Removing local registration keeps the exported files.
5. Closing the last tab returns to the project screen. Open Project scans `ModelManager/userdata/projects` in a source checkout or `userdata/projects` beside the packaged executable. Select a listed working copy to resume editing. A loose SQLite file opens as a copy with its original identity. Use a new project from a template for a separate mod identity.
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
