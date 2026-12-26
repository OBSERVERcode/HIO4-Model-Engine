"""Private IPC metadata for the local preview server. Never persisted in a project."""
import os
from pathlib import Path


def stamp(db):
    path = db.execute('PRAGMA database_list').fetchone()[2]
    if not path or any(Path(path + suffix).exists() for suffix in ('-wal', '-journal')):
        return None
    info = os.stat(path)
    return f'{info.st_mtime_ns}:{info.st_size}'


def has_draft(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='preparation'").fetchone()
                and db.execute('SELECT 1 FROM preparation WHERE id=1').fetchone())


def project_index(db, state, version):
    # Only copy preview inputs. In particular never hold source_inventory or
    # the entire project alive in the server after a snapshot has been sent.
    return dict(version=version, hasDraft=has_draft(db),
                utt=state['project'].get('utt_assignment_version') == 2,
                sources=[{k: s.get(k, '') for k in ('source_uid', 'name', 'root_path')} for s in state['sources']],
                resources=[{k: r.get(k) for k in ('resource_uid', 'source_uid', 'relative_path')}
                           for r in state['resources']],
                models=model_index(state))


def model_index(state):
    records = {}
    for m in state['models']:
        if not m.get('model_uid'):
            continue
        recipe = m.get('source_recipe') or {}
        item = {k: m[k] for k in ('source_mesh_override', 'reuse_model_uid') if k in m}
        if not recipe.get('scene'):
            item['source_recipe'] = recipe
        records[m['model_uid']] = item
    return records


def draft_index(draft, version):
    state = draft['state']
    def card_fields(card):
        if card:
            return {k: card[k] for k in ('icon_path', 'icon_layer', 'package') if k in card}
    icons = {}
    for m in state['models']:
        inventory = m.get('source_inventory') or {}
        icons[m['model_uid']] = card_fields(inventory.get('plugin_card') or inventory.get('relation'))
    choices = (draft.get('catalog') or {}).get('icon_choices') or {}
    return dict(version=version, models=model_index(state), icons=icons,
                choices={k: card_fields(v) for k, v in choices.items()})


def preparation_icon(recipe, card, package):
    import base64
    base = Path([*recipe['dependency_roots'], recipe['source_path']][card['icon_layer']]).resolve()
    rel = card['icon_path']
    if package:
        located = (base / package).resolve()
        if not located.is_relative_to(base):
            raise ValueError('图标预览目录无效')
        base = located
    if base.name.lower() == 'gfx' and rel.lower().startswith('gfx/'):
        rel = rel[4:]
    path = (base / rel).resolve()
    if not path.is_relative_to(base) or path.suffix.lower() != '.dds' or path.stat().st_size > 16777216:
        raise ValueError('图标预览路径无效')
    return base64.b64encode(path.read_bytes()).decode('ascii')
