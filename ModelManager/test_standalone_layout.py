from pathlib import Path
import json
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from owned_assets import audit_names, identity, isolate, private_name
from hio4_source_graph import SourceGraph, texture_names
from standalone_layout import positions
from semantic_assets import allocate
from asset_conflicts import check_peers
from independent_assets import stage


class StandaloneLayout(unittest.TestCase):
    def test_readable_custom_codes(self):
        from standalone_layout import compact
        self.assertEqual(compact('主战坦克'), 'ZZTK')
        self.assertEqual(compact('custom heavy tank'), 'CUSTOM_HEAVY')
        self.assertEqual(compact('CON'), 'X_CON')

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.stage = root/'stage'
        game = root/'game'
        game.mkdir()
        project = dict(game_root=str(game),project_uid='abc',file_prefix='GEO',symbol_prefix='GEO')
        self.mod = self.stage/'mod'/identity(project)
        self.folder = self.mod/'gfx'
        self.folder.mkdir(parents=True)
        self.state = dict(project=project, countries=[dict(country_uid='c',source_tag='USA')],
            families=[dict(family_uid='f',country_uid='c')], routes=[],
            models=[dict(model_uid=str(i),family_uid='f',reality_role=role)
                    for i,role in enumerate(('medium_spg','medium_td','mbt'))])

    def test_author_initials_only_affect_the_preview(self):
        from hio4_symbols import model_labels, technical_stem
        from copy import deepcopy
        self.state['routes'] = [dict(route_uid='r', role='MBSPG')]
        numbers = {}
        for i, author in enumerate(('小辣条', '小蓝天', 'GEO_1')):
            model = self.state['models'][i]
            model.update(route_uid='r', author=author, symbol_slug='PLZ_05')
            numbers[str(i)] = f'T{44680 + 10*i}'
            model['technical_stem'] = technical_stem(model, numbers[str(i)], 'USA', 'MBSPG')
        before = deepcopy(self.state)
        labels = model_labels(self.state, numbers)
        self.assertEqual(labels['0']['standard'], 'T44680_XLT_USA_MBSPG_PLZ_05')
        self.assertEqual(labels['1']['standard'], 'T44690_XLT_USA_MBSPG_PLZ_05')
        self.assertEqual(labels['2']['standard'], before['models'][2]['technical_stem'])
        self.assertEqual(self.state, before)

    def test_mixed_author_and_legacy_keys(self):
        from hio4_symbols import semantic_stem
        model = dict(author='GEO小辣條27', symbol_slug='PLZ_05')
        self.assertEqual(semantic_stem(model,'T44680','PRC','MBSPG'), 'T44680_GEOXLT27_PRC_MBSPG_PLZ_05')
        model['technical_stem'] = 'T44680_A__u5c0f__u8fa3__u6761_PRC_MBSPG_PLZ_05'
        self.assertEqual(semantic_stem(model,'T44680','PRC','MBSPG'), model['technical_stem'])
        model['author'] = '小辣条'
        self.assertEqual(semantic_stem(model,'T44680','PRC','MBSPG'), 'T44680_XLT_PRC_MBSPG_PLZ_05')

    def test_category_not_route(self):
        result = positions(self.state)
        self.assertEqual(result['0']['levels'],['T','SPG','MSPG'])
        self.assertEqual(result['1']['levels'],['T','TD','MTD'])
        self.assertEqual(result['2']['levels'],['T','MBT','MBT'])
        self.state['models'][0]['source_route_role']='MBT'
        self.assertEqual(result,positions(self.state))

    def test_material_name_crosses_directories(self):
        # A different tank's tracks must not shadow the M3 hull by basename.
        image=self.folder/'M3_Lee_02_d.dds'
        image.write_bytes(b'DDS hull')
        peer=self.stage/'other'
        track=peer/'gfx/models/units/SOV/m3_lee_02_D.dds'
        track.parent.mkdir(parents=True)
        track.write_bytes(b'DDS track')
        graph=SourceGraph(self.mod,asset_mode=True)
        with self.assertRaisesRegex(ValueError,'材质同名'):
            check_peers(self.mod,graph,{},[peer],materials=['gfx/'+image.name])
        with self.assertRaisesRegex(ValueError,'材质文件同名'):
            check_peers(self.mod,graph,{},[],materials=['gfx/'+image.name,'gfx/SOV/'+track.name])

    def test_semantic_names_and_tombstones(self):
        models=self.state['models']
        for m in models:
            m.update(reality_role='mbt',name_en='M1A2 Abrams SEP v3')
        ids=allocate(self.state)
        self.assertEqual(ids['0'],'USA_MBT_M1A2_SEPv3')
        self.assertEqual(ids['1'],'USA_MBT_M1A2_SEPv3_02')
        models.pop(0)
        models[0]['name_en']='new label'
        models.append(dict(models[-1],model_uid='4'))
        models.reverse()
        ids=allocate(self.state)
        self.assertEqual(ids['1'],'USA_MBT_M1A2_SEPv3_02')
        self.assertEqual(ids['4'],'USA_MBT_M1A2_SEPv3_04')

    def test_path_mask_and_symbol_collisions(self):
        (self.folder/'x.asset').write_text('entity={ name=GEO_UNIT_entity }')
        graph=SourceGraph(self.mod,asset_mode=True)
        peer=self.stage.parent/'peer'
        (peer/'gfx').mkdir(parents=True)
        txt=peer/'gfx/y.asset'
        txt.write_text('entity={ name=geo_unit_entity }')
        with self.assertRaisesRegex(ValueError,'变量冲突'):
            check_peers(self.mod,graph,{},[peer])
        txt.write_text('entity={ name=unrelated }')
        self.assertEqual(check_peers(self.mod,graph,{},[peer]),1)
        txt.rename(peer/'gfx/X.asset')
        with self.assertRaisesRegex(ValueError,'文件路径冲突'):
            check_peers(self.mod,graph,{},[peer])
        (peer/'descriptor.mod').write_text('replace_path="gfx"')
        with self.assertRaisesRegex(ValueError,'目录屏蔽'):
            check_peers(self.mod,graph,{},[peer])

    @patch('asset_conflicts.enabled_folders',return_value=([],[]))
    def test_dependency_binaries_only(self,_):
        dep=self.stage.parent/'provider'
        assets=dep/'gfx/models'
        assets.mkdir(parents=True)
        (assets/'tank.mesh').write_bytes(b'@@b@[object\0')
        (assets/'roll.anim').write_bytes(b'animation')
        (assets/'card.dds').write_bytes(b'DDS ')
        asset=assets/'old.asset'
        asset.write_text('animation={ name=roll file="roll.anim" }\n'
                         'pdxmesh={ name=shape file="gfx/models/tank.mesh" animation={id=move type=roll} }\n'
                         'entity={name=old_entity pdxmesh=shape state={name=move animation=move}}\n'
                         'entity={name=source_entity clone=old_entity}\n'
                         'spriteTypes={spriteType={ name=GFX_CARD texturefile="gfx/models/card.dds" }}')
        self.state.update(sources=[],resources=[])
        m=self.state['models'][2]
        m.update(name_en='M1A2 SEPv3',source_recipe={'source_path':str(dep)})
        rows=[dict(uid='2',entity='source_entity',icon='GFX_CARD',export_mode='native',rule={})]
        trace={}
        stage(self.state,{'2':m},rows,self.mod,trace=trace,reference=True)
        asset.unlink()
        isolate(self.stage,self.mod,self.state,rows,{'跨国':{'models':{}},'原生池':[]},trace=trace)
        self.assertEqual(rows[0]['entity'],'VANILLA_GEO_USA_MBT_M1A2_SEPv3_entity')
        self.assertEqual(rows[0]['icon'],'GFX_VANILLA_GEO_USA_MBT_M1A2_SEPv3')
        self.assertEqual(len(trace['inputs']),3)
        self.assertFalse(any(p.suffix in ('.mesh','.dds','.anim') for p in self.mod.rglob('*')))
        g=SourceGraph(self.mod,[dep],asset_mode=True,physical_dependencies=True)
        self.assertFalse(g.resolve(dict(entity=rows[0]['entity']))['unresolved'])
        self.assertNotIn(('entity','old_entity'),g.index)
        self.assertTrue((self.mod/'gfx/models/VANILLA_GEO_animations.asset').is_file())
        from hio4_source_icons import resolve_designer_icon
        self.assertEqual(resolve_designer_icon(g,rows[0]['icon'])['relative'],'gfx/models/card.dds')
        from asset_closure import check_paths
        (assets/'roll.anim').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'覆盖或已变化'):
            check_paths(g,trace['inputs'])

    def test_byte_limit(self):
        host = self.stage.parent/'game'
        (host/'gfx').mkdir()
        for size in (63,64):
            token = '中'+'a'*(size-3)
            (host/'gfx/host.asset').write_text('animation={ name="'+token+'" file="a.anim" }','utf8')
            (self.folder/'a.mesh').write_bytes(b'@@b@[object\0')
            (self.folder/'mesh.gfx').write_text('objectTypes={ pdxmesh={ name=m file="gfx/a.mesh" animation={ id=idle type="'+token+'" } } }','utf8')
            graph = SourceGraph(self.mod,[host],asset_mode=True)
            if size==63:
                self.assertEqual(audit_names(graph)['animation_references'],1)
            else:
                with self.assertRaisesRegex(ValueError,'63'):
                    audit_names(graph)
        a,b = [private_name('work','x'*100+n,'A'*16,'_a',budget=37) for n in 'ab']
        self.assertEqual(len(a),37)
        self.assertNotEqual(a,b)

    @patch('asset_conflicts.enabled_folders',return_value=([],[]))
    def test_material_names_follow_source_paths(self,_):
        # Both images claim Model.dds. Discover z before a in the original mesh.
        data=b'@@b@[object\0[[hull\0[[[mesh\0[[[[material\0'
        for key,token in ((b'diff',b'z.dds'),(b'n',b'a.dds')):
            (self.folder/token.decode()).write_bytes(b'DDS '+key)
            data+=b'!'+bytes([len(key)])+key+b's'+struct.pack('<ii',1,len(token)+1)+token+b'\0'
        (self.folder/'body.mesh').write_bytes(data)
        (self.folder/'body.asset').write_text('pdxmesh={ name=m file="gfx/body.mesh" } entity={ name=e pdxmesh=m }')
        isolate(self.stage,self.mod,self.state,[dict(uid='2',entity='e',export_mode='models')],
                {'跨国':{'models':{}},'原生池':[]})
        files=json.loads((self.stage/'resource_map.json').read_text('utf8'))['files']
        self.assertEqual(Path(files['gfx/a.dds']).name,'VANILLA_GEO_Model.dds')
        self.assertEqual(Path(files['gfx/z.dds']).name,'VANILLA_GEO_Model_02.dds')
        self.assertEqual((self.mod/files['gfx/a.dds']).read_bytes(),b'DDS n')

    def test_three_skins_and_ambiguous_material(self):
        # Two material channels change independently. A pre-existing override
        # on the fourth declaration must survive without an extra override.
        self.state['models'].append(dict(self.state['models'][0],model_uid='3'))
        bindings=[]
        script=[]
        expected={}
        for i,m in enumerate(self.state['models']):
            m.update(reality_role='mbt',technical_stem=f'T{3200+i}_OBSERVER_USA_MBT_Abrams_X',
                     is_base=False)
            data=b'@@b@[object\0[[hull\0[[[mesh\0[[[[material\0'
            texture_list=[]
            for prop,ch in [('diff','d'),('n','n'),('spec','s')]:
                label={('d',1):'snow_',('n',2):'1080_',('n',3):'other_'}.get((ch,i),'')
                token=f'ax{i}_{label}body_{ch}.dds'
                value=('DDS '+label+ch).encode()
                (self.folder/token).write_bytes(value)
                texture_list.append(value)
                data+=b'!'+bytes([len(prop)])+prop.encode()+b's'+struct.pack('<ii',1,len(token)+1)+token.encode()+b'\0'
            expected[i]=set(texture_list)
            (self.folder/f'{i}.mesh').write_bytes(data)
            setting='meshsettings={name=hull index=0 texture_diffuse="ax3_body_d.dds"}' if i==3 else ''
            script.append(f'pdxmesh={{name=m{i} file="gfx/{i}.mesh" {setting}}} entity={{name=e{i} pdxmesh=m{i}}}')
            bindings.append(dict(uid=str(i),entity='e'+str(i),export_mode='models'))
        (self.folder/'all.asset').write_text('\n'.join(script),'utf8')
        self.state['models'].reverse()
        bindings.reverse()
        isolate(self.stage,self.mod,self.state,bindings,{'跨国':{'models':{}},'原生池':[]})
        report=json.loads((self.stage/'resource_map.json').read_text('utf8'))
        audit=report['name_audit']
        self.assertEqual((audit['mesh_reuse'],audit['material_overrides']),(2,2))
        self.assertEqual(len(list(self.mod.rglob('*.mesh'))),2)
        folder=next(self.mod.rglob('T3200_OBSERVER_USA_MBT_Abrams_X'))
        self.assertEqual({p.name for p in folder.iterdir()},
            {'T3200_Abrams_X.mesh','T3200_body_d.dds','T3200_body_n.dds','T3200_body_s.dds',
             'T3201_snow_body_d.dds','T3202_1080_body_n.dds'})
        g=SourceGraph(self.mod,asset_mode=True)
        for row in bindings:
            result=g.resolve(dict(entity=row['entity']),reference_only=True)
            self.assertFalse(result['unresolved'])
            self.assertEqual({Path(f['path']).read_bytes() for f in result['files'] if f['relative'].endswith('.dds')},
                             expected[int(row['uid'])])

    @patch('hio4_core.calculate_numbers',return_value={})
    def test_shared_material_and_motion(self,_):
        token = b'common.dds\0'
        (self.folder/'common.dds').write_bytes(b'DDS ')
        bindings = []
        script = ''
        for i in range(3):
            name='long_'+'move_'*16+str(i)
            (self.folder/f'{i}.mesh').write_bytes(b'@@b@[object\0[[hull'+str(i).encode()+b'\0[[[mesh\0[[[[material\0!\x04diffs'+
                    struct.pack('<ii',1,len(token))+token)
            (self.folder/f'{i}.anim').write_bytes(b'same')
            script += ('animation={ name="'+name+'" file="'+str(i)+'.anim" speed='+str(1+i//2)+' }\n'
                       f'pdxmesh={{ name=m{i} file="gfx/{i}.mesh" animation={{ id=idle type="{name}" }} }}\n'
                       f'entity={{ name=e{i} pdxmesh=m{i} state={{ name=idle animation=idle }} }}\n')
            bindings.append(dict(uid=str(i),entity='e'+str(i),export_mode='models'))
        (self.folder/'all.asset').write_text(script,'utf8')
        isolate(self.stage,self.mod,self.state,bindings,{'跨国':{'models':{}},'原生池':[]})
        report=json.loads((self.stage/'resource_map.json').read_text('utf8'))
        self.assertEqual(len(set(report['symbols']['animation'].values())),2)
        self.assertEqual(len(list(self.mod.rglob('*.anim'))),1)
        self.assertEqual(report['name_audit']['animation_references'],3)
        self.assertEqual(len(report['texture_copies']['gfx/common.dds']),2)
        self.assertEqual(report['name_audit']['material_basenames'],3)
        self.assertEqual(len({p.name.casefold() for p in self.mod.rglob('*.dds')}),3)
        for i,branch in enumerate(('SPG/MSPG','TD/MTD','MBT/MBT')):
            mesh = self.mod/report['files'][f'gfx/{i}.mesh']
            self.assertTrue(mesh.parent.parent.as_posix().endswith('USA/T/'+branch))
            self.assertEqual(mesh.parent, self.mod/'gfx/models/units/VANILLA_GEO'/report['physical_layout']['mesh_dirs'][f'gfx/{i}.mesh'])
            for image in texture_names(mesh.read_bytes()):
                self.assertEqual(mesh.with_name(image).read_bytes(),b'DDS ')
        mesh.with_name(image).unlink()
        with self.assertRaisesRegex(ValueError,'独立材质'):
            audit_names(SourceGraph(self.mod,asset_mode=True))


if __name__ == '__main__':
    unittest.main()
