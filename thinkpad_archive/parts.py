"""Validate the optional source-scoped parts index without any network access."""
import re
from urllib.parse import urlsplit

from .validation import fields, identifier, load_json, require, string_list, text, unique, url

SOURCE_KINDS = ('pdf', 'html', 'certification', 'snapshot', 'firmware', 'specimen', 'option', 'accessory')
CATEGORIES = ('adapter', 'battery', 'board', 'cable', 'camera', 'chassis', 'cpu', 'display',
              'fan', 'input', 'keyboard', 'memory', 'networking', 'recovery', 'storage', 'other')
PART_CODE = re.compile(r'(?=[A-Z0-9]*[A-Z])(?=[A-Z0-9]*[0-9])[A-Z0-9]{7}(?:[A-Z0-9]{3})?\Z')
MACHINE_TYPE = re.compile(r'[A-Z0-9]{4}\Z')


def machine_type(value):
    require(type(value) is str and MACHINE_TYPE.fullmatch(value) is not None, 'Invalid parts machine type')


def part_group(code):
    """Stable static shard: keep the archive bounded without losing a native FRU permalink."""
    return 'parts/' + code[:3] + '.html'


def _scope_links(links):
    require(type(links) is list and len(links) <= 16, 'Invalid parts scope references')
    string_list(links, url)
    require(all(len(value) <= 400 for value in links), 'Invalid parts scope reference')


def _index_replacements(rows, by_code):
    require(type(rows) is list and len(rows) <= 30000, 'Invalid replacement list')
    outgoing, incoming, seen = {}, {}, set()
    for row in rows:
        extras = [key for key in ('detail', 'kind', 'scope_urls') if isinstance(row, dict) and key in row]
        fields(row, ' '.join(['from to types title url', *extras]))
        start, end = row['from'], row['to']
        require(all(type(code) is str and PART_CODE.fullmatch(code) for code in (start, end))
                and (start in by_code or end in by_code) and start != end, 'Invalid substitution endpoints')
        kind = row.get('kind', 'replacement')
        require(kind in ('replacement', 'equivalent', 'kit'), 'Invalid substitution kind')
        require(type(row['types']) is list and len(row['types']) <= 32, 'Invalid substitution machine types')
        string_list(row['types'], machine_type)
        require(len(text(row['title'])) <= 160 and len(url(row['url'])) <= 400, 'Invalid substitution reference')
        _scope_links(row.get('scope_urls', []))
        if 'detail' in row:
            _part_detail(row['detail'], limit=280)
        key = (kind, start, end, tuple(sorted(row['types'])), row['url'])
        require(key not in seen, 'Duplicate replacement reference')
        seen.add(key)
        if start in by_code:
            outgoing.setdefault(start, []).append(row)
        if end in by_code:
            incoming.setdefault(end, []).append(row)
    return outgoing, incoming


def _part_detail(detail, *, limit=200):
    fields(detail, 'en es')
    for value in detail.values():
        require(len(text(value)) <= limit, 'Invalid part detail')


def load_parts(path, models):
    """Keep code identities separate from the individual evidence rows."""
    if not (path.exists() or path.is_symlink()):
        return None
    payload = load_json(path)
    fields(payload, 'schema_version sources parts' + (' replacements' if type(payload) is dict and 'replacements' in payload else ''))
    require(type(payload['schema_version']) is int and payload['schema_version'] == 1, 'Invalid parts schema version')
    sources, rows = payload['sources'], payload['parts']
    require(type(sources) is list and len(sources) <= 1000, 'Invalid parts source list')
    require(type(rows) is list and len(rows) <= 120000, 'Invalid parts row list')
    names = {model['id']: model['name'] for model in models}
    for source in sources:
        kind = source.get('kind', 'pdf') if type(source) is dict else None
        require(kind in SOURCE_KINDS, 'Unknown parts source kind')
        keys = 'id model types title url'
        if 'kind' in source:
            keys += ' kind'
        if kind == 'pdf':
            keys += ' pages'
        fields(source, keys)
        identifier(source['id'])
        require(identifier(source['model']) in names, 'Unknown model in parts source')
        string_list(source['types'], machine_type)
        require(0 < len(source['types']) <= 32, 'Parts source needs documented machine types')
        require(len(text(source['title'])) <= 160, 'Invalid parts source title')
        link = urlsplit(url(source['url']))
        require(len(source['url']) <= 400, 'Invalid parts source URL length')
        if kind == 'pdf':
            require(not link.fragment and not link.query and link.path.lower().endswith('.pdf')
                    and len(source['url']) <= 320, 'Parts source must link an unfragmented PDF')
            require(type(source['pages']) is int and 1 <= source['pages'] <= 9999, 'Invalid source page count')
        else:
            require(not link.path.lower().endswith('.pdf'), 'PDF sources require page evidence')
    unique(sources)
    by_source = {source['id']: source for source in sources}
    by_code, by_model, seen, used_sources = {}, {}, set(), set()
    for row in rows:
        require(type(row) is dict, 'Invalid part row')
        source_id = identifier(row.get('source'))
        require(source_id in by_source, 'Unknown part source')
        source = by_source[source_id]
        keys = 'code category source' + (' page' if 'pages' in source else '')
        extras = [key for key in ('detail', 'scope_urls') if key in row]
        fields(row, ' '.join([keys, *extras]))
        kind = source.get('kind', 'pdf')
        code = row['code']
        require(type(code) is str and PART_CODE.fullmatch(code) is not None, 'Invalid part code')
        require(row['category'] in CATEGORIES, 'Invalid part category')
        if kind in ('certification', 'firmware'):
            require(row['category'] == 'battery', 'Expected battery evidence')
        if kind == 'accessory':
            require(row['category'] in ('input', 'adapter', 'battery') and bool(row.get('scope_urls')),
                    'External accessory needs exact compatibility scope')
        if kind in ('specimen', 'option'):
            require(bool(row.get('scope_urls')), 'Parts evidence needs a separate scope reference')
        if 'scope_urls' in row:
            _scope_links(row['scope_urls'])
        if 'pages' in source:
            require(type(row['page']) is int and 1 <= row['page'] <= source['pages'], 'Part page outside source')
        if 'detail' in row:
            _part_detail(row['detail'])
        require((source_id, code) not in seen, 'Duplicate part and source')
        seen.add((source_id, code))
        used_sources.add(source_id)
        by_code.setdefault(code, []).append(row)
        by_model.setdefault(source['model'], set()).add(code)
    require(used_sources == set(by_source), 'Parts sources must have indexed rows')
    outgoing, incoming = _index_replacements(payload.get('replacements', []), by_code)
    if not rows:
        return None
    groups = {}
    for code in sorted(by_code):
        groups.setdefault(part_group(code), []).append(code)
    return {'sources': by_source, 'by_code': by_code, 'by_model': by_model,
            'names': {model_id: names[model_id] for model_id in by_model},
            'groups': groups, 'replacements': outgoing, 'replaces': incoming}
