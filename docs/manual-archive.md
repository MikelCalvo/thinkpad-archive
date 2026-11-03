# Private manual archive (opt-in)

This CLI archives PDF records from `data/documents.json` to a **private** S3
prefix or a chosen **local filesystem directory**. It never reads `drivers.json`,
downloads installers, publishes URLs,
modifies catalogue provenance, deletes remote objects, or schedules work.
The current catalogue contains 489 records: 488 PDF URLs and one reference
record reported as `skipped_non_pdf`. A PDF's source availability does not imply
redistribution permission; see [sources and rights](sources-and-rights.md).

## Local destination (no AWS required)

Copy [the local example](../config/manual-archive.local.example.toml) and set:

```toml
backend = "local"
local_dir = "/your/chosen/manual-copies"
prefix = "manuals"
cache_dir = "/your/archive-state/cache"
inventory_path = "/your/archive-state/inventory.sqlite3"
catalogue = "/your/checkout/data/documents.json"
```

Use the same `status`, `plan`, `sync`, `retry-missing`, `verify` and `export`
commands shown below. Local mode needs only Python's standard library, no AWS
account, SDK, credentials, STS or S3 calls. Source downloads still use the Internet
unless all selected files are available in cache or trusted `--import-dir` inputs.

Files are copied to `local_dir/<prefix>/sha256/<digest>.pdf`; `prefix` can be empty.
They are independent copies, not hardlinks to cache/import files. A same-directory
temporary copy is flushed, rehashed and atomically published without replacing an
existing file; a valid existing copy is adopted, while a corrupt existing file is
left unchanged and reported unresolved. Pending intents are reconciled on retry.
Before recording success for a new, adopted or pending object, the file and its
publication-directory chain are fsynced. A failed barrier stays unresolved;
`sync` and `verify` retry it rather than accepting a readable hash alone. The
pre-publication existing ancestor is retained in the pending intent and shared
across all source receipts for that destination tree. Grouped verification uses
the longest saved directory obligation, so neither a later source nor a failed
new-directory retry can shorten it.
`verify` rehashes destination bytes; if a copy has been removed, a following sync
can recreate it. To replace a corrupt file, move it aside yourself first; the CLI
never deletes or overwrites archive content.

Choose a dedicated, operator-owned directory with enough space. Destination and
cache trees must not overlap; do not place the catalogue or inventory inside the
destination. Destination symlink components are refused. Publication requires
atomic hardlink support on the destination filesystem (ordinary Linux filesystems
and persistent bind mounts support this); unsupported filesystems fail safely.
Copies, retained partials and other files beneath `local_dir` share the configured
3 GiB maximum. Cache is separately bounded, so allow space for both trees. No
automatic cleanup or file version history is provided by the local backend.

The inventory binds local receipts to the absolute configured destination plus
prefix, independently of S3 receipts. Moving/changing a destination therefore
starts a fresh target view and cannot inherit another target's success. Keep
separate TOML files for local and S3; run each to maintain both copies. This is
not an automatic dual-destination transaction. Existing configs without `backend`
continue to use S3 with unchanged target fingerprints and receipt compatibility.

Local exports contain `backend`, `destination_path`, measured hashes/sizes and
verification times, not fake S3 keys or VersionIds. Status remains a fast view of
saved receipts; it does not rehash files until an explicit `verify`.

## S3 configuration and credentials

Python 3.11+ is required. Copy [the example](../config/manual-archive.example.toml)
to a private local path and edit the account, bucket and paths. **Every relative
filesystem path resolves against the configuration file's directory**, not the
shell's working directory. Unknown configuration keys are rejected. Never put
access keys, passwords or tokens in TOML.

`profile = ""` (or omission) uses boto3's normal AWS credential chain, including
environment variables, roles and `credential_process`. A nonempty profile selects
that AWS profile. The implementation checks STS account identity before S3 use;
every S3 request also sends `ExpectedBucketOwner`. Configured endpoint URL
overrides are ignored. Use ordinary AWS endpoints and a private bucket with all
public-access blocks, versioning, BucketOwnerEnforced and default SSE-S3.
PUT explicitly requests SSE-S3 (`AES256`), never a public ACL.

Only S3 `sync`, `retry-missing` and `verify` need the optional SDK:

```sh
python -m venv /private/local/archive-venv
/private/local/archive-venv/bin/pip install -r requirements-archive.txt
```

Minimum permissions: `sts:GetCallerIdentity`; `s3:PutObject`, `s3:GetObject`,
`s3:GetObjectVersion` on the chosen prefix. Prefix-scoped `s3:ListBucket` permits
S3 to distinguish definite absence from access denial. The CLI does not list
objects or buckets, administer buckets, delete objects or use multipart uploads.
Keep the prefix dedicated to this archive. Account/profile choice is local;
configuration does not provision AWS resources.

## Commands

From a source checkout (substitute the local venv Python for online commands):

```sh
python tools/archive_manuals.py --config /private/local/manual-archive.toml status --json
python tools/archive_manuals.py --config /private/local/manual-archive.toml plan --json
python tools/archive_manuals.py --config /private/local/manual-archive.toml sync --limit 1 \
  --import-dir /private/local/verified-pdfs
python tools/archive_manuals.py --config /private/local/manual-archive.toml retry-missing \
  --import-dir /private/local/verified-pdfs
python tools/archive_manuals.py --config /private/local/manual-archive.toml verify --limit 1
python tools/archive_manuals.py --config /private/local/manual-archive.toml export \
  --format json --output /private/local/inventory.json
python tools/archive_manuals.py --config /private/local/manual-archive.toml export \
  --format csv --output /private/local/inventory.csv
```

`status`, `plan`, and `export` are offline, stdlib-only operations: no SDK import,
credential lookup, DNS, S3 request or inventory creation. They report the current
catalogue against locally recorded receipts, **not current remote health**.
Output is JSON (also without the explicit `--json`). `export` uses atomic
replacement, fsync and mode 0600 for JSON/CSV files. Do not export over the
configuration, catalogue or inventory. Treat inventory and exports as private
operational data, not as public website inputs.

`sync` and `retry-missing` have identical missing-only semantics: select new,
failed and pending identities, excluding archived and non-PDF rows. `--limit N`
bounds selected source identities, including failed attempts; it is not a limit
on successful uploads. `verify` deliberately performs fresh checks for recorded
objects, deduplicated by key, and its limit is in unique objects. Normal sync does
not recheck existing successful receipts. New source identity and target changes
cannot reuse an old identity's success directly.

Exit codes: **0** = selected work completed (or no work); **1** = partial batch
failure/pending verification, with other rows still processed; **2** = invalid
configuration, catalogue, imports, dependency or inventory/overlap refusal. A
limited successful batch may still have unselected missing records. Use the
summary, not just exit 0, to establish whole-catalogue completion. Errors stored
in inventory use fixed classifications, never raw exception text or AWS headers.

## Local imports and cache

Repeat `--import-dir ROOT` for verified PDF collections. A scan hashes PDFs once
per invocation; basenames are not trusted. A known catalogue digest can match any
`.pdf` filename. Imported files are rehashed and checked for PDF magic and expected
size before upload. A source with an **unknown** expected digest must have a
trusted URL association, not merely a conveniently named file. Put this local
`manual-imports.json` inside an import root:

```json
{"documents": [{
  "url": "https://original.example/manual.pdf",
  "path": "measured-sha256.pdf",
  "sha256": "replace-with-64-lowercase-hex-characters",
  "bytes": 12345
}]}
```

`path` is relative to that root (absolute paths confined to it also work).
Paths escaping the root are rejected. This is an operator-trusted acquisition
mapping, not a remote attestation; only include successful measured acquisitions,
never hash-mismatch/404 results. A mapping cannot override a known catalogue hash
or size. For an acquisition list using `source_url`, `path`, `sha256`, `bytes`,
convert successful entries to the four fields above; keep files within the root.
Unknown-hash sources without such a mapping are downloaded and measured normally.
The catalogue is never rewritten with measured values.

Verified cache layout is `cache_dir/sha256/<sha256>.pdf`. You may materialize known
verified files there ahead of time; the CLI still rehashes them. Cache is global
by content, while receipts are source-identity and destination-bound. A changed
expected digest, size or canonical URL yields a different identity. Identical
content shares one S3 key: `<prefix>/sha256/<sha256>.pdf`, without per-model copies.

## Durability, verification and bounds

The SQLite inventory is the durable local authority for incremental decisions.
Back it up alongside configuration and cache. It contains source identities,
current document ID/title association, original/final source URLs, expected and
measured checksums/sizes, local paths, target fingerprints, object keys, ETag,
VersionId, intent/upload/verification timestamps and status/error. JSON/CSV
exports contain the current catalogue view and summary; historical identities
remain in SQLite, including receipts bound to previous targets.

Successful receipt commit happens **only after** HEAD verifies size, SHA256
metadata and S3's SHA256 checksum. If S3 does not return a stored SHA256 checksum,
the CLI hashes an exact-version GET (or ETag-conditional GET without a VersionId).
ETag alone is never treated as a digest. A durable pending intent with key, hash
and size is committed before conditional `PUT If-None-Match: *`. Conditional
conflict is accepted only after the existing object's bytes verify. SDK retries
are disabled: a lost upload response leaves `pending`; restart checks only those
pending keys before considering a new conditional PUT. Unknown HEAD errors never
authorize a replay. Objects may exist while the local result remains pending;
that is not an archived success. Verification-only operations never upload.

A bounded Linux `flock` serializes sync/verify on the inventory (2-second overlap
refusal); SQLite commits use FULL synchronous durability. Do not use separate
inventories to write the same target concurrently. Content-addressed conditional
PUT is an additional cross-writer safeguard, not a substitute for preserving the
inventory. Keep cache/inventory directories operator-owned; concurrent untrusted
filesystem mutation is outside the threat model.

Each source download runs in a disposable child with one hard deadline covering
DNS, redirects, TLS and streaming body reads. At most five redirects; all hops
must be public HTTP(S) URLs, without credentials, local/private/reserved or
multicast destinations. DNS answers are validated and the connection pins the
validated IP while retaining the original TLS hostname. No proxies, cookies,
HTTP authentication or implicit redirects. HTML and non-`%PDF-` responses are
rejected. Expected digest/size mismatches never become success.

The configurable maxima cannot exceed **128 MiB per file** or **3 GiB total**.
Cache writes include retained partial files in local accounting, and each stream
is bounded to available cache budget and known expected size. Free space is
reserved before downloading/copying; S3 upload intents are charged by unique key.
Use dedicated cache/inventory roots, monitor filesystem free space and retain
pending artifacts for reconciliation. There is no automatic local or remote
cleanup. Socket timeouts bound SDK calls; unlike source downloads, AWS SDK calls
are not enclosed by a hard whole-process deadline. One manual batch can take
many per-file deadlines. TLS/public DNS helpers come from the existing
`tools/check_external_links.py`; retain tools when running from a checkout.

## Verification

```sh
python -m unittest discover -s tests -p test_manual_archive.py -v
python -m unittest discover -s tests -v
```

Tests use isolated files and fake external transports, not AWS credentials or
real downloads. Operational account/bucket policy and real upload proof must be
verified separately by the operator. Nothing in these tests authorizes public
redistribution, deletion, scheduling or driver archival.
