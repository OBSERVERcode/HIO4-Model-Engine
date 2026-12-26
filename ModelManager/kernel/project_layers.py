"""Versioned, independently readable project layers inside the portable SQLite file.

state/preparation are compatibility snapshots for legacy consumers. All managed
writes publish the three layers in the same transaction. Model IDs join layers.
"""
import hashlib
import json
from hio4_portable import transform

VERSIONS={'model_catalog':1,'host_links':1,'settings':1}
CLASS_PROJECT=set('project_uid reality_catalog_version reality_snapshot reality_catalog reality_position_overrides deleted_reality_ids reality_classification_catalog major_branches'.split())
LINK_PROJECT=set('model_import role_links tier_inheritance tier_preferences host_links_027f cross_native deleted_route_ids official_reality_version'.split())
IDENTITY=set('model_uid family_uid appearance_uid source_uid source_entity source_recipe source_mesh_override reuse_model_uid country_uid name_en name_zh author first_service_year year_proof year_reference reality_fact reality_role reality_major reality_group additional_roles role_origin classification_record reality_candidates series_name series_family_label variant_suffix variant_suffix_zh manual_series sort_year_override same_year_order is_base deleted target_family_uid'.split())
LINKS=set('route_uid route_uids host_routes model_route_links registration_links tech_choices host_unmapped equipment_bindings source_route_role cross_rules routes_unlocked game_card recipient_tag pending_unclassified reference_game_positions mapping_disabled'.split())


def digest(raw):
    return hashlib.sha256(raw.encode('utf8')).hexdigest()


def extract(row,keys):
    return {k:row.pop(k) for k in list(row) if k in keys}


def separate(data,scope):
    """Partition an owned JSON copy. New unknown fields round-trip through settings."""
    state=data['state'] if scope=='preparation' else data
    project=state['project']
    catalog=dict(project=extract(project,CLASS_PROJECT))
    links=dict(project=extract(project,LINK_PROJECT))
    for key in ('countries','sources','appearances','resources','attachments'):
        catalog[key]=state.pop(key)
    # Store stable ID order. Legacy states may reorder countries on first save.
    links['source_order']={'countries':[r['country_uid'] for r in catalog['countries']]}
    catalog['countries'].sort(key=lambda r:r['country_uid'])
    if 'reality_catalog' in catalog['project']:
        links['source_order']['roles']=[r['id'] for r in catalog['project']['reality_catalog']]
        catalog['project']['reality_catalog'].sort(key=lambda r:r['id'])
    for key in ('routes','deployments'):
        links[key]=state.pop(key)
    for key,uid in [('models','model_uid'),('families','family_uid')]:
        catalog[key]={}
        links[key]={}
        for row in state[key]:
            identity=row[uid]
            if identity in catalog[key]:raise ValueError('重复型号或家族 UID')
            item=extract(row,IDENTITY)
            row[uid]=identity
            if pending:=row.get('pending_family'):
                item['pending_family']=extract(pending,IDENTITY)
            mapping=extract(row,LINKS)
            if mapping:links[key][identity]=mapping
            catalog[key][identity]=item
    return dict(model_catalog=catalog,host_links=links,settings=data)


def combine(parts,scope):
    settings=parts['settings']
    state=settings['state'] if scope=='preparation' else settings
    order=parts['host_links'].pop('source_order',{})
    for part in (parts['model_catalog'],parts['host_links']):
        state['project'].update(part.pop('project'))
        for key,uid in [('models','model_uid'),('families','family_uid')]:
            records=part.pop(key)
            for row in state[key]:
                item=records.get(row[uid],{})
                if 'pending_family' in item:
                    row['pending_family'].update(item.pop('pending_family'))
                row.update(item)
        state.update(part)
    for key,rows,uid in [('countries',state['countries'],'country_uid'),('roles',state['project'].get('reality_catalog',[]),'id')]:
        if key in order:
            ranks={k:i for i,k in enumerate(order[key])}
            rows.sort(key=lambda r:ranks[r[uid]])
    return settings


def ensure_tables(db):
    db.execute('''CREATE TABLE IF NOT EXISTS project_layers(
        scope TEXT NOT NULL, layer TEXT NOT NULL, version INTEGER NOT NULL,
        sha256 TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(scope,layer))''')
    db.execute('''CREATE TABLE IF NOT EXISTS layer_manifest(
        scope TEXT PRIMARY KEY, snapshot_hash TEXT NOT NULL)''')


def publish(db,scope,raw):
    if not db.in_transaction:raise RuntimeError('分层写入必须处于项目事务内')
    ensure_tables(db)
    parts=separate(json.loads(raw),scope)
    for key,version in VERSIONS.items():
        payload=json.dumps(parts[key],ensure_ascii=False,sort_keys=True,separators=(',',':'))
        db.execute('''INSERT INTO project_layers VALUES(?,?,?,?,?)
            ON CONFLICT(scope,layer) DO UPDATE SET version=excluded.version,
                sha256=excluded.sha256,payload=excluded.payload
            WHERE project_layers.sha256<>excluded.sha256 OR project_layers.version<>excluded.version''',
            (scope,key,version,digest(payload),payload))
    db.execute('INSERT OR REPLACE INTO layer_manifest VALUES(?,?)',(scope,digest(raw)))


def read_layer(db,scope,key):
    row=db.execute('SELECT version,sha256,payload FROM project_layers WHERE scope=? AND layer=?',
                   (scope,key)).fetchone()
    if not row or row[0]!=VERSIONS[key]:raise ValueError('项目分层缺失或版本不兼容 '+key)
    if digest(row[2])!=row[1]:raise ValueError('项目分层校验失败 '+key)
    return json.loads(row[2])


def read(db,scope,raw):
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='layer_manifest'").fetchone():
        mark=db.execute('SELECT snapshot_hash FROM layer_manifest WHERE scope=?',(scope,)).fetchone()
        if mark:
            if mark[0]!=digest(raw):raise ValueError('项目兼容快照已变化，请恢复一致的备份')
            parts={key:read_layer(db,scope,key) for key in VERSIONS}
            return transform(combine(parts,scope))
    return transform(json.loads(raw))


def insert_state(db,raw):
    db.execute('INSERT INTO state VALUES(1,?)',(raw,))
    publish(db,'state',raw)


def discard_preparation(db):
    db.execute('DELETE FROM preparation')
    for table in ('project_layers','layer_manifest'):
        db.execute('DELETE FROM '+table+" WHERE scope='preparation'")

