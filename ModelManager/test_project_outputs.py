"""An enabled vanilla assignment may target verified equipment without inventing a technology."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
sys.path.insert(0,str(Path(__file__).parent/'kernel'))
from hio4_core import empty_project
from hio4_tier_plan import project_plan
from interface_config import ui_catalog
from plugin_export import export


def check(root):
    folder=root/'common/special_projects/projects'
    folder.mkdir(parents=True)
    eq=root/'common/units/equipment/helicopter.txt'
    eq.parent.mkdir(parents=True)
    eq.write_text('equipments={ helicopter_equipment_1={ year=1936 archetype=helicopter_equipment } }','utf8')
    path=folder/'air_projects.txt'
    direct='sp_air_helicopter={ allowed={ has_dlc="Gotterdammerung" } project_output={ enable_equipments={ helicopter_equipment_1 } } }'
    path.write_text(direct,'utf8')
    s=empty_project('project-only')
    s['project']['game_root']=str(root)
    s['project']['model_import']['host_kind']='vanilla'
    s['routes']=[dict(route_uid='r',archetype='helicopter_equipment')]
    m=dict(model_uid='m',route_uid='r',enabled=True,is_base=True,first_service_year=1980,
           family_uid='f',source_entity='foreign_helicopter_entity',name_en='Example')
    s['models']=[m]
    d=dict(model_uid='m',game_tag='USA',enabled=True)
    s['deployments']=[d]
    def cards():
        missing={}
        result=export(s,'USA',None,cross_rows={'m'},unmapped=missing)
        assert bool(result)!=bool(missing)
        return result
    assert not project_plan(s)
    result=cards()
    assert len(result)==1,'single unguarded project output was dropped'
    card=result[0]
    assert card['equipment']=='helicopter_equipment_1' and not card['technology']
    assert card['project_unlock']['project']=='sp_air_helicopter'
    assert card['project_unlock']['dlc']==['Gotterdammerung']
    assert ['USA',card['equipment'],'m'] in ui_catalog(s)['links']
    assert not project_plan(s) and not m.get('tech_choices')
    # A source host can register the same picture for several equipment variants.
    first=dict(model_uid='m',game_tag='USA',archetype='foreign',equipment='foreign_1',icon_uid='a',
               source_uid='s',resource_uid='r',relative_path='gfx/example.dds')
    second=dict(first,equipment='foreign_2',icon_uid='b')
    s['icons']=[first,second]
    assert cards()[0]['icon']=='gfx/example.dds'
    second['resource_uid']='other'
    assert cards()[0]['icon']=='原版'
    second.update(resource_uid='r',relative_path='gfx/other.dds')
    assert cards()[0]['icon']=='原版'
    second['equipment']='helicopter_equipment_1'
    assert cards()[0]['icon']=='gfx/other.dds'
    s['icons']=[]
    for replacement in ('limit={ tag=USA } helicopter_equipment_1','helicopter_equipment_2','helicopter_equipment_1 helicopter_equipment_2'):
        path.write_text(direct.replace('helicopter_equipment_1',replacement),'utf8')
        assert not cards()
    path.write_text(direct.replace('has_dlc="Gotterdammerung"','original_tag=GER'),'utf8')
    assert not cards()
    path.write_text(direct,'utf8')
    d['tech_choices']={'vanilla':{'helicopter_equipment':'stale/choice'}}
    assert not cards()
    d.pop('tech_choices')
    s['project']['model_import']['host_kind']='kr'
    assert not cards()
    s['project']['model_import']['host_kind']='vanilla'
    eq.write_text('equipments={ helicopter_equipment_1={ archetype=wrong } }','utf8')
    assert not cards()
    path.unlink()
    assert not cards()
    from cross_export import mapping_note
    for role in ('motorized_equipment','light_tank_amphibious_chassis'):
        s['routes'][0]['archetype']=role
        m['registration_record']={'具体装备':role+'_9'}
        issue={}
        assert not export(s,'USA',None,cross_rows={'m'},unmapped=issue)
        assert issue['m'][role]['mode']=='ambiguous'
        assert role+'_0' in mapping_note(s['project'],issue['m'])
        from hio4_tier_plan import catalog,identity
        tiers=catalog('vanilla')[role]['tiers']
        first,last=tiers[0],tiers[-1]
        m['tech_choices']={'vanilla':{role:identity(first)}}
        assert cards()[0]['equipment']==first['equipment']
        d['tech_choices']={'vanilla':{role:identity(last)}}
        assert cards()[0]['equipment']==last['equipment']
        assert m['tech_choices']['vanilla'][role]==identity(first)
        d.pop('tech_choices');m.pop('tech_choices')
    print('PASS direct output, no fake tech, local files, host isolation, ambiguous branches and manual pins')


if __name__=='__main__':
    with TemporaryDirectory() as tmp:check(Path(tmp))

