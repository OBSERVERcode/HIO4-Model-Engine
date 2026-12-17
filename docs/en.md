# HIO4 Model Engine 0.9.13 for Hearts of Iron IV

**The plugin and companion mod give each tech tier, chassis and role its own list of named 3D models within one equipment family.** Selecting a model can update the 2D icon and design name together. This works in the tank designer and in the standard variant window used by trucks.

## What players can do

| Feature | Example from the U.S. test mod |
|---|---|
| Separate models by role and unlock them through research | At the same medium chassis tier, tanks get M60A3, T62 and Leopard 1A3. Tank destroyers get M50, M901 and AMX13H. The lists stay separate as research unlocks later tiers. |
| See localized names and a consistent order | Each model card has its own localization key. The test mod supplies English and Simplified Chinese. Models and icons can share the same sort `weight`. The default armored car, OT65 (1960.99), ranks ahead of BRDM2 (1960.19) and BRDM1 (1950.19). |
| Link models, icons and names | Picking a model can update its icon and name. Picking an icon leaves the model unchanged. Authors can protect player-entered names. In the variant window, Default Icon can restore the default name and icon while keeping the selected model. |
| Set separate defaults | Research and newly unlocked production cards can keep their original icons while the designer uses a separate default model and icon. |
| Filter base-game and DLC content | Authors can hide original models and icons only where they have added models, hide them globally, or use an allowlist or blocklist. |

## One configuration file for three views

**The proposed workflow lets authors register each model once.** Research, production and the designer then reference the same card IDs. Authors can skip per-model helper equipment and separate edits to entity aliases, icon registrations and localization files. The generator turns bilingual text into localization keys and writes the game files. Authors still supply or reference the model, texture and icon assets.

**Proposed syntax.** Version 0.9.13 already uses `equipment_ui.txt` to configure the three views for registered cards. The example below adds asset registration and weights to that same file. It illustrates the proposed English syntax and will not run in the current parser.

```txt
USA = {
  heavy_tank_chassis_3 = {
    role = heavy_tank
    cards = {
      HT401 = {
        name = { simp_chinese = "艾布拉姆斯" english = "Abrams" }
        model = usa_m1_abrams_entity
        icon = "american/usa_m1_abrams_icon.dds"
        weight = 1980.19
      }
      HT403 = {
        name = { simp_chinese = "豹2A1" english = "Leopard 2A1" }
        model = netherlands_leopard_2a1_nl_entity
        icon = "dutch/netherlands_leopard_2a1_nl_icon.dds"
        weight = 1980.99
      }
    }
    research = {
      name = { simp_chinese = "先进重坦技术" english = "Advanced Heavy Tank Technology" }
      icon = vanilla  model = vanilla
    }
    production_on_unlock = {
      name = { simp_chinese = "重型底盘" english = "Heavy Chassis" }
      subtitle = { simp_chinese = "1943 年型" english = "1943 Model" }
      icon = HT401  model = HT401
    }
    designer = {
      blueprint_name = { simp_chinese = "先进重型坦克" english = "Advanced Heavy Tank" }
      name = HT403  icon = HT403  model = HT403
      sync_icon_on_pick = yes  sync_name_on_pick = yes
    }
  }
}
```

Research keeps its original artwork. The production card shows the HT401 icon. The designer opens with HT403 selected. Picking HT401 switches both the icon and the name. The production list displays only the icon. Its model setting supplies a fallback when the designer has no explicit selection. Icon paths start at `gfx/interface/equipmentdesigner/`.

## Evidence from one game session

In a U.S. single-player session on HOI4 1.20.2.0, **33 distinct cards across 11 equipment groups** produced selection records. All 33 model IDs, icon paths and names matched the configuration.

- **Advanced heavy tank.** Filtering left 3 of 8 models and 3 of 40 icons. Selecting the Leopard 2A1 on an existing design produced the matching icon and name.
- **Truck.** In the standard variant window, the name field read “意卡车” (Italian truck) immediately after selection. The value still matched before the next pick.

Selected fields from the same Chinese-language session follow. The numbers refer to lines in the archived `hio4_names.dll.log`.

```text
4992  filter                    before=8  removed=5  after=3
4997  filter-icons              before=40  removed=37  after=3
5001  icon file                 icon=netherlands_leopard_2a1_nl_icon.dds
5002  test5                     verified=豹2A1
5395  test5                     verified=意卡车
5396  name-check post-pick      result=match
5397  name-check before-pick    result=match
```

**Scope.** The U.S. test mod covers 375 land, naval and air equipment groups, with 1,125 main cards and 132 unit-specific cards. Both language mappings were checked offline. The session sampled 33 cards. Save persistence across all cards, multiplayer and compatibility with other game versions remain unverified.

*Sources include the 15 December 2026 baseline build, tables 08, 14 and 47 in `HIO4_All_USA_3`, and the archived session audit from `check_global_names.py`.*
