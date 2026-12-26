"""Catalog display spelling. Never rewrite asset IDs, source evidence or technical symbols."""
import re
from collections import defaultdict

# Preserve conventional closed forms (M113A3, M1A2, C1, FV432, etc.).
DASHED = "E F A B J T CF CL F/A AH CH SH UH AV IL Mi MiG Su Tu Yak Ka AMX ASU AS BM BMD BMP BRDM BTR BOV BVP BWP MBT MIM OF PT STB VCC ZSU".split()
PREFIX = {x.upper():x for x in DASHED}
SEPARATOR = r'[\s‐‑‒–—−-]+'
CODE = re.compile(r'(?<![A-Za-z0-9_/])('+'|'.join(map(re.escape,sorted(DASHED,key=len,reverse=True)))+r')'+r'(?:'+SEPARATOR+r')?(\d+)',re.I)
SERIES = re.compile(r'^([A-Za-z/]+-?\d+)(?:[A-Za-z][A-Za-z0-9]*)?\b')
E_GROUP = re.compile(r'^(?:(?:Flakpanzer|Jagdpanzer|Panzerhaubitze) )?(E-(?:10|50|75))\b(?: (?:Woodland|Camouflage|Standardpanzer|Flakpanzer|Jagdpanzer|Panzerhaubitze|Light Tank|Tank Destroyer|Self Propelled GUN|Anti Aircraft))*$',re.I)

def spelling(text):
    if not text:return text
    def sub(match):
        prefix=PREFIX[match[1].upper()]
        if prefix=='E' and match[2] not in ('10','50','75'):return match[0]
        # National and pre-1962 naval designations have their own punctuation.
        tail=text[match.start():]
        if re.match(r'(?:B1(?= Centauro| bis|[ “]半人马)|A(?:9|10)(?= ?巡洋坦克)|A13(?= Mk (?:Ⅰ|Ⅱ|II?\b))|A109(?=CM)|A129(?![0-9])|F9(?=F)|F2(?=H)|SU-122(?=-54))',tail):
            return match[0]
        # Keep the closed helicopter designations used by the reviewed catalog.
        if match[0] in ('AS565','T129'):return match[0]
        if match.start() and prefix not in ('E','Mi','MiG','Su') and not re.search('[‐‑‒–—−-]',match[0]):return match[0]
        return prefix+'-'+match[2]
    return CODE.sub(sub,text)

def series(text):
    text=spelling(text).strip()
    match=E_GROUP.fullmatch(text)
    if match:return match[1]
    return text

def designation_first(text, english=''):
    """Only move an identifiable model code. Leave suffixes like Mk 5 in place."""
    if not text or not re.match(r'^[\u3400-\u9fff]',text):return text
    # Prefer the code at the start of the corresponding English label.
    first=(english or '').split()
    for match in re.finditer(r'(?<=\s)([A-Za-z]+(?:/[A-Za-z]+)?-?\d+[A-Za-z0-9-]*)(?=\s|$)',text):
        code=match[1]
        if not ((first and first[0].casefold()==code.casefold()) or
                (not first and re.fullmatch(r'(?:M\d+[A-Za-z0-9]*|[A-Za-z]+-\d+[A-Za-z0-9-]*)',code))):
            continue
        return ' '.join(filter(None,[code,text[:match.start()].strip(),text[match.end():].strip()]))
    return text

def normalize_labels(state):
    labels=defaultdict(set)
    for row in [*state.get('families',[]),*state.get('models',[])]:
        old=row.get('name_en')
        for field in ('name_en','name_zh','series_family_label','variant_suffix','variant_suffix_zh'):
            if row.get(field):row[field]=spelling(row[field])
        if row.get('name_zh'):
            row['name_zh']=designation_first(row['name_zh'],row.get('name_en'))
        if row.get('linked_names'):
            row['linked_names']={k:spelling(v) for k,v in row['linked_names'].items()}
        if old and row.get('registration_record') and old!=row['name_en']:
            row.setdefault('registration_sort_name',old)
        title=row.get('series_name')
        if row.get('manual_series') and title:continue
        if old=='B1 Centauro':title='B1 Centauro'
        if title:
            row['series_name']=series(title)
        elif row.get('is_base') or 'model_uid' not in row:
            candidate=row.get('name_en') or row.get('name_zh') or ''
            code=SERIES.match(candidate)
            if code:row['series_name']=code[1]
        if row.get('series_name'):
            labels[re.sub(SEPARATOR, '',row['series_name']).casefold()].add(row['series_name'])
    for row in [*state.get('families',[]),*state.get('models',[])]:
        title=row.get('series_name')
        if title and not row.get('manual_series'):
            choices=labels[re.sub(SEPARATOR, '',title).casefold()]
            if len(choices)>1:
                row['series_name']=min(choices,key=lambda s:('-' not in s,-s.count(' '),s))
    return state
