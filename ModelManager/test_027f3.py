"""Offline contract for F3 titles. No installed game, project or host required."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from titles_027f3 import compile_titles,research_names


class IssueReport(unittest.TestCase):
    def test_optional_input(self):
        from tempfile import TemporaryDirectory
        from export_027f import read_issues
        with TemporaryDirectory() as folder:
            root = Path(folder)
            header, = read_issues(root)
            self.assertEqual((len(header),header[-1]),(9,'处理'))
            report = root/'异常清单.csv'
            self.assertFalse(report.exists())
            report.write_text('实体,处理\nA,仅导出模型\n',encoding='utf-8-sig')
            self.assertEqual(read_issues(root),[['实体','处理'],['A','仅导出模型']])


class Titles(unittest.TestCase):
    def setUp(self):
        self.cfg={}
        self.state={'project':{'interface_configs':self.cfg}}
        base=dict(technology='tech',year=1980,equipment='tank',base='tank',role='tank',name='现代坦克')
        self.tiers={'spg':dict(base,equipment='spg',role='artillery',name='自行火炮'),'tank':base}
        research_names(self.tiers,{'zh':{},'en':{}})
        self.files={'hio4/owners.tsv':'stamp\nUSA\tp0\nSOV\tp0',
                    'hio4/stages_p0.tsv':'tank\t0\nspg\t1'}

    def compile(self):
        with patch('interface_config.role_data',return_value=('utt',self.tiers,{})):
            return compile_titles(self.state,self.files,'h4_abcd')

    def test_default(self):
        self.assertEqual(self.compile(),{'USA/tank':'H4_N3_abcd_USA_tank','SOV/tank':'H4_N3_abcd_SOV_tank'})
        yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
        for key in ('tech','tank','H4_N3_abcd_USA_tank','H4_N3_abcd_SOV_tank'):
            self.assertIn(f' {key}:0 "现代坦克 [1980]"',yml)
        self.assertIn(' spg:0 "自行火炮 [1980]"',yml)
        self.assertIn('Tank [1980]"',self.files['localisation/replace/h4_abcd_names_l_english.yml'])

    def test_project_formats(self):
        patterns={'Name1':'{role} ({year})','Name3':'[year] {role}','Name4':'{role} / {year}'}
        self.state['project']['interface_name_formats']=patterns
        research_names(self.tiers,{'zh':{},'en':{}},self.state['project'])
        self.compile()
        yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
        for line in ('tech:0 "现代坦克 (1980)"','H4_N3_abcd_USA_tank:0 "[1980] 现代坦克"',
                     'tank:0 "现代坦克 / 1980"','spg:0 "自行火炮 / 1980"'):
            self.assertIn(' '+line,yml)
        self.assertEqual(self.tiers['spg']['research_defaults']['zh'],'现代坦克 (1980)')
        for invalid in ('','{foo}','{role} [year','{role}\n','x$y'):
            patterns['Name3']=invalid
            with self.assertRaisesRegex(ValueError,'Name3'):
                research_names(self.tiers,{'zh':{},'en':{}},self.state['project'])

    def test_shared_key(self):
        self.tiers['tank']['technology']='tank'
        self.cfg['utt/*/@type/tank']={'生产':{'副标题':dict(mode='text',zh='冲突')}}
        with self.assertRaisesRegex(ValueError,'共用宿主键'):self.compile()

    def test_shared_and_scoped(self):
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='text',zh='改科研')}}
        self.cfg['utt/USA/tank']={'生产':{'名称':dict(mode='text',zh='只改生产')}}
        self.cfg['utt/SOV/tank']={'生产':{'名称':dict(mode='跟随科研')}}
        self.cfg['utt/*/@type/spg']={'生产':{'副标题':dict(mode='text',zh='独立类型')}}
        self.assertEqual(self.compile(),{'USA/tank':'H4_N3_abcd_USA_tank','SOV/tank':'tech'})
        yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
        self.assertIn(' tech:0 "改科研"',yml)
        self.assertIn(' spg:0 "独立类型"',yml)
        self.assertIn(' H4_N3_abcd_USA_tank:0 "只改生产"',yml)

    def test_native_and_key(self):
        for eq in self.tiers:self.cfg['utt/*/@type/'+eq]={'生产':{'副标题':dict(mode='原版')}}
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='原版')}}
        self.cfg['utt/USA/tank']={'生产':{'名称':dict(mode='原版')}}
        self.cfg['utt/SOV/tank']={'生产':{'名称':dict(mode='key',key='host_key')}}
        self.assertEqual(self.compile(),{'USA/tank':'','SOV/tank':'host_key'})
        self.assertFalse(any(f.endswith('.yml') for f in self.files))

    def test_conflict_and_unsafe(self):
        for tag in ('USA','SOV'):
            self.cfg['utt/'+tag+'/tank']={'科技':{'名称':dict(mode='text',zh=tag)}}
        with self.assertRaisesRegex(ValueError,'Name1'):self.compile()
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='text',zh='bad\ntext')}}
        with self.assertRaises(ValueError):self.compile()


if __name__=='__main__':
    unittest.main()
