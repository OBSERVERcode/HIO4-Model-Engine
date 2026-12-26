"""Project state and V5 numbering for HIO4 Model Manager.

The database is authoritative. Generated files and spreadsheets are projections.
No function here writes to the game or a source package.
"""
from __future__ import annotations

import project_layers
import copy
import json
import re
import sqlite3
from hio4_portable import storage_dumps, storage_loads, bind_catalog
import uuid
from pathlib import Path

SCHEMA_VERSION = 1
RULE_VERSION = "V1.1"
CLASSES = "TASVIH"
V5_TAGS = "GER SOV USA ENG JAP ITA FRA CHI POL AFG ARG ARM AST BEL BOS BRA BUL CAN CHL CZE DEN EST FIN GEN GEO GRE HOL HUN IND IRQ JPN KEN KOR LAT LBA LIT MAL MAN MODERN MOL MOR NOR PAK PRC RAJ ROM SAU SER SIA SLO SPR SWE SYR TAI TUN TUR UAE UKR USMC VIE YUG".split()
SUBRANGES = {
    "T": {"light": (0, 199), "medium": (200, 499), "heavy": (500, 599), "modern": (600, 899), "amphibious": (900, 949)},
    "A": {"carrier": (0, 99), "light": (100, 199), "medium": (200, 299), "heavy": (300, 399), "transport": (400, 499)},
    "S": {"submarine": (0, 99), "destroyer": (100, 199), "cruiser": (200, 299), "battleship": (300, 399), "carrier": (400, 499)},
    "V": {"apc": (0, 199), "ifv": (200, 399), "motorized": (400, 599), "recon": (600, 799)},
    "I": {"infantry": (0, 599), "special": (600, 799), "marine": (800, 899)},
    "H": {"attack": (0, 299), "transport": (300, 599), "recon": (600, 899)},
}
COLLECTIONS = ("sources", "countries", "routes", "families", "appearances", "resources", "attachments", "icons", "models", "deployments")
IDS = {"sources": "source_uid", "countries": "country_uid", "routes": "route_uid", "families": "family_uid", "appearances": "appearance_uid", "resources": "resource_uid", "attachments": "binding_uid", "icons": "icon_uid", "models": "model_uid", "deployments": "binding_uid"}


def new_uid() -> str:
    return str(uuid.uuid4())

def known_subranges(state):
    known = {major: set(subs) for major, subs in SUBRANGES.items()}
    project=state.get('project',{})
    for role in [*project.get('reality_catalog',[]),*project.get('reality_snapshot',[]),*project.get('reality_position_overrides',{}).values()]:
        if role.get('major') and (role.get('subrange') or role.get('group')):
            known.setdefault(role['major'],set()).add(role.get('subrange') or role['group'])
    for entry in [*project.get('classification_catalog',[]),*project.get('reality_classification_catalog',[]) ]:
        known.setdefault(entry.get('code'), set()).update(c.get('key') for c in entry.get('children', []))
    return known


def empty_project(name: str, output_dir: str = "") -> dict:
    from hio4_model_import import import_settings
    state = {"project": {"project_uid": new_uid(), "name": name, "schema_version": SCHEMA_VERSION, "name_template_version": 2,
            "rule_version": RULE_VERSION, "file_prefix": "hio4", "symbol_prefix": "",
            "output_dir": output_dir, "game_root": "", "numbering_mode": "strict", "revision": 0,
            "model_import": import_settings(None)},
            **{key: [] for key in COLLECTIONS}}
    for position, tag in enumerate(V5_TAGS, 1):
        state["countries"].append({"country_uid": new_uid(), "source_tag": tag,
                                   "range_start": position * 1000, "range_end": position * 1000 + 999,
                                   "game_tag": tag if position <= 9 else ""})
    from hio4_reality import apply_defaults
    from hio4_game_install import apply_game_default
    from hio4_host_profiles import ensure_profile
    ensure_profile(state)
    return apply_game_default(apply_defaults(state))


def backup_project(db):
    """Only managed working databases, never an external file or Save As target."""
    import os,contextlib,time
    base=os.environ.get('HIO4_MANAGER_DATA')
    if not base:return
    root=Path(base).resolve()
    source=Path(db.execute('PRAGMA database_list').fetchone()[2]).resolve()
    if source==root/'project.sqlite':key='main'
    elif source.name=='project.sqlite' and source.parent.parent==root/'projects':key=source.parent.name
    else:return
    folder=root/'backups'/key
    if folder.resolve()!=folder:raise ValueError('备份目录无效')
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/f'before-{time.time_ns()}-{uuid.uuid4()}.sqlite'
    temp=target.with_suffix('.tmp')
    try:
        with contextlib.closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as reader, contextlib.closing(sqlite3.connect(temp)) as dest:
            reader.backup(dest)
            dest.execute('PRAGMA journal_mode=DELETE')
            if dest.execute('PRAGMA quick_check').fetchone()!=('ok',):
                raise ValueError('自动备份校验失败，未修改项目')
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    from project_recovery import BACKUP
    backups=(p for p in folder.glob('before-*.sqlite') if BACKUP.fullmatch(p.name) and not p.is_symlink())
    for prior in sorted(backups,reverse=True)[3:]:
        with contextlib.suppress(OSError):prior.unlink()


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS changes (revision INTEGER PRIMARY KEY, action TEXT NOT NULL, before_json TEXT NOT NULL, after_json TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("CREATE TABLE IF NOT EXISTS builds (build_uid TEXT PRIMARY KEY, revision INTEGER NOT NULL, manifest_json TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.commit()
    return db


def initialize(db: sqlite3.Connection, name: str, output_dir: str = "", *, host_kind="vanilla", host_path="") -> dict:
    if db.execute("SELECT 1 FROM state WHERE id=1").fetchone():
        raise ValueError("项目数据库已经存在")
    name=name.strip()
    if not name or len(name)>100:raise ValueError('请填写项目名称')
    if host_kind not in ('vanilla','utt','kr','rt56','tech60'):raise ValueError('未知项目依赖')
    state = empty_project(name, output_dir)
    state['project']['export_mode']='plugin'
    if host_kind in ('kr','rt56','tech60'):
        from hio4_portable import workshop_root,valid_workshop,workshop_host
        from hio4_host_profiles import ensure_profile
        from hio4_model_import import import_settings
        root=host_path.strip() or workshop_root(host_kind)
        if root and not valid_workshop(host_kind,root):raise ValueError('请选择正确的宿主目录 '+' '.join(workshop_host(host_kind)))
        state['project']['model_import']=import_settings(dict(host_kind=host_kind,host_path=str(Path(root).resolve()) if root else ''))
        ensure_profile(state)
    if host_kind=='utt':
        from hio4_portable import utt_root,valid_utt
        from hio4_model_import import import_settings
        from hio4_host_profiles import ensure_profile
        root=host_path.strip() or utt_root()
        if not valid_utt(root):raise ValueError('请选择 UTT 3.0 的 Steam 目录 3413890094')
        state['project']['model_import']=import_settings(dict(host_kind='utt',host_path=str(Path(root).resolve()),shield_host=True,shield_icons=True))
        ensure_profile(state)
    from hio4_numbering import extend_new_project_ranges
    extend_new_project_ranges(state)
    with db:
        project_layers.insert_state(db,storage_dumps(state, ensure_ascii=False))
    return state


def load(db: sqlite3.Connection) -> dict:
    row = db.execute("SELECT payload FROM state WHERE id=1").fetchone()
    if not row:
        raise ValueError("数据库尚未建立项目")
    from hio4_reality import apply_defaults
    from hio4_order import order_state
    from hio4_numbering import freeze_symbols
    from hio4_bindings import sync_bindings
    from hio4_game_install import apply_game_default
    state=bind_catalog(apply_game_default(apply_defaults(project_layers.read(db,'state',row[0]))))
    from hio4_family_sync import normalize_family_bases
    from hio4_designation import normalize_labels
    from hio4_symbols import upgrade_name_templates
    upgrade_name_templates(state['project'])
    normalize_labels(state)
    normalize_family_bases(state)
    sync_bindings(state)
    from hio4_countries import ensure_source_recipients
    ensure_source_recipients(state)
    return freeze_symbols(order_state(state))


def save(db: sqlite3.Connection, state: dict, action: str, expected_revision: int, *, preview=False) -> dict:
    """Validate and replace the entire state in one transaction."""
    if action in ('@history/undo','@history/redo'):
        raise ValueError('保留的历史操作名')
    stored_json = db.execute("SELECT payload FROM state WHERE id=1").fetchone()[0]
    before = project_layers.read(db,'state',stored_json)
    if before["project"]["revision"] != expected_revision:
        raise ValueError("项目修订已变化，请刷新并合并冲突")
    draft = copy.deepcopy(state)
    draft["project"]["name_template_version"]=2
    from hio4_countries import apply_source_changes, ensure_source_recipients
    from hio4_family_sync import apply_family_edits
    from hio4_catalog_rules import family_names, merge_families
    preferred={m.get('_familyTarget') or m['family_uid'] for m in draft['models']
               if m.get('_familyTarget') or m.get('_makeBase')}
    # Compare requested edits before label inference or source-country migration.
    previous={f['family_uid']:family_names(f) for f in before['families']}
    touched=apply_family_edits(draft,before)
    for f in draft['families']:
        if previous.get(f['family_uid'])!=family_names(f):
            touched.add(f['family_uid'])
    old_models={m['model_uid']:m for m in before['models']}
    for m in draft['models']:
        prior=old_models.get(m['model_uid'])
        if prior and m.get('is_base') and any(m.get(k)!=prior.get(k) for k in ('series_name','series_family_label')):
            touched.add(m['family_uid'])
    apply_source_changes(draft)
    from hio4_game_install import apply_game_default
    apply_game_default(draft)
    # A previously linked workshop can be offline. Validate newly selected directories.
    old_host=before['project'].get('model_import') or {}
    new_host=draft['project'].get('model_import') or {}
    if new_host.get('name_format')!=old_host.get('name_format') and 'name_format' in new_host:
        from hio4_symbols import check_name_format
        check_name_format(new_host['name_format'])
    from titles_027f3 import formats
    formats(draft['project'])
    changed=any(old_host.get(k)!=new_host.get(k) for k in ('host_kind','host_path'))
    if old_host.get('host_kind','vanilla')!=new_host.get('host_kind','vanilla'):
        from hio4_bindings import transition
        transition(before,draft)
    bind_catalog(draft,check=changed or not new_host.get('host_path'))
    from hio4_bindings import sync_bindings
    from hio4_family_sync import sync_base_families, normalize_family_bases
    from hio4_designation import normalize_labels
    normalize_labels(draft)
    normalize_family_bases(draft,before)
    sync_base_families(draft)
    sync_bindings(draft)
    from hio4_visual_identity import reconcile_visuals
    # Never merge on load, route edits, changing a host, or an unrelated settings save.
    added={m['model_uid'] for m in draft['models']}-{m['model_uid'] for m in before['models']}
    if not changed and action != 'undo' and added and reconcile_visuals(draft,before):
        sync_base_families(draft)
        sync_bindings(draft)
    if not changed and action != 'undo':
        touched.update(m['family_uid'] for m in draft['models'] if m['model_uid'] in added)
        if touched and merge_families(draft,touched,preferred):
            sync_bindings(draft)
    ensure_source_recipients(draft)
    from hio4_source_icons import sync_auto_icon_families
    sync_auto_icon_families(draft)
    from hio4_class_locks import validate_class_names
    validate_class_names(before, draft)
    from hio4_numbering import freeze_symbols
    freeze_symbols(draft, load(db))
    from hio4_position_sync import stamp_position_changes
    stamp_position_changes(before, draft)
    from hio4_reality import apply_defaults, validate_locks
    validate_locks(apply_defaults(copy.deepcopy(before)), draft)
    from hio4_countries import validate_country_catalog
    validate_country_catalog(before, draft)
    draft["project"]["revision"] = expected_revision + 1
    from hio4_order import order_state
    order_state(draft)
    # Existing libraries may have overlong prefixes. Let unrelated edits through.
    if any(draft['project'].get(k) != before['project'].get(k) for k in ('file_prefix', 'symbol_prefix')):
        from owned_assets import namespace
        namespace(draft['project'])
    errors = validate(draft)
    if errors:
        raise ValueError("\n".join(errors))
    if preview:return draft
    old_json = storage_dumps(before, ensure_ascii=False, sort_keys=True)
    new_json = storage_dumps(draft, ensure_ascii=False, sort_keys=True)
    with db:
        db.execute('BEGIN IMMEDIATE')
        backup_project(db)
        result = db.execute("UPDATE state SET payload=? WHERE id=1 AND payload=?", (new_json, stored_json))
        if result.rowcount != 1:
            raise ValueError("项目在保存时已被其他操作修改")
        project_layers.publish(db,'state',new_json)
        db.execute("INSERT INTO changes(revision,action,before_json,after_json) VALUES(?,?,?,?)",
                   (expected_revision + 1, action, old_json, new_json))
    return draft


def history_heads(db: sqlite3.Connection) -> dict:
    """Rebuild the branch from small journal headers, never load every snapshot."""
    past, future = [], []
    for revision, action in db.execute("SELECT revision,action FROM changes ORDER BY revision"):
        if action == '@history/undo' and past:
            future.append(past.pop())
        elif action == '@history/redo' and future:
            past.append(future.pop())
        else:
            # Legacy undo records are ordinary, reversible state replacements.
            past.append(revision)
            future.clear()
    return {'undo': past[-1] if past else None, 'redo': future[-1] if future else None}


def undo(db: sqlite3.Connection, revision=None, *, redo=False) -> dict:
    """Restore a committed snapshot without replaying imports, exports or UI actions."""
    return _restore_history(db, revision, 'redo' if redo else 'undo')


def discard_changes(db, revision, checkpoint):
    # The next journal entry contains the exact on-disk state at the save point.
    if type(checkpoint) is not int or type(revision) is not int or not 0 <= checkpoint < revision:
        raise ValueError('无效的项目保存点')
    return _restore_history(db, revision, 'discard', checkpoint)


def _restore_history(db, revision, direction, checkpoint=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        raw = db.execute('SELECT payload FROM state WHERE id=1').fetchone()[0]
        current = project_layers.read(db,'state',raw)['project']
        if revision is not None and current['revision'] != revision:
            raise ValueError('项目修订已变化，请刷新后重试')
        target = checkpoint+1 if checkpoint is not None else history_heads(db)[direction]
        if target is None:
            raise ValueError('没有可重做的操作' if direction=='redo' else '没有可撤销的操作')
        column = 'after_json' if direction=='redo' else 'before_json'
        row = db.execute('SELECT '+column+' FROM changes WHERE revision=?',(target,)).fetchone()
        if not row:raise ValueError('未找到项目保存点，已保留当前内容')
        restored = storage_loads(row[0])
        if checkpoint is not None and restored['project']['revision']!=checkpoint:
            raise ValueError('保存点修订不匹配，已保留当前内容')
        if restored['project']['project_uid'] != current['project_uid']:
            raise ValueError('历史记录与当前项目不匹配')
        rev = current['revision'] + 1
        restored['project']['revision'] = rev
        if checkpoint is None or current.get('recovery_copy'):
            restored['project']['output_dir']=current.get('output_dir','')
        if current.get('recovery_copy'):
            restored['project']['recovery_copy']=True
            restored['project']['maintenance_output_dir']=current.get('maintenance_output_dir','')
        backup_project(db)
        payload = storage_dumps(restored,ensure_ascii=False,sort_keys=True)
        db.execute('UPDATE state SET payload=? WHERE id=1',(payload,))
        project_layers.publish(db,'state',payload)
        db.execute('INSERT INTO changes(revision,action,before_json,after_json) VALUES(?,?,?,?)',
                   (rev,'放弃未保存的项目更改' if direction=='discard' else '@history/'+direction,raw,payload))
    from hio4_symbols import upgrade_name_templates
    upgrade_name_templates(restored['project'])
    return restored


def record_build(db: sqlite3.Connection, manifest: dict, backup_path: Path | None = None) -> str:
    build_uid = new_uid()
    with db:
        db.execute("INSERT INTO builds(build_uid,revision,manifest_json) VALUES(?,?,?)",
                   (build_uid, manifest["revision"], storage_dumps(manifest, ensure_ascii=False, sort_keys=True)))
    if backup_path:
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        if backup_path.exists():
            raise FileExistsError(backup_path)
        destination = sqlite3.connect(backup_path)
        try:
            db.backup(destination)
        finally:
            destination.close()
    return build_uid


def _index(state: dict, collection: str) -> dict:
    key = IDS[collection]
    return {item[key]: item for item in state[collection]}


def validate(state: dict, *, preparation=False) -> list[str]:
    errors = []
    project = state.get("project", {})
    if project.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version 不受支持")
    for field in ("project_uid", "name", "file_prefix"):
        if not project.get(field):
            errors.append(f"Project.{field} 为空")
    for field in ("file_prefix", "symbol_prefix"):
        if field == "symbol_prefix" and project.get(field) == "":
            continue  # No legacy fallback when the author is blank.
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", project.get(field, "")):
            errors.append(f"Project.{field} 含非法符号")
    seen_global = set()
    for collection in COLLECTIONS:
        local = set()
        for row in state.get(collection, []):
            ident = row.get(IDS[collection], "")
            try:
                if uuid.UUID(ident).version != 4:
                    raise ValueError("not UUID v4")
            except (ValueError, AttributeError, TypeError):
                errors.append(f"{collection}: 无效 UUID {ident}")
            if ident in local or ident in seen_global:
                errors.append(f"{collection}: 重复 UUID {ident}")
            local.add(ident)
            seen_global.add(ident)
    countries = _index(state, "countries")
    tags = set()
    ranges = []
    for row in state["countries"]:
        tag = row.get("source_tag", "")
        if not re.fullmatch(r"[A-Z0-9_]+", tag) or tag in tags:
            errors.append(f"CountryAllocation.source_tag 无效或重复: {tag}")
        tags.add(tag)
        low, high = row.get("range_start"), row.get("range_end")
        if not isinstance(low, int) or not isinstance(high, int) or low > high or low % 1000 or high != low + 999:
            errors.append(f"{tag}: 号段必须为完整千位段")
        else:
            if any(not (high < a or low > b) for a, b in ranges):
                errors.append(f"{tag}: 与其他来源标签号段重叠")
            ranges.append((low, high))
    valid_subranges=known_subranges(state)
    family_ids = _index(state, "families")
    appearances = _index(state, "appearances")
    routes = _index(state, "routes")
    models_by_family = {uid: [] for uid in family_ids}
    for row in state["families"]:
        uid = row["family_uid"]
        if row.get("country_uid") not in countries:
            errors.append(f"Family {uid}: 来源标签不存在")
        major, sub = row.get("major_class"), row.get("subrange")
        pending_import=(major=='X' and sub=='pending' and row.get('numbering_member') is False
                        and (preparation or project.get('export_mode')=='plugin'))
        if not pending_import and sub not in valid_subranges.get(major, set()):
            errors.append(f"Family {uid}: 非法或保留编号子段 {major}/{sub}")
        elif sub not in __import__('hio4_numbering').ranges(state).get(major, {}) and row.get('numbering_member', True):
            errors.append(f"Family {uid}: 自定义类别 {major}/{sub} 尚无正式编号规则，请保存为未编号草稿")
        if row.get("sort_mode", "auto") not in ("auto", "manual"):
            errors.append(f"Family {uid}: sort_mode 无效")
        year = row.get("first_service_year")
        if year not in (None, "") and (not isinstance(year, int) or not 1800 <= year <= 2200):
            errors.append(f"Family {uid}: 首次服役年无效")
    for row in state["models"]:
        uid = row["model_uid"]
        pending=bool((row.get('host_unmapped') or row.get('host_routes')) and not row.get('route_uid'))
        if row.get('source_recipe') and row.get('enabled') and not row.get('deleted') and not pending:
            from hio4_source_build import model_bindings
            try:
                model_bindings(row)
            except ValueError as exc:
                errors.append(f'Model {uid}: {exc}')
        family_uid = row.get("family_uid")
        if family_uid not in family_ids:
            errors.append(f"Model {uid}: 家族不存在")
            continue
        models_by_family[family_uid].append(row)
        if row.get("appearance_uid") and row["appearance_uid"] not in appearances:
            errors.append(f"Model {uid}: 外观组合不存在")
        if row.get("route_uid") and row["route_uid"] not in routes:
            errors.append(f"Model {uid}: 路线不存在")
        if row.get("route_uid") in routes:
            route = routes[row["route_uid"]]
            if project.get("export_mode")!="plugin" and row.get("enabled") and family_ids[family_uid]["major_class"] == "S" and route.get("kind") == "auxiliary":
                errors.append(f"Model {uid}: 海军辅助装备路线未验证，不可启用")
            if route.get("kind") not in ("auxiliary", "direct_pool"):
                errors.append(f"Model {uid}: 候选路线类型不受支持")
        if row.get("enabled") and not row.get("route_uid") and not pending:
            errors.append(f"Model {uid}: 已启用但缺少路线")
    for uid, rows in models_by_family.items():
        if sum(bool(r.get("is_base")) for r in rows if not r.get("deleted")) > 1:
            errors.append(f"Family {uid}: 基础外观超过一个")
        if project.get("export_mode")!="plugin" and sum(not r.get("is_base") for r in rows if r.get("numbering_member", True) and not r.get("deleted")) > 9:
            errors.append(f"Family {uid}: 超过九个衍生")
    for row in state["appearances"]:
        parent = row.get("inherits_uid")
        visited = {row["appearance_uid"]}
        while parent:
            if parent not in appearances:
                errors.append(f"Appearance {row['appearance_uid']}: 继承来源不存在")
                break
            if parent in visited:
                errors.append(f"Appearance {row['appearance_uid']}: 继承循环")
                break
            visited.add(parent)
            parent = appearances[parent].get("inherits_uid")
    model_ids = _index(state, "models")
    for row in state["deployments"]:
        if row.get("model_uid") not in model_ids:
            errors.append(f"Deployment {row['binding_uid']}: 型号不存在")
        if not re.fullmatch(r"[A-Z0-9_]+", row.get("game_tag", "")):
            errors.append(f"Deployment {row['binding_uid']}: 游戏国家 tag 无效")
    for row in state["resources"]:
        path = row.get("relative_path", "")
        if not path or Path(path).is_absolute() or ".." in Path(path).parts or "\\" in path:
            errors.append(f"Resource {row['resource_uid']}: 路径必须是安全的来源相对路径")
    resource_ids = _index(state, "resources")
    source_ids = _index(state, "sources")
    for row in state["icons"]:
        uid = row["icon_uid"]
        if row.get('model_uid'):
            model = next((m for m in state['models'] if m['model_uid'] == row['model_uid'] and not m.get('deleted')), None)
            if not model or model.get('family_uid') != row.get('family_uid'):
                errors.append(f"Icon {uid}: 关联型号或基础型号家族无效")
        if not re.fullmatch(r"[A-Z0-9_]+", row.get("game_tag", "")):
            errors.append(f"Icon {uid}: 游戏国家 tag 无效")
        if not re.fullmatch(r"[A-Za-z0-9_]+", row.get("archetype", "")):
            errors.append(f"Icon {uid}: 装备族键无效")
        if row.get("resource_uid"):
            resource = resource_ids.get(row["resource_uid"])
            if not resource or resource.get("source_uid") != row.get("source_uid"):
                errors.append(f"Icon {uid}: 图标资源或来源不存在")
            elif not resource.get("relative_path", "").lower().endswith(".dds"):
                errors.append(f"Icon {uid}: 装备设计器图标必须是 DDS")
        elif row.get("source_uid") and row["source_uid"] not in source_ids:
            errors.append(f"Icon {uid}: 来源不存在")
    if not errors:
        try:
            numbers = calculate_numbers(state)
            aliases = {}
            symbols = {}
            for model in state["models"]:
                if not model.get("enabled") or model.get("deleted") or model["model_uid"] not in numbers:
                    continue
                route = routes.get(model.get("route_uid"), {})
                ident = model.get("technical_ident") or numbers[model["model_uid"]]
                # Plugin cards use stable model IDs, never legacy sprite aliases.
                if project.get("export_mode")!="plugin" and route.get("kind") == "auxiliary":
                    sprite = route.get("sprite")
                    if not sprite:
                        errors.append(f"Model {model['model_uid']}: 辅助路线缺少 sprite")
                    else:
                        alias = f"{sprite}_{ident[1:]}_entity"
                        appearance = model.get("appearance_uid")
                        if alias in aliases and aliases[alias] != appearance:
                            errors.append(f"{alias}: 被不同外观组合占用")
                        aliases[alias] = appearance
                slug = model.get("symbol_slug", "")
                if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", slug):
                    errors.append(f"Model {model['model_uid']}: symbol_slug 非法")
                symbol = f"{project.get('symbol_prefix')}_{ident}_{slug}"
                if symbol in symbols and symbols[symbol] != model["model_uid"]:
                    errors.append(f"{symbol}: 输出符号冲突")
                symbols[symbol] = model["model_uid"]
        except ValueError as exc:
            errors.append(str(exc))
    if 'tier_preferences' in project:
        from tier_inheritance import validate_preferences
        try:validate_preferences(project)
        except ValueError as exc:errors.append(str(exc))
    if 'plugin_controls' in project:
        from plugin_controls import compile_controls
        try:compile_controls(project)
        except ValueError as exc:errors.append('插件设置 · '+str(exc))
    if ('country_groups' in project or project.get('cross_native') or any(m.get('cross_rules') for m in state['models'])
            or any(d.get('cross') for d in state['deployments'])):
        from cross_export import validate_sharing
        try:
            validate_sharing(state)
        except ValueError as exc:
            errors.append('跨国分配 · '+str(exc))
    return errors


def calculate_numbers(state: dict) -> dict[str, str]:
    from hio4_numbering import ranges
    configured = ranges(state)
    countries = _index(state, "countries")
    groups = {}
    for family in state["families"]:
        if family.get("numbering_member", True) and not family.get("deleted"):
            key = (family["country_uid"], family["major_class"], family["subrange"])
            groups.setdefault(key, []).append(family)
    result = {}
    for (country_uid, major, sub), families in groups.items():
        if sub not in configured.get(major, {}):
            raise ValueError(f'{major}/{sub}: 尚未配置正式编号规则')
        low, high = configured[major][sub]
        capacity = (high - low + 1) // 10
        mode = families[0].get("sort_mode", "auto")
        if any(f.get("sort_mode", "auto") != mode for f in families):
            raise ValueError(f"{major}/{sub}: 同子段排序模式不一致")
        if mode == "manual":
            families.sort(key=lambda f: (f.get("manual_order", 10**9), f["family_uid"]))
        else:
            families.sort(key=lambda f: (f.get("sort_year_override") or f.get("first_service_year") or 10**9,
                                         f.get("same_year_order", 10**9), f.get("name_en", "").casefold(), f["family_uid"]))
        if len(families) > capacity:
            raise ValueError(f"{countries[country_uid]['source_tag']} {major}/{sub}: 家族数 {len(families)} 超过容量 {capacity}")
        for position, family in enumerate(families):
            base_number = countries[country_uid]["range_start"] + low + position * 10
            rows = [r for r in state["models"] if r.get("family_uid") == family["family_uid"] and r.get("numbering_member", True) and not r.get("deleted")]
            bases = [r for r in rows if r.get("is_base")]
            derivs = [r for r in rows if not r.get("is_base")]
            if mode == "manual":
                derivs.sort(key=lambda r: (r.get("manual_order", 10**9), r["model_uid"]))
            else:
                derivs.sort(key=lambda r: (r.get("name_en", "").casefold(), r["model_uid"]))
            if bases:
                result[bases[0]["model_uid"]] = f"{major}{base_number}"
            for offset, row in enumerate(derivs, 1):
                if offset > 9:
                    # Plugin cards are keyed by UID. Extra variants have no legacy display
                    # number, so they cannot take the next family's base number.
                    if state['project'].get('export_mode')=='plugin':break
                    raise ValueError(f"Family {family['family_uid']}: 第十个衍生超出整十家族")
                result[row["model_uid"]] = f"{major}{base_number + offset}"
    return result


def add_record(state: dict, collection: str, values: dict) -> dict:
    if collection not in COLLECTIONS:
        raise ValueError(collection)
    row = {IDS[collection]: new_uid(), **values}
    state[collection].append(row)
    return row


def soft_delete_model(state: dict, model_uid: str) -> None:
    row = _index(state, "models")[model_uid]
    row["deleted"] = True
    row["enabled"] = False
    row["is_base"] = False
    row["numbering_member"] = False


def reorder_family(state: dict, family_uid: str, before_uid: str | None) -> None:
    families = _index(state, "families")
    family = families[family_uid]
    key = (family["country_uid"], family["major_class"], family["subrange"])
    group = [f for f in state["families"] if (f["country_uid"], f["major_class"], f["subrange"]) == key]
    if before_uid and before_uid not in {f["family_uid"] for f in group}:
        raise ValueError("只能在相同来源标签、大类和子段内移动家族")
    group.sort(key=lambda f: (f.get("manual_order", 10**9), f["family_uid"]))
    group = [f for f in group if f["family_uid"] != family_uid]
    at = next((i for i, f in enumerate(group) if f["family_uid"] == before_uid), len(group))
    group.insert(at, family)
    for order, item in enumerate(group):
        item["manual_order"] = order
        item["sort_mode"] = "manual"
