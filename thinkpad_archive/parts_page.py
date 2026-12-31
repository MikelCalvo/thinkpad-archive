"""Static, bilingual parts pages. Each model association keeps its own evidence."""
from collections import Counter, defaultdict

from .parts import CATEGORIES, SOURCE_KINDS, part_group


def _part_url(lang, code):
    return lang + '/' + part_group(code) + '#fru-' + code


def _model_url(lang, model):
    return lang + '/models/' + model + '.html#parts'


def _replacement_rows(renderer, current, lang, rows, direction, e):
    t, data = renderer.locales[lang], renderer.parts
    sections = []
    side = 'out' if direction == 'to' else 'in'
    for kind in ('replacement', 'kit', 'equivalent'):
        ordered = sorted((r for r in rows if r.get('kind', 'replacement') == kind),
                         key=lambda r: (r[direction], r['types'], r['url']))
        items = []
        for row in ordered:
            code = row[direction]
            ref = (renderer.link(current, _part_url(lang, code), code) if code in data['by_code']
                   else '<code>' + e(code) + '</code>')
            scope = t['parts_list_types'] + ': ' + ', '.join(row['types']) if row['types'] else t['part_replacement_scope']
            detail = row.get('detail')
            items.append('<li><strong class="part-code">' + ref + '</strong><span class="part-type">' + e(scope)
                         + '</span>' + ('<p>' + e(detail[lang]) + '</p>' if detail else '')
                         + renderer.remote(row['url'], row['title'])
                         + ''.join(' · ' + renderer.remote(link, t['part_scope_source'].format(number=i))
                                   for i, link in enumerate(row.get('scope_urls', ()), 1) if link != row['url']) + '</li>')
        if items:
            sections.append('<section class="part-' + kind + '-' + side + '"><h3>' + e(t['part_' + kind + '_' + side])
                            + '</h3><ul>' + ''.join(items) + '</ul></section>')
    return ''.join(sections)


def render_part_group(renderer, current, lang, codes, e):
    t, data = renderer.locales[lang], renderer.parts
    names, sources, by_code = data['names'], data['sources'], data['by_code']
    index = lang + '/parts.html'
    cards = []
    for code in codes:
        heading = 'fru-' + code
        rows = sorted(by_code[code], key=lambda r: (names[sources[r['source']]['model']].casefold(), r['source']))
        entries = []
        for row in rows:
            source = sources[row['source']]
            model = source['model']
            detail = row.get('detail')
            if 'page' in row:
                href = source['url'] + '#page=' + str(row['page'])
                label = source['title'] + ' · ' + t['parts_pdf_page'].format(page=row['page'])
            else:
                href = source['url']
                label = t['parts_source_' + source['kind']] + ' · ' + source['title']
            entries.append('<li>' + renderer.link(current, _model_url(lang, model), names[model], **{'class': 'part-model'})
                           + ' <span class="part-category">' + e(t['parts_cat_' + row['category']]) + '</span>'
                           + ('<p class="part-description">' + e(detail[lang]) + '</p>' if detail else '')
                           + '<p class="part-type">' + e(t['parts_list_types']) + ': ' + e(', '.join(source['types'])) + '</p>'
                           + renderer.remote(href, label)
                           + ''.join(' · ' + renderer.remote(link, t['part_scope_source'].format(number=i))
                                     for i, link in enumerate(row.get('scope_urls', ()), 1) if link != href)
                           + '</li>')
        outgoing = _replacement_rows(renderer, current, lang, data['replacements'].get(code, ()), 'to', e)
        incoming = _replacement_rows(renderer, current, lang, data['replaces'].get(code, ()), 'from', e)
        back = renderer.link(current, index + '?q=' + code + '#' + heading, '← ' + t['part_back'],
                             **{'class': 'part-back'})
        cards.append('<article class="part-record" id="' + heading + '" aria-labelledby="' + heading + '-heading">'
                     + back + '<h2 class="part-code" id="' + heading + '-heading"><span>FRU</span> ' + e(code) + '</h2>'
                     + outgoing + incoming + '<section><h3>' + e(t['part_models']) + '</h3><ul class="part-sources">'
                     + ''.join(entries) + '</ul></section>'
                     + ('' if outgoing else '<p class="part-empty-replacements">' + e(t['part_no_replacements']) + '</p>')
                     + '<p class="parts-caveat">' + e(t['parts_model_note']) + '</p></article>')
    title = t['part_details'] + ' · ' + codes[0][:3]
    body = ('<section class="part-detail-page"><div class="part-group-heading">'
            + renderer.link(current, index, '← ' + t['part_back'], **{'class': 'part-back'})
            + '<h1>' + e(title) + '</h1></div>' + ''.join(cards) + '</section>')
    return renderer.page(current, lang, title, body, kind='part-detail')


def strongest_evidence(sources):
    """Bucket a model once, distinguishing PDF evidence from sparse web and archive listings."""
    kinds = defaultdict(set)
    for source in sources:
        kinds[source['model']].add(source.get('kind', 'pdf'))
    return {model: next(kind for kind in SOURCE_KINDS if kind in observed)
            for model, observed in kinds.items()}


def render_parts(renderer, current, lang, escape):
    t, data = renderer.locales[lang], renderer.parts
    e = escape
    names, sources, by_code = data['names'], data['sources'], data['by_code']
    by_model = sorted(names, key=lambda key: (names[key].casefold(), key))
    primary = strongest_evidence(sources.values())
    other_accessory_models = {sources[row['source']]['model']
                              for rows in by_code.values() for row in rows
                              if row['category'] != 'adapter' and sources[row['source']].get('kind') == 'accessory'}
    covered_by = Counter('adapter-only' if kind == 'accessory' and model not in other_accessory_models else kind
                         for model, kind in primary.items())
    total_models = len(renderer.data['models'])
    breakdown = ['<ul id="parts-coverage-breakdown">']
    for kind in (*SOURCE_KINDS, 'adapter-only'):
        if covered_by[kind]:
            label = t['parts_coverage_' + kind.replace('-', '_')]
            breakdown.append('<li data-evidence-kind="' + kind + '">' + e(label.format(count=covered_by[kind])) + '</li>')
    missing = sorted((m for m in renderer.data['models'] if m['id'] not in names),
                     key=lambda m: (m['name'].casefold(), m['id']))
    if missing:
        breakdown.append('<li data-evidence-kind="missing">' + e(t['parts_coverage_missing'].format(count=len(missing))) + '</li>')
    breakdown.append('</ul>')
    if missing:
        breakdown.extend(['<details id="parts-unindexed"><summary>' + e(t['parts_coverage_view_missing']) + '</summary><ul>',
                          *(('<li>' + renderer.link(current, _model_url(lang, m['id']), m['name']) + '</li>') for m in missing),
                          '</ul></details>'])
    categories = {row['category'] for rows in by_code.values() for row in rows}
    controls = (
        '<div class="parts-controls" role="search" id="parts-controls" hidden>'
        '<div class="parts-query"><label for="parts-search">' + e(t['parts_search']) + '</label>'
        '<input type="search" id="parts-search" maxlength="32" spellcheck="false" autocomplete="off"'
        ' autocapitalize="characters" placeholder="' + e(t['parts_example']) + '"></div>'
        '<div class="parts-filters"><div><label for="parts-model">' + e(t['model']) + '</label>'
        '<select id="parts-model"><option value="">' + e(t['parts_all_models']) + '</option>'
        + ''.join('<option value="' + e(model) + '">' + e(names[model]) + '</option>' for model in by_model)
        + '</select></div><div><label for="parts-category">' + e(t['parts_filter_category']) + '</label>'
        '<select id="parts-category"><option value="">' + e(t['parts_all_categories']) + '</option>'
        + ''.join('<option value="' + e(key) + '">' + e(t['parts_cat_' + key]) + '</option>'
                  for key in CATEGORIES if key in categories)
        + '</select></div></div></div>'
    )
    body = ('<section class="parts-page" aria-labelledby="parts-title"><h1 id="parts-title">' + e(t['parts']) + '</h1>'
            + controls + '<noscript><p class="small">' + e(t['parts_no_script']) + '</p></noscript>'
            '<section aria-labelledby="parts-results-title"><h2 id="parts-results-title" class="visually-hidden">'
            + e(t['parts_results']) + '</h2><div class="parts-toolbar"><p id="parts-count" role="status" data-format="'
            + e(t['parts_count']) + '" data-partial="' + e(t['parts_count_partial']) + '">'
            + e(t['parts_count'].format(count=f'{len(by_code):,}'.replace(',', '.' if lang == 'es' else ',')))
            + '</p><details class="parts-coverage"><summary>' + e(t['parts_coverage'].format(count=len(names), total=total_models)) + '</summary>'
            '<p class="parts-caveat">' + e(t['parts_caveat']) + '</p>' + ''.join(breakdown) + '<ul>'
            + ''.join('<li>' + renderer.link(current, lang + '/models/' + model + '.html#parts', names[model]) + '</li>' for model in by_model)
            + '</ul></details><button type="button" id="parts-reset" hidden>' + e(t['parts_clear']) + '</button></div>'
            '<p id="parts-empty" hidden>' + e(t['parts_empty']) + '</p><ul class="parts-index" id="parts-index">')
    cards = []
    for code, rows in sorted(by_code.items()):
        pairs = sorted({(sources[row['source']]['model'], row['category']) for row in rows},
                       key=lambda pair: (names[pair[0]].casefold(), pair))
        pair_data = ' '.join(model + ':' + category for model, category in pairs)
        models = ', '.join(dict.fromkeys(names[model] for model, _ in pairs))
        categories = ', '.join(t['parts_cat_' + key] for key in CATEGORIES if any(r['category'] == key for r in rows))
        href = renderer.href(current, _part_url(lang, code))
        link = ('<a href="' + e(href) + '" class="part-code">' + e(code) + ' <span class="part-open">'
                + e(t['part_open']) + ' <span aria-hidden="true">→</span></span></a>')
        cards.append('<li id="fru-' + code + '" data-part-code="' + code + '" data-part-pairs="' + e(pair_data)
                     + '"><h3>' + link + '</h3><p class="part-summary">' + e(categories)
                     + '</p><p class="part-summary-models">' + e(models) + '</p></li>')
    end = ('</ul><button type="button" id="parts-more" aria-controls="parts-index" hidden>'
           + e(t['parts_more']) + '</button></section></section>')
    return renderer.page(current, lang, t['parts'], body + ''.join(cards) + end, kind='parts')


def model_parts(renderer, current, lang, model, escape):
    t, data = renderer.locales[lang], renderer.parts
    if not data:
        return ''
    e = escape
    model_id = model['id']
    codes = data['by_model'].get(model_id)
    heading = '<section id="parts" class="model-parts"><h2>' + e(t['parts']) + '</h2>'
    if not codes:
        return heading + '<p>' + e(t['parts_model_empty']) + '</p></section>'
    link = renderer.link(current, lang + '/parts.html?model=' + model_id,
                         t['parts_model_link'].format(count=len(codes)))
    model_sources = [source for source in data['sources'].values() if source['model'] == model_id]
    references = (renderer.remote(source['url'],
                                  (t['parts_source_' + source['kind']] + ' · '
                                   if source.get('kind') not in (None, 'pdf', 'html', 'snapshot') else '')
                                  + source['title']) for source in model_sources)
    external_only = all(source.get('kind') == 'accessory' for source in model_sources)
    note = t['parts_model_external_only'] if external_only else t['parts_model_note']
    return (heading + '<p>' + link + '</p><p class="small">' + e(note) + '</p>'
            + '<p class="small">' + ' · '.join(references) + '</p></section>')
