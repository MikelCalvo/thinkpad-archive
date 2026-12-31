"""Public parts catalogue, variant evidence and offline contract."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

import test_build as fixtures
from thinkpad_archive import build_site
from thinkpad_archive.offline_release import build_offline_release

ROOT = Path(__file__).resolve().parents[1]


def parts_fixture():
    return {
        'schema_version': 1,
        'sources': [
            {'id': 'maker-700c', 'model': '700c', 'types': ['9552'], 'title': 'Maker manual 700C',
             'url': 'https://download.lenovo.com/manual-700c.pdf', 'pages': 25},
            {'id': 'maker-700cs', 'model': '700cs', 'types': ['9553'], 'title': 'Maker manual 700CS',
             'url': 'https://download.lenovo.com/manual-700cs.pdf', 'pages': 13},
        ],
        'parts': [
            {'code': '01AB123', 'category': 'fan', 'source': 'maker-700c', 'page': 3,
             'detail': {'es': 'Variante <UMA>', 'en': 'Variant <UMA>'}},
            {'code': '01AB123', 'category': 'board', 'source': 'maker-700cs', 'page': 9},
            {'code': '5B10W12345', 'category': 'battery', 'source': 'maker-700c', 'page': 11},
        ],
    }


class PublishedPartsCoverage(unittest.TestCase):
    def test_expanded_catalogue_fits_the_existing_offline_release_limits(self):
        from thinkpad_archive.offline_release import release_version
        from tools.release_assets import verified_assets
        with tempfile.TemporaryDirectory() as folder:
            destination = build_offline_release(Path(folder) / 'release')
            assets = verified_assets(destination, release_version())
            with ZipFile(assets[0]['path']) as zipped:
                root = zipped.namelist()[0].split('/')[0] + '/'
                for lang in ('es', 'en'):
                    body = zipped.read(root + lang + '/parts.html')
                    self.assertEqual(body.count(b' data-part-code='), 32847)
                    self.assertRegex(body, rb'data-part-pairs="[^\"]*\bt14-gen-7-amd:display\b')
                    self.assertIn(b'part-kit-in', zipped.read(root + lang + '/parts/01E.html'))
                    self.assertRegex(body, rb'data-part-pairs="[^\"]*\b10:display\b')
                    self.assertRegex(body, rb'data-part-pairs="[^\"]*\b760c:')
                    self.assertIn(b'fru-00HW275', zipped.read(root + lang + '/parts/00H.html'))
                    self.assertIn(b'part-equivalent-out', zipped.read(root + lang + '/parts/00H.html'))

    def test_rare_ibm_sources_preserve_exact_models_and_correct_bom_transcription(self):
        from thinkpad_archive.validation import load_catalogue
        parts = load_catalogue(ROOT / 'data')['parts']
        self.assertEqual(parts['by_model']['230cs'], {'84G8490'})
        self.assertEqual(parts['by_model']['330c'], {'66G8170'})
        self.assertEqual(parts['by_model']['530cs'], {'85G9158', '84G4324'})
        specimen = next(r for r in parts['by_code']['85G9158'] if r['source'] == 'rare-jp-530cs-label-battery')
        self.assertIn('2605-1FP', specimen['detail']['es'])
        self.assertEqual(parts['sources'][specimen['source']]['kind'], 'specimen')
        disk = next(r for r in parts['by_code']['11J8625'] if r['source'] == 'rare-jp-315d-disk-option')
        self.assertEqual(parts['sources'][disk['source']]['kind'], 'option')
        self.assertIn('2600-70J', disk['detail']['es'])
        self.assertTrue({'85G0153', '85G0157', '30H1471', '85G0167', '85G0168'} <= parts['by_model']['850'])
        self.assertFalse({'85GOI53', '85GOI57', '30HI471', '85GOI67', '85GOI68'} & parts['by_model']['850'])
        self.assertFalse(set(parts['by_model']) & {'330cs', '700t', '821', '822', '823', '851'})

    def test_lenovo_boms_add_depth_without_crossing_intel_and_amd_variants(self):
        from thinkpad_archive.validation import load_catalogue
        parts = load_catalogue(ROOT / 'data')['parts']
        self.assertEqual({m:len(parts['by_model'][m]) for m in ('e470', 'e475', 'e570', 'e575', 't570', 'x1-carbon-5th-gen')},
                         {'e470':242, 'e475':180, 'e570':386, 'e575':307, 't570':376, 'x1-carbon-5th-gen':258})
        self.assertTrue({'01EP388', '01EN339'} <= parts['by_model']['e570'])
        self.assertTrue({'01HW709', '01EN345'} <= parts['by_model']['e575'])
        self.assertFalse({'01HW709', '01EN345'} & parts['by_model']['e570'])
        self.assertFalse({'01EP388', '01EN339'} & parts['by_model']['e575'])
        self.assertEqual({r['from'] for r in parts['replaces']['01ER058']}, {'00NY673', '01EN100'})

    def test_expanded_editions_keep_exact_model_and_shared_evidence(self):
        from thinkpad_archive.validation import load_catalogue
        parts = load_catalogue(ROOT / 'data')['parts']
        previous_counts = {
            '600x':141, 't480s':830, 'x230':592, 't450':759, 't450s':727, 't460':526,
            'x270':693, 'yoga-260':475, 'x1-carbon-gen-1':431, 'x1-carbon-gen-2':474,
            'e450':562, 'e531':342, 'l450':593, 't430s':859, 't440':538, 't440p':795,
            't440s':526, 't530':1024, 't540p':502, 'w540':496, 'w541':592,
            'l430':470, 'l440':382, 'l540':403, 't430':588, 't430u':534,
            't431s':415, 'x240':521, 'x240s':381, 'x250':650,
            'e460':393, 'e560':393, 'l560':320, 'p40-yoga':363, 't460p':345,
            't550':637, 'twist':251, 'w530':1127, 'w550s':599, 'x1-carbon-3rd-gen':348,
            'x230-tablet':379, 'yoga-12':406, 'yoga-460':397,
            'e430':440, 'e440':457, 'e530':509, 'e535':498, 'e540':469, 'e545':368,
            'e550':559, 'e555':399, 'l530':384, 'helix-gen-1':319, 'helix-2nd-gen':585,
            '10':195, '10-2nd-gen':229, '8':103, 'tablet-2':431, 'yoga':415, 'yoga-14':512,
            'x1-yoga-1st-gen':375,
        }
        self.assertEqual({k:len(parts['by_model'][k]) for k in previous_counts}, previous_counts)
        self.assertEqual(len(parts['by_model']), 653)
        self.assertEqual(len(parts['by_code']), 32847)
        self.assertEqual(sum(map(len, parts['by_code'].values())), 66885)
        self.assertEqual(len(parts['sources']), 748)
        self.assertTrue({'02DL021', '5B10W13927'} <= parts['by_model']['x13-yoga-gen-1'])
        self.assertEqual(len(parts['by_model']['x1-tablet-2nd-gen']), 391)
        self.assertEqual(parts['sources']['lenovo-x1-tablet-2nd-gen-bom']['types'], ['20JB', '20JC'])
        self.assertEqual({parts['sources'][r['source']]['model'] for r in parts['by_code']['39H6021']}, {'730t', '730te'})
        self.assertEqual(parts['by_model']['345c'], {'39H1865', '39H1863', '73H8601', '39H1861', '39H1886'})
        self.assertEqual(parts['by_model']['345cs'], {'39H1864', '39H1862', '73H8601', '39H1861', '39H1886'})
        self.assertEqual(parts['by_model']['730t'], {'39H6021'})
        self.assertEqual(len(parts['by_model']['730te']), 29)
        self.assertEqual(len(parts['by_code']['39H6021']), 3)
        self.assertTrue({'02DC344', '01AV422'} <= parts['by_model']['a485'])
        self.assertEqual(parts['by_model']['t14s-gen-1-intel'], {'5CB0S95444', '5CB0S95445', '01FR025'})
        self.assertEqual(parts['by_model']['l390-yoga'], {'01LW769', '01FR025'})
        self.assertEqual(parts['by_model']['p72'], {'00HM626'})
        adapter = next(r for r in parts['by_code']['00HM626'] if r['source'] == 'lenovo-final-p72-external-ac')
        self.assertIn('https://download.lenovo.com/pccbbs/options_iso/ocm_2019_2020.xlsx', adapter['scope_urls'])
        self.assertEqual(parts['sources'][adapter['source']]['kind'], 'accessory')
        self.assertEqual(parts['by_model']['x1-titanium-yoga-gen-1'], {'01FR719', '01FR720'})
        self.assertTrue(all(parts['sources'][r['source']]['kind'] == 'accessory' and r['scope_urls']
                            for r in parts['by_code']['01FR719'] if 'x1-titanium' in r['source']))
        for model in ('x1-carbon-gen-12', 'x13s-gen-1'):
            self.assertEqual(parts['sources']['lenovo-battery-finder-' + model]['kind'], 'certification')
        self.assertNotIn('5B10W51979', parts['by_model']['x13s-gen-1'])
        x13s = next(r for r in parts['by_code']['5B10W51879'] if r['source'] == 'lenovo-battery-finder-x13s-gen-1')
        self.assertTrue(any(u.endswith('/SDS-CELEXPERT_BYD.pdf#page=2') for u in x13s['scope_urls']))
        x9_source = parts['sources']['lenovo-n4cbr01w-x9-15-gen-1-battery-firmware']
        self.assertEqual((x9_source['kind'], x9_source['types']), ('firmware', ['21Q6', '21Q7']))
        self.assertEqual(parts['replacements'].get('5B11Q35379'), None)
        self.assertEqual(parts['sources']['classic-next-39t6188-g40']['types'], ['2384', '2387', '2388', '2389'])
        self.assertEqual(parts['sources']['lenovo-t470s-late-bom']['types'], ['20HF', '20HG'])
        self.assertEqual(parts['sources']['libthinkpad-snapshot-11e-4th-gen']['types'], ['20HT'])
        modern = next(r for r in parts['by_code']['5CB1S55656'] if r['source'] == 'lenovo-t14-gen-7-amd-tape-matrix')
        self.assertNotIn('page', modern)
        self.assertIn('RGB', modern['detail']['es'])
        self.assertTrue(any(r['from'] == '5M10V98072' and r['kind'] == 'kit' and r['scope_urls']
                            for r in parts['replaces']['01ER102']))
        self.assertTrue(any(r['to'] == '5T11B10192' and r['kind'] == 'equivalent' and r['types'] == ['20TA', '20TB']
                            for r in parts['replacements']['5T10S73254']))
        self.assertEqual({(r['to'], tuple(r['types'])) for r in parts['replacements']['41V9756']
                          if r['to'] == '42W2900'}, {('42W2900', ('6363','6364','6365','6366','6367','6368'))})
        self.assertTrue(any(r['to'] == '00HM663' and r['kind'] == 'equivalent' and r.get('scope_urls')
                            for r in parts['replacements']['00HM661']))
        self.assertFalse(any(r['to'] == '42W2900' for r in parts['replacements'].get('26R9575', ())))
        sources = parts['sources']
        shared = parts['by_code']['45N1109']
        self.assertEqual({sources[r['source']]['model'] for r in shared},
                         {'a275','t440','t440s','t450','t450s','t460','x230s','x240','x240s','x250','x260','x270'})
        self.assertTrue(all(r['category'] == 'battery' for r in shared))
        cpus = parts['by_code']['04X5939']
        self.assertEqual({sources[r['source']]['model'] for r in cpus}, {'e540','l540','t440p','w541'})
        self.assertTrue(all(r['category'] == 'cpu' and r['detail']['en'] == 'i5-4210M' for r in cpus))
        self.assertEqual(sources['lenovo-yoga-260-bom']['types'], ['20FD','20FE'])
        self.assertEqual(sources['lenovo-e450-bom']['types'], ['20DC','20DD'])
        self.assertEqual(sources['lenovo-e531-bom']['types'], ['6885'])
        self.assertEqual(sources['lenovo-t431s-bom']['types'], ['20AA'])
        self.assertEqual([(sources[r['source']]['model'], r['page']) for r in parts['by_code']['04X1764']], [('t430', 10)])
        self.assertIn('Sin conector de base', parts['by_code']['00HM926'][0]['detail']['es'])
        self.assertIn('Con conector de base', parts['by_code']['00HM944'][0]['detail']['es'])
        self.assertEqual(sources['lenovo-yoga-460-bom']['types'], ['20EL','20EM','20FY'])
        self.assertEqual(sources['lenovo-x1-carbon-3rd-gen-bom']['types'], ['20BS','20BT'])
        self.assertEqual(sources['lenovo-x230-tablet-bom']['types'], ['3434','3435','3436','3437','3438','3441','3442'])
        self.assertEqual({(sources[r['source']]['model'], r['page'], r['category']) for r in parts['by_code']['00HN895']},
                         {('p40-yoga',2,'input'), ('yoga-460',2,'input')})
        self.assertEqual([(sources[r['source']]['model'],r['page']) for r in parts['by_code']['04W1477']], [('x230-tablet',10)])
        self.assertNotIn('04Y1420', parts['by_code'])
        self.assertEqual(sources['lenovo-yoga-14-bom']['types'], ['20DM','20DN'])
        self.assertEqual(sources['lenovo-10-bom']['types'], ['20C1','20C3'])
        self.assertEqual(sources['lenovo-10-2nd-gen-bom']['types'], ['20E3','20E4'])
        self.assertEqual(sources['lenovo-e550-bom']['types'], ['20DF','20DG'])
        panel, = parts['by_code']['00HW275']
        self.assertEqual((panel['source'],panel['page'],panel['category']), ('lenovo-10-bom',5,'display'))
        self.assertIn('Con digitalizador',panel['detail']['es'])
        self.assertEqual({r['source'] for r in parts['by_code']['04W4320']}, {'lenovo-e535-bom','lenovo-e435-bom'})
        self.assertEqual(parts['by_model']['x230i'], {'02K7078', '04W3253'})
        self.assertFalse(set(parts['by_model']) & {'e450c','e550c','e560c','t430i','t430si','t530i','x131e','x140e'})


class PartsTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        self.data = self.base / 'data'
        self.payload = parts_fixture()
        fixtures.write_fixture(self.data)

    def write_parts(self, payload=None):
        (self.data / 'parts.json').write_text(json.dumps(self.payload if payload is None else payload), encoding='utf-8')

    def build(self, *, written=True, **kwargs):
        if written:
            self.write_parts()
        return build_site(self.base / 'site', data_dir=self.data, offline_download=False, **kwargs)

    def test_native_navigation_and_all_static_rows_with_scoped_evidence(self):
        site = self.build(stats_enabled=True)
        for lang, title in [('en', 'Parts'), ('es', 'Piezas')]:
            with self.subTest(lang=lang):
                index = (site / lang / 'index.html').read_text()
                self.assertIn(f'href="parts.html">{title}</a>', index)
                path = site / lang / 'parts.html'
                self.assertTrue(path.is_file())
                body = path.read_text()
                self.assertIn(f'<h1 id="parts-title">{title}</h1>', body)
                self.assertIn('<details class="parts-coverage"><summary>', body)
                self.assertIn('id="parts-coverage-breakdown"', body)
                self.assertIn('data-evidence-kind="pdf"', body)
                self.assertNotIn('data-evidence-kind="snapshot"', body)
                self.assertIn('href="https://thinkpadarchive.com/' + lang + '/parts.html"', body)
                other = 'en' if lang == 'es' else 'es'
                parsed = fixtures.Links()
                parsed.feed(body)
                self.assertIn(('../' + other + '/parts.html', other),
                              {(attrs.get('href'), attrs.get('hreflang')) for tag, attrs in parsed.tags if tag == 'a'})
                self.assertEqual(body.count('id="fru-01AB123"'), 1)
                self.assertIn('id="fru-5B10W12345"', body)
                detail = (site / lang / 'parts/01A.html').read_text()
                for model, machine, page in [('700c', '9552', 3), ('700cs', '9553', 9)]:
                    self.assertRegex(body, rf'data-part-pairs="[^\"]*\b{model}:')
                    self.assertIn(f'href="../models/{model}.html#parts"', detail)
                    self.assertIn(machine, detail)
                    self.assertIn(f'https://download.lenovo.com/manual-{model}.pdf#page={page}', detail)
                    dossier = (site / lang / 'models' / (model + '.html')).read_text()
                    self.assertIn('id="parts"', dossier)
                    self.assertIn(f'../parts.html?model={model}', dossier)
                tablet = (site / lang / 'models/x230-tablet.html').read_text()
                self.assertIn('id="parts"', tablet)
                self.assertNotIn('parts.html?model=x230-tablet', tablet)
                self.assertIn('&lt;UMA&gt;', detail)
                self.assertNotIn('<UMA>', detail)
                self.assertNotIn('analytics.js', body)
        sitemap = (site / 'sitemap.xml').read_text()
        self.assertIn('https://thinkpadarchive.com/es/parts.html', sitemap)
        self.assertIn('https://thinkpadarchive.com/en/parts.html', sitemap)
        from thinkpad_archive.stats_server import document_proxy_matcher
        matcher = document_proxy_matcher(site).split()
        self.assertIn('/es/models/700c.html', matcher)
        self.assertNotIn('/es/parts.html', matcher)
        self.assertNotIn('/en/parts.html', matcher)

    def test_coverage_disclosure_links_unindexed_models_without_adding_them_to_search(self):
        site = self.build()
        for lang, label in [('es', 'Ver modelos sin piezas indexadas'), ('en', 'View models without indexed parts')]:
            with self.subTest(lang=lang):
                index = (site / lang / 'parts.html').read_text()
                missing = index.split('id="parts-unindexed"', 1)[1].split('</details>', 1)[0]
                self.assertIn(f'<summary>{label}</summary>', missing)
                self.assertIn('href="models/x230-tablet.html#parts"', missing)
                self.assertNotIn('href="models/700c.html#parts"', missing)
                self.assertNotIn('<option value="x230-tablet">', index)

    def test_photographed_specimen_and_oem_option_are_not_presented_as_service_lists(self):
        self.payload['sources'] = [
            {'id': 'test-specimen', 'model': '700c', 'types': ['9552'], 'kind': 'specimen',
             'title': 'Manufacturer label on one computer', 'url': 'https://example.org/label.jpg'},
            {'id': 'test-option', 'model': '700cs', 'types': ['9553'], 'kind': 'option',
             'title': 'Maker option-to-FRU index', 'url': 'https://example.org/option'},
        ]
        self.payload['parts'] = [
            {'source': 'test-specimen', 'code': 'AA11A01', 'category': 'keyboard',
             'scope_urls': ['https://example.org/identified-computer']},
            {'source': 'test-option', 'code': 'AA11A02', 'category': 'memory',
             'scope_urls': ['https://example.org/compatibility.pdf#page=2']},
        ]
        site = self.build()
        for lang, photo, option in [('es', 'Etiqueta de un ejemplar', 'Opción documentada'),
                                    ('en', 'Label on one specimen', 'Documented option')]:
            index = (site / lang / 'parts.html').read_text()
            self.assertIn('data-evidence-kind="specimen"', index)
            self.assertIn('data-evidence-kind="option"', index)
            self.assertNotIn('data-evidence-kind="html"', index)
            dossier = (site / lang / 'parts/AA1.html').read_text()
            self.assertIn(photo + ' · Manufacturer label on one computer', dossier)
            self.assertIn(option + ' · Maker option-to-FRU index', dossier)
            self.assertIn('https://example.org/compatibility.pdf#page=2', dossier)
            for model, label in [('700c', photo), ('700cs', option)]:
                self.assertIn(label, (site / lang / 'models' / (model + '.html')).read_text())

    def test_external_power_is_separate_from_service_parts_and_pen_only_coverage(self):
        def external(source, model, code, category):
            self.payload['sources'].append({'id': source, 'model': model, 'types': ['9552'], 'kind': 'accessory',
                                            'title': 'Maker option', 'url': 'https://support.lenovo.com/' + source})
            self.payload['parts'].append({'code': code, 'category': category, 'source': source,
                                          'scope_urls': ['https://download.lenovo.com/compatibility.xlsx']})

        self.payload['sources'] = []
        self.payload['parts'] = []
        external('test-adapter', '700c', 'AA11A01', 'adapter')
        external('test-removable-battery', '700cs', 'AA11A02', 'battery')
        external('test-second-adapter', '700cs', 'AA11A01', 'adapter')
        site = self.build()
        for lang, only_adapter, external_note in [
            ('en', '1 with external AC adapter references only', 'Only external accessories or power options are indexed for this model.'),
            ('es', '1 solo con referencias de adaptadores de corriente externos', 'De este modelo solo se han indexado accesorios u opciones de alimentación externos.')]:
            with self.subTest(lang=lang):
                index = (site / lang / 'parts.html').read_text()
                self.assertIn(f'<li data-evidence-kind="adapter-only">{only_adapter}</li>', index)
                self.assertIn('<li data-evidence-kind="accessory">1 ', index)
                for model in ('700c', '700cs'):
                    self.assertIn(external_note, (site / lang / 'models' / (model + '.html')).read_text())
                self.assertIn('https://download.lenovo.com/compatibility.xlsx', (site / lang / 'parts/AA1.html').read_text())

    def test_native_fru_dossier_and_translated_counterpart(self):
        site = self.build(stats_enabled=True)
        for lang, other, label in [('es', 'en', 'Ver ficha'), ('en', 'es', 'View details')]:
            with self.subTest(lang=lang):
                index = (site / lang / 'parts.html').read_text()
                index_parser = fixtures.Links()
                index_parser.feed(index)
                detail_path = 'parts/01A.html'
                self.assertIn(f'{detail_path}#fru-01AB123',
                              {attrs.get('href') for tag, attrs in index_parser.tags
                               if tag == 'a' and attrs.get('class') == 'part-code'})
                self.assertIn(label, index)
                self.assertNotIn('Variant &lt;UMA&gt;', index)
                self.assertNotIn('Variante &lt;UMA&gt;', index)
                self.assertNotIn('manual-700c.pdf#page=3', index)
                page = (site / lang / detail_path).read_text()
                self.assertIn('id="fru-01AB123"', page)
                self.assertIn('<h2 class="part-code" id="fru-01AB123-heading">', page)
                self.assertIn('href="../parts.html?q=01AB123#fru-01AB123"', page)
                self.assertIn('href="../../' + other + '/' + detail_path + '"', page)
                self.assertIn('href="../models/700c.html#parts"', page)
                self.assertIn('href="../models/700cs.html#parts"', page)
                self.assertIn('9552', page)
                self.assertIn('9553', page)
                self.assertIn('&lt;UMA&gt;', page)
                self.assertNotIn('<UMA>', page)
                self.assertIn('Maker manual 700C', page)
                self.assertIn('Maker manual 700CS', page)
                self.assertIn('manual-700c.pdf#page=3', page)
                self.assertIn('manual-700cs.pdf#page=9', page)
                self.assertNotIn('5B10W12345', page)
                self.assertNotIn('analytics.js', page)
        from tools.check_site import check_site
        from tools.check_seo import check_seo
        from thinkpad_archive.stats_server import document_proxy_matcher
        self.assertEqual(check_site(site)['errors'], [])
        self.assertEqual(check_seo(site)['errors'], [])
        self.assertNotIn('/es/parts/01A.html', document_proxy_matcher(site).split())

    def test_search_projection_keeps_model_and_type_pairs_without_repeating_evidence_markup(self):
        site = self.build()
        for lang in ('es', 'en'):
            index = (site / lang / 'parts.html').read_text()
            self.assertIn('data-part-code="01AB123" data-part-pairs="700c:fan 700cs:board"', index)
            self.assertIn('data-part-code="5B10W12345" data-part-pairs="700c:battery"', index)
            self.assertNotIn('data-part-model=', index)
            self.assertIn('href="parts/01A.html#fru-01AB123"', index)
            detail = (site / lang / 'parts/01A.html').read_text()
            for model in ('700c', '700cs'):
                self.assertIn(f'href="../models/{model}.html#parts"', detail)

    def test_web_and_historical_sources_keep_native_citations_without_pdf_page(self):
        rows = [
            ('html', 'AA11B22', 'https://support.lenovo.com/us/en/documents/pd123456#battery'),
            ('snapshot', 'AA11B23', 'https://github.com/example/archive/blob/9f6b5293e811269dae71e8ba9660dc08aab98ed92/parts/9552.json'),
        ]
        for kind, code, href in rows:
            self.payload['sources'].append({'id': 'evidence-' + kind, 'kind': kind, 'model': '700c',
                                            'types': ['9552'], 'title': 'Parts evidence ' + kind, 'url': href})
            self.payload['parts'].append({'code': code, 'category': 'battery', 'source': 'evidence-' + kind})
        site = self.build()
        index = (site / 'es/parts.html').read_text()
        self.assertIn('href="parts/AA1.html#fru-AA11B23"', index)
        self.assertNotIn('data-evidence-kind="snapshot"', index)  # 700C is already counted under PDF.
        self.assertNotIn('data-evidence-kind="html"', index)
        for lang, labels in [('es', ('Fuente web', 'Captura histórica')), ('en', ('Web source', 'Historical snapshot'))]:
            with self.subTest(lang=lang):
                detail = (site / lang / 'parts/AA1.html').read_text()
                for (kind, _, href), label in zip(rows, labels):
                    self.assertIn(f'href="{href}" target="_blank" rel="noopener noreferrer"', detail)
                    self.assertIn(f'{label} · Parts evidence {kind}', detail)
                self.assertNotIn('#page=', detail)

    def test_firmware_sources_are_labeled_as_support_not_fit(self):
        source = {'id': 'maker-firmware', 'kind': 'firmware', 'model': '700cs', 'types': ['9553'],
                  'title': 'Maker readme', 'url': 'https://download.lenovo.com/battery.txt'}
        self.payload['sources'] = [self.payload['sources'][0], source]
        self.payload['parts'] = [self.payload['parts'][0],
                                 {'code': 'AA11B22', 'category': 'battery', 'source': 'maker-firmware'}]
        site = self.build()
        for lang, label in [('es', 'Solo soporte de firmware'), ('en', 'Firmware support only')]:
            with self.subTest(lang=lang):
                index = (site / lang / 'parts.html').read_text()
                self.assertIn('data-evidence-kind="firmware"', index)
                self.assertNotIn('data-evidence-kind="html"', index)
                model = (site / lang / 'models/700cs.html').read_text()
                self.assertIn(label, model)
                dossier = (site / lang / 'parts/AA1.html').read_text()
                self.assertIn(label + ' · Maker readme', dossier)
                self.assertNotIn('battery.txt#page=', dossier)
                self.assertNotIn('part-equivalent-out', dossier)

    def test_certification_and_external_accessory_cite_their_distinct_scope(self):
        cert = {'id': 'cert-test', 'kind': 'certification', 'model': '700c', 'types': ['9552'],
                'title': 'Maker workbook', 'url': 'https://download.lenovo.com/batteries.xlsx'}
        pen = {'id': 'pen-test', 'kind': 'accessory', 'model': '700cs', 'types': ['9553'],
               'title': 'Pen service parts', 'url': 'https://support.lenovo.com/pen'}
        self.payload['sources'] = [cert, pen]
        self.payload['parts'] = [
            {'code': 'AA11B22', 'category': 'battery', 'source': 'cert-test',
             'scope_urls': ['https://download.lenovo.com/safety.pdf#page=2']},
            {'code': 'AA11B23', 'category': 'input', 'source': 'pen-test',
             'scope_urls': ['https://psref.lenovo.com/l/accessory/4X81H95633?tab=Compatibility']},
        ]
        site = self.build()
        for lang, cert_label, pen_label in [('es', 'Certificación inicial', 'Accesorio externo'),
                                           ('en', 'Initial certification', 'External accessory')]:
            index = (site / lang / 'parts.html').read_text()
            self.assertIn('data-evidence-kind="certification"', index)
            self.assertIn('data-evidence-kind="accessory"', index)
            dossier = (site / lang / 'parts/AA1.html').read_text()
            self.assertIn(cert_label + ' · Maker workbook', dossier)
            self.assertIn(pen_label + ' · Pen service parts', dossier)
            self.assertIn('https://download.lenovo.com/safety.pdf#page=2', dossier)
            self.assertIn('https://psref.lenovo.com/l/accessory/4X81H95633?tab=Compatibility', dossier)
            self.assertNotIn('batteries.xlsx#page=', dossier)
            self.assertIn(pen_label, (site / lang / 'models/700cs.html').read_text())

    def test_web_source_metadata_rejects_mislabeled_pages_and_unsafe_urls(self):
        source = {'id': 'evidence-web', 'kind': 'html', 'model': '700c', 'types': ['9552'],
                  'title': 'Web parts evidence', 'url': 'https://support.lenovo.com/us/en/documents/pd123456'}
        row = {'code': 'AA11B22', 'category': 'battery', 'source': 'evidence-web'}
        for new_source, new_row in [
            (source, dict(row, page=1)), (dict(source, pages=1), row),
            (dict(source, kind='unknown'), row), (dict(source, url='http://support.lenovo.com/parts'), row),
            (dict(source, url='https://support.lenovo.com/manual.pdf'), row),
            (source, dict(row, scope_urls=['file:///var/tmp/safety.pdf'])),
            (source, dict(row, scope_urls=['https://support.lenovo.com/safety'] * 2)),
            (dict(source, kind='certification'), dict(row, category='fan')),
            (dict(source, kind='accessory'), row),
            (dict(source, kind='accessory'), dict(row, category='display', scope_urls=['https://support.lenovo.com/scope'])),
            (dict(source, kind='accessory'), dict(row, category='adapter', scope_urls=[])),
            (dict(source, kind='specimen'), dict(row, scope_urls=[])),
            (dict(source, kind='option'), dict(row, scope_urls=[])),
        ]:
            self.write_parts(dict(self.payload, sources=self.payload['sources'] + [new_source], parts=self.payload['parts'] + [new_row]))
            with self.assertRaises(ValueError):
                self.build(written=False)
            self.assertFalse((self.base / 'site').exists())

    def test_replacements_are_directed_and_keep_the_exact_source(self):
        self.payload['replacements'] = [
            {'from': '01AB123', 'to': '5B10W12345', 'types': ['9552'], 'title': 'Maker substitution notice',
             'url': 'https://download.lenovo.com/substitutes.pdf#page=2'},
            {'from': '01AB123', 'to': '77XY789', 'types': [], 'title': 'Maker notice, no type scope',
             'url': 'https://support.lenovo.com/us/en/solutions/ht1234',
             'detail': {'es': 'Solo con kit.', 'en': 'Requires kit.'}},
        ]
        site = self.build()
        original = (site / 'es/parts/01A.html').read_text()
        target = (site / 'es/parts/5B1.html').read_text()
        self.assertIn('class="part-replacement-out"', original)
        self.assertLess(original.index('class="part-replacement-out"'), original.index('class="part-sources"'))
        self.assertIn('href="5B1.html#fru-5B10W12345"', original)
        self.assertIn('https://download.lenovo.com/substitutes.pdf#page=2', original)
        self.assertIn('9552', original.split('class="part-replacement-out"', 1)[1])
        self.assertIn('<code>77XY789</code>', original)
        self.assertIn('Solo con kit.', original)
        self.assertFalse((site / 'es/parts/77X.html').exists())
        self.assertIn('class="part-replacement-in"', target)
        self.assertNotIn('class="part-replacement-out"', target)
        self.assertIn('href="01A.html#fru-01AB123"', target)

    def test_equivalents_and_replacements_with_one_known_endpoint(self):
        notice = {'types': ['9552'], 'title': 'Maker substitution notice',
                  'url': 'https://download.lenovo.com/substitutes.pdf#page=2'}
        self.payload['replacements'] = [
            dict(notice, **{'from': '77XY788', 'to': '01AB123'}),
            dict(notice, **{'from': '01AB123', 'to': '5B10W12345', 'kind': 'equivalent',
                            'scope_urls': ['https://download.lenovo.com/manual-700c.pdf']}),
        ]
        site = self.build()
        original = (site / 'es/parts/01A.html').read_text()
        other = (site / 'es/parts/5B1.html').read_text()
        self.assertIn('Equivalentes indicados para esta pieza', original)
        self.assertIn('Equivalente indicado desde la referencia', other)
        self.assertIn('class="part-equivalent-out"', original)
        self.assertIn('href="https://download.lenovo.com/manual-700c.pdf"', original.split('class="part-equivalent-out"', 1)[1])
        self.assertNotIn('class="part-replacement-out"', original)
        self.assertIn('class="part-equivalent-in"', other)
        self.assertNotIn('class="part-replacement-in"', other)
        self.assertIn('<code>77XY788</code>', original)
        self.assertIn('class="part-replacement-in"', original)
        self.assertNotIn('href="77X.html', original)

    def test_rejects_bad_replacement_evidence_before_output(self):
        good = {'from': '01AB123', 'to': '77XY789', 'types': ['9552'], 'title': 'Maker notice',
                'url': 'https://download.lenovo.com/replacements.pdf#page=2'}
        bad = [[dict(good, to=good['from'])], [dict(good, **{'from': '77XY788'})],
               [dict(good, types=['bad!'])], [dict(good, url='javascript:alert(1)')],
               [dict(good, kind='possible')], [dict(good, detail={'es': 'Falta inglés'})], [good, good]]
        for i, rows in enumerate(bad):
            with self.subTest(i=i):
                self.write_parts(dict(self.payload, replacements=rows))
                with self.assertRaises(ValueError):
                    self.build(written=False)
                self.assertFalse((self.base / 'site').exists())

    def test_parts_ui_prioritizes_search_and_keeps_citations_compact(self):
        site = self.build()
        for lang, search, sample, citation, more in (
            ('es', 'Código de pieza (FRU)', 'Ej. 01AV478', 'PDF · pág. 3', 'Mostrar más'),
            ('en', 'Part number (FRU)', 'E.g. 01AV478', 'PDF · p. 3', 'Show more'),
        ):
            with self.subTest(lang=lang):
                body = (site / lang / 'parts.html').read_text()
                self.assertIn(f'<label for="parts-search">{search}</label>', body)
                self.assertIn(f'placeholder="{sample}"', body)
                self.assertIn('id="parts-reset" hidden', body)
                self.assertIn(f'id="parts-more" aria-controls="parts-index" hidden>{more}', body)
                self.assertLess(body.index('id="parts-search"'), body.index('class="parts-coverage"'))
                detail = (site / lang / 'parts/01A.html').read_text()
                self.assertIn(f'https://download.lenovo.com/manual-700c.pdf#page=3" target="_blank" rel="noopener noreferrer">Maker manual 700C · {citation}</a>', detail)
                self.assertIn('href="../models/700c.html#parts"', detail)
                self.assertEqual(body.count(' data-part-code='), 2)

    def test_absent_optional_metadata_preserves_site_and_offline_membership(self):
        site = self.build(written=False)
        self.assertFalse((site / 'es/parts.html').exists())
        self.assertNotIn('parts.html', (site / 'es/index.html').read_text())
        self.assertFalse((site / 'assets/parts.js').exists())
        self.write_parts({'schema_version': 1, 'sources': [], 'parts': []})
        empty_site = build_site(self.base / 'empty-site', data_dir=self.data, offline_download=False)
        self.assertFalse((empty_site / 'es/parts.html').exists())
        dest = build_offline_release(self.base / 'offline-empty', data_dir=self.data)
        with ZipFile(next(dest.glob('*.zip'))) as zipped:
            self.assertFalse(any(name.endswith(('/parts.html', '/parts.js')) for name in zipped.namelist()))

    def test_zip_contains_bilingual_search_and_evidence_without_source_pdfs(self):
        self.write_parts()
        dest = build_offline_release(self.base / 'offline', data_dir=self.data)
        with ZipFile(next(dest.glob('*.zip'))) as zipped:
            root = zipped.namelist()[0].split('/')[0] + '/'
            for path in ('en/parts.html', 'es/parts.html', 'assets/parts.js', 'en/parts/01A.html', 'es/parts/01A.html'):
                self.assertIn(root + path, zipped.namelist())
            self.assertIn(b'manual-700c.pdf#page=3', zipped.read(root + 'es/parts/01A.html'))
            body = zipped.read(root + 'es/parts.html').decode()
            self.assertIn('href="../models/700c.html#parts"', zipped.read(root + 'es/parts/01A.html').decode())
            self.assertIn('src="../assets/parts.js"', body)
            self.assertFalse(any(name.endswith('.pdf') for name in zipped.namelist()))

    def test_invalid_associations_fail_before_output_creation(self):
        changes = {
            'foreign model': lambda p: p['sources'][0].update(model='nothing'),
            'unknown source': lambda p: p['parts'][0].update(source='other'),
            'duplicate id': lambda p: p['sources'].append(copy.deepcopy(p['sources'][0])),
            'duplicate code and source': lambda p: p['parts'].append(copy.deepcopy(p['parts'][0])),
            'source fragment': lambda p: p['sources'][0].update(url=p['sources'][0]['url'] + '#page=3'),
            'unnormalized code': lambda p: p['parts'][0].update(code='01ab123'),
            'not a mixed code': lambda p: p['parts'][0].update(code='1234567'),
            'unknown category': lambda p: p['parts'][0].update(category='unclassified'),
            'bad type': lambda p: p['sources'][0].update(types=['9552', '20L7-AAA']),
            'bad locale': lambda p: p['parts'][0].update(detail={'es': 'Incompleto'}),
            'unpinned page': lambda p: p['parts'][0].update(page=26),
            'non-integer page': lambda p: p['parts'][0].update(page=True),
        }
        for label, change in changes.items():
            with self.subTest(label=label):
                payload = parts_fixture()
                change(payload)
                self.write_parts(payload)
                with self.assertRaises(ValueError):
                    self.build(written=False)
                self.assertFalse((self.base / 'site').exists())

    @unittest.skipUnless(shutil.which('node'), 'Node is required for Parts script checks')
    def test_search_combines_model_and_category_on_same_association(self):
        script = ROOT / 'assets/parts.js'
        self.assertTrue(script.is_file(), 'Parts search script is missing')
        program = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
function el(data={}) {return {dataset:data, hidden:false, value:'', events:{},
  addEventListener(name,fn){this.events[name]=fn;},
  trigger(name){this.events[name]({preventDefault(){}});} };}
const otherCodes = Array.from({length:25}, (_,i) => 'XY'+String(i).padStart(5,'0'));
const rows = ['01AB123','5B10W12345','01AB124',...otherCodes].map(code => el({partCode:code}));
const associations = ['700c:fan 700cs:board','700c:battery','700cs:fan',...otherCodes.map(()=>'700cs:board')];
let focused;
rows.forEach((item,i)=>{
  item.dataset.partPairs=associations[i];
  item.summary={'.part-summary':el(),'.part-summary-models':el()};
  item.querySelector=selector=>selector === '.part-code' ? {focus:()=>focused=item.dataset.partCode} : item.summary[selector];
});
const root = el(); root.querySelectorAll = () => rows;
const classes = new Set(); root.classList = {toggle:(name,on)=>on ? classes.add(name) : classes.delete(name)};
const q = el(), model = el(), category = el(), count = el({format:'{count} parts',partial:'{shown} of {count} parts'}), empty=el();
const controls = el(); controls.hidden = true;
model.options = ['', '700c', '700cs'].map(value => ({value, textContent: value}));
category.options = ['', 'fan', 'board', 'battery'].map(value => ({value, textContent: value}));
const elements = {'parts-index':root,'parts-controls':controls,'parts-search':q,'parts-model':model,
  'parts-category':category,'parts-count':count,'parts-empty':empty,'parts-reset':el(),'parts-more':el()};
const handlers = {};
const loc = {pathname:'/es/parts.html',search:'?q=01ab-12&model=700c&category=board&keep=%20',hash:'',protocol:'http:'};
const history = Object.fromEntries(['replaceState','pushState'].map(method=>[method,(_state,_title,href)=>{
  const parsed = new URL(href,'http://example.test'); loc.search=parsed.search; loc.hash=parsed.hash;
}]));
const w = {location:loc,history,addEventListener:(name,fn)=>handlers[name]=fn};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{document:{getElementById:id=>elements[id]},window:w,URLSearchParams});
function visible(){return rows.filter(r=>!r.hidden).map(r=>r.dataset.partCode);}
assert.deepEqual(visible(),[]); assert.equal(empty.hidden,false);
assert.equal(controls.hidden,false);
category.value='fan'; category.trigger('change');
assert.deepEqual(visible(),['01AB123']);
assert.equal(rows[0].summary['.part-summary-models'].textContent,'700c');
assert.equal(rows[0].summary['.part-summary'].textContent,'fan');
assert.equal(count.textContent,'1 parts'); assert.match(loc.search,/keep=%20/);
q.value='5b10w-12345'; q.trigger('input'); assert.deepEqual(visible(),[]);
category.value=''; category.trigger('change'); assert.deepEqual(visible(),['5B10W12345']);
elements['parts-reset'].trigger('click');
const allCodes=['01AB123','5B10W12345','01AB124',...otherCodes];
assert.deepEqual(visible(),allCodes.slice(0,24));
assert.equal(classes.has('parts-single'),false);
assert.equal(count.textContent,'24 of 28 parts');
assert.equal(elements['parts-reset'].hidden,true);
assert.equal(elements['parts-more'].hidden,false);
assert.equal(loc.search,'?keep=%20');
elements['parts-more'].trigger('click');
assert.deepEqual(visible(),allCodes);
assert.equal(focused,allCodes[24]);
assert.equal(elements['parts-more'].hidden,true);
q.value='XY00024'; q.trigger('input'); assert.deepEqual(visible(),['XY00024']);
assert.equal(classes.has('parts-single'),true);
assert.equal(elements['parts-reset'].hidden,false);
loc.search='?model=700cs&category=fan&q=01AB12';handlers.popstate();
assert.deepEqual(visible(),['01AB124']);
loc.search='?model=700cs'; loc.hash='#fru-XY00024';handlers.popstate();
assert.equal(visible().length,27);
assert.equal(visible().at(-1),'XY00024');
assert.equal(loc.hash,'#fru-XY00024');
loc.search='?model=700c'; loc.hash='#fru-5B10W12345';handlers.popstate();
assert.deepEqual(visible(),['01AB123','5B10W12345']);
assert.equal(loc.hash,'#fru-5B10W12345');
"""
        result = subprocess.run(['node', '-e', program, str(script)], text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
