"""Filesystem destination for the manual archive; no SDK or cloud operations."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import stat
import uuid

from . import manual_archive as core


def checked_path(config, row):
    """Derive destination from target + measured digest, never a saved path."""
    digest = row['sha256']
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('invalid_digest')
    root = config.local_dir
    if root is None:
        raise ValueError('missing_local_directory')
    destination = root / config.object_key(digest)
    # Owner-trusted directories, but never follow preexisting destination symlinks.
    for path in [*reversed(destination.parents), destination]:
        if path.is_symlink():
            raise ValueError('unsafe_destination_path')
        if path != destination and path.exists() and not path.is_dir():
            raise ValueError('unsafe_destination_path')
    if destination.exists() and not stat.S_ISREG(destination.stat().st_mode):
        raise ValueError('unsafe_destination_path')
    return destination


def persistence_anchor(config, row):
    """Keep the pre-publication existing ancestor through failed mkdir retries."""
    if row.get('persistence_anchor'):
        anchor = Path(row['persistence_anchor'])
        if not anchor.is_absolute() or not config.local_dir.is_relative_to(anchor):
            raise ValueError('unsafe_destination_path')
        return anchor
    anchor = config.local_dir.parent
    while not anchor.exists():
        anchor = anchor.parent
    return anchor


def shared_persistence_anchor(config, rows):
    """A visible directory from a failed source is not a new durable boundary."""
    anchors = [persistence_anchor(config, row) for row in rows]
    anchors.append(persistence_anchor(config, {}))
    return str(min(anchors, key=lambda path: len(path.parts)))


def verify_local_object(config, row):
    destination = checked_path(config, row)
    core.check_file(destination, row['sha256'], row['bytes'], config.max_file_bytes)
    # A readable checksum does not repair a failed file/namespace durability
    # barrier. Repeat them for pending retries and adopted existing copies too.
    fd = os.open(destination, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    anchor = persistence_anchor(config, row)
    parent = destination.parent
    while True:
        core.fsync_dir(parent)
        if parent == anchor:
            break
        parent = parent.parent
    return dict(status='archived', backend='local', destination_path=str(destination),
                verified_at=core.utcnow(), verification_method='local_sha256', error=None)


def destination_usage(config):
    root = config.local_dir
    if root is None:
        raise ValueError('missing_local_directory')
    # Check the configured root without creating it.
    for path in [*reversed(root.parents), root]:
        if path.is_symlink():
            raise ValueError('unsafe_destination_path')
    if not root.exists():
        return 0
    used = 0
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('unsafe_destination_path')
        if path.is_file():
            used += path.stat().st_size
    return used


def publish_local(config, row):
    """Copy independently of cache; atomically publish without replacing a file."""
    destination = checked_path(config, row)
    if destination.exists():
        return verify_local_object(config, row)
    used = destination_usage(config)
    if used + row['bytes'] > config.max_total_bytes:
        raise ValueError('archive_budget_exceeded')
    # Create each directory separately and persist each new namespace entry.
    missing = []
    parent = destination.parent
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in reversed(missing):
        directory.mkdir(exist_ok=True)
        core.fsync_dir(directory.parent)
    checked_path(config, row)
    if shutil.disk_usage(destination.parent).free < row['bytes'] + 1024**2:
        raise ValueError('insufficient_disk_space')
    temporary = destination.parent / ('.' + uuid.uuid4().hex + '.part')
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as output, open(row['local_path'], 'rb') as source:
            count = 0
            while chunk := source.read(65536):
                count += len(chunk)
                if count > row['bytes']:
                    raise ValueError('size_mismatch')
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        core.check_file(temporary, row['sha256'], row['bytes'], config.max_file_bytes)
        # link is atomic create-only; this links the dedicated copy, not cache.
        try:
            os.link(temporary, destination, follow_symlinks=False)
        except FileExistsError:
            pass
        core.fsync_dir(destination.parent)
        row['copied_at'] = core.utcnow()
        return verify_local_object(config, row)
    finally:
        temporary.unlink(missing_ok=True)
        core.fsync_dir(destination.parent)


def sync_local(config, *, downloader=None, import_dirs=(), limit=None):
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('limit must be positive')
    processed = errors = 0
    with core.inventory_lock(config):
        work = [row for row in core.plan(config)
                if row['status'] not in {'archived', 'skipped_non_pdf'}]
        if limit is not None:
            work = work[:limit]
        if not work:
            return dict(core.status(config), exit_code=0, processed=0)
        imports = core.imports_index(config, import_dirs)
        with core.inventory_db(config) as db:
            # Carry the longest existing obligation across every source using
            # this target tree, including receipts retained from previous runs.
            target_anchor = shared_persistence_anchor(config, core.read_receipts(config).values())
            for row in work:
                processed += 1
                row['backend'] = 'local'
                row['persistence_anchor'] = target_anchor
                try:
                    if row['status'] == 'pending':
                        try:
                            row.update(verify_local_object(config, row))
                            core.save_receipt(db, config, row)
                            continue
                        except FileNotFoundError:
                            # Definite absence only: reconcile before another copy.
                            pass
                        try:
                            core.check_file(row['local_path'], row['sha256'], row['bytes'],
                                            config.max_file_bytes)
                        except (FileNotFoundError, ValueError):
                            row.update(core.acquire(config, row, downloader or core.download_pdf, imports))
                    else:
                        # Resolve content before applying destination growth limits:
                        # another source can adopt an existing object at capacity.
                        row.update(core.acquire(config, row, downloader or core.download_pdf, imports))
                    row['destination_path'] = str(checked_path(config, row))
                    row['persistence_anchor'] = str(persistence_anchor(config, row))
                    row.update(status='pending', error=None,
                               intent_at=row.get('intent_at') or core.utcnow())
                    core.save_receipt(db, config, row)
                    row.update(publish_local(config, row))
                    core.save_receipt(db, config, row)
                except Exception as error:
                    errors += 1
                    row['error'] = core.safe_error(error)
                    row['status'] = 'pending' if row.get('status') == 'pending' else 'failed'
                    row['last_attempt_at'] = core.utcnow()
                    core.save_receipt(db, config, row)
    return dict(core.status(config), exit_code=1 if errors else 0, processed=processed)


def verify_local(config, *, limit=None):
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError('limit must be positive')
    processed = errors = 0
    with core.inventory_lock(config), core.inventory_db(config) as db:
        grouped = {}
        receipts = core.read_receipts(config)
        target_anchor = shared_persistence_anchor(config, receipts.values())
        for row in receipts.values():
            if row['status'] in {'archived', 'pending'}:
                grouped.setdefault(str(checked_path(config, row)), []).append(row)
        for group in list(grouped.values())[:limit]:
            processed += 1
            # Deduplication of byte hashing must not drop another receipt's
            # longer namespace-persistence obligation.
            for row in group:
                row['persistence_anchor'] = target_anchor
            try:
                result = verify_local_object(config, group[0])
            except Exception as error:
                errors += 1
                result = dict(status='failed' if isinstance(error, FileNotFoundError) else 'pending',
                              checked_at=core.utcnow(), error=core.safe_error(error))
            for row in group:
                row.update(result)
                core.save_receipt(db, config, row)
    return dict(core.status(config), exit_code=1 if errors else 0, processed=processed)
