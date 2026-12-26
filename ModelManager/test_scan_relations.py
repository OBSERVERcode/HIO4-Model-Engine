"""Independent, local fixtures for static evidence and a type 2 -> type 1 round trip."""
from test_unified import HOME,Path,os,tempfile,open_db,initialize,read,load,create,dispatch_preparation,transfer,copy
from unified_scan import scan

def fixture(root):
    def put(path,body):
        file=root/path
        file.parent.mkdir(exist_ok=True,parents=True)
        if isinstance(body,str):file.write_text(body,'utf-8-sig')
        else:file.write_bytes(body)
    put('gfx/models/trace.mesh',b'@@b@')
    put('gfx/entities/trace.gfx','objectTypes = { pdxmesh = { name = trace_mesh file = "gfx/models/trace.mesh" } }')
    put('gfx/entities/trace.asset','\n'.join('entity = { name = '+k+'_entity pdxmesh = trace_mesh }'
         for k in ['USA_trace_59','trace_A','trace_B','trace_C','trace_D','trace_none','trace_variant','trace_direct','trace_override']))
    base='gfx/interface/equipmentdesigner/'
    for p in ['production','research','one','two','spare','design']:
        put(base+p+'.dds',b'DDS '+p.encode())
    put('interface/trace.gfx','spriteTypes = { spriteType = { name = "GFX_USA_trace_type_medium" texturefile = "'+base+'production.dds" } spriteType = { name = "GFX_USA_trace_tech_medium" texturefile = "'+base+'research.dds" } }')
    put('common/units/equipment/trace.txt','equipments = { trace_type = { archetype = trace_arch sprite = trace visual_level = 59 year = 1959 } trace_plain = { model = trace_direct_entity } }')
    put('common/technologies/trace.txt','technologies = { trace_tech = { enable_equipments = { trace_type } start_year = 1960 } }')
    put('events/trace.txt','country_event = { immediate = { set_technology = { trace_tech = 1 } } }')
    put('history/countries/USA - trace.txt','create_equipment_variant = { name = TRACE_NAME type = trace_history model = trace_variant_entity icon = "'+base+'design.dds" }')
    put('history/units/USA - trace.txt','division_template = { override_model = trace_override_entity }')
    put('localisation/english/trace_l_english.yml','l_english:\n USA_trace_type:0 "Test 59"\n TRACE_NAME:0 "Variant test"\n')
    put('localisation/simp_chinese/trace_l_simp_chinese.yml','l_simp_chinese:\n USA_trace_type:0 "$TRACE_ALIAS$"\n TRACE_ALIAS:0 "实测五九"\n')
    put(base+'graphic_db/trace.txt','''USA = { trace_eq = {
        pool = { models = { trace_A_entity } weight = 1990.90 }
        pool = { models = { trace_B_entity } icons = { gfx/interface/equipmentdesigner/two.dds } }
        pool = { icons = { gfx/interface/equipmentdesigner/one.dds } weight = 1990.9 }
        pool = { models = { trace_C_entity trace_D_entity } icons = { gfx/interface/equipmentdesigner/spare.dds } }
    } trace_none = { pool = { models = { trace_none_entity } } } }''')
    put('hio4/cards.tsv','trace_none\ttrace_none\ttrace_none\ttrace_none_entity\tgfx/interface/equipmentdesigner/gone.dds\t199099\n')

def check_host_icons(work):
    game,mod=work/'base',work/'extra'
    fixture(mod)
    (game/'gfx/interface/technologies').mkdir(parents=True)
    (game/'common').mkdir()
    (game/'hoi4.exe').touch()
    generic='gfx/interface/technologies/generic_air.dds'
    (game/generic).write_bytes(b'DDS base')
    (game/'common/units/equipment').mkdir(parents=True)
    (game/'common/units/equipment/air.txt').write_text(
        'equipments={ trace_none={ is_archetype=yes } trace_none_1={ archetype=trace_none } }','utf8')
    (game/'common/special_projects/projects').mkdir(parents=True)
    (game/'common/special_projects/projects/air.txt').write_text(
        'sp_test_air={ project_output={ enable_equipments={ trace_none_1 } } }','utf8')
    sprites=mod/'interface/trace.gfx'
    sprites.write_text(sprites.read_text('utf-8-sig').replace('gfx/interface/equipmentdesigner/production.dds',generic)
        .replace('spriteTypes = {','spriteTypes = { spriteType = { name = "GFX_trace_none_medium" texturefile = "'+generic+'" }'),'utf8')
    cards=mod/'hio4/cards.tsv'
    cards.write_text(cards.read_text('utf-8-sig').replace('gfx/interface/equipmentdesigner/gone.dds',generic),'utf8')
    def scan_rows():
        result=scan(dict(source_path=str(mod),dependency_roots=[str(game)],reference_only=True),None,{},[],[])
        return {row['entity']:row for row in result['rows']}
    rows=scan_rows()
    r=rows['USA_trace_59_entity']['relation']
    assert r['stage']=='科研' and len(r['options'])==1,r
    row=rows['trace_none_entity']
    assert row['special_projects'][0]['project']=='sp_test_air'
    assert not row['relation']['options'] and not row['relation'].get('icon_path') and not row['plugin_card'].get('icon_path')
    assert any(route.get('production',{}).get('path')==generic for route in row['original_routes'])
    # Same sprite and path, different effective owner.
    (mod/generic).parent.mkdir(parents=True)
    (mod/generic).write_bytes(b'DDS mod')
    rows=scan_rows()
    assert rows['USA_trace_59_entity']['relation']['stage']=='生产'
    assert rows['trace_none_entity']['plugin_card']['icon_path']==generic
    print('PASS generic game fallback, production evidence, alternate art, card and DDS override')


def check(work):
    root=work/'fixture'
    fixture(root)
    os.environ['HIO4_STUDIO_DATA']=str(work)
    result=scan(dict(source_path=str(root),dependency_roots=[],reference_only=True),None,{},[],[])
    models={i['entity'].removesuffix('_entity'):i for i in result['rows']}
    native=models['USA_trace_59']
    assert {'equipment.visual_level','technology.enable_equipments','set_technology'}<={e.get('kind') for e in native['memberships']},native['memberships']
    r=native['relation']
    assert r['name_en']=='Test 59' and r['name_zh']=='实测五九',r
    assert [x['stage'] for x in r['options']]==['生产','科研'],r
    for name,stem in [('trace_A','one'),('trace_B','two'),('trace_variant','design')]:
        assert models[name]['relation']['icon_path'].endswith(stem+'.dds'),models[name]['relation']
    assert models['trace_variant']['relation']['name_en']=='Variant test'
    for name in ['trace_C','trace_D','trace_none']:
        assert not models[name]['relation'].get('icon_path') and models[name]['status']=='resolved',models[name]
    assert 'icon_warning' in models['trace_none']['plugin_card']
    assert all(models[name]['memberships'] for name in ('trace_override','trace_direct'))
    print('PASS technology, grants, visual level, bilingual labels, separate stage icons, history, units, pools, ambiguous and missing icons',flush=True)
    db=open_db(work/'main/project.sqlite')
    initialize(db,'main',str(work/'output'))
    batch=work/'batch/project.sqlite'
    create(db,dict(action='new_batch',name='batch',target=str(batch)))
    src=open_db(batch)
    assert load(src)['project']['project_kind']=='batch'
    draft=dispatch_preparation(src,dict(action='preparation_scan',preparation_revision=0,source_path=str(root),dependency_roots=[str(work/'empty')]))
    spare=next(k for k in draft['catalog']['icon_choices'] if k.endswith('spare.dds'))
    for m in draft['state']['models']:
        m['import_selected']=m['source_entity'] in ('trace_none_entity','trace_C_entity')
        m['author']='Fixture'
        if m['source_entity']=='trace_C_entity':m['manual_icon']=spare
    dispatch_preparation(src,dict(action='preparation_save',state=draft['state'],preparation_revision=draft['revision']))
    src.close()
    src=open_db(batch)
    draft=read(src,load(src))
    args=dict(state=copy.deepcopy(draft['state']),preparation_revision=draft['revision'],revision=0,copy_assets=True,keep_position=False)
    dest=work/'transfer/project.sqlite'
    create(src,dict(args,target=str(dest)))
    new=open_db(dest)
    saved=load(new)
    assert saved['project'].get('project_kind')!='batch'
    assert len(saved['models'])==2 and len(saved['icons'])==1 and saved['icons'][0]['relative_path']==spare
    new.close()
    ref=load(db)['project']
    db.close()
    result=transfer(src,dict(args,target=str(work/'main/project.sqlite'),target_uid=ref['project_uid'],target_revision=ref['revision']))
    assert result['merged']==2 and result['icons_bound']==1,result
    src.close()
    print('PASS batch save, reopen, manual DDS, missing DDS, new and existing project copy')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='h4-relations-') as temp:
        work=Path(temp)
        (work/'empty').mkdir()
        check(work)
        check_host_icons(work)

