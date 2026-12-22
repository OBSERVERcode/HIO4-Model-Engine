"""Explicit gaps share the ordinary tier policy, without changing any source binding."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from copy import deepcopy

sys.path.insert(0, str(Path(__file__).resolve().parent / 'kernel'))
from explicit_inheritance import fill_equipment
from tier_inheritance import route_choices, route_issue


class ExplicitGaps(unittest.TestCase):
    def setUp(self):
        self.rules = [dict(tag='*', role='tank', fill=True)]
        self.project = dict(model_import=dict(host_kind='utt'), tier_inheritance={'utt': self.rules})
        self.library = {'a': {'family_uid':'a'}, 'b': {'family_uid':'b'}}
        self.homes={'a':'USA','b':'USA'}
        self.rows = []
        choices = {'tank': [dict(equipment='tank_'+str(i), technology='t'+str(i), id=str(i),
                                 year=1950+i, blocked='') for i in range(1, 6)]}
        mock = patch('explicit_inheritance.route_choices', return_value=choices)
        mock.start()
        self.addCleanup(mock.stop)

    def add(self, eq, uid='a', **overrides):
        rule = dict(countries='USA', equipment=eq, mode='managed')
        rule.update(overrides)
        self.rows.append((dict(uid=uid, equipment=eq, entity=uid+'_entity', weight='1960.99'), rule))

    def run_fill(self):
        original = deepcopy(self.rows)
        result = fill_equipment(self.project, self.rows, self.library,
                                lambda r: set(r['countries'].split()) - set(r.get('exclude', '').split()),homes=self.homes)
        self.assertEqual(self.rows, original)
        return [(c,r) for c,r in result if c.get('inherited_from')]

    def test_nearest_actual_tier_and_no_reverse_or_role_leak(self):
        self.add('tank_2')
        self.add('spg_3')
        self.add('tank_4', 'b')
        self.assertEqual([(c['equipment'], c['inherited_from'], c['uid']) for c,_ in self.run_fill()],
                         [('tank_3','tank_2','a'), ('tank_5','tank_4','b')])

    def test_shared_conditions_and_home_only(self):
        self.homes['a']='FRA'
        self.rules.append(dict(tag='CAN', role='tank', fill=False))
        self.add('tank_4', countries='FRA CAN USA', exclude='USA', groups='grp_test',
                 ideologies='neutrality', sub_units='armor', limit='has_dlc = "Man the Guns"')
        (c,r), = self.run_fill()
        self.assertEqual((r['countries'],r['ideologies'],r['sub_units'],r['limit'],c['weight']),
                         ('FRA','neutrality','armor','has_dlc = "Man the Guns"','1960.99'))
        self.assertNotIn('groups',r)
        self.assertNotIn('exclude',r)

    def test_legacy_country_rule_never_enables_gap_or_early(self):
        self.rules[0].update(tag='USA',start='1',history=2)
        self.project['tier_preferences']={'utt':dict(fill_enabled=True)}
        self.add('tank_2')
        self.add('tank_4','b')
        (card,rule),=self.run_fill()
        self.assertEqual((card['inherit_kind'],card['equipment'],rule['countries']),('history','tank_4','USA'))
        self.rules.append(dict(tag='*',role='tank',fill=True,start=''))
        self.assertEqual({c['equipment'] for c,_ in self.run_fill()},{'tank_3','tank_4','tank_5'})

    def test_global_gap_setting_with_two_origins(self):
        self.homes['b']='CAN'
        self.rules.append(dict(tag='CAN',role='tank',fill=False))
        self.add('tank_1',countries='USA CAN')
        self.add('tank_2','b',countries='USA CAN')
        result=self.run_fill()
        self.assertEqual({(r['countries'],c['uid'],c['equipment']) for c,r in result},
                         {(tag,uid,'tank_'+str(i)) for tag,uid in [('USA','a'),('CAN','b')] for i in (3,4,5)})
        self.project['tier_preferences']={'utt':dict(fill_enabled=False)}
        self.assertFalse(self.run_fill())

    def test_foreign_only_cannot_seed_early_or_late_gaps(self):
        self.rules[0].update(start='1',history=-1)
        self.add('tank_3',countries='CAN')
        self.assertFalse(self.run_fill())
        self.rows[0][0]['model_uid']='b'
        self.homes['a']='CAN'
        self.assertFalse(self.run_fill())
        self.homes['b']='CAN'
        self.assertEqual(len(self.run_fill()),4)

    def test_automatic_does_not_fill_from_a_shared_model(self):
        from tier_inheritance import expand
        from hio4_countries import home_tags
        homes=home_tags(dict(countries=[dict(country_uid=1,source_tag='USA',game_tag='USX'),
                                         dict(country_uid=2,source_tag='CAN',game_tag='CAN')],
                              families=[dict(family_uid='a',country_uid=1),dict(family_uid='b',country_uid=2)]))
        self.rules[0].update(start='1',history=-1)
        with patch('tier_inheritance.tree',return_value={'tank':[dict(equipment='tank_'+str(i),technology='t'+str(i),
                id=str(i),year=1950+i,parent='') for i in range(1,6)]}):
            for tag,expected in [('USX',{'a'}),('CAN',{'b'}),('FRA',set())]:
                groups={'tank_2':{'a':('tank',dict(technology='t2'))},'tank_3':{'b':('tank',dict(technology='t3'))}}
                expand(self.project,tag,self.library,groups,set(self.library),homes=homes)
                for eq in ('tank_1','tank_4','tank_5'):
                    self.assertEqual(set(groups.get(eq,{})),expected)
                self.assertIn('a',groups['tank_2'])
                self.assertIn('b',groups['tank_3'])

    def test_history_without_fill_and_priority_tie(self):
        self.rules[0].update(fill=False, history=1)
        self.add('tank_1',ideologies='communism')
        self.add('tank_3','b')
        (c,r),=self.run_fill()
        self.assertEqual((c['equipment'],c['inherited_from'],c['inherit_kind']),('tank_3','tank_1','history'))
        self.assertNotIn('weight',r)
        self.assertEqual((c['weight'],c['iconWeight'],r['ideologies']),('1960.98','1960.98','communism'))

    def test_early_and_gap_sources_are_not_cascaded(self):
        self.rules[0].update(start='1',history=-1)
        self.add('tank_2')
        self.add('tank_4','b')
        self.assertEqual([(c['equipment'],c['inherit_kind'],c['inherited_from']) for c,_ in self.run_fill()],
            [('tank_1','early','tank_2'),('tank_3','gap','tank_2'),('tank_4','history','tank_2'),
             ('tank_5','gap','tank_4'),('tank_5','history','tank_2')])

    def test_history_dedup_and_country_override(self):
        self.rules[0].update(fill=False,history=-1)
        self.rules.append(dict(tag='CAN',role='tank',fill=False,history=0))
        self.add('tank_1',countries='USA CAN')
        self.add('tank_2',countries='USA CAN')
        self.add('tank_3','b',countries='USA CAN')
        (c,r),=self.run_fill()
        self.assertEqual((c['equipment'],c['inherited_from'],r['countries']),('tank_3','tank_2','USA'))

    def test_no_icons_or_special_as_sources(self):
        self.add('tank_2',mode='icons')
        self.add('tank_4','b')
        self.library['b']['source_inventory']={'special_projects':['special']}
        self.assertFalse(self.run_fill())

    def test_automatic_gap_cannot_replace_explicit_models(self):
        self.add('tank_2')
        self.rows[0][0].update(inherit_kind='gap', inherited_from='tank_1')
        self.add('tank_2','b')
        self.assertEqual([c['uid'] for c,_ in self.run_fill()], ['b']*3)

    def test_roles_sharing_a_base_chassis_keep_distinct_unlocks(self):
        tree = route_choices(self.project)
        self.assertFalse(tree['modern_tank_artillery_chassis'][0]['blocked'])
        self.assertTrue(tree['motorized_equipment'][0]['blocked'])
        self.assertTrue(tree['light_tank_chassis'][0]['blocked'])
        self.assertTrue(route_issue([dict(year=1,equipment='a',parent=''),
                                     dict(year=2,equipment='b',parent='x')]))


if __name__ == '__main__':
    unittest.main()
