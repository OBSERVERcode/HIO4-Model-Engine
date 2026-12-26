"""Export saved designer line art after resource isolation, inside the staging tree."""
import base64
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import json
import re
import struct
import zlib

from hio4_host_profiles import host
from hio4_source_scan import fields, parse, scalar
from host_art import main_image_slots
from native_fields import roots

WIDTH, HEIGHT = 508, 248
_automatic = ContextVar('automatic_blueprints', default=None)


@contextmanager
def use_blueprints(images):
    # None for checks, a request-local mapping for actual Mod output.
    if images is not None and not isinstance(images,dict):
        raise ValueError('自动蓝图数据无效')
    token = _automatic.set(images)
    try:
        yield
    finally:
        _automatic.reset(token)


def line_dds(encoded):
    if not isinstance(encoded, str) or len(encoded)>170000:
        raise ValueError('蓝图数据无效')
    count = WIDTH*HEIGHT
    try:
        decoder = zlib.decompressobj()
        alpha = decoder.decompress(base64.b64decode(encoded,validate=True), count+1)
    except (ValueError,zlib.error) as exc:
        raise ValueError('蓝图解码失败') from exc
    if len(alpha)!=count or not decoder.eof or decoder.unused_data or not any(alpha):
        raise ValueError('蓝图应为 508 × 248 非空线稿')
    header = [0]*32
    header[:6] = [0x20534444,124,0x100f,HEIGHT,WIDTH,WIDTH*4]
    header[19:28] = [32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000]
    pixels = bytearray(4*count)
    white = alpha.translate(b'\0'+b'\xff'*255)
    pixels[0::4] = pixels[1::4] = pixels[2::4] = white
    pixels[3::4] = alpha
    return struct.pack('<32I',*header)+pixels


def layouts(project, categories):
    """Keep the full host layout, including equipment modules and sibling windows."""
    found = {}
    seen = set()
    for _,root in roots(project):
        for folder in ('interface/replace','interface'):
            for category in sorted(categories):
                directory = root/folder/'equipmentdesigner'/category
                for path in sorted(directory.glob('*.gui')):
                    rel = path.relative_to(root).as_posix()
                    if rel.lower() in seen or not path.resolve().is_relative_to(root.resolve()):
                        continue
                    seen.add(rel.lower())
                    try:
                        # Keep BOM, CRLF, comments, siblings and all non-image fields intact.
                        text = path.read_bytes().decode('utf8')
                        nodes = parse(' '+text[1:] if text.startswith('\ufeff') else text,spans=True)
                    except (ValueError,OSError,RecursionError):
                        continue
                    for group in fields(nodes,'guiTypes'):
                        if not isinstance(group,list):continue
                        for window in group:
                            if (window['key'] or '').lower()!='containerwindowtype':continue
                            body = window['value']
                            if not isinstance(body,list):continue
                            name = (scalar(body,'name') or '').lower()
                            if not name.startswith('equipment_designer_'):continue
                            for icon in main_image_slots(body):
                                sprite = next((n for n in icon if (n['key'] or '').lower()=='spritetype' and isinstance(n['value'],str)),None)
                                if sprite:
                                    found.setdefault((category,name.removeprefix("equipment_designer_")),(rel,text,window,sprite))
    return found


def category(role):
    if 'chassis' in role:return 'tanks'
    if 'airframe' in role:return 'planes'
    if 'ship_hull' in role:return 'ships'
    if 'helicopter' in role:return 'helicopter'
    return None


def selected_sources(project,bindings,country=None):
    profile = host(project)
    selected = {}
    for row in bindings:
        eq = row['equipment']
        uid = row.get('model_uid') or row['uid']
        for tag in ([country] if country else row.get('blueprint_tags',[])):
            cfg = project.get('interface_configs',{}).get(f'{profile}/{tag}/{eq}',{})
            mode = cfg.get('blueprintPicture')
            if mode=='high-model':
                art = cfg.get('highBlueprint') or {}
                if art.get('uid')!=uid:continue
                role,alpha = art.get('role',''),art.get('alpha')
            elif mode=='model-contour' and cfg.get('contourModel')==uid:
                role,alpha = row.get('role') or eq,None
            else:continue
            if (not re.fullmatch('[A-Za-z0-9]{3}',tag) or not re.fullmatch('[A-Za-z0-9_]+',eq)
                    or not re.fullmatch('[A-Za-z0-9_]+',role)):
                raise ValueError('蓝图装备定位无效')
            selected[tag,eq] = (uid,role,mode,alpha)
    return selected


def artwork_plan(project,icons,bindings,country=None):
    jobs = [dict(key=tag+'/'+eq,uid=uid,role=role)
            for (tag,eq),(uid,role,mode,_) in sorted(selected_sources(project,bindings,country).items())
            if mode=='model-contour']
    return dict(icons=icons,blueprints=jobs)


def export_blueprints(stage,mod,project,bindings,summary,country=None):
    automatic = _automatic.get()
    selected = selected_sources(project,bindings,country)
    if automatic is None:
        selected = {k:v for k,v in selected.items() if v[2]!='model-contour'}
    if not selected:return
    available = layouts(project,{category(r) for _,r,_,_ in selected.values()}-{None})
    from owned_assets import namespace
    from semantic_assets import Names, clean
    prefix = namespace({'file_prefix':'HIO4',**project})
    names_used = Names()
    patches,files,used,report = {},{},{},[]
    sprites = []
    for (tag,eq),(uid,role,mode,encoded) in sorted(selected.items()):
        if mode=='model-contour':
            encoded = automatic.get(tag+'/'+eq)
            if not encoded:raise ValueError(f'{tag} {eq} 缺少指定的自动线框，请在 Pro 重新导出')
        data = line_dds(encoded)
        kind = category(role)
        names = dict.fromkeys([eq.lower(),role.lower(),re.sub(r'_\d+$','',eq.lower())])
        suffix = '_'+tag.lower()
        match = next((k for n in names for k in (n+suffix,n) if (kind,k) in available),None)
        token = names_used.take(clean(tag+'_'+eq),head=prefix+'_blueprint_',budget=59)
        path = 'gfx/interface/equipmentdesigner/'+prefix+'/'+token+'.dds'
        sprite = 'GFX_'+token
        window_name = None
        if match:
            rel,text,window,field = available[kind,match]
            shared = not match.endswith(suffix)
            target = match+suffix if shared else match
            window_name = 'equipment_designer_'+target
            if window_name in used:
                previous,previous_path = used[window_name]
                if data!=files[previous_path]:
                    raise ValueError(f'{tag} 的 {previous} 和 {eq} 共用蓝图窗口，请只在一个档位指定主图')
                continue
            used[window_name] = (eq,path)
            if shared:
                # Specialize a generic layout for this tag without replacing other countries.
                title = next(n for n in window['value'] if (n['key'] or '').lower()=='name')
                start = window['start']
                block = window['code']
                for node,value in sorted([(title,window_name),(field,sprite)],key=lambda p:-p[0]['start']):
                    block = block[:node['value_start']-start]+'"'+value+'"'+block[node['end']-start:]
                dest = 'interface/equipmentdesigner/'+kind+'/'+token+'.gui'
                files[dest] = ('guiTypes = {\n'+block+'\n}\n').encode()
            else:
                # A country-specific window may share its old texture with a different chassis.
                edits = patches.setdefault(rel,(text,[]))[1]
                edits.append((field['value_start'],field['end'],'"'+sprite+'"'))
        else:
            message = f'{tag} {eq} 缺少设计器主图窗口，已输出蓝图 DDS，未自动绑定。'
            warnings = summary.setdefault('warnings',[])
            if message not in warnings:warnings.append(message)
        files[path] = data
        sprites.append(f'\tspriteType = {{ name = "{sprite}" texturefile = "{path}" }}')
        report.append(dict(country=tag,equipment=eq,model_uid=uid,source=mode,window=window_name,sprite=sprite,texture=path))
    for rel,(text,edits) in patches.items():
        for start,end,value in sorted(edits,reverse=True):
            text = text[:start]+value+text[end:]
        files[rel] = text.encode()
    files['interface/'+prefix+'_blueprints.gfx'] = ('spriteTypes = {\n'+'\n'.join(sprites)+'\n}\n').encode()
    manifest_path = stage/'resource_manifest.json'
    manifest = json.loads(manifest_path.read_text('utf8')) if manifest_path.is_file() else None
    for rel,data in files.items():
        dest = mod/rel
        if dest.exists() or not dest.resolve().is_relative_to(mod.resolve()):
            raise ValueError('蓝图资源路径冲突 '+rel)
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
        if manifest is not None:manifest[rel]=sha256(data).hexdigest()
    if manifest is not None:
        manifest_path.write_text(json.dumps(manifest,indent=2),'utf8')
        if 'assets' in summary:summary['assets']['files']=len(manifest)
    (stage/'blueprints.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    summary['blueprints']=len(report)
