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

    def test_isolate_typed_references(self):
        from independent_assets import isolate_block
        aliases={('pdxmesh','body'):'safe_body',('entity','gun'):'safe_gun',('animation','idle'):'safe_idle'}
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
