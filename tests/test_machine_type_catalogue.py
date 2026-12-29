"""Real renderer and data admission for catalogue machine-type lookups."""
from pathlib import Path
import tempfile
import unittest
from html.parser import HTMLParser

import test_build as fixtures
from thinkpad_archive import build_site
from thinkpad_archive.render import Renderer
from thinkpad_archive.validation import load_catalogue, load_locales

ROOT = Path(__file__).resolve().parents[1]


class Tags(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class MachineTypeCatalogue(unittest.TestCase):
    def test_existing_resources_and_machine_variants_stay_distinct_in_catalogue_rows(self):
        data = load_catalogue(ROOT / 'data')
        html = Renderer(data, load_locales(ROOT / 'locales')).home('es/index.html', 'es')
        tags = Tags(html).tags
        rows = {a['data-model-id']: a for tag, a in tags if tag == 'tr' and 'data-model-id' in a}
        self.assertEqual(len(rows), len(data['models']))
        self.assertEqual(rows['t480'].get('data-machine-types'), '20L5 20L6')
        self.assertEqual(rows['t480s'].get('data-machine-types'), '20L7 20L8')
        self.assertEqual(rows['a22m-2629'].get('data-machine-types'), '2633')
        self.assertNotIn('2629', rows['a22m-2629']['data-search'], 'The historical slug is not a machine type')
        self.assertNotIn('3435', rows['x230'].get('data-machine-types', ''))
        self.assertIn('3435', rows['x230-tablet'].get('data-machine-types', '').split())
        self.assertTrue(any(tag == 'details' and a.get('id') == 'catalogue-filter-options' for tag, a in tags))
        self.assertLess(html.index('id="model-search"'), html.index('id="timeline"'))
        self.assertIn('Modelo o tipo de máquina', html)

    def test_optional_source_records_are_validated_before_output_creation(self):
        for bad in ([{'codes':['ZZZZ'], 'url':'https://example.org/source'}],
                    [{'codes':['20L5','20L5'], 'url':'https://example.org/source'}],
                    [{'codes':['20L5'], 'url':'http://example.org/source'}],
                    [{'codes':['20L5'], 'url':'https://example.org/source', 'serial':'not-allowed'}]):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                data = fixtures.fixture_data()
                data['models']['models'][0]['machine_types'] = bad
                fixtures.write_fixture(root / 'data', data)
                with self.assertRaises(ValueError):
                    build_site(root / 'output', data_dir=root / 'data', offline_download=False)
                self.assertFalse((root / 'output').exists())

    def test_valid_sourced_group_is_rendered_and_linked_on_detail(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            data = fixtures.fixture_data()
            data['models']['models'][0]['machine_types'] = [{'codes': ['20L5'], 'url': 'https://example.org/machine-type-source'}]
            fixtures.write_fixture(root / 'data', data)
            path = build_site(root / 'output', data_dir=root / 'data', offline_download=False)
            html = (path / 'es/models/700c.html').read_text()
            self.assertIn('Tipos de máquina', html)
            self.assertIn('href="https://example.org/machine-type-source"', html)
            self.assertIn('20L5</a>', html)
