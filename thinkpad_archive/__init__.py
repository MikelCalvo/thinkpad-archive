"""Static, offline-readable ThinkPad catalogue builder (Python stdlib only)."""
from __future__ import annotations

from pathlib import Path
import hashlib
import tempfile

from .render import Renderer
from .validation import LANG, load_catalogue, load_locales, no_symlinks, read_bytes, require

ROOT = Path(__file__).resolve().parents[1]


def build_site(output, *, data_dir=None, locales_dir=None, default_language=None, stats_enabled=False, offline_download=True):
    """Validate public metadata, locales and assets, then create a fresh output.

    English is the default. Returns the output Path. No network, manufacturer
    originals, archived software or devices are consumed by this builder.
    """
    try:
        require(type(stats_enabled) is bool, "Stats opt-in must be a boolean")
        require(type(offline_download) is bool, "Offline download option must be a boolean")
        destination = no_symlinks(output)
        require(not destination.exists(), "Output must be a new directory")
        source_data = no_symlinks(data_dir if data_dir is not None else ROOT / "data")
        source_locales = no_symlinks(locales_dir if locales_dir is not None else ROOT / "locales")
        # An output inside source inputs makes later builds self-consuming.
        require(not any(destination == p or destination.is_relative_to(p) for p in (source_data, source_locales, ROOT / "assets", ROOT / "thinkpad_archive")), "Output cannot be inside source input directories")
        require(destination.parent.is_dir(), "Output parent directory must exist")
        data = load_catalogue(source_data)
        locales = load_locales(source_locales)
        language = default_language if default_language is not None else "en"
        require(type(language) is str and LANG.fullmatch(language) is not None and language in locales, "Unknown default language")
        profile_path = source_data / "profiles.json"
        profiles = None
        if profile_path.exists() or profile_path.is_symlink():
            from .profiles import load_profiles
            profiles = load_profiles(profile_path, {model["id"] for model in data["models"]})
        if profiles is not None:
            from .model_design import ModelDesignRenderer
            renderer = ModelDesignRenderer(data, locales, profiles=profiles)
        else:
            renderer = Renderer(data, locales)
        renderer.stats_enabled = stats_enabled
        downloads = {}
        if offline_download:
            from .offline_release import build_offline_release, release_version, MAX_TOTAL
            renderer.offline_version = release_version()
            # Finish the archive first: its hash is rendered into hosted pages.
            # The inner build disables downloads, avoiding a circular ZIP/hash.
            with tempfile.TemporaryDirectory(prefix='.thinkpad-download-', dir=destination.parent) as temporary:
                packaged = build_offline_release(Path(temporary) / 'release', data_dir=source_data,
                                                 locales_dir=source_locales, default_language=language)
                for asset in sorted(packaged.iterdir()):
                    downloads['downloads/' + asset.name] = read_bytes(asset, limit=MAX_TOTAL)
            name = 'thinkpad-archive-' + renderer.offline_version + '-offline.zip'
            renderer.offline_sha256 = hashlib.sha256(downloads['downloads/' + name]).hexdigest()
            renderer.offline_bytes = len(downloads['downloads/' + name])
        pages = renderer.render(language)
        from .seo import crawler_files
        pages.update(crawler_files(data, locales))
        assets = {"assets/" + name: read_bytes(ROOT / "assets" / name) for name in ("style.css", "search.js", "ui.js", "theme.js", "language.js", "packages.js", "stats.css", "stats.js", "analytics.js")}
        if data.get("parts"):
            assets["assets/parts.js"] = read_bytes(ROOT / "assets/parts.js")
        assets["favicon.svg"] = read_bytes(ROOT / "assets/favicon.svg")
        for code in ('en', 'es'):
            assets['assets/social-' + code + '.png'] = read_bytes(ROOT / ('assets/social-' + code + '.png'))
        if profiles is not None:
            assets["assets/style.css"] += b"\n" + read_bytes(ROOT / "assets/model-design.css")
        payload = {name: text.encode("utf-8") for name, text in pages.items()}
        payload.update(assets)
        payload.update(downloads)
        try:
            destination.mkdir(mode=0o755)
        except FileExistsError:
            raise ValueError("Output must be a new directory") from None
        for member, body in payload.items():
            target = destination / member
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(body)
        return destination
    except OSError:
        # Paths in exceptions are private input, not CLI diagnostics.
        raise ValueError("Build could not read input or write the new output") from None
