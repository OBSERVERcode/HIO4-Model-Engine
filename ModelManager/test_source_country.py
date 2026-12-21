"""Source ownership is independent from the game's recipients."""
import sys,unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from hio4_countries import apply_source_changes
from hio4_core import calculate_numbers

class SourceCountry(unittest.TestCase):
    def setUp(self):
        self.family=dict(family_uid='f',country_uid='GEN',major_class='T',subrange='medium',
                         sort_mode='auto',name_en='Tank',numbering_member=True)
        self.base=dict(family_uid='f',model_uid='base',name_en='Tank',is_base=True)
        self.variant=dict(family_uid='f',model_uid='variant',name_en='Tank A',is_base=False,
                          tech_choices={'utt':{'armor':'tech/tank_1'}},initial_tag='GEN')
        self.state=dict(project=dict(export_mode='plugin',numbering_plan={'T':[dict(key='medium',capacity=2)]}),
                        countries=[dict(source_tag=t,country_uid=t,range_start=n*1000) for n,t in enumerate(['GEN','ENG'])],
                        families=[self.family],models=[self.base,self.variant],
                        icons=[dict(model_uid=m['model_uid'],family_uid='f') for m in [self.base,self.variant]],
                        deployments=[dict(model_uid='variant',game_tag=t,game_card=dict(en=t)) for t in ['ENG','CAN']])

    def move(self,model,scope,tag='ENG'):
        model['_sourceChange']=dict(tag=tag,scope=scope,new_family_uid='split')
        apply_source_changes(self.state)

    def test_split(self):
        before=deepcopy(self.state)
        self.move(self.variant,'model')
        self.assertEqual(self.state['deployments'],before['deployments'])
        self.assertEqual(self.variant,dict(before['models'][1],family_uid='split',is_base=True))
        self.assertEqual(self.base,before['models'][0])
        self.assertEqual([x['family_uid']for x in self.state['icons']],['f','split'])
        self.assertEqual(calculate_numbers(self.state),dict(base='T0',variant='T1000'))

    def test_family_and_manual_order(self):
        self.state['families'].append(dict(self.family,family_uid='existing',country_uid='ENG',sort_mode='manual',manual_order=8))
        self.move(self.base,'family')
        self.assertEqual(self.family['manual_order'],9)
        self.assertEqual(calculate_numbers(self.state),dict(base='T1010',variant='T1011'))

    def test_plugin_overflow_and_return(self):
        for i in range(2):self.state['families'].append(dict(self.family,family_uid=str(i),country_uid='ENG'))
        self.move(self.base,'family')
        self.assertEqual(calculate_numbers(self.state),{})
        self.assertTrue(self.family['origin_overflow'])
        self.move(self.base,'family','GEN')
        self.assertNotIn('origin_overflow',self.family)
        self.assertEqual(calculate_numbers(self.state),dict(base='T0',variant='T1'))

    def test_invalid_country(self):
        with self.assertRaises(ValueError):self.move(self.base,'model','MISSING')

if __name__=='__main__':unittest.main()
