"""Offline family editing and UI fixture. Never open a user project."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from hio4_core import initialize, save, load, new_uid, open_db, undo, calculate_numbers
from hio4_family_sync import apply_family_edits
from hio4_catalog_rules import merge_families


def seed(path,third_series='Falcon'):
    with closing(open_db(path)) as db:
        s=initialize(db,'Family test')
        country=next(r['country_uid'] for r in s['countries'] if r['source_tag']=='USA')
        for i,(series,label,name) in enumerate([('Falcon','Alpha','Falcon One'),('Eagle','Bravo','Eagle Two'),(third_series,'Charlie','Falcon Three')]):
            fid=new_uid()
            f=dict(family_uid=fid,series_name=series,series_family_label=label,manual_series=True,
                   reality_role='mbt',name_en=name,name_zh=name,first_service_year=1970+i)
            s['families'].append(dict(f,country_uid=country,major_class='T',subrange='modern',sort_mode='auto'))
            m=dict(f,model_uid=new_uid(),is_base=True,symbol_slug='Unit'+str(i),enabled=False,author='Test')
            s['models'].append(m)
            s['deployments'].append(dict(binding_uid=new_uid(),game_tag='USA',model_uid=m['model_uid'],enabled=True))
            s['icons'].append(dict(icon_uid=new_uid(),model_uid=m['model_uid'],family_uid=fid,game_tag='USA',archetype='modern_tank_chassis'))
        save(db,s,'fixture',0)


def unit(s,index):
    return next(m for m in s['models'] if m['symbol_slug']=='Unit'+str(index))


class FamilyEditing(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path=Path(temp.name)/'project.sqlite'
        seed(path)
        self.db=open_db(path)
        self.addCleanup(self.db.close)
        self.s=load(self.db)

    def commit(self):
        revision=self.s['project']['revision']
        preview=save(self.db,self.s,'web_model',revision,preview=True)
        self.assertEqual(load(self.db)['project']['revision'],revision)
        save(self.db,self.s,'web_model',revision)
        self.s=load(self.db)
        self.assertEqual(calculate_numbers(preview),calculate_numbers(self.s))

    def test_batch_and_split(self):
        fid=unit(self.s,0)['family_uid']
        for i in (1,2):
            unit(self.s,i)['_familyTarget']=fid
        self.commit()
        self.assertEqual(len(self.s['families']),1)
        for i in (0,1):
            unit(self.s,i).update(name_en='Alpha',_splitFamily=new_uid())
        self.commit()
        self.assertEqual(len(self.s['families']),3)
        self.assertEqual({f['series_family_label'] for f in self.s['families']},{'Alpha','Alpha (2)','Alpha (3)'})
        self.assertEqual(unit(self.s,2)['family_uid'],fid)
        for m in self.s['models']:
            self.assertTrue(m['is_base'])
            self.assertNotIn('_splitFamily',m)
            self.assertEqual(next(i for i in self.s['icons'] if i['model_uid']==m['model_uid'])['family_uid'],m['family_uid'])
        undo(self.db)
        self.assertEqual(len(load(self.db)['families']),1)
        undo(self.db)
        self.assertEqual(len(load(self.db)['families']),3)

    def test_detach_base_promotes_first_visible_and_keeps_suffix(self):
        b=unit(self.s,0)
        b.update(name_en='M1A1 Abrams',name_zh='M1A1 艾布拉姆斯')
        for n in (1,2):
            unit(self.s,n)['_familyTarget']=b['family_uid']
        self.commit()
        for n,suffix in [(1,'SEP4'),(2,'SEP3')]:
            unit(self.s,n).update(independent_variant_name=False,variant_suffix=suffix,variant_suffix_zh='')
        self.commit()
        self.assertEqual(unit(self.s,2)['name_en'],'M1A1 Abrams SEP3')
        self.assertEqual(unit(self.s,2)['name_zh'],'M1A1 艾布拉姆斯 SEP3')
        unit(self.s,0)['_splitFamily']=new_uid()
        self.commit()
        self.assertTrue(unit(self.s,2)['is_base'])
        self.assertFalse(unit(self.s,1)['is_base'])
        self.assertEqual(unit(self.s,1)['name_en'],'M1A1 Abrams SEP4')

    def test_keep_last(self):
        unit(self.s,0)['_splitFamily']=new_uid()
        with self.assertRaises(ValueError):
            self.commit()
        self.assertEqual(load(self.db)['project']['revision'],self.s['project']['revision'])

    def test_move_promote_and_undo(self):
        target=unit(self.s,0)['family_uid']
        u=unit(self.s,1)
        uid=u['model_uid']
        binding=next(d for d in self.s['deployments'] if d['model_uid']==uid)
        u['_familyTarget']=target
        self.commit()
        self.assertEqual(len(self.s['families']),2)
        self.assertEqual(unit(self.s,1)['family_uid'],target)
        self.assertTrue(unit(self.s,0)['is_base'])
        self.assertFalse(unit(self.s,1)['is_base'])
        self.assertIn(binding,self.s['deployments'])
        self.assertEqual(next(i for i in self.s['icons'] if i['model_uid']==uid)['family_uid'],target)
        unit(self.s,1)['_makeBase']=True
        self.commit()
        self.assertTrue(unit(self.s,1)['is_base'])
        self.assertFalse(unit(self.s,0)['is_base'])
        self.assertEqual(unit(self.s,1)['series_family_label'],'Alpha')
        self.assertEqual(unit(self.s,1)['series_name'],'Falcon')
        self.assertEqual(unit(self.s,0)['name_en'],'Falcon One')
        self.assertEqual(unit(self.s,1)['name_en'],'Eagle Two')
        self.assertTrue(calculate_numbers(self.s)[uid].endswith('0'))
        self.assertFalse(any(k.startswith('_family') or k=='_makeBase' for m in self.s['models'] for k in m))
        undo(self.db)
        self.assertTrue(unit(load(self.db),0)['is_base'])
        undo(self.db)
        self.assertEqual(len(load(self.db)['families']),3)

    def test_auto_merge_on_edit_and_distinct_v(self):
        unit(self.s,1).update(series_name='FAL-CON',series_family_label=' aLpHa ')
        self.commit()
        self.assertEqual(len(self.s['families']),2)
        self.assertEqual(unit(self.s,0)['family_uid'],unit(self.s,1)['family_uid'])
        self.assertNotEqual(unit(self.s,2)['family_uid'],unit(self.s,0)['family_uid'])
        self.assertTrue(unit(self.s,0)['is_base'])
        self.assertEqual(unit(self.s,1)['name_en'],'Eagle Two')

    def test_move_base_and_preserve_names(self):
        unit(self.s,1)['_familyTarget']=unit(self.s,0)['family_uid']
        self.commit()
        unit(self.s,0).update(_familyTarget=unit(self.s,2)['family_uid'],_makeBase=True)
        self.commit()
        self.assertEqual([unit(self.s,i)['is_base'] for i in range(3)],[True,True,False])
        self.assertEqual(unit(self.s,1)['series_family_label'],'Alpha')
        self.assertEqual(unit(self.s,0)['series_family_label'],'Charlie')
        self.assertEqual(unit(self.s,2)['name_en'],'Falcon Three')

    def test_reject_foreign_or_wrong_role(self):
        first=unit(self.s,0)
        other=unit(self.s,1)
        other['_familyTarget']=first['family_uid']
        other['reality_role']='other'
        with self.assertRaises(ValueError):save(self.db,self.s,'web_model',1)
        other['reality_role']='mbt'
        f=next(f for f in self.s['families'] if f['family_uid']==other['family_uid'])
        f.update(country_uid='elsewhere',series_name='Falcon',series_family_label='Alpha')
        self.assertEqual(merge_families(self.s),{})
        with self.assertRaises(ValueError):apply_family_edits(self.s)
        self.assertEqual(load(self.db)['project']['revision'],1)

    def test_promoting_suffix_variant_keeps_sibling_names_and_pins(self):
        base=unit(self.s,0)
        for n in (1,2):
            m=unit(self.s,n)
            m.update(_familyTarget=base['family_uid'],tech_choices={'utt':{'armor':'tech/pin'}})
        self.commit()
        for n in (1,2):
            unit(self.s,n).update(independent_variant_name=False,variant_suffix=str(n))
        self.commit()
        self.assertEqual(unit(self.s,2)['name_en'],'Falcon One 2')
        unit(self.s,1)['_makeBase']=True
        self.commit()
        self.assertEqual([unit(self.s,i)['name_en'] for i in range(3)],['Falcon One','Falcon One 1','Falcon One 2'])
        self.assertEqual(unit(self.s,2)['tech_choices']['utt']['armor'],'tech/pin')
        self.assertEqual(sum(m['is_base'] for m in self.s['models']),1)

    def test_same_iv_only_and_different_position(self):
        unit(self.s,1)['series_name']='Falcon'
        self.commit()
        self.assertEqual(len(self.s['families']),3)
        f=next(f for f in self.s['families'] if f['family_uid']==unit(self.s,1)['family_uid'])
        f.update(series_family_label='Alpha',reality_role='another')
        unit(self.s,1)['reality_role']='another'
        self.assertFalse(merge_families(self.s))

    def test_source_move_cannot_silently_change_target(self):
        unit(self.s,1).update(_familyTarget=unit(self.s,0)['family_uid'],_sourceChange={'tag':'ENG'})
        with self.assertRaisesRegex(ValueError,'来源国家'):self.commit()


if __name__=='__main__':
    unittest.main()
