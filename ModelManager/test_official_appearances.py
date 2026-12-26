"Official-only, recolour, recursive assembly, strict mesh and evidence round trips."
from contextlib import closing
import os
import sqlite3
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from hio4_core import open_db, initialize
from hio4_preparation import dispatch_preparation
from physical_index import lookup


def put(root, name, data):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)


def body(name, texture):
    token = texture.encode()+b'\0'
    return (b'@@b@[object\0[['+name.encode()+b'\0[[[mesh\0[[[[material\0!\x04diffs'+
            struct.pack('<ii', 1, len(token))+token)


def check(work):
    game, mod = work/'game', work/'mod'
    os.environ['HIO4_STUDIO_DATA'] = str(work)
    (game/'common/units').mkdir(parents=True)
    put(game,'hoi4.exe',b'fixture')
    put(game,'gfx/body.mesh',body('tank','old.dds'))
    put(game,'gfx/old.dds',b'DDS official')
    put(game,'gfx/body.gfx','pdxmesh={name=tank file="gfx/body.mesh"}')
    put(game,'gfx/body.asset','entity={name=base_entity pdxmesh=tank}')
    dlc = game/'dlc/pack'
    put(dlc,'gfx/gun.mesh',body('rifle','old.dds'))
    put(dlc,'gfx/weapon.gfx','pdxmesh={name=rifle file="gfx/gun.mesh"}')
    put(dlc,'gfx/weapon.asset','''
        entity={name=gun_entity pdxmesh=rifle}
        entity={name=owner_entity pdxmesh=tank attach={name=s right=gun_entity}}
    ''')
    pools = 'gfx/interface/equipmentdesigner/graphic_db/'
    put(dlc,pools+'base.txt','USA={light_tank_chassis_0={pool={models={owner_entity gun_entity}}}}')
    put(mod,'gfx/new.mesh',body('new','old.dds'))
    put(mod,'gfx/copy.mesh',body('tank','old.dds'))
    put(mod,'gfx/new.dds',b'DDS new')
    put(mod,'gfx/mod.gfx','''
        pdxmesh={name=new file="gfx/new.mesh"}
        pdxmesh={name=copy file="gfx/copy.mesh"}
        pdxmesh={name=paint file="gfx/copy.mesh" meshsettings={name=tank index=0 texture_diffuse="new.dds"}}
    ''')
    put(mod,'gfx/mod.asset','''
        entity={name=new_entity pdxmesh=new}
        entity={name=copy_entity pdxmesh=copy}
        entity={name=renamed_entity clone=base_entity}
        entity={name=repaint_entity pdxmesh=paint}
        entity={name=mixed_entity pdxmesh=new attach={name=s right=gun_entity}}
        entity={name=nested_entity pdxmesh=new attach={name=s top=mixed_entity}}
        entity={name=changed_entity pdxmesh=tank attach={name=s left=gun_entity}}
        entity={name=old_combination_entity pdxmesh=tank attach={name=s right=gun_entity}}
        entity={name=fresh_entity pdxmesh=new attach={name=s left=new_entity}}
    ''')
    put(mod,pools+'mod.txt','USA={light_tank_chassis_1={pool={models={base_entity gun_entity '
        'new_entity copy_entity renamed_entity repaint_entity mixed_entity nested_entity '
        'changed_entity old_combination_entity fresh_entity}}}}')
    def scan(label, **opts):
        with closing(open_db(work/label/'project.sqlite')) as db:
            initialize(db,'check')
            data=dispatch_preparation(db,dict(action='preparation_scan',preparation_revision=0,
                source_path=str(mod),dependency_roots=[str(game)],**opts))
            saved=dispatch_preparation(db,dict(action='preparation_load'))
            assert data['catalog']['appearance_filter']==saved['catalog']['appearance_filter']
            return saved
    def units(d):
        return {m['source_entity'] for m in d['state']['models']}
    new=scan('new')
    assert not new['catalog']['appearance_filter']['cached']
    cache = work/'knowledge'/'official_appearances_v1.sqlite'
    assert cache.is_file()
    from reality_knowledge import knowledge_library
    view=knowledge_library(work)
    assert len(view['official'])==3 and len(view['meshes'])==2
    assert any('gfx/body.mesh' in row['paths'] for row in view['official'])
    assert str(game) not in str(view['official'])
    assert not knowledge_library(work/'absent')['official']
    legacy=work/'legacy'
    (legacy/'知识库').mkdir(parents=True)
    (legacy/'知识库'/cache.name).write_bytes(cache.read_bytes())
    assert knowledge_library(legacy)['official']==view['official']
    assert not (legacy/'knowledge').exists()
    with closing(sqlite3.connect(cache.as_uri()+'?mode=ro',uri=True)) as db:
        assert db.execute('select count(*) from official_meshes').fetchone()[0]==2
        assert db.execute('select count(*) from official_entities').fetchone()[0]==3
    assert units(new)=={'new_entity','repaint_entity','mixed_entity','nested_entity','changed_entity','fresh_entity'},units(new)
    assert lookup(new,'gfx/body.mesh')['rows']['base_entity']['memberships'][0]['equipment']=='light_tank_chassis_1'
    assert 'copy_entity' in lookup(new,'gfx/copy.mesh')['rows']
    strict=scan('strict',appearance_scope='strict')
    assert strict['catalog']['appearance_filter']['cached']
    assert units(strict)=={'new_entity','fresh_entity'},units(strict)
    full=scan('all',appearance_scope='all')
    assert {'base_entity','old_combination_entity','gun_entity'}<=units(full)
    assert 'copy_entity' in lookup(full,'gfx/copy.mesh')['rows']
    # A texture-only Mod and inherited holder still count, without any Mod entity declaration.
    mod=work/'paint'
    put(mod,'gfx/old.dds',b'DDS alternate')
    assert {'owner_entity','gun_entity'}<=units(scan('replace'))
    put(game,'gfx/old.dds',b'DDS alternate')
    again=scan('rebuild')
    assert not again['catalog']['appearance_filter']['cached']
    assert not units(again)
    assert lookup(again,'gfx/gun.mesh')['rows']['gun_entity']['memberships']
    put(dlc,'gfx/gun.mesh',body('newrifle','old.dds'))
    assert not scan('dlc_changed')['catalog']['appearance_filter']['cached']


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        check(Path(folder))
    print('PASS official appearance index, reskins, nesting, strict geometry, evidence, cache refresh')
