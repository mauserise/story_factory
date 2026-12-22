#!/usr/bin/env python3
"""Deterministic asset indexer and validator for story_factory (`assets/manifest.json`).

Indexes canonical repository asset sources:
- `assets/svg/` (`characters/pill_bobble`, `characters/bobble`, `characters/*.svg`,
  `characters/expressions`, `overlays`, `traits`, `stamps`)
- `assets/stickers/catalog.json`
- `assets/media_bank/attribution.json` (validated via `scripts.render.media_cards`)
- `assets/backdrops/catalog.json` (validated against `entry_fields` and `resolution_px`)

Usage:
  python3 scripts/build_asset_manifest.py --write
  python3 scripts/build_asset_manifest.py --check
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# Ensure repo root is importable when invoked as `python3 scripts/build_asset_manifest.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.render.media_cards import (  # noqa: E402
    ALLOWED_PHOTO_LICENSES,
    ATTRIBUTION_FILENAME,
    PHOTO_MIME_TYPES,
    validate_photo_attribution,
)

SCHEMA_VERSION = "1.0.0"
DEFAULT_SVG_LICENSE = "repo-original-cc0"
ALLOWED_BACKDROP_LICENSES = frozenset(ALLOWED_PHOTO_LICENSES | {DEFAULT_SVG_LICENSE})
IGNORED_BANK_FILENAMES = frozenset({".gitkeep"})
REQUIRED_MANIFEST_FIELDS = (
    "id",
    "layer_type",
    "category",
    "path",
    "tags",
    "safe_zone",
    "license",
)
REQUIRED_BACKDROP_FIELDS = (
    "id",
    "file",
    "category",
    "mood",
    "safe_zone",
    "license",
    "source_url",
    "author",
)
RASTER_EXTENSIONS = frozenset(PHOTO_MIME_TYPES.keys())


def _is_within(path: Path, parent: Path) -> bool:
    """Return True if resolved `path` is strictly inside resolved `parent`."""
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _rel_posix(path: Path, repo_root: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def _parse_svg_metadata(svg_path: Path) -> tuple[bool, str | None, str | None]:
    """Parse an SVG file with ElementTree and extract its optional viewBox."""
    try:
        tree = ET.parse(svg_path)
    except ET.ParseError as exc:
        return False, None, f"Invalid SVG XML in {svg_path}: {exc}"
    root = tree.getroot()
    tag = root.tag.split("}", 1)[-1]
    if tag != "svg":
        return False, None, f"Root element in {svg_path} is <{tag}>, expected <svg>"
    return True, root.attrib.get("viewBox"), None


def _read_image_size_stdlib(image_path: Path) -> tuple[int, int]:
    """Read (width, height) from PNG, JPEG, or WebP headers using stdlib only."""
    data = image_path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return int(width), int(height)

    if data.startswith(b"\xff\xd8"):
        idx = 2
        length = len(data)
        while idx < length:
            while idx < length and data[idx] != 0xFF:
                idx += 1
            while idx < length and data[idx] == 0xFF:
                idx += 1
            if idx >= length:
                break
            marker = data[idx]
            idx += 1
            if marker in (0xD8, 0xD9):
                continue
            if idx + 2 > length:
                break
            seg_len = struct.unpack(">H", data[idx : idx + 2])[0]
            if marker in (
                0xC0,
                0xC1,
                0xC2,
                0xC3,
                0xC5,
                0xC6,
                0xC7,
                0xC9,
                0xCA,
                0xCB,
                0xCD,
                0xCE,
                0xCF,
            ):
                if idx + 7 <= length:
                    height, width = struct.unpack(">HH", data[idx + 3 : idx + 7])
                    return int(width), int(height)
                break
            idx += seg_len
        raise ValueError(f"Could not determine JPEG dimensions for {image_path}")

    if data.startswith(b"RIFF") and len(data) >= 30 and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            return width, height
        if chunk == b"VP8 " and len(data) >= 30:
            width = struct.unpack("<H", data[26:28])[0] & 0x3FFF
            height = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            return int(width), int(height)
        if chunk == b"VP8L" and len(data) >= 25:
            bits = struct.unpack("<I", data[21:25])[0]
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            return int(width), int(height)
        raise ValueError(f"Unsupported WebP chunk {chunk!r} in {image_path}")

    raise ValueError(f"Unsupported or corrupt image format: {image_path}")


def _read_image_size(image_path: Path) -> tuple[int, int]:
    """Read raster image dimensions using Pillow when installed, else stdlib headers."""
    try:
        from PIL import Image

        with Image.open(image_path) as img:
            return int(img.width), int(img.height)
    except ImportError:
        return _read_image_size_stdlib(image_path)


def _safe_tags(raw: Any, fallback: list[str]) -> list[str]:
    if isinstance(raw, list):
        return sorted({str(t).strip() for t in raw if str(t).strip()})
    if isinstance(raw, str) and raw.strip():
        return [raw.strip()]
    return sorted(fallback)


def _index_svg_groups(
    repo_root: Path,
    assets_dir: Path,
    entries: list[dict[str, Any]],
    errors: list[str],
) -> None:
    """Index canonical SVG folders under `assets/svg/`."""
    svg_root = assets_dir / "svg"
    if not svg_root.is_dir():
        return

    groups: list[tuple[Path, str, str, str]] = [
        (
            svg_root / "characters" / "pill_bobble",
            "character_pill_bobble",
            "character",
            "char.pill_bobble",
        ),
        (svg_root / "characters" / "bobble", "character_bobble", "character", "char.bobble"),
        (svg_root / "traits", "trait", "trait", "trait"),
        (svg_root / "stamps", "stamp", "stamp", "stamp"),
    ]

    for folder, layer_type, category, id_prefix in groups:
        if not folder.is_dir():
            continue
        for svg_path in sorted(folder.rglob("*.svg")):
            if not svg_path.is_file():
                continue
            if not _is_within(svg_path, assets_dir):
                errors.append(f"SVG path escapes assets/: {svg_path}")
                continue
            ok, view_box, err = _parse_svg_metadata(svg_path)
            if not ok:
                errors.append(err or f"Invalid SVG: {svg_path}")
                continue
            rel_parts = svg_path.relative_to(folder).with_suffix("").parts
            rel_dotted = ".".join(rel_parts)
            stem = svg_path.stem
            record: dict[str, Any] = {
                "id": f"{id_prefix}.{rel_dotted}",
                "layer_type": layer_type,
                "category": category,
                "path": _rel_posix(svg_path, repo_root),
                "tags": sorted({category, layer_type, *rel_parts[:-1], stem}),
                "safe_zone": "full",
                "license": DEFAULT_SVG_LICENSE,
            }
            if view_box:
                record["viewBox"] = view_box
            entries.append(record)


def _index_stickers(
    repo_root: Path,
    assets_dir: Path,
    entries: list[dict[str, Any]],
    errors: list[str],
) -> None:
    """Index and validate `assets/stickers/catalog.json`."""
    catalog_path = assets_dir / "stickers" / "catalog.json"
    if not catalog_path.is_file():
        return
    try:
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {catalog_path}: {exc}")
        return

    license_default = str(payload.get("license_default") or DEFAULT_SVG_LICENSE)
    stickers = payload.get("stickers", {})
    if not isinstance(stickers, dict):
        errors.append(f"{catalog_path}: 'stickers' must be a JSON object")
        return

    for key in sorted(stickers.keys()):
        meta = stickers[key]
        if not isinstance(meta, dict):
            errors.append(f"Sticker {key!r}: entry must be an object")
            continue
        rel_path_str = str(meta.get("path", "")).strip()
        if not rel_path_str:
            errors.append(f"Sticker {key!r}: missing 'path'")
            continue
        full_path = (repo_root / rel_path_str).resolve()
        if not _is_within(full_path, assets_dir):
            errors.append(f"Sticker {key!r}: path escapes assets/: {rel_path_str!r}")
            continue
        if not full_path.is_file():
            errors.append(f"Sticker {key!r}: missing file {rel_path_str!r}")
            continue
        if full_path.suffix.lower() == ".svg":
            ok, view_box, err = _parse_svg_metadata(full_path)
            if not ok:
                errors.append(f"Sticker {key!r}: {err}")
                continue
        else:
            view_box = None

        category = str(meta.get("category") or "sticker")
        lic = str(meta.get("license") or license_default).strip()
        if not lic:
            errors.append(f"Sticker {key!r}: missing license")
            continue
        record: dict[str, Any] = {
            "id": f"sticker.{key}",
            "layer_type": "sticker",
            "category": category,
            "path": _rel_posix(full_path, repo_root),
            "tags": _safe_tags(meta.get("tags"), [category, key]),
            "safe_zone": str(meta.get("safe_zone") or "full"),
            "license": lic,
        }
        if meta.get("viewBox") or view_box:
            record["viewBox"] = str(meta.get("viewBox") or view_box)
        if "has_label_slot" in meta:
            record["has_label_slot"] = bool(meta["has_label_slot"])
        if "recommended_scale" in meta:
            record["recommended_scale"] = meta["recommended_scale"]
        entries.append(record)


def _find_orphan_files(
    bank_dir: Path,
    indexed_files: set[str],
    label: str,
    errors: list[str],
) -> None:
    """Flag unindexed non-JSON, non-.gitkeep files inside a bank directory."""
    if not bank_dir.is_dir():
        return
    for candidate in sorted(bank_dir.rglob("*")):
        if not candidate.is_file():
            continue
        if candidate.name in IGNORED_BANK_FILENAMES or candidate.suffix.lower() == ".json":
            continue
        rel = candidate.relative_to(bank_dir).as_posix()
        if rel not in indexed_files:
            errors.append(f"Orphan unindexed file in {label}: {rel!r}")


def _index_media_bank(
    repo_root: Path,
    assets_dir: Path,
    entries: list[dict[str, Any]],
    errors: list[str],
) -> int:
    """Index and validate `assets/media_bank/attribution.json` using media_cards validators."""
    bank_dir = assets_dir / "media_bank"
    attr_path = bank_dir / ATTRIBUTION_FILENAME
    if not attr_path.is_file():
        return 0
    try:
        payload = json.loads(attr_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {attr_path}: {exc}")
        return 0

    raw_assets = payload.get("assets", []) if isinstance(payload, dict) else payload
    if not isinstance(raw_assets, list):
        errors.append(f"{attr_path}: 'assets' must be a list")
        return 0

    indexed_files: set[str] = set()
    count = 0
    for idx, item in enumerate(raw_assets):
        if not isinstance(item, dict):
            errors.append(f"{attr_path}: entry[{idx}] must be an object")
            continue
        rel_file = str(item.get("file", "")).strip()
        if not rel_file:
            errors.append(f"{attr_path}: entry[{idx}] missing 'file'")
            continue
        indexed_files.add(rel_file)

        # Reuse canonical license / attribution validator from scripts/render/media_cards.py.
        try:
            validated = validate_photo_attribution(bank_dir, rel_file)
        except ValueError as exc:
            errors.append(f"media_bank attribution error: {exc}")
            continue

        full_path = (bank_dir / rel_file).resolve()
        if not _is_within(full_path, assets_dir):
            errors.append(f"media_bank file escapes assets/: {rel_file!r}")
            continue
        if not full_path.is_file():
            errors.append(f"media_bank missing file: {rel_file!r}")
            continue
        if full_path.suffix.lower() not in RASTER_EXTENSIONS:
            errors.append(f"media_bank unsupported raster extension: {rel_file!r}")
            continue
        try:
            width, height = _read_image_size(full_path)
        except Exception as exc:
            errors.append(f"media_bank unreadable image {rel_file!r}: {exc}")
            continue

        asset_id = str(item.get("id") or f"media.{Path(rel_file).stem}").strip()
        category = str(item.get("category") or "photo").strip()
        record: dict[str, Any] = {
            "id": asset_id,
            "layer_type": "media_photo",
            "category": category,
            "path": _rel_posix(full_path, repo_root),
            "tags": _safe_tags(item.get("tags"), [category]),
            "safe_zone": item.get("safe_zone") or "full",
            "license": str(validated["license"]),
            "source": str(validated["source"]),
            "is_ai_generated": False,
            "resolution_px": [width, height],
        }
        if item.get("mood"):
            record["mood"] = str(item["mood"])
        entries.append(record)
        count += 1

    _find_orphan_files(bank_dir, indexed_files, "assets/media_bank", errors)
    return count


def _index_backdrops(
    repo_root: Path,
    assets_dir: Path,
    entries: list[dict[str, Any]],
    errors: list[str],
) -> int:
    """Index and validate `assets/backdrops/catalog.json`."""
    backdrops_dir = assets_dir / "backdrops"
    catalog_path = backdrops_dir / "catalog.json"
    if not catalog_path.is_file():
        return 0
    try:
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {catalog_path}: {exc}")
        return 0

    expected_res = payload.get("resolution_px")
    if (
        not isinstance(expected_res, list)
        or len(expected_res) != 2
        or not all(isinstance(v, int) and v > 0 for v in expected_res)
    ):
        errors.append(f"{catalog_path}: 'resolution_px' must be [width, height] positive integers")
        return 0
    expected_w, expected_h = expected_res[0], expected_res[1]

    entry_fields_doc = payload.get("entry_fields")
    required_fields = (
        tuple(entry_fields_doc.keys())
        if isinstance(entry_fields_doc, dict) and entry_fields_doc
        else REQUIRED_BACKDROP_FIELDS
    )

    raw_entries = payload.get("entries", [])
    if not isinstance(raw_entries, list):
        errors.append(f"{catalog_path}: 'entries' must be a list")
        return 0

    indexed_files: set[str] = set()
    count = 0
    for idx, item in enumerate(raw_entries):
        if not isinstance(item, dict):
            errors.append(f"{catalog_path}: entries[{idx}] must be an object")
            continue
        missing = [
            f
            for f in required_fields
            if (
                f not in item
                or item[f] is None
                or (isinstance(item[f], str) and not item[f].strip())
            )
        ]
        if missing:
            errors.append(f"backdrop entries[{idx}]: missing required fields {missing}")
            rel_file = str(item.get("file", "")).strip()
            if rel_file:
                indexed_files.add(rel_file)
            continue

        rel_file = str(item["file"]).strip()
        indexed_files.add(rel_file)
        lic = str(item["license"]).strip()
        if lic not in ALLOWED_BACKDROP_LICENSES:
            errors.append(f"backdrop {item['id']!r}: disallowed license {lic!r}")
            continue

        full_path = (backdrops_dir / rel_file).resolve()
        if not _is_within(full_path, assets_dir):
            errors.append(f"backdrop {item['id']!r}: path escapes assets/: {rel_file!r}")
            continue
        if not full_path.is_file():
            errors.append(f"backdrop {item['id']!r}: missing file {rel_file!r}")
            continue
        if full_path.suffix.lower() not in RASTER_EXTENSIONS:
            errors.append(f"backdrop {item['id']!r}: unsupported extension {rel_file!r}")
            continue

        try:
            width, height = _read_image_size(full_path)
        except Exception as exc:
            errors.append(f"backdrop {item['id']!r}: unreadable image {rel_file!r}: {exc}")
            continue

        if (width, height) != (expected_w, expected_h):
            errors.append(
                f"backdrop {item['id']!r}: resolution {width}x{height} does not match "
                f"required {expected_w}x{expected_h}"
            )
            continue

        category = str(item["category"]).strip()
        mood = str(item["mood"]).strip()
        record: dict[str, Any] = {
            "id": str(item["id"]).strip(),
            "layer_type": "backdrop",
            "category": category,
            "path": _rel_posix(full_path, repo_root),
            "tags": _safe_tags(item.get("tags"), [category, mood]),
            "mood": mood,
            "safe_zone": item["safe_zone"],
            "license": lic,
            "source_url": str(item["source_url"]).strip(),
            "author": str(item["author"]).strip(),
            "resolution_px": [width, height],
        }
        entries.append(record)
        count += 1

    _find_orphan_files(backdrops_dir, indexed_files, "assets/backdrops", errors)
    return count


def build_manifest(repo_root: Path) -> tuple[dict[str, Any], list[str]]:
    """Build deterministic manifest dict and return `(manifest, errors)`."""
    assets_dir = repo_root / "assets"
    entries: list[dict[str, Any]] = []
    errors: list[str] = []

    if not assets_dir.is_dir():
        return {}, [f"Assets directory not found: {assets_dir}"]

    _index_svg_groups(repo_root, assets_dir, entries, errors)
    _index_stickers(repo_root, assets_dir, entries, errors)
    media_count = _index_media_bank(repo_root, assets_dir, entries, errors)
    backdrop_count = _index_backdrops(repo_root, assets_dir, entries, errors)

    # Enforce unique IDs and required manifest fields across all entries.
    seen_ids: dict[str, str] = {}
    for entry in entries:
        missing = [f for f in REQUIRED_MANIFEST_FIELDS if f not in entry or entry[f] in (None, "")]
        if missing:
            errors.append(f"Asset {entry.get('id', '?')!r}: missing required fields {missing}")
        asset_id = str(entry.get("id", ""))
        if asset_id in seen_ids:
            errors.append(
                f"Duplicate asset id {asset_id!r}: {seen_ids[asset_id]!r} and {entry.get('path')!r}"
            )
        else:
            seen_ids[asset_id] = str(entry.get("path", ""))

    entries.sort(key=lambda e: (str(e["id"]), str(e["path"])))

    counts_by_type: dict[str, int] = {}
    for entry in entries:
        lt = str(entry["layer_type"])
        counts_by_type[lt] = counts_by_type.get(lt, 0) + 1

    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "counts": {
            "total": len(entries),
            "media_bank": media_count,
            "backdrops": backdrop_count,
            "by_layer_type": dict(sorted(counts_by_type.items())),
        },
        "assets": entries,
    }
    return manifest, errors


def _format_manifest(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build and validate deterministic assets/manifest.json."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root directory (default: detected repo root).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Manifest output path (default: <repo-root>/assets/manifest.json).",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--write",
        action="store_true",
        help="Validate sources and write sorted assets/manifest.json.",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Validate sources and verify existing assets/manifest.json has zero drift.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    manifest_path = (args.output or (repo_root / "assets" / "manifest.json")).resolve()

    manifest, errors = build_manifest(repo_root)
    if errors:
        print(f"FAIL: {len(errors)} validation error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    rendered = _format_manifest(manifest)
    counts = manifest["counts"]

    if args.write:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(rendered, encoding="utf-8")
        print(
            f"WROTE {manifest_path} "
            f"(total={counts['total']}, media_bank={counts['media_bank']}, "
            f"backdrops={counts['backdrops']})"
        )
        return 0

    if not manifest_path.is_file():
        print(f"FAIL: Missing manifest file {manifest_path} (run with --write)", file=sys.stderr)
        return 1
    existing = manifest_path.read_text(encoding="utf-8")
    if existing != rendered:
        print(
            f"FAIL: {manifest_path} is out of date (run with --write to regenerate).",
            file=sys.stderr,
        )
        return 1

    print(
        f"OK: {manifest_path} is up to date "
        f"(total={counts['total']}, media_bank={counts['media_bank']}, "
        f"backdrops={counts['backdrops']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
