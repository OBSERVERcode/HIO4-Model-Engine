"""Offline regression for the 027F joint projection and isolated export boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from joint_review import compare,projection,resources
from joint_export import prepare,compile_joint


def work(key,weight=1,tag='USA',eq='tank'):
    card=dict(work=key,weight=weight,alias=key+'a',parent=key+'mesh')
    return dict(info=dict(id=key,defaults=True,prefix=key.upper()),loc={},profiles={tag:'p0'},aliases={card['alias']},
                cards={(tag,eq):[card]},stages={(tag,eq):dict(work=key,title='name'+key)},
                keep={(tag,eq):{card['alias']}},scope='imported',conditional=set(),
                eligible=None,host=True,official=False)


def state(key):
    return dict(project=dict(project_uid=key,name=key,plugin_controls=dict(multi027=True),
                             export_settings=dict(folder='not-a-destination',installer=True),
                             model_import=dict(host_kind='vanilla')))


class Joint(unittest.TestCase):
    def test_later_work_outranks_weight(self):
        a,b=work('a',9900),work('b')
        view=projection([a,b],'USA','tank')
        self.assertEqual((view['default'],view['stage']['work'],view['visible']),('ba','b',2))
        b['info']['defaults']=False
        self.assertEqual(projection([a,b],'USA','tank')['default'],'aa')
        a['info']['defaults']=False
        view=projection([a,b],'USA','tank')
        self.assertIsNone(view['stage'])
        self.assertEqual((view['default'],view['visible']),('-',2))

    def test_dedup_only_same_parent_and_exact_equipment(self):
        a,b=work('a'),work('b')
        b['cards']['USA','tank'][0]['parent']='amesh'
        view=projection([a,b],'USA','tank')
        self.assertEqual((view['merged'],view['default']),(1,'ba'))
        self.assertEqual(projection([b,a],'USA','tank')['default'],'aa')
        self.assertEqual(projection([a,b],'CAN','tank')['visible'],0)
        self.assertEqual(projection([a,b],'USA','truck')['visible'],0)

    def test_fallback_only_when_country_absent(self):
        a=work('a',tag='*')
        self.assertEqual(projection([a],'CAN','tank')['default'],'aa')
        a['profiles']['CAN']='p1'
        self.assertEqual(projection([a],'CAN','tank')['default'],'-')

    def test_f5_exempt_and_independent_source_policies(self):
        a,b=work('a'),work('b',eq='truck')
        b.update(official=True,host=False)
        view=lambda:projection([a,b],'USA','tank')['filters']
        self.assertEqual(view(),dict(host=['a'],official=[]))
        b['scope']='all'
        self.assertEqual(view(),dict(host=['a'],official=['b']))
        b['eligible']={'truck'}
        self.assertEqual(view(),dict(host=[],official=[]))

    @patch('joint_review.resources',return_value=[])
    def test_shared_text_conflict_and_three_works(self,_):
        a,b,c=work('a'),work('b'),work('c')
        a['loc']={'tank':{'zh':'坦克','en':'tank'},'tech':{'en':'tech'}}
        b['loc']={'tank':{'zh':'坦克','en':'armour'},'tech':{'en':'tech'}}
        result=compare([a,b,c],{'tank':'tech'})
        self.assertEqual((result['changed'],result['commonNames'],list(result['names'])),(1,2,['tank']))
        row,=result['rows']
        self.assertTrue(row['nameConflict'])
        self.assertEqual(row['iconStatus'],'missing')
        a['stages']['USA','tank'].update(icon='a.dds',digest='same')
        b['stages']['USA','tank'].update(icon='b.dds',digest='same')
        self.assertEqual(compare([a,b])['rows'][0]['iconStatus'],'same')
        b['stages']['USA','tank']['digest']='other'
        self.assertEqual(compare([a,b])['rows'][0]['iconStatus'],'different')
        self.assertEqual((row['forward']['default'],row['reverse']['default']),('ca','aa'))

    def test_fail_closed_on_duplicates_host_or_wrong_mode(self):
        a,b=state('a'),state('b')
        with self.assertRaisesRegex(ValueError,'ID'):prepare([a,a])
        b['project']['model_import']['host_kind']='utt'
        with self.assertRaisesRegex(ValueError,'宿主'):prepare([a,b])
        b['project']['export_settings']['mode']='native'
        with self.assertRaisesRegex(ValueError,'增强'):prepare([a,b])

    def test_private_path_and_alias_collision(self):
        with TemporaryDirectory() as temp:
            works=[work('a'),work('b')]
            for w in works:
                root=Path(temp)/w['info']['id']
                (root/'gfx').mkdir(parents=True)
                (root/'gfx/shared.dds').write_bytes(b'test')
                w.update(root=root,report=dict(labels={},physical_inputs={}))
            self.assertIn('路径冲突',resources(works)[0]['message'])
            works[1]['aliases']=works[0]['aliases']
            self.assertIn('标识重复',resources(works)[0]['message'])
            works[1]['info']['prefix']=works[0]['info']['prefix']
            self.assertIn('前缀重复',resources(works)[0]['message'])

    def test_cleanup_after_failure(self):
        from asset_conflicts import _isolated
        folders=[]
        def fail(s,path,opts):
            folders.append(path.parent)
            self.assertTrue(_isolated.get())
            self.assertNotIn('folder',opts)
            self.assertFalse(opts['installer'])
            raise ValueError('fixture')
        with patch('mod_export.export_mod',side_effect=fail),patch('interface_config.role_data',return_value=('',{},{})):
            with self.assertRaisesRegex(ValueError,'fixture'):compile_joint([state('a'),state('b')])
        self.assertFalse(_isolated.get())
        self.assertFalse(folders[0].exists())


if __name__=='__main__':unittest.main()
