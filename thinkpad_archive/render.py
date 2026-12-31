"""Original static HTML renderer; every text and attribute operand is escaped."""
from __future__ import annotations

from html import escape
from decimal import Decimal, ROUND_HALF_UP
from pathlib import PurePosixPath
from urllib.parse import quote, urlencode, urlsplit
import re
import posixpath
import json

from .package_filters import operating_system_groups
from .parts_page import model_parts, render_parts, render_part_group
from .social import SITE_ORIGIN, page_metadata, sharing_head
from .seo import canonical_url, structured_page


# Presentation groups do not alter source categories or model associations.
CATEGORIES = (
    ("audio", "♫", ("audio",)),
    ("graphics", "▣", ("display and video graphics", "multimedia")),
    ("network", "⇄", ("networking", "networking: lan (ethernet)", "networking: wireless lan", "networking: wireless wan")),
    ("bluetooth", "⌁", ("bluetooth and modem",)),
    ("chipset", "▦", ("chipset", "memory")),
    ("power", "ϟ", ("power management",)),
    ("input", "⌨", ("mouse and keyboard", "input")),
    ("storage", "▤", ("storage", "accessories : storage (hdd / ssd / dvd / blu-ray / usb / card reader)", "diskette drive")),
    ("optical", "◎", ("optical drive", "cd and dvd drives")),
    ("usb", "⌘", ("usb device, firewire, ieee 1394",)),
    ("security", "◇", ("security", "fingerprint reader")),
    ("camera", "◉", ("camera and card reader",)),
    ("expansion", "⊞", ("pcmcia (pc card)", "docking station and port replicator")),
    ("updates", "↻", ("windows update", "patch", "operating system installation and update")),
    ("utilities", "⚙", ("thinkvantage technology", "software and utility", "software and utilities", "utility", "enterprise management", "software installation/configuration", "preloaded software", "data migration", "installation and user guide")),
    ("recovery", "↶", ("recovery",)),
    ("diagnostics", "+", ("diagnostic",)),
    ("bios", "▧", ("bios", "bios/uefi")),
    ("other", "⋯", ()),
)


def category_key(source_category):
    normalized = source_category.strip().casefold()
    return next((key for key, _, names in CATEGORIES if normalized in names), "other")


def e(value):
    return escape(str(value), quote=True)


def human_size(size, lang):
    """Decimal file-size units, at most one decimal, localized punctuation."""
    units = ('B', 'kB', 'MB', 'GB', 'TB')
    value = Decimal(size)
    unit = 0
    while value >= 1000 and unit < len(units) - 1:
        value /= 1000
        unit += 1
    text = format(value.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP), 'f').removesuffix('.0')
    return (text.replace('.', ',') if lang == 'es' else text) + ' ' + units[unit]


class Renderer:
    def __init__(self, data, locales):
        self.stats_enabled = False
        self.offline_version: str | None = None
        self.offline_sha256: str | None = None
        self.offline_bytes = 0
        self.data, self.locales = data, locales
        self.docs = {row["id"]: row for row in data["documents"]}
        self.drivers = {row["id"]: row for row in data["drivers"]}
        self.sources = {row["id"]: row for row in data["sources"]}
        self.resources = data.get('resources')
        self.parts = data.get('parts')

    @staticmethod
    def href(current, target):
        return posixpath.relpath(target, str(PurePosixPath(current).parent))

    def link(self, current, target, label, **attrs):
        extra = "".join(' ' + key + '="' + e(value) + '"' for key, value in attrs.items())
        return '<a href="' + e(self.href(current, target)) + '"' + extra + '>' + e(label) + '</a>'

    @staticmethod
    def remote(url, label):
        return '<a href="' + e(url) + '" target="_blank" rel="noopener noreferrer">' + e(label) + '</a>'

    def correction(self, lang, model):
        """Create a draft-only link from public catalogue fields, never browser state."""
        t = self.locales[lang]
        path = lang + '/models/' + model['id'] + '.html'
        body = ('### ' + t['model'] + '\n' + model['name'] + '\n\n'
                + 'ID: ' + model['id'] + '\n' + SITE_ORIGIN + '/' + path + '\n\n'
                + '### ' + t['correction_problem'] + '\n\n\n'
                + '### ' + t['correction_proposed'] + '\n\n\n'
                + '### ' + t['correction_sources'] + '\n' + t['correction_source_hint'] + '\n\n'
                + t['correction_variant_hint'] + '\n' + t['correction_privacy_hint'] + '\n')
        url = 'https://github.com/MikelCalvo/thinkpad-archive/issues/new?' + urlencode({
            'title': t['correction_issue_title'].format(model=model['name']), 'body': body,
        }, quote_via=quote)
        icon = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
                '<path d="m15 5 4 4M4 20l4-1L20 7a2.8 2.8 0 0 0-4-4L4 15Z"/></svg>')
        return ('<p class="model-correction-row"><a class="model-correction" href="' + e(url)
                + '" target="_blank" rel="noopener noreferrer" title="' + e(t['correction_title'])
                + '" aria-label="' + e(t['correction_label'] + ' (GitHub)') + '">' + icon
                + '<span>' + e(t['correction_label']) + '</span><span aria-hidden="true">↗</span></a></p>')

    def offline_control(self, current, lang):
        if self.offline_version is None:
            return ''
        t = self.locales[lang]
        name = 'thinkpad-archive-' + self.offline_version + '-offline.zip'
        icon = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
                '<path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/></svg>')
        return ('<details class="offline-picker"><summary class="icon-control" aria-label="' + e(t['offline_menu'])
                + '" title="' + e(t['offline_menu']) + '">' + icon + '</summary>'
                '<div class="offline-panel"><p class="offline-version">' + e(t['offline_version'].format(version=self.offline_version)) + '</p>'
                '<a class="offline-download" href="' + e(self.href(current, 'downloads/' + name))
                + '" download="' + e(name) + '" aria-label="' + e(t['offline_download']) + '">'
                + icon + '<span><span>' + e(t['offline_download']) + '</span> <span class="offline-size">('
                + e(human_size(self.offline_bytes, lang)) + ')</span></span></a><p>' + e(t['offline_note']) + '</p>'
                + '<div class="offline-hash-heading"><label class="offline-checksum" for="offline-hash">' + e(t['offline_checksum']) + '</label>'
                + '<button id="offline-copy" class="offline-copy icon-control" type="button" hidden'
                + ' aria-label="' + e(t['offline_copy']) + '" title="' + e(t['offline_copy']) + '"'
                + ' data-copy-label="' + e(t['offline_copy']) + '" data-copied-label="' + e(t['offline_copied']) + '"'
                + ' data-copy-failed="' + e(t['offline_copy_failed']) + '">'
                + '<svg class="copy-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/></svg>'
                + '<svg class="copy-check" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m5 12 4 4L19 6"/></svg></button></div>'
                + '<textarea id="offline-hash" class="offline-hash" rows="2" readonly spellcheck="false"'
                + ' aria-label="' + e(t['offline_checksum']) + '">' + e(self.offline_sha256) + '</textarea>'
                + '<p id="offline-copy-status" class="offline-copy-status" role="status" aria-live="polite"></p></div></details>')

    @staticmethod
    def metadata(items):
        return '<dl class="metadata">' + ''.join('<div><dt>' + e(key) + '</dt><dd>' + e(value) + '</dd></div>' for key, value in items) + '</dl>'

    def page(self, current, lang, title, body, kind="home", model_id=None, selection=None):
        t = self.locales[lang]
        nav = []
        items = [("catalogue", "index.html"), ("sources", "sources.html")]
        if self.parts:
            items.insert(1, ("parts", "parts.html"))
        for key, filename in items:
            active = {"aria-current": "page"} if key == ({"home": "catalogue", "year": "catalogue", "all": "catalogue", "part-detail": "parts"}.get(kind, kind)) else {}
            nav.append(self.link(current, lang + "/" + filename, t[key], **active))
        languages, alternates = [], []
        filename = current.split('/', 1)[1] if kind == 'part-detail' else {
            'sources': 'sources.html', 'stats': 'stats.html', 'parts': 'parts.html'}.get(kind, 'index.html')
        for code, translation in self.locales.items():
            target = self.year_target(code, selection) if kind in ('year', 'all') else (
                code + '/models/' + model_id + '.html' if model_id else code + '/' + filename)
            year_attrs = {'data-year-url':self.href(current, code + '/years/__year__.html'), 'data-all-url':self.href(current, code + '/index.html')} if kind in ('home', 'year', 'all') else {}
            languages.append(self.link(current, target, translation["language_name"], hreflang=code, lang=code, **{'data-language-choice': code}, **year_attrs, **({"aria-current": "true"} if code == lang else {})))
            alternates.append('<link rel="alternate" hreflang="' + e(code) + '" href="' + e(canonical_url(target, code, kind)) + '" data-language-target="' + e(self.href(current, target)) + '">\n')
            if code == getattr(self, 'default_language', 'en'):
                alternates.append('<link rel="alternate" hreflang="x-default" href="' + e(canonical_url(target, code, kind)) + '">\n')
        language_picker = ('<details id="language-picker" class="language-picker"><summary class="icon-control" aria-label="' + e(t['choose_language']) + '" title="' + e(t['choose_language']) + '">'
                           '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18"/></svg>'
                           '<span class="language-code" aria-hidden="true">' + e(lang.upper()) + '</span></summary>'
                           '<nav class="language-nav" aria-label="' + e(t['language']) + '">' + ''.join(languages) + '</nav></details>')
        home = '' if kind == 'home' else ('<a class="home-link" href="' + e(self.href(current, lang + '/index.html')) + '" aria-label="' + e(t['home_link']) + '" title="' + e(t['home_link']) + '">'
                    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M3 10.5 12 3l9 7.5M5.5 9v11h5v-6h3v6h5V9"/></svg></a>')
        css = self.href(current, "assets/style.css")
        script = self.href(current, "assets/search.js")
        tools = ('<div class="header-tools">' + self.offline_control(current, lang) + language_picker +
                 '<button id="theme-toggle" class="icon-control" type="button" hidden aria-label="' + e(t["theme_dark"]) + '" data-light-label="' + e(t["theme_light"]) + '" data-dark-label="' + e(t["theme_dark"]) + '">'
                 '<svg class="theme-moon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.5 13.2A8.5 8.5 0 0 1 10.8 3.5a8.5 8.5 0 1 0 9.7 9.7Z"/></svg>'
                 '<svg class="theme-sun" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg></button>'
                 '<a class="github-link icon-control" href="https://github.com/MikelCalvo/thinkpad-archive" target="_blank" rel="noopener noreferrer" aria-label="' + e(t["github_repository"]) + '" title="' + e(t["github_repository"]) + '">'
                 # Simple Icons GitHub path (CC0); attribution in sources-and-rights.md.
                 '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/></svg></a></div>')
        collect = self.stats_enabled and kind not in ('stats', 'parts', 'part-detail')
        stats_link = (' <span aria-hidden="true">·</span> <a class="footer-stats" href="' + e(self.href(current, lang + '/stats.html')) + '" aria-label="' + e('Estadísticas públicas' if lang == 'es' else 'Public statistics') + '"><span aria-hidden="true">📊</span> Stats</a>')
        extras = (('<link rel="stylesheet" href="' + e(self.href(current, 'assets/stats.css')) + '">\n<script src="' + e(self.href(current, 'assets/stats.js')) + '" defer></script>\n') if kind == 'stats' else '')
        if kind == 'parts':
            extras += '<script src="' + e(self.href(current, 'assets/parts.js')) + '" defer></script>\n'
        if collect:
            extras += '<script src="' + e(self.href(current, 'assets/analytics.js')) + '" defer></script>\n'
        connect = ' connect-src &#39;self&#39;;' if collect or kind == 'stats' else ''
        schema, schema_hash = structured_page(current, lang, title, kind, selection, t)
        page_title, _, _ = page_metadata(current, lang, title, kind, selection, t)
        noindex = kind == 'stats' or (kind == 'year' and (selection == 'unknown' or not any(selection in self.model_years(model) for model in self.data['models'])))
        robots = '<meta name="robots" content="noindex,follow">\n' if noindex else ''
        return ('<!DOCTYPE html>\n<html lang="' + e(lang) + '"' + (' data-language-entry="true"' if current == 'index.html' else '') + (' data-stats-enabled="true"' if collect else '') + '>\n<head>\n<meta charset="utf-8">\n'
                '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                '<meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; style-src &#39;self&#39;; img-src &#39;self&#39;; script-src &#39;self&#39; ' + e(schema_hash) + ';' + connect + ' base-uri &#39;none&#39;; form-action &#39;none&#39;">\n'
                '<meta name="referrer" content="no-referrer">\n<title>' + e(page_title) + '</title>\n'
                + sharing_head(current, lang, title, kind, selection, t) + robots + schema + ''.join(alternates) + '<script src="' + e(self.href(current, "assets/language.js")) + '"></script>\n'
                '<script src="' + e(self.href(current, "assets/theme.js")) + '"></script>\n'
                '<link rel="icon" type="image/svg+xml" href="' + e(self.href(current, 'favicon.svg')) + '">\n'
                '<link rel="stylesheet" href="' + e(css) + '">\n'
                + '<script src="' + e(self.href(current, "assets/ui.js")) + '" defer></script>\n'
                + ('<script src="' + e(script) + '" defer></script>\n' if kind in ("home", "year", "all") else '') + ('<script src="' + e(self.href(current, 'assets/packages.js')) + '" defer></script>\n' if kind == 'model' else '') + extras + '</head>\n<body>\n'
                '<a class="skip-link" href="#main">' + e(t["skip"]) + '</a>\n'
                '<header class="site-header"><div class="topbar">'
                '<nav class="main-nav" aria-label="' + e(t["site_name"]) + '">' + home + ''.join(nav) + '</nav>' + tools + '</div></header>\n'
                '<main id="main">' + body + '</main>\n<footer><p>' + e(t["footer"]) + '</p><p>' + e(t["created_by"]) + ' ' + self.remote('https://mikelcalvo.net/', 'Mikel Calvo') + stats_link + '</p></footer>\n</body>\n</html>\n')

    @staticmethod
    def document_kind(doc):
        title = doc['title'].casefold()
        parts = urlsplit(doc['url'])
        filename = parts.path.rsplit('/', 1)[-1].lower()
        if 'hardware maintenance manual' in title or re.search(r'\bhmm\b', title):
            return 'repair'
        if (doc['source_kind'] == 'official' and parts.hostname == 'download.lenovo.com'
                and re.search(r'(?:^|[_-])hmm(?:[_-]|\.)', filename)):
            return 'repair'
        if ('product specifications' in title or 'personal systems reference' in title
                or parts.hostname in ('psref.lenovo.com', 'psrefstuff.lenovo.com')):
            return 'specs'
        return 'other'

    def official_software(self, lang, model):
        """Use recorded support for this ID, never a reconstructed model route."""
        if self.resources is None:
            return '', ''
        t = self.locales[lang]
        support = self.resources['official_support'].get(model['id'])
        if support:
            return support, t['resource_support_software']
        matrix = model['matrix_url']
        if matrix and matrix not in self.resources['unavailable'] and urlsplit(matrix).netloc == 'download.lenovo.com':
            return matrix, t['resource_legacy_software']
        return '', ''

    def document_recovery(self, model, doc):
        if self.resources is None:
            return None, None
        return (self.resources['unavailable'].get(doc['url']),
                self.resources['alternatives'].get((model['id'], doc['id'])))

    def machine_type_references(self, lang, model):
        groups = model.get('machine_types', [])
        if not groups:
            return ''
        links = ' · '.join(self.remote(group['url'], ', '.join(group['codes'])) for group in groups)
        return '<p class="machine-type-references"><strong>' + e(self.locales[lang]['machine_types']) + ':</strong> ' + links + '</p>'

    def resource_shortcuts(self, lang, model):
        if self.resources is None:
            return ''
        t = self.locales[lang]
        groups = self.document_groups(model)
        shortcuts = []
        for kind, empty in (('repair', 'resource_no_repair'), ('specs', 'resource_no_specs')):
            docs = groups[kind]
            # Keep dead originals in Documentación, never make them primary actions.
            links = []
            for doc in docs:
                observed, alternative = self.document_recovery(model, doc)
                if alternative:
                    links.append(self.remote(alternative['url'], t['resource_archive_pdf']))
                elif not observed:
                    label = t['resource_open_pdf'] if urlsplit(doc['url']).path.lower().endswith('.pdf') else t['reference']
                    links.append(self.remote(doc['url'], label))
            if len(docs) > 1:
                action = '<a href="#model-' + kind + '">' + e(t['resource_view_' + kind]) + '</a>'
            elif links:
                action = links[0]
            elif docs:
                action = '<a href="#model-' + kind + '">' + e(t['resource_view_' + kind]) + '</a><p>' + e(t['resource_no_alternative']) + '</p>'
            else:
                action = '<p>' + e(t[empty]) + '</p>'
            shortcuts.append((t['resource_' + kind], action))
        support, label = self.official_software(lang, model)
        search = self.remote(self.support_search_url(lang), t['resource_search_support'])
        shortcuts.append((t['resource_support'], self.remote(support, label) if support else '<p>' + e(t['resource_no_support']) + '</p>' + search))
        return ('<section id="model-resources" class="model-resources" aria-labelledby="model-resources-heading">'
                '<h2 id="model-resources-heading">' + e(t['resources_heading']) + '</h2><dl>' + ''.join(
                    '<div><dt>' + e(heading) + '</dt><dd>' + action + '</dd></div>' for heading, action in shortcuts
                ) + '</dl></section>')

    @staticmethod
    def support_search_url(lang):
        return 'https://pcsupport.lenovo.com/es/es' if lang == 'es' else 'https://support.lenovo.com/us/en/'

    def software_fallback(self, lang, model, has_software):
        if self.resources is None:
            return ''
        t = self.locales[lang]
        support, label = self.official_software(lang, model)
        if not support and has_software:
            return ''
        return '<p class="software-fallback">' + self.remote(support or self.support_search_url(lang), label or t['resource_search_support']) + '</p>'

    def document_groups(self, model):
        groups = {'repair': [], 'specs': [], 'other': []}
        for key in model['document_ids']:
            doc = self.docs[key]
            groups[self.document_kind(doc)].append(doc)
        return groups

    def render_model_documents(self, current, lang, model, render, grid, empty):
        if not model['document_ids']:
            return empty
        if self.resources is None:
            return '<div class="' + grid + '">' + ''.join(render(self.docs[key], None) for key in model['document_ids']) + '</div>'
        t = self.locales[lang]
        return ''.join('<div id="model-' + kind + '" class="document-group"><h3>' + e(t[label]) + '</h3>'
                       '<div class="' + grid + '">' + ''.join(render(doc, model) for doc in docs) + '</div></div>'
                       for (kind, docs), label in zip(self.document_groups(model).items(),
                                                      ('resource_repair', 'resource_specs', 'resource_documents')) if docs)

    def document_action(self, lang, model, doc, label, *, action_class=''):
        t = self.locales[lang]
        checked, alternative = self.document_recovery(model, doc) if model else (None, None)
        primary = ''
        if not checked or alternative:
            url = alternative['url'] if alternative else doc['url']
            text = t['resource_archive_pdf'] if alternative else label
            primary = ('<a class="' + e(action_class) + '" href="' + e(url)
                       + '" target="_blank" rel="noopener noreferrer">' + e(text) + '</a>') if action_class else self.remote(url, text)
        if not checked:
            return primary
        archive_title = '<p>' + e(alternative['title']) + '</p>' if alternative else ''
        return ('<div class="document-recovery">' + primary + archive_title + '<p>' + e(t['resource_missing_date'])
                + ' <time datetime="' + e(checked) + '">' + e(checked) + '</time>. '
                + self.remote(doc['url'], t['resource_original']) + '</p>'
                + ('' if alternative else '<p>' + e(t['resource_no_alternative']) + '</p>') + '</div>')

    def document(self, current, lang, doc, model=None):
        t = self.locales[lang]
        items = [(t["source_kind"], t[doc["source_kind"]]), (t["model_hint"], doc["model_hint"] or t["not_recorded"]), (t["bytes"], doc["bytes"] if doc["bytes"] is not None else t["not_recorded"])]
        action = self.document_action(lang, model, doc, t["remote"])
        heading = 'h4' if model else 'h3'
        return ('<article class="document"><' + heading + '>' + e(doc["title"]) + '</' + heading + '><div>' + action + '</div><p class="small">' + e(t["metadata_only"]) + '</p>' + self.metadata(items) + '<dl class="metadata"><div class="digest"><dt>' + e(t["digest"]) + '</dt><dd><code>' + e(doc["sha256"] or t["not_recorded"]) + '</code></dd></div></dl></article>')

    @staticmethod
    def package_attributes(driver):
        attributes = ' data-package-id="' + e(driver['id']) + '"'
        if driver['risk'] == 'software':
            search = ' '.join([driver['title'], driver['category'], driver['version'] or '', *driver['operating_systems']])
            attributes += ' data-package-search="' + e(search) + '" data-package-os="' + e(json.dumps(operating_system_groups(driver['operating_systems']), ensure_ascii=False)) + '"'
        return attributes

    def package_controls(self, lang, software):
        if not software:
            return ''
        t = self.locales[lang]
        systems = operating_system_groups([label for row in software for label in row['operating_systems']])
        body = ('<form id="package-filters" class="package-filters" hidden>'
                '<div class="package-search-field"><label for="package-search">' + e(t['package_search']) + '</label>'
                '<input type="search" id="package-search" placeholder="' + e(t['package_search_hint']) + '" autocomplete="off"></div>'
                '<div><label for="package-os">' + e(t['package_os']) + '</label><select id="package-os">'
                '<option value="">' + e(t['package_os_all']) + '</option>')
        for system in systems:
            body += '<option value="' + e(system) + '">' + e(system) + '</option>'
        if any(not row['operating_systems'] for row in software):
            body += '<option value="__unrecorded__">' + e(t['package_os_unknown']) + '</option>'
        return (body + '</select></div><button type="reset">' + e(t['reset']) + '</button>'
                '<p class="package-filter-note">' + e(t['package_filter_note']) + '</p>'
                '<p id="package-filter-status" class="package-filter-status" aria-live="polite" data-pattern="' + e(t['package_filter_count']) + '" hidden></p></form>'
                '<p id="package-empty" class="notice" aria-live="polite" hidden>' + e(t['package_filter_empty']) + '</p>')

    def driver(self, lang, driver):
        t = self.locales[lang]
        items = [(t["category"], driver["category"]), (t["version"], driver["version"] or t["not_recorded"]), (t["operating_systems"], ' / '.join(driver["operating_systems"]) or t["not_recorded"]), (t["released"], driver["released"] or t["not_recorded"]), (t["evidence"], t[driver["evidence"]])]
        links = ' <span aria-hidden="true">·</span> '.join(self.remote(link["url"], t[link["kind"]]) for link in driver["links"])
        body = '<article class="driver"' + self.package_attributes(driver) + '><h3>' + e(driver["title"]) + '</h3>' + self.metadata(items)
        body += '<p class="package-links">' + links + '</p>' if links else '<p>' + e(t["no_package_links"]) + '</p>'
        kinds = {link["kind"] for link in driver["links"]}
        for kind in ("download", "readme"):
            if kind not in kinds:
                body += '<p class="small">' + e(t["missing_" + kind]) + '</p>'
        body += '<p>' + self.remote(driver["source_url"], t["source_url"]) + '</p><p class="small">' + e(t["availability_note"]) + '</p>'
        body += '<dl class="metadata"><div class="digest"><dt>' + e(t["source_digest"]) + '</dt><dd><code>' + e(driver["source_sha256"] or t["not_recorded"]) + '</code></dd></div></dl></article>'
        return body

    @staticmethod
    def model_years(model):
        return sorted({r["year"] for r in model.get("introduced", [])})

    @classmethod
    def has_unknown_year(cls, model):
        return not cls.model_years(model) or bool(model.get("introduced_unknown"))

    def calendar_years(self):
        known = [year for model in self.data["models"] for year in self.model_years(model)]
        return list(range(min(known), max(known) + 1)) if known else []

    def year_target(self, lang, year):
        if year == "all":
            return lang + '/index.html'
        return lang + '/years/' + str(year) + '.html'

    def timeline(self, current, lang, selected):
        t = self.locales[lang]
        years = self.calendar_years()
        counts = {year: sum(year in self.model_years(model) for model in self.data["models"]) for year in years}
        controls = '<nav class="timeline-track" aria-label="' + e(t["timeline"]) + '">'
        for year in ["all"] + years:
            label = t['all_years'] if year == 'all' else str(year)
            count = len(self.data['models']) if year == 'all' else counts[year]
            attributes = {'data-year':year, 'aria-current':'true' if str(year) == str(selected) else 'false'}
            controls += '<a href="' + e(self.href(current, self.year_target(lang, year))) + '"' + ''.join(' ' + key + '="' + e(value) + '"' for key, value in attributes.items()) + '>' + e(label) + '<span class="year-count">' + str(count) + '</span></a>'
        controls += '</nav>'
        if years:
            value = selected if type(selected) is int else years[0] - 1
            controls += '<input id="year-slider" type="range" min="' + str(years[0] - 1) + '" max="' + str(years[-1]) + '" step="1" value="' + str(value) + '" aria-label="' + e(t['choose_year']) + '" hidden>'
        label = t['unknown_year'] if selected == 'unknown' else t['all_years'] if selected == 'all' else t['introduced_in'] + ' ' + str(selected)
        return '<div id="timeline" class="timeline" data-selected-year="' + e(selected) + '" data-default-year="' + e('all') + '" data-all-value="' + e(years[0] - 1 if years else '') + '" data-all-label="' + e(t['all_years']) + '" data-unknown-label="' + e(t['unknown_year']) + '" data-year-label="' + e(t['introduced_in']) + '">' + controls + '<h2 id="selected-year" class="visually-hidden">' + e(label) + '</h2></div>'

    def home(self, current, lang, selection=None):
        t, data = self.locales[lang], self.data
        years = self.calendar_years()
        selected = selection if selection is not None else 'all'
        def selected_model(model):
            return selected == 'all' or (selected == 'unknown' and self.has_unknown_year(model)) or (type(selected) is int and selected in self.model_years(model))
        selected_count = sum(selected_model(model) for model in data['models'])
        body = '<section class="hero"><h1 class="archive-title" aria-label="ThinkPad Archive"><span class="title-word" aria-hidden="true">Th<span class="title-i">i</span>nkPad</span> <span class="archive-word" aria-hidden="true">Archive</span></h1></section>'
        body += '<section aria-label="' + e(t['catalogue']) + '">'
        body += '<form id="filters" class="filters" hidden><div class="search-field"><label for="model-search">' + e(t["search"]) + '</label><input type="search" id="model-search" placeholder="' + e(t["search_hint"]) + '" autocomplete="off" autocapitalize="off" spellcheck="false" aria-controls="model-rows"></div>'
        body += '<details id="catalogue-filter-options" class="catalogue-filter-options"><summary>' + e(t['catalogue_filters']) + '</summary><div class="catalogue-filter-fields">'
        body += '<div><label for="family-filter">' + e(t["family"]) + '</label><select id="family-filter"><option value="">' + e(t["all_families"]) + '</option>'
        for family in sorted({m["family"] for m in data["models"]}):
            body += '<option value="' + e(family) + '">' + e(family.upper()) + '</option>'
        body += '</select></div>'
        for control, key, singular in (("driver", "driver_availability", "drivers"), ("manual", "manual_availability", "manuals")):
            body += '<div><label for="' + control + '-filter">' + e(t[key]) + '</label><select id="' + control + '-filter"><option value="">' + e(t["all_entries"]) + '</option>'
            for presence in ("with", "without"):
                body += '<option value="' + presence + '">' + e(t[presence + '_' + singular]) + '</option>'
            body += '</select></div>'
        body += '<button type="reset">' + e(t["reset"]) + '</button></div></details></form>'
        body += self.timeline(current, lang, selected)
        body += '<div class="table-wrap catalogue-results" role="region" aria-labelledby="selected-year" tabindex="0"><table class="catalogue" role="table"><thead role="rowgroup"><tr role="row">' + ''.join('<th scope="col" role="columnheader">' + e(t[key]) + '</th>' for key in ("model", "family", "manual_availability", "driver_availability")) + '</tr></thead><tbody id="model-rows" role="rowgroup">'
        order = {key: i for i, key in enumerate(("early", "classic", "lenovo", "modern", "unknown"))}
        for model in sorted(data["models"], key=lambda m: (order[m["era"]], m["name"].casefold(), m["id"])):
            aliases = ' / '.join(model["aliases"])
            manual_presence = 'with' if model["document_ids"] else 'without'
            driver_presence = 'with' if model["driver_ids"] else 'without'
            model_path = lang + '/models/' + model["id"] + '.html'
            row_years = ' '.join(str(year) for year in self.model_years(model))
            visibility = '' if selected_model(model) else ' hidden'
            machine_types = [code for group in model.get('machine_types', []) for code in group['codes']]
            body += ('<tr role="row" data-model-id="' + e(model['id']) + '" data-years="' + e(row_years) + '" data-unknown-year="' + str(self.has_unknown_year(model)).lower() + '"' + visibility
                     + ' data-model-name="' + e(model['name']) + '" data-model-aliases="' + e(json.dumps(model['aliases'], ensure_ascii=False)) + '" data-machine-types="' + e(' '.join(machine_types))
                     + '" data-search="' + e(' '.join([model['name'], *model['aliases']])) + '" data-family="' + e(model['family']) + '" data-manuals="' + manual_presence
                     + '" data-drivers="' + driver_presence + '"><th scope="row" role="rowheader">' + self.link(current, model_path, model['name'])
                     + ('<span class="alias">' + e(aliases) + '</span>' if aliases else '')
                     + ('<span class="model-type-codes" hidden>' + e(t['machine_types']) + ': ' + e(', '.join(machine_types)) + '</span>' if machine_types else '')
                     + '</th><td role="cell" class="catalogue-family"><span class="family-code">' + e(model['family'].upper()) + '</span><span class="alias">' + e(t['era_' + model['era']]) + '</span></td>')
            for ids, label_key in ((model["document_ids"], "manuals"), (model["driver_ids"], "drivers")):
                section = label_key
                if label_key == "drivers" and ids and all(self.drivers[key]["risk"] == "firmware" for key in ids):
                    section = "firmware"
                caption = t['manual_availability' if label_key == 'manuals' else 'firmware' if section == 'firmware' else 'driver_availability']
                body += '<td role="cell" class="catalogue-support" data-label="' + e(caption) + '">' + (
                    self.link(current, model_path + '#' + section, str(len(ids)), **{'aria-label': caption + ': ' + str(len(ids))}) if ids else '0') + '</td>'
            body += '</tr>'
        body += '</tbody></table></div><p id="empty-results" class="notice" aria-live="polite"' + (' hidden' if selected_count else '') + '>' + e(t["empty_results"]) + '</p></section>'
        kind = 'all' if selection == 'all' else 'year' if selection is not None else 'home'
        return self.page(current, lang, t["catalogue"], body, kind=kind, selection=selected)

    def driver_categories(self, current, lang, drivers, prefix):
        t = self.locales[lang]
        grouped = {}
        for driver in drivers:
            grouped.setdefault(category_key(driver["category"]), []).append(driver)
        navigation, sections = [], []
        for key, icon, _ in CATEGORIES:
            if key not in grouped:
                continue
            packages = sorted(grouped[key], key=lambda row: (row["title"].casefold(), row["version"] or "", row["id"]))
            target = prefix + '-cat-' + key
            label = t['category_' + key]
            content = ('<span class="category-icon" aria-hidden="true">' + e(icon) + '</span><span>' + e(label) + '</span><span class="category-count">' + str(len(packages)) + '</span>')
            navigation.append('<a href="#' + e(target) + '" data-category-target="' + e(target) + '">' + content + '</a>')
            sections.append('<details class="driver-category" id="' + e(target) + '"><summary>' + content + '</summary><div class="driver-grid">' + ''.join(self.driver(lang, row) for row in packages) + '</div></details>')
        return ('<nav class="category-nav" aria-label="' + e(t['browse_categories']) + '">' + ''.join(navigation) + '</nav><div class="category-groups">' + ''.join(sections) + '</div>')

    def thinkwiki(self, lang, model):
        t = self.locales[lang]
        references = model.get("thinkwiki", [])
        if references:
            links = ' <span aria-hidden="true">·</span> '.join(self.remote(r["url"], 'ThinkWiki: ' + r["title"]) for r in references)
            return '<p class="model-references">' + links + ' <span class="small">(' + e(t["community"]) + ')</span></p>'
        search = 'https://www.thinkwiki.org/w/index.php?' + urlencode({"search": model["name"].removeprefix('ThinkPad ')}, quote_via=quote)
        return '<p class="model-references">' + self.remote(search, t["thinkwiki_search"]) + ' <span class="small">' + e(t["thinkwiki_missing"]) + '</span></p>'

    def model(self, current, lang, model):
        t = self.locales[lang]
        items = [(t["aliases"], ' / '.join(model["aliases"]) or t["not_recorded"]), (t["era"], t["era_" + model["era"]])]
        body = '<section class="model-hero"><p class="eyebrow">' + e(t["family"]) + ' ' + e(model["family"].upper()) + '</p><h1>' + e(model["name"]) + '</h1><p>' + e(t["source_listing"]) + '</p>' + self.metadata(items) + self.thinkwiki(lang, model) + self.correction(lang, model) + '</section>'
        body += self.resource_shortcuts(lang, model)
        body += self.machine_type_references(lang, model)
        body += model_parts(self, current, lang, model, e)
        introductions = model.get('introduced', [])
        if introductions:
            dates = ' <span aria-hidden="true">·</span> '.join(self.remote(row['url'], str(row['year']) + ' · ' + ', '.join(row['variants'])) for row in introductions)
            label = t['documented_years'] if any('evidence' in row for row in introductions) else t['introduced_in']
            body += '<p class="introduction-references"><span class="small">' + e(label) + ': </span>' + dates + '</p>'
            for row in introductions:
                if 'evidence' in row:
                    evidence = row['evidence']
                    note = evidence['note'].get(lang, evidence['note']['en'])
                    body += '<p class="date-evidence small"><strong>' + e(str(row['year']) + ' · ' + t['evidence_' + evidence['kind']]) + ': </strong>' + e(note) + '</p>'
        else:
            body += '<p class="small">' + e(t['unknown_year']) + '</p>'
        unknown_variants = model.get('introduced_unknown', [])
        if unknown_variants:
            body += '<p class="small">' + e(t['unknown_year']) + ': ' + e(', '.join(unknown_variants)) + '</p>'
        body += '<section id="manuals"><h2>' + e(t["resource_documents"] if self.resources is not None else t["manuals"]) + '</h2>'
        if self.resources is None:
            body += '<p>' + e(t['document_note']) + '</p>'
        body += self.render_model_documents(current, lang, model,
                                           lambda doc, entry: self.document(current, lang, doc, entry),
                                           'document-grid', '<p>' + e(t['no_manuals']) + '</p>')
        linked_drivers = [self.drivers[driver_id] for driver_id in model["driver_ids"]]
        software = [driver for driver in linked_drivers if driver["risk"] == "software"]
        firmware = [driver for driver in linked_drivers if driver["risk"] == "firmware"]
        body += '</section><section id="drivers"><h2>' + e(t["drivers"]) + '</h2><p>' + e(t["driver_note"]) + '</p>'
        body += self.package_controls(lang, software)
        if software:
            body += self.driver_categories(current, lang, software, 'drivers')
        elif firmware:
            body += '<p>' + self.link(current, current + '#firmware', t["firmware"]) + '</p>'
        else:
            body += '<p>' + e(t["no_drivers"]) + '</p>'
        body += self.software_fallback(lang, model, bool(software))
        body += '</section><section id="firmware"><h2>' + e(t["firmware"]) + '</h2>'
        if firmware:
            body += '<aside class="firmware-warning"><h3>' + e(t["firmware_warning"]) + '</h3><p>' + e(t["firmware_warning_text"]) + '</p></aside>'
            body += self.driver_categories(current, lang, firmware, 'firmware')
        else:
            body += '<p>' + e(t["no_firmware"]) + '</p>'
        body += '</section>'
        body += '<section><h2>' + e(t["sources"]) + '</h2><ul class="source-list">'
        for source_id in model["sources"]:
            source = self.sources[source_id]
            body += '<li>' + self.remote(source["url"], source["title"]) + ' <span class="small">— ' + e(t[source["kind"]]) + '</span></li>'
        body += '</ul><p>' + (self.remote(model["matrix_url"], t["matrix"]) if model["matrix_url"] else e(t["source_unavailable"])) + '</p></section>'
        return self.page(current, lang, model["name"], body, kind="model", model_id=model["id"])

    def source_page(self, current, lang):
        t = self.locales[lang]
        scope_lang = lang if lang in self.data["scope"] else "en"
        body = ('<div class="sources-page"><section class="sources-intro"><h1>' + e(t['sources']) + '</h1>'
                '<p class="lede">' + e(t['sources_intro']) + '</p></section>')
        # Curated entry points use recorded identities, never guessed source URLs.
        families = (
            ('manufacturer', 'IBM / Lenovo', 'sources_docs_text', 'official',
             'M5 3h10l4 4v14H5ZM14 3v5h5M8 12h8M8 16h6',
             (('lenovo-eol-manuals', 'sources_manual_link'), ('lenovo-eol-selector', 'sources_software_link'))),
            ('specifications', 'PSREF', 'sources_specs_text', 'official',
             'M4 5h16v14H4ZM4 10h16M10 10v9',
             (('lenovo-psref', 'sources_psref_link'), ('psref-twbook', 'sources_books_link'))),
            ('community', 'ThinkWiki', 'sources_wiki_text', 'community',
             'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18',
             (('thinkwiki-history', 'sources_wiki_link'),)),
        )
        cards = []
        for key, title, description, kind, icon, entries in families:
            links = [self.remote(self.sources[source_id]['url'], t[label]) for source_id, label in entries
                     if source_id in self.sources and self.sources[source_id]['kind'] == kind]
            if links:
                cards.append('<article class="source-family" data-source-family="' + e(key) + '">'
                             '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="' + e(icon) + '"/></svg>'
                             '<h3>' + e(title) + '</h3><p>' + e(t[description]) + '</p>'
                             '<div class="source-entry-links">' + ''.join(links) + '</div></article>')
        if cards:
            body += ('<section aria-labelledby="sources-primary"><h2 id="sources-primary">' + e(t['sources_primary']) + '</h2>'
                     '<div class="source-families">' + ''.join(cards) + '</div></section>')
        body += ('<section aria-labelledby="sources-evidence"><h2 id="sources-evidence">' + e(t['sources_evidence_heading']) + '</h2>'
                 '<dl class="source-evidence">')
        for key in ('listing', 'readme', 'compatibility'):
            body += '<div><dt>' + e(t['sources_' + key]) + '</dt><dd>' + e(t['sources_' + key + '_text']) + '</dd></div>'
        body += ('</dl></section><aside class="source-install" aria-labelledby="sources-install"><h2 id="sources-install">' + e(t['safety_heading']) + '</h2>'
                 '<p>' + e(t['safety_text']) + '</p><p class="source-firmware"><strong>BIOS / firmware.</strong> ' + e(t['sources_firmware_text']) + '</p></aside>'
                 '<div class="source-details"><details id="source-references"><summary>' + e(t['sources_reference_heading']) + '</summary>'
                 '<div class="source-details-body"><p class="small">' + e(t['sources_reference_intro']) + '</p><div class="source-reference-groups">')
        for kind, heading in (('official', 'sources_official_heading'), ('community', 'sources_community_heading')):
            sources = [s for s in self.data['sources'] if s['kind'] == kind]
            if sources:
                body += '<div><h3>' + e(t[heading]) + '</h3><ul class="source-reference-list">'
                for source in sources:
                    body += '<li>' + self.remote(source['url'], source['title']) + '</li>'
                body += '</ul></div>'
        body += ('</div></div></details><details id="source-methodology"><summary>' + e(t['sources_method_heading']) + '</summary>'
                 '<div class="source-details-body"><p lang="' + e(scope_lang) + '">' + e(self.data['scope'][scope_lang]) + '</p>')
        for key in ('dates', 'files', 'operations'):
            body += '<p>' + e(t['sources_method_' + key]) + '</p>'
        body += '</div></details></div></div>'
        return self.page(current, lang, t["sources"], body, kind="sources")

    def render(self, default_language):
        from .stats_page import STATS_COPY, stats_body
        self.default_language = default_language
        result = {"index.html": self.home("index.html", default_language)}
        for lang in self.locales:
            current = lang + '/stats.html'
            dashboard = stats_body(lang)
            result[current] = self.page(current, lang, STATS_COPY.get(lang, STATS_COPY['en'])['title'], dashboard, kind='stats')
            for filename, method in (("index.html", self.home), ("sources.html", self.source_page)):
                current = lang + "/" + filename
                result[current] = method(current, lang)
            if self.parts:
                current = lang + '/parts.html'
                result[current] = render_parts(self, current, lang, e)
                for group, codes in self.parts['groups'].items():
                    current = lang + '/' + group
                    result[current] = render_part_group(self, current, lang, codes, e)
            current = lang + '/catalogue.html'
            result[current] = self.home(current, lang, 'all')
            for year in self.calendar_years() + ['unknown']:
                current = self.year_target(lang, year)
                result[current] = self.home(current, lang, year)
            for model in self.data["models"]:
                current = lang + "/models/" + model["id"] + ".html"
                result[current] = self.model(current, lang, model)
        return result
