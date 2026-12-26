"""Offline contract for F3 titles. No installed game, project or host required."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from titles_027f3 import compile_titles,research_names


class Presets(unittest.TestCase):
    def test_local_storage(self):
        from tempfile import TemporaryDirectory
        from export_presets import manage
        import json
        project={'model_import':{'host_kind':'utt'}}
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(manage(project,{},root),[])
            self.assertFalse(list(root.iterdir()))
            value=dict(form=dict(mode='enhanced',scope='project',standalone=True,installer=False,
                                 instructions=True,name='PRIVATE',version='PRIVATE',author='PRIVATE',
                                 cover='PRIVATE',folder='PRIVATE',intro='PRIVATE'),
                       controls={'filter_groups':{'utt':{'I/infantry':False},'PRIVATE':{}}},
                       options=dict(titles={'interface_name_follow':{'Name4':'format'}},format='{name}',
                                    formatCards=True,preferences={},rules=[]),native='PRIVATE')
            request=dict(operation='save',name='A',value=value)
            saved,=manage(project,request,root)
            self.assertNotIn('PRIVATE',json.dumps(saved))
            self.assertEqual(manage({}, {},root),[])
            self.assertEqual(manage(project,{},root),[saved])
            with self.assertRaises(ValueError):manage(project,request,root)
            request['token']=saved['token']
            value['options']['format']='{invalid}'
            with self.assertRaises(ValueError):manage(project,request,root)
            self.assertEqual(manage(project,{},root),[saved])
            value['options']['format']='[year] {name}'
            updated,=manage(project,request,root)
            self.assertNotEqual(updated['token'],saved['token'])
            request.update(operation='delete')
            with self.assertRaises(ValueError):manage(project,request,root)
            request.update(token=updated['token'])
            self.assertEqual(manage(project,request,root),[])


class IssueReport(unittest.TestCase):
    def test_optional_input(self):
        from tempfile import TemporaryDirectory
        from export_027f import read_issues
        with TemporaryDirectory() as folder:
            root = Path(folder)
            header, = read_issues(root)
            self.assertEqual((len(header),header[-1]),(9,'处理'))
            report = root/'issues.csv'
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

    def test_literal_brackets_and_old_storage(self):
        from hio4_symbols import localized_name,upgrade_name_templates,check_name_format
        from export_presets import read_preset
        from titles_027f3 import caption,formats
        import json
        m={'name_zh':'M48 巴顿'}
        fmt=lambda pattern:localized_name(m,'USA',year=1952,options={'name_format':pattern})
        self.assertEqual(fmt('[{year}] {name}'),'[1952] M48 巴顿')
        self.assertEqual(fmt('[year] [country] [{country}] {name}'),'[year] [country] [USA] M48 巴顿')
        self.assertEqual(fmt('[prototype] {year}'),'[prototype] 1952 M48 巴顿')
        self.assertEqual(caption('[role] [{role}] [{year}]','坦克',1952),'[role] [坦克] [1952]')
        for bad in ('{unknown}','{year','{{name}}','{[year]}'):
            with self.assertRaises(ValueError):check_name_format(bad)
        old={'model_import':{'name_format':'[year] [author] [country] [name]'},
             'interface_name_formats':{'Name1':'[role] [year]','Name4':'[文字] {role}'}}
        upgrade_name_templates(old)
        self.assertEqual(old['model_import']['name_format'],'[{year}] [{author}] [{country}] [{name}]')
        self.assertEqual(formats(old)['Name1'],'[{role}] [{year}]')
        self.assertEqual(formats(old)['Name4'],'[文字] {role}')
        old['model_import']['name_format']='[year] {name}'
        upgrade_name_templates(old)
        self.assertEqual(old['model_import']['name_format'],'[year] {name}')
        legacy={'options':{'format':'[year] {name}','titles':{'interface_name_formats':{'Name3':'[role]'}}}}
        converted=read_preset(json.dumps(legacy))['options']
        self.assertEqual(converted['format'],'[{year}] {name}')
        self.assertEqual(converted['titles']['interface_name_formats']['Name3'],'[{role}]')
        legacy['name_template_version']=2
        self.assertEqual(read_preset(json.dumps(legacy))['options'],legacy['options'])

    def test_legacy_project_history(self):
        from hio4_core import empty_project,open_db,save,load,undo,project_layers,storage_dumps
        from contextlib import closing
        from tempfile import TemporaryDirectory
        state=empty_project('Legacy names')
        p=state['project']
        p.pop('name_template_version')
        p['model_import']['name_format']='[year] {name}'
        p['interface_name_formats']={'Name1':'[role] [year]'}
        with TemporaryDirectory() as tmp,closing(open_db(Path(tmp)/'project.sqlite')) as db:
            with db:project_layers.insert_state(db,storage_dumps(state,ensure_ascii=False))
            writes=db.total_changes
            draft=load(db)
            self.assertEqual(writes,db.total_changes)
            self.assertEqual(draft['project']['model_import']['name_format'],'[{year}] {name}')
            self.assertEqual(draft['project']['interface_name_formats']['Name1'],'[{role}] [{year}]')
            draft['project']['model_import']['name_format']='[year] {name}'
            draft['project']['interface_name_formats']['Name1']='[role] {year}'
            save(db,draft,'new literal brackets',0)
            self.assertEqual(load(db)['project']['model_import']['name_format'],'[year] {name}')
            self.assertEqual(undo(db)['project']['model_import']['name_format'],'[{year}] {name}')
            self.assertEqual(undo(db,redo=True)['project']['interface_name_formats']['Name1'],'[role] {year}')
            self.assertEqual(load(db)['project']['model_import']['name_format'],'[year] {name}')

    def test_project_formats(self):
        patterns={'Name1':'{role} ({year})','Name3':'[{year}] {role}','Name4':'{role} / {year}'}
        self.state['project']['interface_name_formats']=patterns
        research_names(self.tiers,{'zh':{},'en':{}},self.state['project'])
        self.compile()
        yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
        for line in ('tech:0 "现代坦克 (1980)"','H4_N3_abcd_USA_tank:0 "[1980] 现代坦克"',
                     'tank:0 "现代坦克 / 1980"','spg:0 "自行火炮 / 1980"'):
            self.assertIn(' '+line,yml)
        self.assertEqual(self.tiers['spg']['research_defaults']['zh'],'现代坦克 (1980)')
        for invalid in ('','{foo}','{role} {year','{role}\n','x$y'):
            patterns['Name3']=invalid
            with self.assertRaisesRegex(ValueError,'Name3'):
                research_names(self.tiers,{'zh':{},'en':{}},self.state['project'])

    def test_follow_independently(self):
        from interface_config import export_config
        project=self.state['project']
        project['model_import']={'host_kind':'utt'}
        patterns={'Name1':'{year} · {role}','Name3':'P {role}','Name4':'T {role}'}
        project['interface_name_formats']=patterns.copy()
        for p in (False,'format',True):
            for t in (False,'format',True):
                project['interface_name_follow']={'Name3':p,'Name4':t}
                research_names(self.tiers,{'zh':{},'en':{}},project)
                result=self.compile()
                yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
                self.assertEqual(result['USA/tank'],'tech' if p is True else 'H4_N3_abcd_USA_tank')
                self.assertIn(' spg:0 "1980 · 现代坦克"' if t is True else ' spg:0 "1980 · 自行火炮"' if t else ' spg:0 "T 自行火炮"',yml)
                self.assertEqual('H4_N3_abcd_USA_tank:0 "P 现代坦克"' in yml,not p)
                self.assertEqual('H4_N3_abcd_USA_tank:0 "1980 · 现代坦克"' in yml,p=="format")
                self.assertEqual(self.tiers['spg']['defaults']['en'],'1980 · Tank' if t is True else '1980 · Artillery' if t else 'T Artillery')
                self.assertEqual(project['interface_name_formats'],patterns)
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='text',zh='科研覆盖')}}
        self.cfg['utt/USA/tank']={'生产':{'名称':dict(mode='text',zh='美国生产')}}
        self.cfg['utt/*/@type/tank']={'生产':{'副标题':dict(mode='text',zh='类型覆盖')}}
        self.assertEqual(self.compile(),{'USA/tank':'H4_N3_abcd_USA_tank','SOV/tank':'tech'})
        yml=self.files['localisation/replace/h4_abcd_names_l_simp_chinese.yml']
        for line in ('tank:0 "类型覆盖"','spg:0 "科研覆盖"','H4_N3_abcd_USA_tank:0 "美国生产"'):
            self.assertIn(' '+line,yml)
        cfg=export_config(project,'USA','spg','artillery','tech',{'科技':{'图标':'GFX_Test'}})
        self.assertEqual(cfg['生产']['名称']['zh'],'科研覆盖')
        self.assertEqual(cfg['生产']['副标题']['zh'],'科研覆盖')
        self.cfg['utt/*/@full']={'spg':{'zh':'保留已有全名'}}
        cfg=export_config(project,'USA','spg','artillery','tech',{'科技':{'图标':'GFX_Test'}})
        self.assertNotIn('副标题',cfg['生产'])

    def test_snapshot_keeps_independent_pattern(self):
        import json
        from tempfile import TemporaryDirectory
        from host_links_027f import snapshots
        settings={'interface_name_follow':{'Name4':True},'interface_name_formats':{'Name4':'[role]'}}
        with TemporaryDirectory() as tmp:
            snapshots(Path(tmp),dict(project=settings,models=[],families=[]),[],{})
            data=json.loads((Path(tmp)/'export_settings.json').read_text('utf8'))
            for key,value in settings.items():self.assertEqual(data[key],value)

    def test_follow_derived_only_does_not_change_research(self):
        self.state['project']['interface_name_follow']={'Name3':True,'Name4':True}
        self.files['hio4/stages_p0.tsv']='spg\t1'
        self.assertEqual(self.compile(),{})
        for lang in ('simp_chinese','english'):
            yml=self.files[f'localisation/replace/h4_abcd_names_l_{lang}.yml']
            self.assertIn(' spg:0 "$tech$"',yml)
            self.assertNotIn(' tech:0',yml)

    def test_follow_native_key_and_guard(self):
        project=self.state['project']
        for bad in ([],{'Name1':True},{'Name3':1},{'Name4':'false'}):
            project['interface_name_follow']=bad
            with self.assertRaisesRegex(ValueError,'Name1'):
                research_names(self.tiers,{'zh':{},'en':{}},project)
        project['interface_name_follow']={'Name4':True}
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='原版')}}
        self.compile()
        path='localisation/replace/h4_abcd_names_l_simp_chinese.yml'
        self.assertIn(' spg:0 "$tech$"',self.files[path])
        self.cfg['utt/*/@tech/tech']={'科技':{'名称':dict(mode='key',key='spg')}}
        self.compile()
        self.assertNotIn(' spg:0 "$spg$"',self.files[path])
        self.tiers['tank']['technology']='tank'
        self.compile()
        self.assertNotIn(' tank:0 "$tank$"',self.files[path])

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
