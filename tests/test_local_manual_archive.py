"""Local archive behavior; no AWS credentials or external network."""
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from thinkpad_archive import manual_archive as m

PDF = b'%PDF-1.4\nlocal archive fixture\n%%EOF\n'
HASH = hashlib.sha256(PDF).hexdigest()
ROOT = Path(__file__).resolve().parents[1]


class LocalArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalogue = self.root / 'documents.json'
        self.docs = [dict(id='manual', title='A manual', url='https://example.com/manual.pdf',
                          sha256=HASH, bytes=len(PDF)),
                     dict(id='ref', title='Reference', url='https://example.com/reference',
                          sha256=None, bytes=None)]
        self.write_docs()
        self.config_path = self.root / 'local.toml'
        self.config_path.write_text('''backend = "local"
local_dir = "copies"
prefix = "manuals"
cache_dir = "cache"
inventory_path = "inventory.sqlite3"
catalogue = "documents.json"
timeout = 10
''')
        self.imports = self.root / 'imports'
        self.imports.mkdir()
        (self.imports / 'not-a-trusted-filename.pdf').write_bytes(PDF)

    def write_docs(self):
        self.catalogue.write_text(json.dumps({'documents': self.docs}))

    def config(self):
        return m.load_config(self.config_path)

    def destination(self, config=None):
        c = config or self.config()
        return c.local_dir / 'manuals' / 'sha256' / (HASH + '.pdf')

    def sync(self, config=None, **kwargs):
        with mock.patch.object(m, 'create_s3', side_effect=AssertionError('AWS forbidden')):
            return m.sync(config or self.config(), import_dirs=[self.imports], **kwargs)

    def test_local_config_needs_no_aws_and_resolves_paths(self):
        c = self.config()
        self.assertEqual(c.backend, 'local')
        self.assertEqual(c.local_dir, self.root / 'copies')
        self.assertEqual(c.account_id, '')
        self.assertEqual(m.status(c)['missing'], 1)
        self.assertFalse(c.local_dir.exists())
        self.assertFalse(c.inventory_path.exists())

    def test_real_copy_verified_and_second_sync_no_acquisition_or_aws(self):
        c = self.config()
        result = self.sync(c)
        self.assertEqual((result['exit_code'], result['archived'], result['stored_bytes']), (0, 1, len(PDF)))
        dest = self.destination(c)
        self.assertEqual(dest.read_bytes(), PDF)
        cached = c.cache_dir / 'sha256' / (HASH + '.pdf')
        self.assertNotEqual(dest.stat().st_ino, cached.stat().st_ino)
        before = (dest.stat().st_mtime_ns, dest.stat().st_ino)
        with mock.patch.object(m, 'imports_index', side_effect=AssertionError('import scan repeated')), \
             mock.patch.object(m, 'acquire', side_effect=AssertionError('acquisition repeated')):
            repeat = self.sync(c)
        self.assertEqual((repeat['exit_code'], repeat['processed']), (0, 0))
        self.assertEqual(before, (dest.stat().st_mtime_ns, dest.stat().st_ino))
        row = m.plan(c)[0]
        self.assertEqual(row['backend'], 'local')
        self.assertEqual(row['destination_path'], str(dest))
        self.assertEqual(row['verification_method'], 'local_sha256')
        self.assertNotIn('s3_key', row)

    def test_duplicate_content_one_local_object(self):
        self.docs.insert(1, dict(self.docs[0], id='second', url='https://example.com/second.pdf'))
        self.write_docs()
        result = self.sync()
        self.assertEqual((result['archived'], result['unique_objects'], result['stored_bytes']), (2, 1, len(PDF)))
        self.assertEqual(len(list(self.config().local_dir.rglob('*.pdf'))), 1)

    def test_duplicate_content_at_exact_destination_budget(self):
        self.docs.insert(1, dict(self.docs[0], id='second', url='https://example.com/second.pdf'))
        self.write_docs()
        c = dataclasses.replace(self.config(), max_total_bytes=len(PDF))
        result = self.sync(c)
        self.assertEqual((result['exit_code'], result['archived'], result['unique_objects']), (0, 2, 1))
        self.assertEqual(result['stored_bytes'], len(PDF))
        self.assertEqual(len(list(c.local_dir.rglob('*.pdf'))), 1)

    def test_new_content_cannot_exceed_occupied_destination_budget(self):
        c = dataclasses.replace(self.config(), max_total_bytes=len(PDF))
        c.local_dir.mkdir()
        (c.local_dir / 'retained-other-file').write_bytes(b'x')
        cached = c.cache_dir / 'sha256' / (HASH + '.pdf')
        cached.parent.mkdir(parents=True)
        cached.write_bytes(PDF)
        result = self.sync(c)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(result['archived'], 0)
        self.assertFalse(self.destination(c).exists())
        self.assertEqual((c.local_dir / 'retained-other-file').read_bytes(), b'x')

    def test_existing_valid_file_adopted_without_rewrite(self):
        dest = self.destination()
        dest.parent.mkdir(parents=True)
        dest.write_bytes(PDF)
        stat = dest.stat()
        result = self.sync()
        self.assertEqual(result['archived'], 1)
        self.assertEqual((dest.stat().st_ino, dest.stat().st_mtime_ns), (stat.st_ino, stat.st_mtime_ns))

    def test_existing_corrupt_file_is_not_overwritten_or_archived(self):
        dest = self.destination()
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b'%PDF-bad')
        result = self.sync()
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(result['archived'], 0)
        self.assertEqual(dest.read_bytes(), b'%PDF-bad')

    def test_verify_detects_corruption_and_missing_file_can_be_repaired(self):
        self.assertEqual(self.sync()['archived'], 1)
        c = self.config()
        dest = self.destination(c)
        dest.write_bytes(b'%PDF-corrupt')
        with mock.patch.object(m, 'create_s3', side_effect=AssertionError('AWS forbidden')):
            result = m.verify(c)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(result['archived'], 0)
        dest.unlink()
        result = self.sync(c)
        self.assertEqual(result['archived'], 1)
        self.assertEqual(dest.read_bytes(), PDF)
        with mock.patch.object(m, 'create_s3', side_effect=AssertionError('AWS forbidden')):
            self.assertEqual(m.verify(c)['exit_code'], 0)

    def test_target_change_and_s3_legacy_identity_are_independent(self):
        c = self.config()
        self.assertEqual(self.sync(c)['archived'], 1)
        changed = m.load_config(self.config_path, local_dir=str(self.root / 'other'))
        self.assertNotEqual(c.target_fingerprint, changed.target_fingerprint)
        self.assertEqual(m.status(changed)['archived'], 0)
        legacy = m.load_config(self.config_path, backend='s3', local_dir=None,
                               account_id='123456789012', region='eu-central-1', bucket='valid-bucket')
        self.assertEqual(legacy.target_fingerprint, m.fingerprint(['123456789012', 'valid-bucket', 'manuals']))
        self.assertEqual(m.status(legacy)['archived'], 0)
        self.assertEqual(self.sync(changed)['archived'], 1)

    def test_failed_publication_remains_pending_and_restart_adopts_published_file(self):
        c = self.config()
        # Interrupt after publication but before recording success.
        from thinkpad_archive import local_manual_archive as local
        original = local.verify_local_object
        seen = []
        def interrupted(config, row):
            seen.append(Path(row['destination_path']).exists())
            if len(seen) == 1:
                raise OSError('synthetic post-publication failure')
            return original(config, row)
        with mock.patch.object(local, 'verify_local_object', side_effect=interrupted):
            result = self.sync(c)
        self.assertEqual(seen, [True])
        self.assertEqual((result['archived'], result['pending']), (0, 1))
        dest = self.destination(c)
        inode = dest.stat().st_ino
        result = self.sync(c)
        self.assertEqual((result['archived'], result['pending']), (1, 0))
        self.assertEqual(dest.stat().st_ino, inode)

    def durability_retry_case(self, command):
        c = self.config()
        dest = self.destination(c)
        original_fsync = m.fsync_dir
        failures = []
        def fail_published_directory(path):
            if Path(path) == dest.parent and dest.exists():
                failures.append(str(path))
                raise OSError('synthetic destination fsync failure')
            return original_fsync(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=fail_published_directory):
            initial = self.sync(c)
        self.assertEqual((initial['archived'], initial['pending']), (0, 1))
        self.assertGreaterEqual(len(failures), 2)
        self.assertEqual(dest.read_bytes(), PDF)
        failures.clear()
        # An unresolved barrier must stay non-success under both retry APIs.
        with mock.patch.object(m, 'fsync_dir', side_effect=fail_published_directory):
            refused = self.sync(c) if command == 'sync' else m.verify(c)
        self.assertEqual((refused['exit_code'], refused['archived'], refused['pending']), (1, 0, 1))
        self.assertGreater(len(failures), 0)
        seen = []
        def record_directory(path):
            seen.append(Path(path))
            return original_fsync(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=record_directory):
            accepted = self.sync(c) if command == 'sync' else m.verify(c)
        self.assertEqual((accepted['exit_code'], accepted['archived'], accepted['pending']), (0, 1, 0))
        self.assertIn(dest.parent, seen)
        self.assertIn(c.local_dir.parent, seen)

    def test_sync_retries_failed_publication_durability_before_success(self):
        self.durability_retry_case('sync')

    def test_verify_retries_failed_publication_durability_before_success(self):
        self.durability_retry_case('verify')

    def test_adoption_requires_file_and_directory_persistence(self):
        dest = self.destination()
        dest.parent.mkdir(parents=True)
        dest.write_bytes(PDF)
        original = os.fsync
        observed = []
        def observe(fd):
            observed.append(os.fstat(fd).st_ino)
            return original(fd)
        with mock.patch('os.fsync', side_effect=observe):
            result = self.sync()
        self.assertEqual(result['archived'], 1)
        self.assertIn(dest.stat().st_ino, observed)
        self.assertIn(dest.parent.stat().st_ino, observed)

    def test_failed_ancestor_persistence_is_retried_without_false_success(self):
        c = self.config()
        original = m.fsync_dir
        def fail_root_parent(path):
            if Path(path) == c.local_dir.parent:
                raise OSError('synthetic ancestor fsync failure')
            return original(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=fail_root_parent):
            first = self.sync(c)
        self.assertEqual((first['archived'], first['pending']), (0, 1))
        self.assertFalse(self.destination(c).exists())
        seen = []
        def record(path):
            seen.append(Path(path))
            return original(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=record):
            result = self.sync(c)
        self.assertEqual(result['archived'], 1)
        self.assertIn(c.local_dir.parent, seen)

    def test_nested_multi_source_keeps_shared_ancestor_obligation(self):
        self.config_path.write_text(self.config_path.read_text().replace('local_dir = "copies"',
                                                                         'local_dir = "new/parents/copies"'))
        self.docs.insert(1, dict(self.docs[0], id='second', url='https://example.com/second.pdf'))
        self.write_docs()
        c = self.config()
        original = m.fsync_dir
        def fail_shared(path):
            if Path(path) == self.root:
                raise OSError('synthetic shared-ancestor failure')
            return original(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=fail_shared):
            initial = self.sync(c)
            following = m.verify(c)
        self.assertEqual((initial['archived'], initial['pending']), (0, 2))
        self.assertEqual((following['exit_code'], following['archived'], following['pending']), (1, 0, 2))
        rows = list(m.read_receipts(c).values())
        self.assertTrue(all(r['persistence_anchor'] == str(self.root) for r in rows))
        result = m.verify(c)
        self.assertEqual((result['exit_code'], result['archived'], result['unique_objects']), (0, 2, 1))

    def test_grouped_verify_honors_longest_saved_anchor(self):
        self.config_path.write_text(self.config_path.read_text().replace('local_dir = "copies"',
                                                                         'local_dir = "new/parents/copies"'))
        self.docs.insert(1, dict(self.docs[0], id='second', url='https://example.com/second.pdf'))
        self.write_docs()
        c = self.config()
        self.assertEqual(self.sync(c)['archived'], 2)
        rows = list(m.read_receipts(c).values())
        with m.inventory_db(c) as db:
            rows[0]['persistence_anchor'] = str(c.local_dir.parent)
            rows[1]['persistence_anchor'] = str(self.root)
            rows[1]['status'] = 'pending'
            for row in rows:m.save_receipt(db, c, row)
        original = m.fsync_dir
        def fail_shared(path):
            if Path(path) == self.root:raise OSError('synthetic longest-anchor failure')
            return original(path)
        with mock.patch.object(m, 'fsync_dir', side_effect=fail_shared):
            result = m.verify(c)
        self.assertEqual((result['exit_code'], result['archived'], result['pending']), (1, 0, 2))
        self.assertEqual(m.verify(c)['archived'], 2)

    def test_symlinked_destination_component_cannot_escape(self):
        c = self.config()
        c.local_dir.mkdir()
        outside = self.root / 'outside'
        outside.mkdir()
        (c.local_dir / 'manuals').symlink_to(outside, target_is_directory=True)
        result = self.sync(c)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(result['archived'], 0)
        self.assertEqual(list(outside.iterdir()), [])

    def test_budget_and_invalid_config_refuse_without_false_success(self):
        c = dataclasses.replace(self.config(), max_total_bytes=len(PDF)-1)
        # No oversized import tree: exercise the acquisition/destination budget,
        # not the separate import-index configuration guard.
        with mock.patch.object(m, 'create_s3', side_effect=AssertionError('AWS forbidden')):
            self.assertEqual(m.sync(c)['archived'], 0)
        self.assertFalse(self.destination(c).exists())
        for overrides in [dict(backend='typo'), dict(local_dir=None),
                          dict(local_dir=str(self.root / 'cache')), dict(local_dir=str(self.root / 'cache/sub'))]:
            with self.assertRaises(ValueError):
                m.load_config(self.config_path, **overrides)

    def test_local_cli_sync_verify_exports_without_sdk_or_network(self):
        script = '''import builtins,runpy,sys
original=builtins.__import__
def guarded(name,*a,**k):
    if name.startswith(('boto3','botocore')): raise RuntimeError('AWS imported')
    return original(name,*a,**k)
builtins.__import__=guarded
def no_net(event,args):
    if event.startswith('socket.'):raise RuntimeError('network forbidden')
sys.addaudithook(no_net)
sys.argv=['tools/archive_manuals.py','--config',sys.argv[1],*sys.argv[2:]]
runpy.run_path('tools/archive_manuals.py',run_name='__main__')
'''
        for args in [['sync','--import-dir',str(self.imports)], ['verify'], ['status'],
                     ['export','--format','json','--output',str(self.root/'export.json')],
                     ['export','--format','csv','--output',str(self.root/'export.csv')]]:
            child = subprocess.run([sys.executable,'-c',script,str(self.config_path),*args],
                                   cwd=ROOT,capture_output=True,text=True,timeout=15)
            self.assertEqual(child.returncode, 0, child.stderr)
        exported = json.loads((self.root/'export.json').read_text())
        self.assertEqual(exported['summary']['archived'], 1)
        self.assertEqual(exported['documents'][0]['destination_path'], str(self.destination()))
        self.assertTrue((self.root/'export.csv').read_text().startswith('backend,'))


if __name__ == '__main__':
    unittest.main()
