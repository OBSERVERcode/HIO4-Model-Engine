"""The base-model family owns the service year used by generated content."""
def service_year(record):
    year = record.get('first_service_year')
    if type(year) is not int or not 1800 <= year <= 2200:
        raise ValueError('请填写基础型号的服役起始年份（1800–2200）')
    return year

def set_equipment_years(package, years):
    import re
    from hio4_source_scan import parse, walk
    found = set()
    for path in (package/'common/units/equipment').glob('*.txt'):
        text = path.read_text('utf-8-sig')
        for node in walk(parse(text)):
            if node['key'] in years and isinstance(node['value'], list):
                code = node['code']
                updated, count = re.subn(r'\byear\s*=\s*\d+', 'year = '+str(years[node['key']]), code)
                if count != 1:
                    raise ValueError('装备年份字段缺失或不唯一: '+node['key'])
                text = text.replace(code, updated)
                found.add(node['key'])
        path.write_text(text, encoding='utf-8')
    if found != set(years):
        raise ValueError('未找到年份传递的装备定义: '+str(set(years)-found))


def tier_floor(year, available):
    """Use actual technology years, including gaps and irregular intervals."""
    return max((y for y in available if y <= year), default=None)
