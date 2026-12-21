"""Validate custom country metadata; official identities remain immutable."""
import base64
import json
import re
from pathlib import Path

def validate_country_catalog(before, after):
    official=json.loads((Path(__file__).resolve().parents[1]/'src/countryNames.json').read_text('utf-8'))
    seen=set()
    for row in after['project'].get('custom_countries',[]):
        tag=row.get('tag','')
        if not re.fullmatch(r'[A-Z][A-Z0-9]{2}',tag) or re.fullmatch(r'D\d{2}',tag):
            raise ValueError('国家 TAG 无效或属于动态国家保留范围')
        if tag in official or tag in seen:
            raise ValueError('不能覆盖原版国家或重复的国家 TAG')
        seen.add(tag)
        if not all(str(row.get(k,'')).strip() for k in ('zh','en','source_mod')):
            raise ValueError('Mod 国家需要中英文名称及来源 Mod')
        image=row.get('image','')
        if not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',image):
            raise ValueError('Mod 国旗必须为内嵌 PNG、JPEG 或 WebP')
        raw=base64.b64decode(image.split(',',1)[1],validate=True)
        if not raw or len(raw)>2*1024*1024:
            raise ValueError('国旗文件大小无效')
    previous={c['country_uid']:c for c in before['countries']}
    for row in after['countries']:
        old=previous.get(row['country_uid'])
        if old and old['source_tag'] in official and any(row.get(k)!=old.get(k) for k in ('source_tag','game_tag')):
            raise ValueError('原版国家 TAG 已锁定')
    after['countries'].sort(key=lambda c:c['source_tag'])
