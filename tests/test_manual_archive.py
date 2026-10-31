"""Offline tests: no credentials, real AWS calls or source downloads."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PDF = b'%PDF-1.4\nmanual fixture\n%%EOF\n'
DIGEST = hashlib.sha256(PDF).hexdigest()


def api():
    spec = importlib.util.find_spec('thinkpad_archive.manual_archive')
    assert spec is not None, 'manual archival API must exist'
    from thinkpad_archive import manual_archive
    return manual_archive


class OfflineInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalogue = self.root / 'documents.json'
        self.documents = [dict(id='one', title='Manual', url='https://example.com/a.pdf',
                               sha256=DIGEST, bytes=len(PDF)),
                          dict(id='reference', title='Reference', url='https://example.com/info',
                               sha256=None, bytes=None)]
        self.write_documents()
        self.config_path = self.root / 'config.toml'
        self.config_path.write_text('''account_id = "123456789012"
region = "eu-west-1"
bucket = "private-manual-test"
prefix = "manuals"
cache_dir = "cache"
inventory_path = "inventory.sqlite3"
catalogue = "documents.json"
max_file_bytes = 134217728
max_total_bytes = 3221225472
timeout = 10
''')

    def write_documents(self):
        self.catalogue.write_text(json.dumps({'documents': self.documents}))

    def config(self):
        return api().load_config(self.config_path)

    def test_offline_plan_has_exact_counts_without_creating_state(self):
        m = api()
        config = self.config()
        with mock.patch('socket.getaddrinfo', side_effect=AssertionError('network forbidden')):
            summary = m.status(config)
            plan = m.plan(config)
        self.assertEqual(summary['total'], 2)
        self.assertEqual(summary['missing'], 1)
        self.assertEqual(summary['skipped_non_pdf'], 1)
        self.assertEqual(summary['archived'], 0)
        self.assertEqual(plan[0]['status'], 'missing')
        self.assertFalse(config.inventory_path.exists())
        self.assertFalse(config.cache_dir.exists())

    def test_paths_are_config_relative_not_working_directory(self):
        config = self.config()
        self.assertEqual(config.cache_dir, self.root / 'cache')
        self.assertEqual(config.catalogue, self.catalogue)
        self.assertEqual(config.inventory_path, self.root / 'inventory.sqlite3')

    def test_identity_binds_expected_hash_size_and_canonical_url(self):
        m = api()
        row = self.documents[0]
        canonical = dict(row, url='https://EXAMPLE.com/a.pdf#page=3')
        self.assertEqual(m.source_identity(row), m.source_identity(canonical))
        for changed in [dict(row, sha256='0' * 64), dict(row, bytes=2),
                        dict(row, url='https://example.com/b.pdf')]:
            self.assertNotEqual(m.source_identity(row), m.source_identity(changed))
        self.assertNotEqual(self.config().target_fingerprint,
                            m.load_config(self.config_path, bucket='other-private-bucket').target_fingerprint)

    def test_invalid_config_and_credential_urls_refuse_without_echo(self):
        m = api()
        self.config_path.write_text(self.config_path.read_text() + 'aws_secret_access_key="not-a-real-key"\n')
        with self.assertRaises(ValueError) as caught:
            m.load_config(self.config_path)
        self.assertNotIn('not-a-real-key', str(caught.exception))
        with self.assertRaises(ValueError):
            m.source_identity(dict(self.documents[0], url='https://user:private@example.com/a.pdf'))

    def test_normal_cli_offline_without_boto3(self):
        script = """import builtins,runpy,sys
original=builtins.__import__
def guarded(name,*a,**k):
    if name.startswith(('boto3','botocore')): raise AssertionError('SDK imported offline')
    return original(name,*a,**k)
builtins.__import__=guarded
sys.argv=['tools/archive_manuals.py','--config',sys.argv[1],'status','--json']
runpy.run_path('tools/archive_manuals.py',run_name='__main__')
"""
        child = subprocess.run([sys.executable, '-c', script, str(self.config_path)],
                               cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(json.loads(child.stdout)['missing'], 1)


class DownloadTests(unittest.TestCase):
    def test_streaming_pdf_validates_hash_size_and_closes(self):
        m = api()
        response = FakeResponse(PDF)
        connection = FakeConnection(response)
        with tempfile.TemporaryDirectory() as root:
            target = Path(root) / 'file.part'
            result = m.download_stream('https://example.com/a.pdf', target,
                                       DIGEST, len(PDF), 1024, 10,
                                       connection_factory=lambda *args: connection)
            self.assertEqual(target.read_bytes(), PDF)
            self.assertEqual(result['sha256'], DIGEST)
            self.assertEqual(result['bytes'], len(PDF))
        self.assertTrue(connection.closed)

    def test_pdf_hash_size_html_and_limits_rejected(self):
        m = api()
        cases = [(b'<html>not a PDF</html>', None, None, 1024, ''),
                 (PDF, '0' * 64, len(PDF), 1024, ''),
                 (PDF, DIGEST, len(PDF) + 1, 1024, ''),
                 (PDF, None, None, 5, ''),
                 (PDF, None, None, 1024, 'text/html')]
        for body, digest, size, maximum, content_type in cases:
            with self.subTest(case=cases.index((body, digest, size, maximum, content_type))):
                with tempfile.TemporaryDirectory() as root:
                    target = Path(root) / 'file.part'
                    connection = FakeConnection(FakeResponse(body, content_type=content_type))
                    with self.assertRaises(ValueError):
                        m.download_stream('https://example.com/a.pdf', target,
                                          digest, size, maximum, 10,
                                          connection_factory=lambda *args: connection)
                    self.assertFalse(target.exists())

    def test_redirect_to_private_or_credentials_refused_before_connection(self):
        m = api()
        for destination in ['http://127.0.0.1/a.pdf', 'http://169.254.169.254/a.pdf',
                            'http://[::1]/a.pdf', 'https://user:private@example.com/a.pdf',
                            'http://localhost/a.pdf']:
            calls = []
            def connect(url, timeout):
                calls.append(url)
                return FakeConnection(FakeResponse(b'', status=302, location=destination))
            with tempfile.TemporaryDirectory() as root:
                with self.assertRaises(ValueError):
                    m.download_stream('https://example.com/a.pdf', Path(root) / 'file.part',
                                      None, None, 1024, 10, connection_factory=connect)
            self.assertEqual(len(calls), 1)

    def test_finite_redirect_chain_and_whole_download_timeout(self):
        m = api()
        calls = []
        def connect(url, timeout):
            calls.append(url)
            return FakeConnection(FakeResponse(b'', status=302,
                                  location='https://example.com/' + str(len(calls)) + '.pdf'))
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                m.download_stream('https://example.com/a.pdf', Path(root) / 'file.part',
                                  None, None, 1024, 10, connection_factory=connect)
        self.assertLessEqual(len(calls), 6)
        with mock.patch('subprocess.run', side_effect=subprocess.TimeoutExpired('worker', 1)):
            with tempfile.TemporaryDirectory() as root:
                with self.assertRaises(TimeoutError):
                    m.download_pdf('https://example.com/a.pdf', Path(root) / 'file.part',
                                   None, None, 1024, 1)

    def test_public_dns_connection_is_pinned_and_mixed_private_dns_refused(self):
        from tools import check_external_links
        with mock.patch.object(check_external_links.socket, 'getaddrinfo', return_value=[
            (2, 1, 6, '', ('93.184.216.34', 443)), (2, 1, 6, '', ('10.0.0.1', 443))]):
            with self.assertRaises(ValueError):
                check_external_links.open_public_connection('https://example.com/a.pdf', 2)


class FakeResponse(io.BytesIO):
    def __init__(self, body, status=200, location=None, content_type='application/pdf'):
        super().__init__(body)
        self.status = status
        self.headers = {'Content-Type': content_type}
        if location:
            self.headers['Location'] = location

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class FakeConnection:
    def __init__(self, response):
        self.response = response
        self.closed = False

    def request(self, *args, **kwargs):
        pass

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


class SyncTests(unittest.TestCase):
    setUp = OfflineInventoryTests.setUp
    write_documents = OfflineInventoryTests.write_documents
    config = OfflineInventoryTests.config

    def fetch(self, url, target, expected_hash, expected_size, maximum, timeout):
        self.downloads.append(url)
        Path(target).write_bytes(PDF)
        return {'sha256': DIGEST, 'bytes': len(PDF), 'final_url': url}

    def run_sync(self, client=None, **kwargs):
        if not hasattr(self, 'downloads'):
            self.downloads = []
        return api().sync(self.config(), s3=client or self.client,
                          downloader=self.fetch, **kwargs)

    def test_cli_sdk_errors_do_not_emit_traceback_or_private_exception(self):
        m = api()
        stderr = io.StringIO()
        class SDKFailure(Exception):
            pass
        with mock.patch.object(m, 'create_s3', side_effect=SDKFailure('private upstream details')):
            with contextlib.redirect_stderr(stderr):
                result = m.main(['--config', str(self.config_path), 'sync', '--limit', '1'])
        self.assertEqual(result, 2)
        self.assertNotIn('private', stderr.getvalue())
        self.assertNotIn('Traceback', stderr.getvalue())

    def test_dependency_failure_precedes_download_and_has_configuration_exit(self):
        m = api()
        downloads = []
        with mock.patch.object(m, 'create_s3', side_effect=ValueError('install SDK')):
            with self.assertRaises(ValueError):
                m.sync(self.config(), downloader=lambda *args: downloads.append(True))
        self.assertEqual(len(downloads), 0)

    def test_import_final_redirect_url_is_retained(self):
        root = self.root / 'imports'
        root.mkdir()
        (root / 'manual.pdf').write_bytes(PDF)
        self.documents[0].update(sha256=None, bytes=None)
        self.write_documents()
        final_url = 'https://cdn.example.com/final.pdf'
        (root / 'manual-imports.json').write_text(json.dumps({'documents': [{
            'url': self.documents[0]['url'], 'final_url': final_url,
            'path': 'manual.pdf', 'sha256': DIGEST, 'bytes': len(PDF)}]}))
        self.client = FakeS3()
        self.assertEqual(self.run_sync(import_dirs=[root])['exit_code'], 0)
        self.assertEqual(api().plan(self.config())[0]['final_url'], final_url)

    def test_known_size_caps_stream_before_excessive_writes(self):
        m = api()
        config = self.config()
        seen = []
        def download(url, target, digest, size, maximum, timeout):
            seen.append(maximum)
            Path(target).write_bytes(PDF)
            return {'final_url': url}
        self.assertEqual(m.sync(config, s3=FakeS3(), downloader=download)['exit_code'], 0)
        self.assertEqual(seen, [len(PDF)])

    def test_verify_unknown_failure_preserves_pending_no_new_put(self):
        self.client = FakeS3(ambiguous=True)
        self.run_sync()
        self.client.head_failure = True
        result = api().verify(self.config(), s3=self.client)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(api().plan(self.config())[0]['status'], 'pending')
        self.assertEqual(self.run_sync()['exit_code'], 1)
        self.assertEqual(len(self.client.puts), 1)

    def test_no_remote_budget_space_stops_before_acquiring_new_source(self):
        m = api()
        config = m.load_config(self.config_path, max_total_bytes=len(PDF))
        self.downloads = []
        self.assertEqual(m.sync(config, s3=FakeS3(), downloader=self.fetch)['exit_code'], 0)
        self.documents.insert(1, dict(self.documents[0], id='unknown', sha256=None, bytes=None,
                                     url='https://example.com/unknown.pdf'))
        self.write_documents()
        self.downloads.clear()
        result = m.sync(config, s3=FakeS3(), downloader=self.fetch)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(len(self.downloads), 0)

    def test_symlinked_cache_subdirectory_is_rejected(self):
        outside = self.root / 'outside'
        outside.mkdir()
        config = self.config()
        config.cache_dir.mkdir()
        (config.cache_dir / 'sha256').symlink_to(outside, target_is_directory=True)
        self.client = FakeS3()
        result = self.run_sync()
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(len(self.client.puts), 0)
        self.assertEqual(len(list(outside.iterdir())), 0)

    def test_cli_verbs_and_exports_are_usable_without_sdk_when_no_work(self):
        self.documents = [self.documents[1]]
        self.write_documents()
        for verb in ['sync', 'retry-missing', 'verify']:
            child = subprocess.run([sys.executable, 'tools/archive_manuals.py', '--config',
                                    str(self.config_path), verb, '--limit', '1'],
                                   cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(json.loads(child.stdout)['processed'], 0)
        output = self.root / 'inventory.csv'
        child = subprocess.run([sys.executable, 'tools/archive_manuals.py', '--config',
                                str(self.config_path), 'export', '--format', 'csv',
                                '--output', str(output)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertIn('skipped_non_pdf', output.read_text())

    def test_read_receipts_closes_readonly_database(self):
        self.client = FakeS3()
        self.run_sync()
        m = api()
        connections = []
        original = m.sqlite3.connect
        def connect(*args, **kwargs):
            connection = original(*args, **kwargs)
            connections.append(connection)
            return connection
        with mock.patch.object(m.sqlite3, 'connect', side_effect=connect):
            m.read_receipts(self.config())
        self.assertEqual(len(connections), 1)
        with self.assertRaises(m.sqlite3.ProgrammingError):
            connections[0].execute('SELECT 1')

    def test_success_is_verified_conditional_and_second_sync_is_zero_io(self):
        self.client = FakeS3()
        result = self.run_sync()
        self.assertEqual(result['exit_code'], 0)
        summary = api().status(self.config())
        self.assertEqual(summary['archived'], 1)
        self.assertEqual(summary['stored_bytes'], len(PDF))
        self.assertEqual(len(self.client.puts), 1)
        self.assertEqual(len(self.client.heads), 1)
        put = self.client.puts[0]
        self.assertEqual(put['IfNoneMatch'], '*')
        self.assertEqual(put['ExpectedBucketOwner'], '123456789012')
        self.assertEqual(put['ServerSideEncryption'], 'AES256')
        row = api().plan(self.config())[0]
        self.assertEqual(row['status'], 'archived')
        self.assertEqual(row['sha256'], DIGEST)
        self.assertEqual(row['version_id'], 'v1')
        self.assertTrue(row['verified_at'])
        before = (len(self.client.puts), len(self.client.heads), len(self.downloads))
        result = self.run_sync()
        self.assertEqual(result['exit_code'], 0)
        self.assertEqual(before, (len(self.client.puts), len(self.client.heads), len(self.downloads)))
        with mock.patch.object(api(), 'create_s3', side_effect=AssertionError('SDK must stay idle')):
            self.assertEqual(api().sync(self.config())['exit_code'], 0)

    def test_download_failure_is_failed_never_archived_and_batch_continues(self):
        m = api()
        self.documents.insert(0, dict(self.documents[0], id='bad', url='https://example.com/bad.pdf', sha256=None))
        self.write_documents()
        client = FakeS3()
        def fetch(url, *args):
            if 'bad.pdf' in url:
                raise OSError('sensitive upstream token intentionally not copied')
            return self.fetch(url, *args)
        self.downloads = []
        result = m.sync(self.config(), s3=client, downloader=fetch)
        self.assertEqual(result['exit_code'], 1)
        rows = m.plan(self.config())
        self.assertEqual([r['status'] for r in rows], ['failed', 'archived', 'skipped_non_pdf'])
        self.assertNotIn('sensitive', json.dumps(rows))

    def test_changed_target_or_source_cannot_skip_receipt(self):
        self.client = FakeS3()
        self.run_sync()
        m = api()
        config = m.load_config(self.config_path, prefix='other-manuals')
        self.assertEqual(m.status(config)['missing'], 1)
        m.sync(config, s3=self.client, downloader=self.fetch)
        self.assertEqual(len(self.client.puts), 2)
        self.documents[0]['url'] = 'https://example.com/changed.pdf'
        self.write_documents()
        self.assertEqual(m.status(self.config())['missing'], 1)

    def test_corrupt_cache_is_not_uploaded(self):
        config = self.config()
        cache = config.cache_dir / 'sha256' / (DIGEST + '.pdf')
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b'%PDF-corrupt')
        self.client = FakeS3()
        self.downloads = []
        def fail(*args):
            raise OSError('offline')
        result = api().sync(config, s3=self.client, downloader=fail)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(len(self.client.puts), 0)
        self.assertEqual(api().status(config)['archived'], 0)

    def test_ambiguous_put_persists_intent_and_reconciles_without_second_put(self):
        self.client = FakeS3(ambiguous=True)
        result = self.run_sync()
        self.assertEqual(result['exit_code'], 1)
        row = api().plan(self.config())[0]
        self.assertEqual(row['status'], 'pending')
        self.assertEqual(row['sha256'], DIGEST)
        self.assertTrue(row['intent_at'])
        self.assertEqual(api().status(self.config())['archived'], 0)
        self.client.ambiguous = False
        result = self.run_sync()
        self.assertEqual(result['exit_code'], 0)
        self.assertEqual(len(self.client.puts), 1)
        self.assertEqual(api().status(self.config())['archived'], 1)

    def test_no_success_until_head_verifies_and_unknown_reconcile_never_reputs(self):
        self.client = FakeS3(head_failure=True)
        self.assertEqual(self.run_sync()['exit_code'], 1)
        self.assertEqual(api().status(self.config())['archived'], 0)
        self.assertEqual(self.run_sync()['exit_code'], 1)
        self.assertEqual(len(self.client.puts), 1)
        self.client.head_failure = False
        self.assertEqual(self.run_sync()['exit_code'], 0)
        self.assertEqual(len(self.client.puts), 1)

    def test_existing_conditional_conflict_requires_checksum_validation(self):
        self.client = FakeS3()
        self.client.objects[self.config().object_key(DIGEST)] = PDF
        self.assertEqual(self.run_sync()['exit_code'], 0)
        self.assertEqual(len(self.client.puts), 1)
        self.assertEqual(len(self.client.heads), 1)
        self.assertEqual(api().status(self.config())['archived'], 1)

    def test_duplicate_content_has_one_put_one_verified_object(self):
        self.documents.insert(1, dict(self.documents[0], id='two', url='https://example.com/two.pdf'))
        self.write_documents()
        self.client = FakeS3()
        self.assertEqual(self.run_sync()['exit_code'], 0)
        self.assertEqual(len(self.client.puts), 1)
        self.assertEqual(len(self.downloads), 1)
        self.assertEqual(api().status(self.config())['archived'], 2)
        self.assertEqual(api().status(self.config())['unique_objects'], 1)

    def test_head_without_checksum_falls_back_to_exact_version_get(self):
        self.client = FakeS3(no_checksum=True)
        self.assertEqual(self.run_sync()['exit_code'], 0)
        self.assertEqual(len(self.client.gets), 1)
        self.assertEqual(self.client.gets[0]['VersionId'], 'v1')

    def test_corrupt_remote_never_archived(self):
        self.client = FakeS3(corrupt=True)
        self.assertEqual(self.run_sync()['exit_code'], 1)
        self.assertEqual(api().status(self.config())['archived'], 0)

    def test_verify_detects_deleted_remote_and_retry_recreates_only_missing(self):
        self.client = FakeS3()
        self.run_sync()
        self.client.objects.clear()
        result = api().verify(self.config(), s3=self.client)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(api().status(self.config())['archived'], 0)
        self.assertEqual(self.run_sync()['exit_code'], 0)
        self.assertEqual(len(self.client.puts), 2)

    def test_import_hash_files_and_unknown_url_manifest_avoid_download(self):
        root = self.root / 'imports'
        root.mkdir()
        (root / (DIGEST + '.pdf')).write_bytes(PDF)
        self.documents.insert(1, dict(self.documents[0], id='unknown', sha256=None, bytes=None,
                                      url='https://example.com/unknown.pdf'))
        self.write_documents()
        (root / 'manual-imports.json').write_text(json.dumps({'documents': [
            {'url': 'https://example.com/unknown.pdf', 'path': DIGEST + '.pdf',
             'sha256': DIGEST, 'bytes': len(PDF)}]}))
        self.client = FakeS3()
        self.assertEqual(self.run_sync(import_dirs=[root])['exit_code'], 0)
        self.assertEqual(len(self.downloads), 0)
        self.assertEqual(api().status(self.config())['archived'], 2)

    def test_limit_bounds_attempts_and_total_budget_precedes_network(self):
        self.documents.insert(1, dict(self.documents[0], id='two', url='https://example.com/two.pdf'))
        self.write_documents()
        self.client = FakeS3()
        self.assertEqual(self.run_sync(limit=1)['processed'], 1)
        self.assertEqual(api().status(self.config())['missing'], 1)
        other = api().load_config(self.config_path, prefix='small', max_total_bytes=1)
        result = api().sync(other, s3=self.client, downloader=self.fetch)
        self.assertEqual(result['exit_code'], 1)
        self.assertEqual(len(self.client.puts), 1)

    def test_inventory_overlap_fails_bounded(self):
        m = api()
        config = self.config()
        with m.inventory_lock(config, timeout=0.1):
            with self.assertRaises(TimeoutError):
                with m.inventory_lock(config, timeout=0.01):
                    self.fail('overlap admitted')

    def test_exports_are_offline_and_atomic(self):
        self.client = FakeS3()
        self.run_sync()
        m = api()
        for fmt in ['json', 'csv']:
            output = self.root / ('export.' + fmt)
            with mock.patch.object(m, 'create_s3', side_effect=AssertionError('not offline')):
                m.export_inventory(self.config(), output, fmt)
            self.assertIn('archived', output.read_text())
            self.assertFalse(list(self.root.glob('*.part')))


class S3Error(Exception):
    def __init__(self, code):
        self.response = {'Error': {'Code': code}}


class FakeS3:
    def __init__(self, ambiguous=False, head_failure=False, no_checksum=False, corrupt=False):
        self.ambiguous = ambiguous
        self.head_failure = head_failure
        self.no_checksum = no_checksum
        self.corrupt = corrupt
        self.objects = {}
        self.puts, self.heads, self.gets = [], [], []

    def put_object(self, **kwargs):
        self.puts.append({k: v for k, v in kwargs.items() if k != 'Body'})
        key = kwargs['Key']
        if key in self.objects:
            raise S3Error('PreconditionFailed')
        self.objects[key] = kwargs['Body'].read()
        if self.corrupt:
            self.objects[key] = b'%PDF-wrong'
        if self.ambiguous:
            raise OSError('simulated response lost')
        return {'ETag': 'etag', 'VersionId': 'v1'}

    def head_object(self, **kwargs):
        import base64
        self.heads.append(kwargs)
        if self.head_failure:
            raise OSError('unknown transport failure')
        if kwargs['Key'] not in self.objects:
            raise S3Error('404')
        body = self.objects[kwargs['Key']]
        result = {'ContentLength': len(body), 'Metadata': {'sha256': DIGEST},
                  'ETag': 'etag', 'VersionId': 'v1', 'ServerSideEncryption': 'AES256'}
        if not self.no_checksum:
            result['ChecksumSHA256'] = base64.b64encode(hashlib.sha256(body).digest()).decode()
        return result

    def get_object(self, **kwargs):
        self.gets.append(kwargs)
        return {'Body': io.BytesIO(self.objects[kwargs['Key']])}


if __name__ == '__main__':
    unittest.main()
