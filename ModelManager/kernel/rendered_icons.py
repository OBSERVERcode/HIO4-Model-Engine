"""Embedded model images and per-export DDS references."""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
import base64
import struct
import zlib

_images = ContextVar('rendered_icons', default=(None, None, frozenset()))


def finish_import(db, current, q):
    """Complete only the server-owned staged import against its original revision."""
    from contextlib import closing
    from pathlib import Path
    import sqlite3
    from hio4_core import load, save
    with closing(sqlite3.connect(Path(q['staged']).as_uri()+'?mode=ro',uri=True)) as staged:
        draft=load(staged)
    if (draft['project']['project_uid']!=current['project']['project_uid']
            or draft['project']['revision']!=q['revision']+1):
        raise ValueError('导入副本与当前项目不一致')
    op=q['operation']
    ids=set(q['ids'])
    images=q['icons']
    if not isinstance(images,dict) or not set(images)<=ids:
        raise ValueError('导入图标不属于本次型号')
    for model in draft['models']:
        uid=model['model_uid']
        if uid not in ids:continue
        if op in ('scene_save','physical_import'):
            model.pop('side_icon_png',None)
        if uid not in images:continue
        value=images[uid]
        prefix='data:image/png;base64,'
        if not isinstance(value,str) or not value.startswith(prefix) or len(value)>160000:
            raise ValueError('侧视图格式无效')
        png=base64.b64decode(value[len(prefix):],validate=True)
        if (not png.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR') or len(png)<45
                or struct.unpack_from('>II',png,16) not in {(173,77),(144,61),(146,54),(332,69)}
                or not png.endswith(b'IEND\xaeB\x60\x82')):
            raise ValueError('侧视图尺寸或内容无效')
        model['side_icon_png']=value
    if op=='batch_import' and isinstance(q.get('flags'),bool):
        draft['project']['icon_flags']=q['flags']
    label={'batch_import':'批量导入','saved_models':'添加现有项目数据'}.get(op,op)
    save(db,draft,label,q['revision'])



@contextmanager
def use_icons(images, policy=None, models=()):
    # The same per-card rules must run during planning and final delivery.
    # No policy means the legacy API, including its automatic fallback behavior.
    if policy not in (None,'missing','all'):
        raise ValueError('图标选项无效')
    saved = {m['model_uid'] for m in models if m.get('high_icon_png') or m.get('side_icon_png')} if policy=='missing' else set()
    token = _images.set((images, policy, saved))
    try:
        yield
    finally:
        _images.reset(token)


def read_icon(encoded):
    if not isinstance(encoded, str) or len(encoded)>140000:
        raise ValueError('渲染图标数据无效')
    try:
        decoder = zlib.decompressobj()
        data = decoder.decompress(base64.b64decode(encoded,validate=True), 100000)
        height, width = struct.unpack_from('<II', data, 12)
        if (decoder.eof and not decoder.unused_data and
                (width, height) in {(173,77),(144,61),(146,54),(332,69)} and
                len(data) == 128+width*height*4 and any(data[131::4])):
            header = [0]*32
            header[:6] = [0x20534444,124,0x100f,height,width,width*4]
            header[19:28] = [32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000]
            if data[:128] == struct.pack('<32I',*header):
                return data
    except (ValueError, zlib.error, struct.error):
        pass
    raise ValueError('装备图标渲染结果无效，请重新导出')


class IconBatch:
    def __init__(self, planning):
        self.jobs, self.images, self.decoded = {}, {}, {}
        supplied, self.policy, self.saved = _images.get()
        self.supplied = None if planning else supplied

    def select(self, card_uid, uid, fallback):
        if self.policy=='missing' and fallback and fallback!='原版' and uid not in self.saved:
            return fallback
        self.jobs[uid] = None
        if not self.supplied or uid not in self.supplied:
            return fallback
        if uid not in self.decoded:
            self.decoded[uid] = read_icon(self.supplied[uid])
        digest = sha256((card_uid+'/'+uid).encode()).hexdigest()[:24]
        path = 'gfx/interface/equipmentdesigner/mmp_auto/'+digest+'.dds'
        self.images[path] = self.decoded[uid]
        return path


def resolve_icons(pending, planning):
    batch, rows = IconBatch(planning), []
    for card, rule in pending:
        card = card.copy()
        automatic = card.pop('render_icon', False)
        mode = rule.get('mode','managed')
        if (automatic and mode in ('managed','native','icons')
                and not rule.get('icon') and (mode=='managed' or not rule.get('native_icons'))):
            path = batch.select(card['uid'], card.get('model_uid') or card['uid'], card['icon'])
            if path in batch.images:
                card.update(icon=path, icon_resource_uid=None)
        rows.append((card, rule))
    return list(batch.jobs), rows, batch.images


def write_image(patch, rel, content):
    target = patch/rel
    if target.exists():
        if target.read_bytes() != content:
            raise ValueError('自动图标路径冲突 '+rel)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
