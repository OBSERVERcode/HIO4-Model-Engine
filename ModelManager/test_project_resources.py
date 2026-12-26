"""Small fixtures, no game installation or AI needed."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from project_resources import Resources,inspect,export_checks
from project_recovery import digest
from hio4_bindings import transition,sync_bindings

class ProjectResources(unittest.TestCase):
    def test_infantry_attack_uses_local_mesh_id(self):
        from independent_assets import check_infantry_states
        from hio4_source_scan import parse
        from unittest.mock import Mock
        graph=Mock()
        body=parse('pdxmesh=body attach={name=rifle1 Right_Hand_node=gun} '
                   'state={name=attack animation=charge_mg} state={name=attack animation=charge_rifle}')
        mesh=parse('animation={id=charge_mg type=charge_rifle}')
        graph.effective.side_effect=lambda kind,name:dict(nodes=body if kind=='entity' else mesh)
        with self.assertRaisesRegex(ValueError,'attack → charge_rifle'):
            check_infantry_states(graph,'soldier')
        body[1]['value'][0]['value']='primary'
        with self.assertRaisesRegex(ValueError,'attack → charge_rifle'):
            check_infantry_states(graph,'soldier')
        mesh.extend(parse('animation={id=charge_rifle type=rifle_clip}'))
        check_infantry_states(graph,'soldier')

    def test_utt_infantry_tiers_are_host_specific(self):
        from hio4_tier_plan import catalog
        self.assertEqual(len(catalog('vanilla')['infantry_equipment']['tiers']),4)
        spec=catalog('utt')['infantry_equipment']
        self.assertEqual(spec['sprite'],'infantry')
        self.assertEqual([t['equipment'] for t in spec['tiers']],['infantry_equipment_'+str(i) for i in range(9)])
        self.assertEqual([(t['technology'],t['parent']) for t in spec['tiers'][4:]],
                         [('infantry_cw'+str(i),'infantry_equipment_'+str(i+2)) for i in range(1,6)])

    def test_author_prefix(self):
        from hio4_core import empty_project
        from hio4_symbols import author_initials
        from owned_assets import namespace
        project=empty_project('新项目')['project']
        self.assertEqual(namespace(project),'VANILLA_HIO4')
        project['symbol_prefix']='GEO'  # Historical default should not be mistaken for an author.
        self.assertEqual(namespace(project),'VANILLA_HIO4')
        project['export_settings']={'author':'小辣条'}
        self.assertEqual(namespace(project),'VANILLA_HIO4_XLT')
        project.update(file_prefix='Ax',symbol_prefix='Old',model_import={'host_kind':'utt'})
        project['export_settings']['author']='Ab小辣條27'
        self.assertEqual(author_initials('Ab小辣條27'),'AbXLT27')
        self.assertEqual(namespace(project),'UTT_AX_ABXLT27')
        project['export_settings']['author']=''
        self.assertEqual(namespace(project),'UTT_AX_OLD')

    def test_owned_prefix(self):
        from owned_assets import namespace
        project=dict(file_prefix='hio4',symbol_prefix='geo',project_uid='A')
        prefix=namespace(project)
        self.assertEqual(prefix, 'VANILLA_HIO4_GEO')
        self.assertEqual(namespace(dict(project,project_uid='B')),prefix)
        self.assertEqual(namespace(dict(project,name='Different title')),prefix)
        self.assertEqual(namespace(dict(project,file_prefix='GEO')), 'VANILLA_GEO')
        geo=dict(project, file_prefix='majorgeo',symbol_prefix='MAJORGEO',model_import={'host_kind':'utt'})
        self.assertEqual(namespace(geo),'UTT_GEO')
        self.assertEqual(namespace(dict(geo,file_prefix='UTT',symbol_prefix='GEO')),'UTT_GEO')
        self.assertEqual(namespace(dict(geo,model_import={'host_kind':'rt56'})),'RT56_GEO')
        for value in ('../x','123','a'*49):
            with self.assertRaises(ValueError):
                namespace(dict(project,file_prefix=value))

    def test_short_private_declarations(self):
        from owned_assets import namespace, private_name, rewrite_script
        source='major9_geo_GER_infantry_rifle_idle_animation'
        prefix=namespace(dict(file_prefix='F'*40,symbol_prefix='symbol',model_import={'host_kind':'utt'}))
        self.assertEqual(len(prefix),16)
        for suffix in ('_animation','_entity','_mesh','.anim'):
            name=private_name('work1',source,prefix,suffix)
            self.assertLessEqual(len(name.encode()),63)
            self.assertTrue(name.startswith(prefix+'_') and name.endswith(suffix))
            self.assertNotEqual(name,private_name('work2',source,prefix,suffix))
            self.assertNotEqual(name,private_name('work1',source+'2',prefix,suffix))
            self.assertEqual(name,private_name('work1',source,prefix,suffix))
        name=private_name('work1',source,'UTT_GEO','_animation')
        script=('animation={name="'+source+'" file="idle.anim"} '
                'pdxmesh={name=tank animation={id=idle type="'+source+'"}}')
        text=rewrite_script(script,'gfx/a.asset',{'animation':{source:name}},lambda t,r:'gfx/'+t)
        self.assertIn('name="'+name+'"',text)
        self.assertIn('id=idle type="'+name+'"',text)
        self.assertNotIn(source,text)

    def test_colocate_embedded_override(self):
        import struct
        from hio4_source_graph import SourceGraph
        from owned_assets import colocate
        mesh=self.high/'gfx/model.mesh'
        token=b'gone.dds\0'
        mesh.write_bytes(b'@@b@[object\0[[hull\0[[[mesh\0[[[[material\0!\x04diffs'+
                         struct.pack('<ii',1,len(token))+token)
        for name in ('one','two'):
            (self.high/f'gfx/{name}.dds').write_bytes(b'DDS ')
        def definition(name):
            return ('pdxmesh={ name='+name+' file="gfx/model.mesh" meshsettings={'
                    ' texture_diffuse="gfx/'+name+'.dds" } }\n')
        self.asset.write_text(definition('one'))
        files=['gfx/model.mesh','gfx/one.dds','gfx/two.dds']
        groups={files[0]:'USA/MBT/A',files[1]:'USA/MBT/B'}
        _,images=colocate(self.high,SourceGraph(self.high,asset_mode=True),files,groups)
        self.assertEqual(images[files[0]]['gone.dds'],files[1])
        self.assertEqual(set(groups.values()),{'shared'})
        self.asset.write_text(definition('one')+definition('two'))
        with self.assertRaisesRegex(ValueError,'唯一的材质覆盖'):
            colocate(self.high,SourceGraph(self.high,asset_mode=True),files,groups)

    def test_animation_and_override_use_local_files(self):
        from owned_assets import rewrite_script, colocate
        from hio4_source_graph import SourceGraph
        asset='gfx/a.asset'
        code=('animation={name=idle file="idle.anim"} '
              'pdxmesh={name=tank file="gfx/a.mesh" meshsettings={texture_diffuse="paint.dds"}}')
        self.asset.write_text(code)
        (self.high/'gfx/a.mesh').write_bytes(self.file.read_bytes())
        (self.high/'gfx/paint.dds').write_bytes(b'DDS ')
        (self.high/'gfx/idle.anim').write_bytes(b'@@b@')
        groups={'gfx/a.mesh':'A','gfx/paint.dds':'B'}
        colocate(self.high,SourceGraph(self.high,asset_mode=True),list(groups),groups)
        self.assertEqual(set(groups.values()),{'shared'})
        mapping={'idle.anim':'gfx/safe_idle.anim','gfx/a.mesh':'gfx/shared/tank.mesh',
                 'paint.dds':'gfx/shared/safe_paint.dds'}
        def resource(name,context,original=False):
            return name if original else mapping[name]
        result=rewrite_script(code,asset,{},resource)
        self.assertIn('file="safe_idle.anim"',result)
        self.assertIn('file="gfx/shared/tank.mesh"',result)
        self.assertIn('texture_diffuse="safe_paint.dds"',result)
        for key in ['idle.anim','paint.dds']:
            old=mapping[key]
            mapping[key]='gfx/other/'+Path(old).name
            with self.assertRaisesRegex(ValueError,'同一目录'):
                rewrite_script(code,asset,{},resource)
            mapping[key]=old

    def test_isolate_typed_references(self):
        from owned_assets import rewrite_script
        def isolate_block(code, symbols, paths):
            return rewrite_script(code,'gfx/units/test.asset',symbols,
                                  lambda name,context,original=False: name if original else paths.get(name,name))
        aliases={'pdxmesh':{'body':'safe_body'},'entity':{'gun':'safe_gun'},'animation':{'idle':'safe_idle'}}
        paths={'gfx/units/body.mesh':'gfx/units/mod_body.mesh'}
        entity='entity={name="tank" pdxmesh=body state={name=idle animation=idle} attach={name=gun Right_Hand_node="gun"}}'
        block=isolate_block(entity,aliases,paths)
        self.assertIn('pdxmesh="safe_body"',block)
        self.assertIn('name=gun Right_Hand_node="safe_gun"',block)
        self.assertIn('name=idle animation=idle',block)
        mesh='pdxmesh={name=body file="gfx/units/body.mesh" animation={id=idle type="idle"}}'
        self.assertEqual(isolate_block(mesh,aliases,paths),'pdxmesh={name="safe_body" file="gfx/units/mod_body.mesh" animation={id=idle type="safe_idle"}}')
        self.assertEqual(isolate_block(mesh,{},{}),mesh)

    def setUp(self):
        box=tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.low=Path(box.name)/'base'
        self.high=Path(box.name)/'overlay'
        for root in (self.low,self.high):(root/'gfx').mkdir(parents=True)
        self.file=self.low/'gfx/a.mesh'
        self.file.write_bytes(b'@@b@')
        self.asset=self.high/'gfx/a.asset'
        self.asset.write_text('entity={name="tank" pdxmesh="body"} pdxmesh={name="body" file="a.mesh"}')
        self.model=dict(model_uid='m',source_recipe=dict(source_path=str(self.high),dependency_roots=[str(self.low)],entity='tank'))
        self.state=dict(models=[self.model],icons=[],resources=[])
        self.audit=[dict(uid='m')]

    def check(self):
        return inspect(self.state)['counts']

    def test_damage_and_reconnect(self):
        self.assertEqual(self.check(),{})
        self.file.unlink()
        with self.assertRaisesRegex(ValueError,'a.mesh'):export_checks(self.state,self.audit)
        self.file.write_bytes(b'@@b@')
        self.assertEqual(self.check(),{})
        self.low.rename(self.low.with_name('offline'))
        self.assertEqual(self.check(),{'dependency':1})
        self.high.rename(self.high.with_name('unmounted'))
        self.assertEqual(self.check(),{'source':1,'dependency':1})

    def test_mask_and_layers(self):
        other=self.high/'gfx/a.mesh'
        other.write_bytes(b'@@b@')
        self.assertEqual(self.check(),{'same':1})
        other.write_bytes(b'invalid')
        self.assertEqual(self.check(),{'override':1,'blocked':1})
        other.unlink()
        (self.high/'descriptor.mod').write_text('replace_path="gfx"')
        self.assertEqual(self.check(),{'masked':1,'blocked':1})

    def test_entity_and_material(self):
        (self.high/'gfx/dup.asset').write_text('entity={name="tank" pdxmesh="other"}')
        self.assertEqual(self.check(),{'conflict':1,'blocked':1})
        (self.high/'gfx/dup.asset').unlink()
        self.asset.write_text(self.asset.read_text()+' entity={name="other"}')
        self.asset.write_text(self.asset.read_text().replace('file="a.mesh"','file="a.mesh" texture_diffuse="missing.dds"'))
        self.assertEqual(self.check(),{'texture':1})
        self.assertTrue(export_checks(self.state,self.audit)[0])

    def test_mounted_dlc_does_not_override_itself(self):
        (self.low/'common/units').mkdir(parents=True)
        dlc=self.low/'dlc/extra'
        dlc.parent.mkdir()
        self.high.rename(dlc)
        self.model['source_recipe']['source_path']=str(dlc)
        self.assertEqual(self.check(),{})

    def test_pinned_icon(self):
        rel='gfx/a.dds'
        for i,p in enumerate([self.low/rel,self.high/rel]):
            p.write_bytes(bytes([i]))
            self.state['resources'].append(dict(resource_uid=str(i),relative_path=rel,original_path=str(p),sha256=digest(p)))
        self.state['icons']=[dict(model_uid='m',relative_path=rel,resource_uid='1')]
        self.assertEqual(self.check(),{'conflict':1,'override':1})
        self.assertTrue(Resources(self.state).icon_issue(rel))
        _,issues=export_checks(self.state,[dict(uid='m',icon_resource_uid='0',icon=rel)])
        self.assertIn('覆盖',issues['m','0',rel])
        p.write_bytes(b'changed')
        self.assertEqual(self.check()['changed'],1)
        p.unlink()
        self.assertTrue(Resources(self.state).icon_issue(rel,'1'))
        self.assertFalse(Resources(self.state).icon_issue(rel,'0'))
        self.assertEqual(self.check(),{'icon':1})

    def test_routes_without_role(self):
        from hio4_host_profiles import PROFILES,HOST_FAMILIES
        import copy
        route=next(r for r in PROFILES['utt']['routes'] if r['archetype'] not in HOST_FAMILIES['vanilla'])
        self.state.update(project=dict(model_import=dict(host_kind='utt')),routes=[copy.deepcopy(route)],families=[])
        self.model.update(route_uid=route['route_uid'],route_uids=[route['route_uid']])
        for target in ('vanilla','utt'):
            before=copy.deepcopy(self.state)
            self.state['project']['model_import']=dict(host_kind=target)
            transition(before,self.state)
            sync_bindings(self.state)
            self.assertEqual(self.model['route_uid'],route['route_uid'] if target=='utt' else '')

if __name__=='__main__':unittest.main()
