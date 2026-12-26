def suffix_from_name(name, base):
    name=(name or '').strip();base=(base or '').strip()
    if base and name.startswith(base+' '):return name[len(base):].strip()
    return '' if name==base else name

def sync_variant_names(state):
    families={f['family_uid']:f for f in state['families']}
    bases={m['family_uid']:m for m in state['models'] if m.get('is_base') and not m.get('deleted')}
    for m in state['models']:
        if m.get('is_base') or m.get('deleted') or m.get('independent_variant_name'):continue
        base=bases.get(m['family_uid']) or families.get(m['family_uid'],{})
        en=base.get('name_en') or base.get('name_zh') or '';zh=base.get('name_zh') or en
        had_suffix='variant_suffix' in m
        if not had_suffix:m['variant_suffix']=suffix_from_name(m.get('name_en'),en)
        if 'variant_suffix_zh' not in m:m['variant_suffix_zh']='' if had_suffix else suffix_from_name(m.get('name_zh'),zh)
        separator=m.get('variant_separator',' ')
        if separator not in ('',' ','-'):raise ValueError('请选择改型连接符')
        m['name_en']=separator.join(v for v in [en,m['variant_suffix'].strip()] if v)
        m['name_zh']=separator.join(v for v in [zh,(m['variant_suffix_zh'] or m['variant_suffix']).strip()] if v)
    return state
