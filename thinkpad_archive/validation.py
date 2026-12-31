"""Strict public metadata and locale validation, with no network access."""
from __future__ import annotations

from datetime import date
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit

ID = re.compile(r"[a-z0-9][a-z0-9-]*\Z", re.ASCII)
LANG = re.compile(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*\Z", re.ASCII)
LOCALE_KEYS = frozenset("social_home_description social_model_description social_sources_description social_year_title social_year_description social_unknown_title social_unknown_description social_image_alt social_locale language_name site_name catalogue sources skip language choose_language home_link browse_categories category_audio category_graphics category_network category_bluetooth category_chipset category_power category_input category_storage category_optical category_usb category_security category_camera category_expansion category_updates category_utilities category_recovery category_diagnostics category_bios category_other package_search package_search_hint package_os package_os_all package_os_unknown package_filter_note package_filter_count package_filter_empty scope_heading model_count driver_count manual_count browse_heading search search_hint family all_families all_entries driver_availability manual_availability with_drivers without_drivers with_manuals without_manuals model aliases era source_listing source_unavailable matching reset empty_results manuals no_manuals official community remote metadata_only document_note digest bytes not_recorded model_hint utilities utilities_note diagnostic_description reference_description sources_intro safety_heading safety_text source_kind matrix back_catalogue footer created_by legacy_note era_early era_classic era_lenovo era_modern era_unknown drivers no_drivers firmware no_firmware firmware_warning firmware_warning_text category version operating_systems released download readme reference source_url evidence manufacturer_listing readme_model_list availability_note driver_note missing_download missing_readme no_package_links source_digest thinkwiki_search thinkwiki_missing theme_light theme_dark github_repository timeline choose_year unknown_year all_years introduced_in reference_library sources_primary sources_docs_text sources_specs_text sources_wiki_text sources_manual_link sources_software_link sources_psref_link sources_books_link sources_wiki_link sources_evidence_heading sources_listing sources_listing_text sources_readme sources_readme_text sources_compatibility sources_compatibility_text sources_firmware_text sources_reference_heading sources_reference_intro sources_official_heading sources_community_heading sources_method_heading sources_method_dates sources_method_files sources_method_operations documented_years evidence_commercial_listing evidence_regional_availability evidence_regional_sku_launch".split())
LOCALE_KEYS |= frozenset('correction_label correction_title correction_issue_title correction_problem correction_proposed correction_sources correction_source_hint correction_variant_hint correction_privacy_hint'.split())
LOCALE_KEYS |= frozenset('offline_menu offline_version offline_download offline_note offline_checksum offline_copy offline_copied offline_copy_failed'.split())
LOCALE_KEYS |= frozenset('resources_heading resource_repair resource_specs resource_support resource_documents resource_archive resource_archive_pdf resource_missing_date resource_original resource_no_repair resource_no_specs resource_no_support resource_search_support resource_support_software resource_legacy_software resource_no_alternative resource_view_repair resource_view_specs resource_open_pdf'.split())
LOCALE_KEYS |= frozenset('catalogue_filters machine_types'.split())
LOCALE_KEYS |= frozenset(('parts parts_intro parts_search parts_example parts_all_models parts_all_categories '
                          'parts_coverage parts_coverage_pdf parts_coverage_html parts_coverage_snapshot parts_coverage_firmware parts_coverage_certification parts_coverage_specimen parts_coverage_option parts_coverage_accessory parts_coverage_adapter_only parts_coverage_missing parts_coverage_view_missing parts_caveat parts_no_script parts_results parts_count parts_count_partial parts_more parts_clear parts_empty parts_filter_category '
                          'parts_pdf_page parts_source_html parts_source_snapshot parts_source_firmware parts_source_certification parts_source_specimen parts_source_option parts_source_accessory parts_list_types parts_model_external_only parts_model_empty parts_model_link parts_model_note '
                          'part_open part_back part_details part_models part_no_replacements part_replacement_out part_replacement_in part_replacement_scope '
                          'part_equivalent_out part_equivalent_in part_kit_out part_kit_in part_scope_source '
                          'parts_cat_adapter parts_cat_battery parts_cat_board parts_cat_cable parts_cat_camera '
                          'parts_cat_chassis parts_cat_cpu parts_cat_display parts_cat_fan parts_cat_input parts_cat_keyboard '
                          'parts_cat_memory parts_cat_networking parts_cat_recovery parts_cat_storage parts_cat_other').split())
MAX_INPUT = 16 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def no_symlinks(path):
    """Reject symlinks at any input/output path component."""
    path = Path(os.path.abspath(path))
    require(not any(part.is_symlink() for part in (path, *path.parents)), "Symlink paths are not allowed")
    return path


def read_bytes(path, limit=MAX_INPUT):
    path = no_symlinks(path)
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode), "Input must be a regular file")
            require(info.st_size <= limit, "Input exceeds size limit")
            body = stream.read(limit + 1)
            require(len(body) <= limit, "Input exceeds size limit")
            return body
    except OSError:
        raise ValueError("Input file cannot be read") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON keys are not allowed")
        result[key] = value
    return result


def load_json(path):
    try:
        return json.loads(read_bytes(path).decode("utf-8"), object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON number")))
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Input must be valid UTF-8 JSON") from None


def fields(record, keys):
    require(type(record) is dict and set(record) == set(keys.split()), "Unexpected or missing metadata fields")


def text(value, *, empty=False):
    require(type(value) is str and (empty or bool(value.strip())), "Expected text")
    require(len(value) <= 20000 and all(ord(c) >= 32 and ord(c) != 127 for c in value), "Invalid text characters")
    require(not re.search(r"(?:file:/{1,3}|/(?:home|Users|root|mnt|media|run/user|tmp|var/tmp)/|(?<![A-Za-z])[A-Za-z]:[\\/])", value, re.I), "Host paths are not metadata")
    return value


def identifier(value):
    require(type(value) is str and ID.fullmatch(value) is not None and len(value) <= 128, "Invalid identifier")
    return value


def url(value):
    text(value)
    require(not any(c.isspace() for c in value) and "\\" not in value, "Invalid source URL")
    require(re.search(r"%(?![0-9a-f]{2})", value, re.I) is None, "Malformed URL escape")
    require(not re.search(r"%(?:0[0-9a-f]|1[0-9a-f]|7f)", value, re.I), "Invalid encoded URL control")
    try:
        parts = urlsplit(value)
        require(parts.scheme == "https" and bool(parts.hostname) and parts.username is None and parts.password is None, "Source URLs must use HTTPS without userinfo")
        require(parts.port is None or 1 <= parts.port <= 65535, "Invalid URL port")
        host = parts.hostname
        if ":" in host:
            ipaddress.IPv6Address(host)
        else:
            require(re.fullmatch(r"[A-Za-z0-9.-]+", host) is not None, "Invalid URL host")
            require(not host.startswith(".") and ".." not in host, "Invalid URL host")
        require("%" not in parts.netloc, "Invalid URL host")
    except ValueError:
        raise ValueError("Invalid source URL") from None
    return value


def string_list(value, validator=text):
    require(type(value) is list, "Expected a list")
    for item in value:
        validator(item)
    require(len(value) == len(set(value)), "Repeated list values")


def records(payload, name):
    fields(payload, "schema_version " + name + (" scope sources" if name == "models" else ""))
    require(type(payload["schema_version"]) is int and payload["schema_version"] == 2, "Unsupported schema version")
    require(type(payload[name]) is list, "Expected metadata list")
    return payload[name]


def unique(items):
    require(len(items) == len({item["id"] for item in items}), "Repeated metadata identifiers")


def digest(value):
    require(value is None or (type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None), "Invalid source digest")


def localized_text(value):
    require(type(value) is dict and {"en", "es"} <= set(value), "Localized text needs English and Spanish")
    for code, body in value.items():
        require(type(code) is str and LANG.fullmatch(code) is not None, "Invalid text language")
        text(body)


def load_resources(path, models, documents):
    """Optional display-only evidence, bound to existing catalogue identities."""
    if not (path.exists() or path.is_symlink()):
        return None
    resources = load_json(path)
    fields(resources, "schema_version official_support unavailable alternatives")
    require(type(resources['schema_version']) is int and resources['schema_version'] == 1,
            "Unsupported resource schema version")
    support, unavailable, alternatives = (resources[key] for key in ('official_support', 'unavailable', 'alternatives'))
    require(type(support) is dict and type(unavailable) is dict and type(alternatives) is list,
            "Invalid resource collections")
    by_model = {model['id']: model for model in models}
    by_document = {doc['id']: doc for doc in documents}
    resource_urls = ({doc['url'] for doc in documents}
                     | {m['matrix_url'] for m in models if m['matrix_url']})
    for key, value in support.items():
        require(key in by_model, "Unknown support model")
        parts = urlsplit(url(value))
        require(parts.netloc == 'pcsupport.lenovo.com' and not parts.query and not parts.fragment
                and re.fullmatch(r'/[a-z]{2}/[a-z]{2}/products/laptops-and-netbooks/'
                                 r'[a-z0-9-]+/[a-z0-9-]+/downloads/driver-list', parts.path),
                "Expected an exact Lenovo product driver page")
    for value, checked_on in unavailable.items():
        require(value in resource_urls, "Unavailable URL is not catalogued")
        if not isinstance(checked_on, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', checked_on):
            raise ValueError("Invalid resource check date")
        date.fromisoformat(checked_on)
    bindings = {}
    for row in alternatives:
        if not isinstance(row, dict):
            raise ValueError("Invalid document alternative")
        fields(row, 'model_id document_id url title')
        model_id, document_id = identifier(row['model_id']), identifier(row['document_id'])
        key = (model_id, document_id)
        require(model_id in by_model and document_id in by_model[model_id]['document_ids'],
                "Alternative must match an associated document and model")
        require(key not in bindings, "Repeated document alternative")
        original = by_document[document_id]['url']
        alternative_url = url(row['url'])
        require(original in unavailable and alternative_url not in unavailable and alternative_url != original
                and urlsplit(alternative_url).path.lower().endswith('.pdf'), "Invalid archival alternative")
        text(row['title'])
        bindings[key] = row
    return {'official_support': support, 'unavailable': unavailable, 'alternatives': bindings}


def validate_machine_types(groups):
    """Only public four-character machine types with explicit source bindings."""
    require(type(groups) is list and bool(groups), "Expected machine type source groups")
    seen = set()
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError('Invalid machine type source group')
        fields(group, 'codes url')
        url(group['url'])
        codes = group['codes']
        require(type(codes) is list and bool(codes), "Expected machine type codes")
        for code in codes:
            require(type(code) is str and re.fullmatch(r'[0-9]{2}[A-Z0-9]{2}', code) is not None,
                    "Invalid machine type code")
            require(code not in seen, "Repeated machine type code on model")
            seen.add(code)


def load_catalogue(directory):
    directory = Path(directory)
    data = {name: load_json(directory / (name + ".json")) for name in ("models", "documents", "utilities", "drivers")}
    models, docs, utilities, drivers = (records(data[name], name) for name in ("models", "documents", "utilities", "drivers"))
    localized_text(data["models"]["scope"])
    sources = data["models"]["sources"]
    require(type(sources) is list and sources, "Sources are required")
    for source in sources:
        fields(source, "id title url kind")
        identifier(source["id"])
        text(source["title"])
        url(source["url"])
        require(source["kind"] in ("official", "community"), "Invalid source kind")
    for doc in docs:
        fields(doc, "id title url source_kind sha256 bytes model_hint")
        identifier(doc["id"])
        text(doc["title"])
        url(doc["url"])
        text(doc["model_hint"], empty=True)
        require(doc["source_kind"] in ("official", "community"), "Invalid document source kind")
        digest(doc["sha256"])
        require(doc["bytes"] is None or (type(doc["bytes"]) is int and doc["bytes"] >= 0), "Invalid document size")
    for utility in utilities:
        fields(utility, "id title url category")
        identifier(utility["id"])
        text(utility["title"])
        url(utility["url"])
        require(utility["category"] in ("diagnostic", "reference"), "Invalid utility category")
    for driver in drivers:
        fields(driver, "id title category version operating_systems released links source_url evidence risk source_sha256")
        identifier(driver["id"])
        text(driver["title"])
        text(driver["category"])
        for key in ("version", "released"):
            if driver[key] is not None:
                text(driver[key])
        string_list(driver["operating_systems"])
        require(type(driver["links"]) is list, "Expected package links")
        for link in driver["links"]:
            fields(link, "url kind")
            url(link["url"])
            require(link["kind"] in ("download", "readme", "reference"), "Invalid package link kind")
        require(len(driver["links"]) == len({(link["url"], link["kind"]) for link in driver["links"]}), "Repeated package links")
        url(driver["source_url"])
        require(driver["evidence"] in ("manufacturer_listing", "readme_model_list"), "Invalid evidence level")
        require(driver["risk"] in ("firmware", "software"), "Invalid package risk")
        digest(driver["source_sha256"])
    source_ids, doc_ids, driver_ids = ({item["id"] for item in rows} for rows in (sources, docs, drivers))
    for model in models:
        model_fields = "id name aliases family era sources matrix_url document_ids driver_ids"
        optional = ('thinkwiki', 'introduced', 'introduced_unknown', 'machine_types')
        fields(model, model_fields + ''.join(' ' + key for key in optional if type(model) is dict and key in model))
        if 'machine_types' in model:
            validate_machine_types(model['machine_types'])
        if "introduced_unknown" in model:
            string_list(model["introduced_unknown"])
        if "introduced" in model:
            require(type(model["introduced"]) is list, "Expected introduction references")
            seen_introductions = set()
            for introduction in model["introduced"]:
                fields(introduction, "year variants url" + (" evidence" if type(introduction) is dict and "evidence" in introduction else ""))
                if "evidence" in introduction:
                    evidence = introduction["evidence"]
                    fields(evidence, "kind note")
                    require(evidence["kind"] in ("commercial_listing", "regional_availability", "regional_sku_launch"), "Invalid introduction evidence kind")
                    localized_text(evidence["note"])
                require(type(introduction["year"]) is int and 1992 <= introduction["year"] <= 2100, "Invalid introduction year")
                string_list(introduction["variants"])
                require(bool(introduction["variants"]), "Introduction needs explicit variants")
                url(introduction["url"])
                identity = (introduction["year"], introduction["url"])
                require(identity not in seen_introductions, "Repeated introduction reference")
                seen_introductions.add(identity)
        if "thinkwiki" in model:
            require(type(model["thinkwiki"]) is list, "Expected ThinkWiki references")
            for reference in model["thinkwiki"]:
                fields(reference, "title url")
                text(reference["title"])
                url(reference["url"])
                parts = urlsplit(reference["url"])
                require(parts.netloc == "www.thinkwiki.org" and parts.path.startswith("/wiki/Category:") and bool(parts.path.removeprefix("/wiki/Category:")) and not parts.query and not parts.fragment, "Invalid ThinkWiki category URL")
            require(len(model["thinkwiki"]) == len({r["url"] for r in model["thinkwiki"]}), "Repeated ThinkWiki references")
        identifier(model["id"])
        identifier(model["family"])
        text(model["name"])
        string_list(model["aliases"])
        require(model["era"] in ("early", "classic", "lenovo", "modern", "unknown"), "Invalid era")
        string_list(model["sources"], identifier)
        string_list(model["document_ids"], identifier)
        string_list(model["driver_ids"], identifier)
        require(bool(model["sources"]) and set(model["sources"]) <= source_ids, "Unknown source reference")
        require(set(model["document_ids"]) <= doc_ids, "Unknown document reference")
        require(set(model["driver_ids"]) <= driver_ids, "Unknown driver reference")
        if model["matrix_url"] is not None:
            url(model["matrix_url"])
    for items in (sources, models, docs, utilities, drivers):
        unique(items)
    from .parts import load_parts
    return {"models": models, "documents": docs, "utilities": utilities, "drivers": drivers,
            "parts": load_parts(directory / "parts.json", models),
            "sources": sources, "scope": data["models"]["scope"],
            "resources": load_resources(directory / 'resources.json', models, docs)}


def load_locales(directory):
    directory = no_symlinks(directory)
    require(directory.is_dir(), "Locales directory is missing")
    result = {}
    for path in sorted(directory.glob("*.json")):
        code = path.stem
        require(LANG.fullmatch(code) is not None, "Invalid locale filename")
        payload = load_json(path)
        require(type(payload) is dict and set(payload) == LOCALE_KEYS, "Translation keyset mismatch")
        for value in payload.values():
            text(value)
        result[code] = payload
    require({"en", "es"} <= set(result), "English and Spanish translations are required")
    return result
