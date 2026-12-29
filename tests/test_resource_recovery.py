import json
from pathlib import Path
import shutil
import tempfile
import unittest

from thinkpad_archive import build_site

ROOT = Path(__file__).resolve().parents[1]
R32_SOURCE = 'https://download.lenovo.com/pccbbs/mobiles_pdf/02r2914.pdf'
R32_COPY = 'https://ps-2.kev009.com/pccbbs/mobiles_pdf/02r2914.pdf'
T480_MANUAL = 'https://download.lenovo.com/pccbbs/mobiles_pdf/t480_hmm_en.pdf'
T480_SUPPORT = 'https://pcsupport.lenovo.com/gb/en/products/laptops-and-netbooks/thinkpad-t-series-laptops/thinkpad-t480-type-20l5-20l6/downloads/driver-list'
R40_COPY = 'https://ps-2.kev009.com/pccbbs/mobiles_pdf/13n6183.pdf'


def section(page, element_id):
    return page.split(f'<section id="{element_id}"', 1)[1].split('</section>', 1)[0]


class ResourceRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)
        cls.site = build_site(cls.work / 'web', offline_download=False)
        legacy = cls.work / 'legacy-data'
        shutil.copytree(ROOT / 'data', legacy, ignore=shutil.ignore_patterns('profiles.json'))
        cls.legacy = build_site(cls.work / 'legacy', data_dir=legacy, offline_download=False)

    def page(self, name, lang='es', *, legacy=False):
        return ((self.legacy if legacy else self.site) / lang / 'models' / f'{name}.html').read_text()

    def test_t480_repair_specifications_and_official_support_are_distinct(self):
        for lang, labels in [('es', ('Manual de reparación', 'Especificaciones', 'Soporte oficial')),
                             ('en', ('Repair manual', 'Specifications', 'Official support'))]:
            for legacy in (False, True):
                with self.subTest(lang=lang, legacy=legacy):
                    page = self.page('t480', lang, legacy=legacy)
                    self.assertIn('id="model-resources"', page)
                    resources = section(page, 'model-resources')
                    for label in labels:
                        self.assertIn(label, resources)
                    self.assertIn(f'href="{T480_MANUAL}" target="_blank" rel="noopener noreferrer"', resources)
                    self.assertIn('ThinkPad_T480_Spec.PDF', resources)
                    self.assertIn(f'href="{T480_SUPPORT}" target="_blank" rel="noopener noreferrer"', resources)
                    self.assertIn(T480_SUPPORT, section(page, 'drivers'))
                    self.assertNotIn(T480_MANUAL, self.page('t480s', lang, legacy=legacy))
                    self.assertNotIn(T480_SUPPORT, self.page('t480s', lang, legacy=legacy))

    def test_r32_prefers_archive_copy_but_keeps_dated_original_in_same_document(self):
        for lang in ('es', 'en'):
            with self.subTest(lang=lang):
                page = self.page('r32', lang)
                self.assertIn('id="model-resources"', page)
                self.assertIn(R32_COPY, section(page, 'model-resources'))
                documents = section(page, 'manuals')
                self.assertIn('404', documents)
                self.assertIn('datetime="2026-12-29"', documents)
                self.assertRegex(documents, r'href="' + R32_COPY.replace('.', r'\.') + r'"[^>]*>[^<]+')
                self.assertRegex(documents, r'href="' + R32_SOURCE.replace('.', r'\.') + r'"[^>]*>[^<]+')
                self.assertLess(documents.index(R32_COPY), documents.index(R32_SOURCE))

    def test_historical_copy_stays_with_exact_model_and_other_sections_still_work(self):
        self.assertIn(R40_COPY, self.page('r40'))
        self.assertNotIn(R40_COPY, self.page('r40e'))
        self.assertIn('404', section(self.page('r40e'), 'manuals'))
        self.assertNotIn(R32_COPY, self.page('701c'))
        x230 = self.page('x230')
        self.assertIn('id="package-search"', section(x230, 'drivers'))
        self.assertIn('class="firmware-warning"', section(x230, 'firmware'))
        self.assertNotIn('data-package-search=', section(x230, 'firmware'))

    def test_model_without_exact_support_offers_only_labelled_general_search(self):
        page = self.page('x201si')
        self.assertIn('id="model-resources"', page)
        resources = section(page, 'model-resources')
        self.assertIn('Sin enlace directo para este modelo', resources)
        self.assertIn('https://pcsupport.lenovo.com/es/es', resources)
        self.assertNotIn('/downloads/driver-list', resources)
        self.assertNotIn('class="model-resources"', (self.site / 'es/index.html').read_text())

    def test_invalid_resource_bindings_fail_before_output(self):
        invalid = [
            ({'not-a-model': T480_SUPPORT}, {}, []),
            ({'t480': 'https://example.org/not-official'}, {}, []),
            ({}, {'https://example.org/not-catalogued.pdf': '2026-12-29'}, []),
            ({}, {R32_SOURCE: '2026-02-31'}, []),
            ({}, {R32_SOURCE: '2026-12-29'}, [{'model_id': 't480', 'document_id': 'manual-02r2914', 'url': R32_COPY, 'title': 'IBM'}]),
            ({}, {}, [{'model_id': 'r32', 'document_id': 'manual-02r2914', 'url': R32_COPY, 'title': 'IBM'}]),
        ]
        fixtures = self.work / 'invalid-data'
        shutil.copytree(ROOT / 'data', fixtures)
        for i, (support, missing, alternatives) in enumerate(invalid):
            with self.subTest(i=i):
                (fixtures / 'resources.json').write_text(json.dumps({
                    'schema_version': 1, 'official_support': support,
                    'unavailable': missing, 'alternatives': alternatives,
                }))
                output = self.work / f'invalid-{i}'
                with self.assertRaises(ValueError):
                    build_site(output, data_dir=fixtures, offline_download=False)
                self.assertFalse(output.exists())
