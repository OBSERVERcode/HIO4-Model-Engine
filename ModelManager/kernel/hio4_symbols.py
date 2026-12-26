"""Stable author namespaces; never rename original source lookup keys."""
import re
from functools import lru_cache

def author_namespace(author):
    value = str(author or 'GEO').strip() or 'GEO'
    # Escape all non-alphanumeric codepoints including underscores unambiguously.
    encoded = ''.join(c if c.isascii() and c.isalnum() else f'_u{ord(c):x}_' for c in value)
    return encoded if encoded[0].isalpha() else 'A_' + encoded

def technical_stem(model, visual, country, role):
    """Permanent game symbol: number, author, country, game role, English slug."""
    number = str(visual)
    if not re.fullmatch(r'[TASVIH]\d+', number):
        number = 'T' + number
    parts = (number, author_namespace(model.get('author')), country,
             role, model.get('symbol_slug') or 'Model')
    return '_'.join(re.sub(r'[^A-Za-z0-9_]', '_', str(part)).strip('_') or 'Unknown'
                    for part in parts)


@lru_cache(maxsize=512)
def author_initials(author):
    """Shared by standard display names and the work author's resource prefix."""
    from pinyin_initials import INITIALS
    parts = []
    for ch in author:
        if ch.isascii() and ch.isalnum():
            parts.append(ch)
        elif '\u3400' <= ch <= '\u9fff':
            initial = INITIALS[ord(ch) - 0x3400]
            parts.append(initial if initial != '-' else f'U{ord(ch):X}')
        elif ch.isalnum():
            parts.append(f'U{ord(ch):X}')
    return ''.join(parts)


@lru_cache(maxsize=512)
def _author_display(author):
    """Abbreviate only the author field of a preview, never an asset lookup key."""
    if author.isascii() or not re.search(r'[\u3400-\u9fff]', author):
        return None
    short = author_initials(author)
    return author_namespace(author).rstrip('_') + '_', short + '_'


def semantic_stem(model, ident, country, role):
    stem = model.get("technical_stem") or technical_stem(model, str(ident).removeprefix('T'), country, role)
    display = _author_display(str(model.get('author') or '').strip())
    if display:
        old, short = display
        number, _, tail = stem.partition('_')
        if tail.startswith(old) and re.fullmatch(r'[A-Z]+\d+', number):
            return number + '_' + short + tail[len(old):]
    return stem


def label_language(options, language):
    choice=(options or {}).get('name_language','auto')
    return choice if choice in ('en','zh') else language


DEFAULT_NAME_FORMAT='[{year}] {name}'
TOKEN=re.compile(r'\{([^{}]*)\}')
FIELDS={'author','country','year','name'}


def upgrade_name_templates(project):
    # Convert only the persisted legacy syntax. Newly typed [year] is plain text.
    if project.get('name_template_version',1)>=2:return
    def upgrade(value,allowed):
        if not isinstance(value,str):return value
        return re.sub(r'\[(\w+)\]',lambda m:'[{'+m[1]+'}]' if m[1] in allowed else m[0],value)
    options=project.get('model_import') or {}
    if 'name_format' in options:options['name_format']=upgrade(options['name_format'],FIELDS)
    titles=project.get('interface_name_formats')
    if isinstance(titles,dict):
        for field in titles:titles[field]=upgrade(titles[field],{'role','year'})
    project['name_template_version']=2


def check_name_format(template):
    if not isinstance(template,str) or len(template)>160 or re.search(r'[\x00-\x1f"\\]',template):
        raise ValueError('名称格式最多 160 个字符，不支持双引号、反斜杠或控制字符')
    if re.search(r'[{}]',TOKEN.sub('',template)):
        raise ValueError('名称格式的括号未配对')
    for match in TOKEN.finditer(template):
        if match[1] not in FIELDS:
            raise ValueError('未知名称字段 '+match[0])
    return template

def localized_name(model, country, language='zh', *, year=None, options=None):
    settings=options or {}
    language=label_language(settings,language)
    name=model.get('name_'+language) or model.get('name_en') or model.get('name_zh') or ''
    values={'author':str(model.get('author') or 'GEO').strip(), 'country':country, 'year':year,'name':str(name).strip()}
    template=check_name_format(settings.get('name_format',DEFAULT_NAME_FORMAT))
    def substitute(match):
        value=values[match[1]]
        if not value:return ''
        return str(value)
    rendered=TOKEN.sub(substitute,template)
    if '{name}' not in template:
        rendered=rendered.rstrip()+' '+values['name']
    return rendered.strip()


def model_labels(state, numbers):
    families = {f['family_uid']: f for f in state['families']}
    countries = {c['country_uid']: c for c in state['countries']}
    routes = {r['route_uid']: r for r in state['routes']}
    options=state['project'].get('model_import') or {}
    schedule={}
    if options.get('host_kind')=='utt' and state['project'].get('utt_assignment_version')==2:
        from hio4_tier_plan import project_plan
        schedule=project_plan(state)
    result = {}
    for model in state['models']:
        family = families.get(model['family_uid'], {})
        country = countries.get(family.get('country_uid'), {}).get('source_tag', '')
        route = routes.get(model.get('route_uid'), {})
        ident = numbers.get(model['model_uid'])
        stem = ''
        role = model.get('source_route_role', 'MBT') if route.get('adapter') == 'land_air_72' else (route.get('role') or route.get('code') or route.get('archetype'))
        if ident and country and role and model.get('symbol_slug'):
            stem = semantic_stem(model, model.get('technical_ident') or ident, country, role)
        country=model.get('recipient_tag') or country
        tier=schedule.get((model['model_uid'],country,route.get('archetype')), {})
        result[model['model_uid']] = {'display': localized_name(model, country or '未设置国家',
            year=tier.get('year') or model.get('first_service_year') or family.get('first_service_year'), options=state['project'].get('model_import')),
            'display_en': localized_name(model, country or 'No country', language='en',
            year=tier.get('year') or model.get('first_service_year') or family.get('first_service_year'), options=state['project'].get('model_import')),
            'standard': stem, 'pool_name': route.get('kind') == 'direct_pool'}
    return result
