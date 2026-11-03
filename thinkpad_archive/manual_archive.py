"""Private, manual-only content-addressed archive; offline inventory is stdlib-only.

No network or SDK initialization occurs at import or during status/plan/export.
"""
from __future__ import annotations

import argparse
import base64
import collections
import contextlib
import dataclasses
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import tomllib
from urllib.parse import urlsplit, urlunsplit


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def canonical_url(url):
    if not isinstance(url, str) or re.search(r'[\x00-\x20\x7f\\]', url):
        raise ValueError('unsafe source URL')
    p = urlsplit(url)
    if p.scheme not in {'https', 'http'} or not p.hostname or p.username is not None or p.password is not None:
        raise ValueError('unsafe source URL')
    host = p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
    host = '[' + host + ']' if ':' in host else host
    port = p.port
    netloc = host + (f':{port}' if port and port != (443 if p.scheme == 'https' else 80) else '')
    return urlunsplit((p.scheme, netloc, p.path or '/', p.query, ''))


def source_identity(document):
    return fingerprint([canonical_url(document['url']), document.get('sha256'), document.get('bytes')])


@dataclasses.dataclass(frozen=True)
class Config:
    account_id: str = ''
    region: str = ''
    bucket: str = ''
    prefix: str = ''
    cache_dir: Path = Path('cache')
    inventory_path: Path = Path('inventory.sqlite3')
    catalogue: Path = Path('documents.json')
    profile: str = ''
    backend: str = 's3'
    local_dir: Path | None = None
    max_file_bytes: int = 128 * 1024**2
    max_total_bytes: int = 3 * 1024**3
    timeout: float = 120

    @property
    def target_fingerprint(self):
        if self.backend == 'local':
            return fingerprint(['local', str(self.local_dir), self.prefix])
        # Preserve existing S3 receipt identities exactly.
        return fingerprint([self.account_id, self.bucket, self.prefix])

    def object_key(self, digest):
        return '/'.join(x for x in [self.prefix, 'sha256', digest + '.pdf'] if x)


def load_config(path, **overrides):
    path = Path(path).expanduser().resolve()
    try:
        data = tomllib.loads(path.read_text())
        if set(data) - {f.name for f in dataclasses.fields(Config)}:
            raise ValueError()
        data.update(overrides)
        for name in ['cache_dir', 'inventory_path', 'catalogue']:
            p = Path(data[name]).expanduser()
            data[name] = (path.parent / p).resolve()
        if data.get('local_dir') is not None:
            p = Path(data['local_dir']).expanduser()
            if not str(data['local_dir']).strip():
                raise ValueError()
            # Keep symlink components visible to the publication guard.
            data['local_dir'] = Path(os.path.abspath(path.parent / p))
        config = Config(**data)
        if config.backend not in {'s3', 'local'}:
            raise ValueError()
        if config.backend == 's3':
            if not re.fullmatch(r'\d{12}', config.account_id):
                raise ValueError()
            if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', config.bucket):
                raise ValueError()
            if not re.fullmatch(r'[a-z0-9-]+', config.region):
                raise ValueError()
        else:
            if config.local_dir is None:
                raise ValueError()
            destination = config.local_dir.resolve()
            cache = config.cache_dir.resolve()
            if (destination.is_relative_to(cache) or cache.is_relative_to(destination)
                    or config.catalogue.is_relative_to(destination)
                    or config.inventory_path.is_relative_to(destination)):
                raise ValueError()
        if not isinstance(config.profile, str) or not isinstance(config.prefix, str):
            raise ValueError()
        prefix = config.prefix.strip('/')
        if any(x in {'.', '..', ''} for x in prefix.split('/')) and prefix:
            raise ValueError()
        if not re.fullmatch(r'[A-Za-z0-9/_-]*', prefix):
            raise ValueError()
        config = dataclasses.replace(config, prefix=prefix)
        if any(type(v) is not int or v <= 0 for v in [config.max_file_bytes, config.max_total_bytes]):
            raise ValueError()
        if config.max_file_bytes > 128 * 1024**2 or config.max_total_bytes > 3 * 1024**3:
            raise ValueError()
        if isinstance(config.timeout, bool) or not math.isfinite(config.timeout) or not 0 < config.timeout <= 3600:
            raise ValueError()
        return config
    except (OSError, KeyError, TypeError, ValueError):
        raise ValueError('invalid archive configuration (unknown keys, paths, target or limits)') from None


def documents(config):
    rows = json.loads(config.catalogue.read_text())['documents']
    if not isinstance(rows, list):
        raise ValueError('invalid documents catalogue')
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or row['id'] in seen:
            raise ValueError('invalid or duplicate document ID')
        seen.add(row['id'])
        source_identity(row)
        digest = row.get('sha256')
        size = row.get('bytes')
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)):
            raise ValueError('invalid expected checksum')
        if size is not None and (type(size) is not int or size <= 0):
            raise ValueError('invalid expected size')
    return rows


def read_receipts(config):
    if not config.inventory_path.exists():
        return {}
    with contextlib.closing(sqlite3.connect(config.inventory_path.as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
        return {identity: json.loads(payload) for identity, payload in db.execute(
            'SELECT identity,payload FROM receipts WHERE target=?', (config.target_fingerprint,))}


def plan(config):
    receipts = read_receipts(config)
    result = []
    for document in documents(config):
        identity = source_identity(document)
        row = dict(receipts.get(identity, {}))
        row.update(document_id=document['id'], title=document.get('title', ''),
                   original_url=document['url'], source_url=canonical_url(document['url']),
                   identity=identity, expected_sha256=document.get('sha256'),
                   expected_bytes=document.get('bytes'), target_fingerprint=config.target_fingerprint)
        if not urlsplit(document['url']).path.lower().endswith('.pdf'):
            row['status'] = 'skipped_non_pdf'
        else:
            row.setdefault('status', 'missing')
        result.append(row)
    return result


def status(config):
    rows = plan(config)
    counts = collections.Counter(row['status'] for row in rows)
    objects = {row.get('destination_path') or row['s3_key']: row['bytes']
               for row in rows if row['status'] == 'archived'}
    return dict(total=len(rows), archived=counts['archived'], failed=counts['failed'],
                pending=counts['pending'], missing=counts['missing'],
                skipped_non_pdf=counts['skipped_non_pdf'], unique_objects=len(objects),
                stored_bytes=sum(objects.values()), target_fingerprint=config.target_fingerprint)


def check_file(path, expected_hash=None, expected_size=None, maximum=128 * 1024**2):
    """Rehash every byte; only strict PDF magic, never an HTML/interstitial receipt."""
    path = Path(path)
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        if stream.read(5) != b'%PDF-':
            raise ValueError('not_pdf')
        stream.seek(0)
        while chunk := stream.read(65536):
            size += len(chunk)
            if size > maximum:
                raise ValueError('file_limit')
            digest.update(chunk)
    measured = digest.hexdigest()
    if expected_hash is not None and measured != expected_hash:
        raise ValueError('checksum_mismatch')
    if expected_size is not None and size != expected_size:
        raise ValueError('size_mismatch')
    return {'sha256': measured, 'bytes': size}


def download_stream(url, target, expected_hash, expected_size, maximum, timeout,
                    *, connection_factory=None):
    """Worker body. Caller enforces hard DNS/TLS/body deadline in a child."""
    import time
    from urllib.parse import urljoin
    from tools.check_external_links import open_public_connection, validate_url, REDIRECTS
    target = Path(target)
    factory = connection_factory or open_public_connection
    deadline = time.monotonic() + timeout
    current = canonical_url(url)
    seen = set()
    created = False
    try:
        if expected_size is not None and expected_size > maximum:
            raise ValueError('file_limit')
        for redirect in range(6):
            validate_url(current)
            if current in seen:
                raise ValueError('redirect_loop')
            seen.add(current)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('download_timeout')
            connection = factory(current, remaining)
            try:
                p = urlsplit(current)
                connection.request('GET', (p.path or '/') + ('?' + p.query if p.query else ''),
                                   headers={'User-Agent': 'ThinkPadArchive-ManualArchive/1.0',
                                            'Accept-Encoding': 'identity', 'Connection': 'close'})
                response = connection.getresponse()
                if response.status in REDIRECTS:
                    location = response.getheader('Location')
                    if not location or redirect == 5:
                        raise ValueError('redirect_limit')
                    current = canonical_url(urljoin(current, location))
                    continue
                if response.status != 200:
                    raise ValueError('source_http_error')
                if 'html' in response.getheader('Content-Type', '').lower():
                    raise ValueError('not_pdf')
                if response.getheader('Content-Encoding', 'identity').lower() not in {'', 'identity'}:
                    raise ValueError('unexpected_encoding')
                length = response.getheader('Content-Length')
                if length is not None and (int(length) < 0 or int(length) > maximum):
                    raise ValueError('file_limit')
                count = 0
                with target.open('xb') as output:
                    created = True
                    while True:
                        if time.monotonic() >= deadline:
                            raise TimeoutError('download_timeout')
                        chunk = response.read(min(65536, maximum - count + 1))
                        if not chunk:
                            break
                        count += len(chunk)
                        if count > maximum:
                            raise ValueError('file_limit')
                        output.write(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                measured = check_file(target, expected_hash, expected_size, maximum)
                if length is not None and measured['bytes'] != int(length):
                    raise ValueError('size_mismatch')
                return dict(measured, final_url=current)
            finally:
                connection.close()
        raise ValueError('redirect_limit')
    except BaseException:
        if created:
            target.unlink(missing_ok=True)
        raise


def download_pdf(url, target, expected_hash, expected_size, maximum, timeout):
    import subprocess
    worker = Path(__file__).resolve().parents[1] / 'tools' / 'archive_manuals.py'
    payload = dict(url=url, target=str(target), expected_hash=expected_hash,
                   expected_size=expected_size, maximum=maximum, timeout=timeout)
    try:
        result = subprocess.run([sys.executable, str(worker), '--_download'],
                                input=json.dumps(payload), text=True, capture_output=True,
                                timeout=timeout, env={'PATH': os.defpath, 'PYTHONIOENCODING': 'utf-8'})
        if result.returncode:
            raise ValueError('download_failed')
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        Path(target).unlink(missing_ok=True)
        raise TimeoutError('download_timeout') from None


def download_worker():
    try:
        payload = json.loads(sys.stdin.read(16384))
        result = download_stream(**payload)
        print(json.dumps(result))
        return 0
    except Exception:
        print('download_failed', file=sys.stderr)
        return 1


@contextlib.contextmanager
def inventory_lock(config, timeout=2):
    """Bounded advisory lock shared by sync/verify; retained lock inode is stable."""
    import fcntl
    import time
    config.inventory_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = config.inventory_path.with_name(config.inventory_path.name + '.lock')
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError('inventory_busy') from None
                time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        yield
    finally:
        os.close(fd)


@contextlib.contextmanager
def inventory_db(config):
    if config.inventory_path.is_symlink():
        raise ValueError('unsafe_inventory_path')
    fd = os.open(config.inventory_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    db = sqlite3.connect(config.inventory_path, timeout=2)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS receipts '
                   '(target TEXT NOT NULL,identity TEXT NOT NULL,payload TEXT NOT NULL,'
                   'PRIMARY KEY(target,identity))')
        db.commit()
        yield db
    finally:
        db.close()


def save_receipt(db, config, row):
    row['updated_at'] = utcnow()
    db.execute('INSERT INTO receipts(target,identity,payload) VALUES(?,?,?) '
               'ON CONFLICT(target,identity) DO UPDATE SET payload=excluded.payload',
               (config.target_fingerprint, row['identity'], json.dumps(row, sort_keys=True)))
    db.commit()


def create_s3(config):
    """SDK only here. Disable implicit retries; journal owns ambiguous PUT recovery."""
    try:
        import boto3
        from botocore.config import Config as SDKConfig
    except ImportError:
        raise ValueError('install requirements-archive.txt for sync/verify') from None
    session = boto3.Session(profile_name=config.profile or None, region_name=config.region)
    sdk_config = SDKConfig(connect_timeout=min(30, config.timeout),
                           read_timeout=min(30, config.timeout),
                           retries={'total_max_attempts': 1},
                           ignore_configured_endpoint_urls=True)
    sts = session.client('sts', config=sdk_config)
    if sts.get_caller_identity().get('Account') != config.account_id:
        raise ValueError('AWS account does not match configured account_id')
    return session.client('s3', config=sdk_config)


def s3_code(error):
    response = getattr(error, 'response', {})
    return str(response.get('Error', {}).get('Code', '')) if isinstance(response, dict) else ''


def verify_object(config, s3, row):
    """Never trust ETag or caller-supplied metadata alone as content evidence."""
    request = dict(Bucket=config.bucket, Key=row['s3_key'], ExpectedBucketOwner=config.account_id)
    if row.get('version_id'):
        request['VersionId'] = row['version_id']
    head = s3.head_object(**request, ChecksumMode='ENABLED')
    if head.get('ContentLength') != row['bytes']:
        raise ValueError('remote_size_mismatch')
    if head.get('Metadata', {}).get('sha256') != row['sha256']:
        raise ValueError('remote_metadata_mismatch')
    checksum = base64.b64encode(bytes.fromhex(row['sha256'])).decode('ascii')
    if head.get('ChecksumSHA256') is not None:
        if head['ChecksumSHA256'] != checksum:
            raise ValueError('remote_checksum_mismatch')
        method = 'head_sha256'
    else:
        if head.get('VersionId'):
            request['VersionId'] = head['VersionId']
        elif head.get('ETag'):
            request['IfMatch'] = head['ETag']
        response = s3.get_object(**request)
        body = response['Body']
        digest = hashlib.sha256()
        count = 0
        try:
            while chunk := body.read(min(65536, row['bytes'] - count + 1)):
                count += len(chunk)
                if count > row['bytes']:
                    raise ValueError('remote_size_mismatch')
                digest.update(chunk)
        finally:
            body.close()
        if count != row['bytes'] or digest.hexdigest() != row['sha256']:
            raise ValueError('remote_checksum_mismatch')
        method = 'get_sha256'
    return dict(status='archived', etag=head.get('ETag'), version_id=head.get('VersionId'),
                verified_at=utcnow(), verification_method=method, error=None)


def cache_usage(config):
    if not config.cache_dir.exists():
        return 0
    return sum(p.stat().st_size for p in config.cache_dir.rglob('*')
               if p.is_file() and not p.is_symlink())


def imports_index(config, roots):
    """Index once; unknown checksums require a URL-bound acquisition manifest."""
    by_hash, by_url = {}, {}
    total = 0
    for root in roots:
        root = Path(root).expanduser().resolve()
        if not root.is_dir():
            raise ValueError('invalid_import_directory')
        manifest = root / 'manual-imports.json'
        if manifest.exists():
            for entry in json.loads(manifest.read_text())['documents']:
                candidate = (root / entry['path']).resolve()
                if not candidate.is_relative_to(root):
                    raise ValueError('import_path_outside_root')
                measured = check_file(candidate, entry['sha256'], entry['bytes'], config.max_file_bytes)
                by_url[canonical_url(entry['url'])] = (candidate, measured,
                    canonical_url(entry.get('final_url', entry['url'])))
        for candidate in root.rglob('*'):
            if candidate.is_symlink() or candidate.suffix.lower() != '.pdf' or not candidate.is_file():
                continue
            if not candidate.resolve().is_relative_to(root):
                raise ValueError('import_path_outside_root')
            total += candidate.stat().st_size
            if total > config.max_total_bytes:
                raise ValueError('import_budget_exceeded')
            try:
                measured = check_file(candidate, maximum=config.max_file_bytes)
            except ValueError:
                continue
            by_hash[measured['sha256']] = (candidate, measured)
    return by_hash, by_url


def acquire(config, row, downloader, imports):
    import shutil
    import uuid
    expected_hash, expected_size = row.get('expected_sha256'), row.get('expected_bytes')
    if config.cache_dir.is_symlink() or (config.cache_dir / 'sha256').is_symlink():
        raise ValueError('unsafe_cache_path')
    if expected_hash:
        cached = config.cache_dir / 'sha256' / (expected_hash + '.pdf')
        try:
            measured = check_file(cached, expected_hash, expected_size, config.max_file_bytes)
            return dict(measured, local_path=str(cached), final_url=row['source_url'])
        except (OSError, ValueError):
            pass
    mapped = imports[1].get(row['source_url'])
    source = mapped if mapped and (not expected_hash or mapped[1]['sha256'] == expected_hash) else imports[0].get(expected_hash)
    reserve = source[1]['bytes'] if source else expected_size or config.max_file_bytes
    maximum = min(config.max_file_bytes, reserve, config.max_total_bytes - cache_usage(config))
    if reserve > maximum or maximum <= 0:
        raise ValueError('local_budget_exceeded')
    config.cache_dir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(config.cache_dir).free < reserve + 1024**2:
        raise ValueError('insufficient_disk_space')
    tmp = config.cache_dir / (uuid.uuid4().hex + '.part')
    try:
        if source:
            with source[0].open('rb') as input_stream, tmp.open('xb') as output:
                count = 0
                while chunk := input_stream.read(65536):
                    count += len(chunk)
                    if count > maximum:
                        raise ValueError('local_budget_exceeded')
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
            final_url = source[2] if len(source) > 2 else row['source_url']
        else:
            info = downloader(row['source_url'], tmp, expected_hash, expected_size,
                              maximum, config.timeout)
            final_url = canonical_url(info['final_url'])
        measured = check_file(tmp, expected_hash, expected_size, maximum)
        if source and measured != source[1]:
            raise ValueError('import_changed')
        destination = config.cache_dir / 'sha256' / (measured['sha256'] + '.pdf')
        destination.parent.mkdir(exist_ok=True)
        os.replace(tmp, destination)
        fsync_dir(destination.parent)
        return dict(measured, local_path=str(destination), final_url=final_url)
    finally:
        tmp.unlink(missing_ok=True)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sync(config, *, s3=None, downloader=None, import_dirs=(), limit=None):
    """Missing-only sync. Intent is committed before conditional publication."""
    if config.backend == 'local':
        from .local_manual_archive import sync_local
        return sync_local(config, downloader=downloader, import_dirs=import_dirs, limit=limit)
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('limit must be positive')
    processed = errors = 0
    with inventory_lock(config):
        rows = plan(config)
        work = [r for r in rows if r['status'] not in {'archived', 'skipped_non_pdf'}]
        if limit is not None:
            work = work[:limit]
        if not work:
            return dict(status(config), exit_code=0, processed=0)
        index = imports_index(config, import_dirs)
        client = s3 if s3 is not None else create_s3(config)
        with inventory_db(config) as db:
            all_receipts = read_receipts(config)
            objects = {r['s3_key']: r for r in all_receipts.values() if r.get('s3_key') and
                       r['status'] in {'archived', 'pending'}}
            for row in work:
                processed += 1
                try:
                    # Pending requests reconcile only this exact target/key intent.
                    if row['status'] == 'pending':
                        client = client if client is not None else create_s3(config)
                        try:
                            row.update(verify_object(config, client, row))
                            save_receipt(db, config, row)
                            objects[row['s3_key']] = dict(row)
                            continue
                        except Exception as error:
                            if s3_code(error) not in {'404', 'NoSuchKey', 'NotFound', 'NoSuchVersion'}:
                                raise
                            row.pop('version_id', None)
                    else:
                        row.update(acquire(config, row, downloader or download_pdf, index))
                        row['s3_key'] = config.object_key(row['sha256'])
                        previous = objects.get(row['s3_key'])
                        if previous and previous['status'] == 'archived':
                            # Still processed the new source identity and verified its local bytes.
                            for key in ['etag', 'version_id', 'verified_at', 'verification_method', 'uploaded_at']:
                                row[key] = previous.get(key)
                            row.update(status='archived', error=None, deduplicated=True)
                            save_receipt(db, config, row)
                            continue
                        if previous and previous['status'] == 'pending':
                            row.update(status='pending', intent_at=previous['intent_at'])
                            save_receipt(db, config, row)
                            client = client if client is not None else create_s3(config)
                            row.update(verify_object(config, client, row))
                            save_receipt(db, config, row)
                            objects[row['s3_key']] = dict(row)
                            continue
                    # Count unique reserved remote content, including unfinished requests.
                    used = sum(r['bytes'] for key, r in objects.items() if key != row['s3_key'])
                    if used + row['bytes'] > config.max_total_bytes:
                        raise ValueError('archive_budget_exceeded')
                    check_file(row['local_path'], row['sha256'], row['bytes'], config.max_file_bytes)
                    row.update(status='pending', error=None, intent_at=row.get('intent_at') or utcnow())
                    save_receipt(db, config, row)
                    objects[row['s3_key']] = dict(row)
                    client = client if client is not None else create_s3(config)
                    try:
                        with open(row['local_path'], 'rb') as body:
                            receipt = client.put_object(Bucket=config.bucket, Key=row['s3_key'], Body=body,
                                ContentLength=row['bytes'], ContentType='application/pdf',
                                ChecksumSHA256=base64.b64encode(bytes.fromhex(row['sha256'])).decode('ascii'),
                                Metadata={'sha256': row['sha256'], 'bytes': str(row['bytes'])},
                                IfNoneMatch='*', ExpectedBucketOwner=config.account_id,
                                ServerSideEncryption='AES256')
                        row.update(uploaded_at=utcnow(), etag=receipt.get('ETag'),
                                   version_id=receipt.get('VersionId'))
                        save_receipt(db, config, row)
                    except Exception as error:
                        if s3_code(error) not in {'PreconditionFailed', '412'}:
                            raise
                        row['upload_result'] = 'existing_object'
                    row.update(verify_object(config, client, row))
                    save_receipt(db, config, row)
                    objects[row['s3_key']] = dict(row)
                except Exception as error:
                    errors += 1
                    row['error'] = safe_error(error)
                    row['status'] = 'pending' if row.get('status') == 'pending' else 'failed'
                    row['last_attempt_at'] = utcnow()
                    save_receipt(db, config, row)
    return dict(status(config), exit_code=1 if errors else 0, processed=processed)


def safe_error(error):
    # Never persist exception text: it can contain signed URLs, headers or credentials.
    if isinstance(error, TimeoutError):
        return 'timeout'
    known = {'not_pdf', 'file_limit', 'checksum_mismatch', 'size_mismatch',
             'remote_size_mismatch', 'remote_metadata_mismatch', 'remote_checksum_mismatch',
             'local_budget_exceeded', 'archive_budget_exceeded', 'insufficient_disk_space',
             'download_failed', 'download_timeout', 'import_changed'}
    if isinstance(error, ValueError) and str(error) in known:
        return str(error)
    return 'operation_failed'


def verify(config, *, s3=None, limit=None):
    if config.backend == 'local':
        from .local_manual_archive import verify_local
        return verify_local(config, limit=limit)
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('limit must be positive')
    errors = processed = 0
    with inventory_lock(config), inventory_db(config) as db:
        rows = read_receipts(config)
        grouped = collections.defaultdict(list)
        for row in rows.values():
            if row['status'] in {'archived', 'pending'}:
                grouped[row['s3_key']].append(row)
        client = s3
        for group in list(grouped.values())[:limit]:
            processed += 1
            client = client if client is not None else create_s3(config)
            try:
                result = verify_object(config, client, group[0])
            except Exception as error:
                errors += 1
                absent = s3_code(error) in {'404', 'NoSuchKey', 'NotFound', 'NoSuchVersion'}
                result = dict(error=safe_error(error), checked_at=utcnow(),
                              status='failed' if absent else 'pending')
            for row in group:
                # Unknown outcomes keep a recoverable pending intent.
                row.update(result)
                save_receipt(db, config, row)
    return dict(status(config), exit_code=1 if errors else 0, processed=processed)


def export_inventory(config, output, fmt='json'):
    import csv
    import tempfile
    rows = plan(config)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=output.name + '.', suffix='.part', dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            if fmt == 'json':
                json.dump({'summary': status(config), 'documents': rows}, stream, indent=2)
                stream.write('\n')
            elif fmt == 'csv':
                writer = csv.DictWriter(stream, fieldnames=sorted({k for row in rows for k in row}))
                writer.writeheader()
                writer.writerows(rows)
            else:
                raise ValueError('invalid export format')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, output)
        fsync_dir(output.parent)
    finally:
        Path(tmp).unlink(missing_ok=True)


def main(argv=None):
    if (sys.argv[1:] if argv is None else argv) == ['--_download']:
        return download_worker()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ['status', 'plan']:
        p = sub.add_parser(command)
        p.add_argument('--json', action='store_true')
    for command in ['sync', 'retry-missing', 'verify']:
        p = sub.add_parser(command)
        p.add_argument('--limit', type=int)
        if command != 'verify':
            p.add_argument('--import-dir', action='append', default=[])
    p = sub.add_parser('export')
    p.add_argument('--format', choices=['json', 'csv'], default='json')
    p.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command in {'sync', 'retry-missing'}:
            result = sync(config, limit=args.limit, import_dirs=args.import_dir)
        elif args.command == 'verify':
            result = verify(config, limit=args.limit)
        elif args.command == 'export':
            export_inventory(config, args.output, args.format)
            result = {'exported': str(args.output), 'format': args.format}
        else:
            result = status(config) if args.command == 'status' else plan(config)
        print(json.dumps(result, indent=2))
        return result.get('exit_code', 0) if isinstance(result, dict) else 0
    except Exception:
        # Last-resort CLI boundary also covers SDK/credential_process exceptions;
        # never expose request headers, signed URLs or provider stderr.
        print('archive error: invalid configuration, catalogue, import, dependency or inventory (check lock)', file=sys.stderr)
        return 2
