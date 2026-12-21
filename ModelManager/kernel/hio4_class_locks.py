"""Built-in class names are fixed; custom labels remain editable."""
MAJORS = dict(I='步兵', V='车辆', T='坦克', A='飞机', H='直升机', S='舰艇')
BRANCHES = dict(land='陆军', air='空军', sea='海军')
def validate_class_names(before, after):
    old, new = before['project'], after['project']
    for field, defaults in (('major_labels', MAJORS), ('branch_labels', BRANCHES)):
        labels = new.setdefault(field, {})
        for code, name in defaults.items():
            value = labels.get(code)
            if value is not None and value != name and value != old.get(field, {}).get(code):
                raise ValueError(f'内置分类 {code} 名称已锁定为 {name}')
            labels[code] = name
    for field in ('classification_catalog', 'reality_classification_catalog'):
        previous = {r['code']: r for r in old.get(field, [])}
        for row in new.get(field, []):
            code = row.get('code')
            if code in MAJORS:
                if row.get('name') not in (None, MAJORS[code], previous.get(code, {}).get('name')):
                    raise ValueError(f'内置分类 {code} 名称不可修改')
                row['name'] = MAJORS[code]
