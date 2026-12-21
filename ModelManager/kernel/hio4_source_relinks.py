"""Source registration evidence stored in catalog records, including legacy projects."""
import hashlib

from hio4_source_scan import parse, scalar


VARIANT_EFFECTS = ('create_equipment_variant', 'set_equipment_variant')
MAP_EVIDENCE = {'unit.sprite', 'equipment.sprite'}


def fingerprint(text):
    return hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest()


def host_mod_name(source):
    descriptor = source / 'descriptor.mod'
    if not descriptor.is_file():
        return None
    return scalar(parse(descriptor.read_text('utf-8-sig')), 'name')


def source_links(memberships, definition, entity):
    links = [{**item['site'], 'kind': item.get('kind', 'graphic_db.models'),
              'file': item['file'], 'country': item.get('country')}
             for item in memberships if item.get('site')]
    if definition:
        node = definition['node']
        links.append(dict(kind='map_entity', file=definition['relative'], line=node['line'], token=entity,
                          block_sha256=fingerprint(node['code']),
                          uses=[{key: item[key] for key in ('country', 'sprite', 'file', 'line', 'unit') if key in item}
                                for item in memberships if item.get('kind') in MAP_EVIDENCE]))
    return links
