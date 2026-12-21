"""Project full and short names, including the derived equipment type."""
import json
import re
from pathlib import Path

def short_overrides(project,country,kind='short'):
    from hio4_tier_plan import host
    data=project.get('interface_configs',{})
    return {k:v for scope in ('*',country)
            for k,v in data.get(f"{host(project)}/{scope}/@{kind}",{}).items()}

def write_short_names(root:Path,items:dict,kind='short'):
    if kind not in ('short','full'):raise ValueError('未知名称类型')
    pattern=r'[A-Za-z0-9_.-]+_short' if kind=='short' else r'(?!.*_short$)[A-Za-z0-9_.-]+'
    for lang,folder in [('zh','simp_chinese'),('en','english')]:
        lines=['l_'+folder+':']
        for key,labels in sorted(items.items()):
            if not re.fullmatch(pattern,key) or not isinstance(labels,dict):
                raise ValueError('无效名称键 '+key)
            text=labels.get(lang,'')
            if not isinstance(text,str) or any(c in text for c in '"$\r\n'):
                raise ValueError(key+' 名称需为单行纯文本')
            if text.strip():
                lines.append(' '+key+':0 '+json.dumps(text.strip(),ensure_ascii=False))
        if len(lines)>1:
            path=root/'localisation/replace'/f'zzzz_h4mm_{kind}_l_{folder}.yml'
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('\n'.join(lines)+'\n','utf-8-sig')

