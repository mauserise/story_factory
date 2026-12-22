"""Unit tests for scripts/build_asset_manifest.py."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

from scripts.build_asset_manifest import build_manifest, main


def _write_png(path: Path, width: int, height: int) -> None:
    """Write a minimal valid solid-color PNG using stdlib only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"".join(b"\x00" + (b"\xff\xee\xdd" * width) for _ in range(height))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        crc = zlib.crc32(body) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + body + struct.pack(">I", crc)

    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 1))
        + _chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def _write_svg(path: Path, body: str = '<rect width="10" height="10"/>') -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">{body}</svg>\n',
        encoding="utf-8",
    )


def _create_base_repo(tmp_path: Path) -> Path:
    """Create a minimal valid synthetic repo layout with empty media_bank/backdrops."""
    _write_svg(tmp_path / "assets/svg/characters/pill_bobble/happy.svg")
    _write_svg(tmp_path / "assets/svg/characters/bobble/stand.svg")
    _write_svg(tmp_path / "assets/svg/traits/glasses.svg")
    _write_svg(tmp_path / "assets/svg/stamps/check.svg")
    _write_svg(tmp_path / "assets/svg/props/coin.svg")

    stickers_dir = tmp_path / "assets/stickers"
    stickers_dir.mkdir(parents=True, exist_ok=True)
    (stickers_dir / "catalog.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "license_default": "repo-original-cc0",
                "stickers": {
                    "coin": {
                        "path": "assets/svg/props/coin.svg",
                        "category": "money",
                        "tags": ["coin", "cash"],
                        "license": "repo-original-cc0",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    media_dir = tmp_path / "assets/media_bank"
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir / ".gitkeep").write_text("", encoding="utf-8")
    (media_dir / "attribution.json").write_text(json.dumps({"assets": []}), encoding="utf-8")

    backdrops_dir = tmp_path / "assets/backdrops"
    backdrops_dir.mkdir(parents=True, exist_ok=True)
    (backdrops_dir / ".gitkeep").write_text("", encoding="utf-8")
    (backdrops_dir / "catalog.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "resolution_px": [1920, 1080],
                "entry_fields": {
                    "id": "id",
                    "file": "file",
                    "category": "category",
                    "mood": "mood",
                    "safe_zone": "safe_zone",
                    "license": "license",
                    "source_url": "source_url",
                    "author": "author",
                },
                "entries": [],
            }
        ),
        encoding="utf-8",
    )
    return tmp_path


def test_valid_svgs_and_empty_banks_build_deterministic_manifest(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    manifest_a, errors_a = build_manifest(repo)
    manifest_b, errors_b = build_manifest(repo)

    assert errors_a == []
    assert errors_b == []
    assert manifest_a == manifest_b
    assert manifest_a["counts"]["media_bank"] == 0
    assert manifest_a["counts"]["backdrops"] == 0
    assert manifest_a["counts"]["total"] == 5

    assert main(["--repo-root", str(repo), "--write"]) == 0
    assert main(["--repo-root", str(repo), "--check"]) == 0


def test_missing_sticker_file_fails_validation(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    (repo / "assets/svg/props/coin.svg").unlink()
    _, errors = build_manifest(repo)
    assert any("missing file" in err for err in errors)


def test_invalid_photo_license_fails_validation(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    _write_png(repo / "assets/media_bank/sample.png", 64, 40)
    (repo / "assets/media_bank/attribution.json").write_text(
        json.dumps(
            {
                "assets": [
                    {
                        "file": "sample.png",
                        "source": "https://example.com/photo",
                        "license": "ALL-RIGHTS-RESERVED",
                        "is_ai_generated": False,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    _, errors = build_manifest(repo)
    assert any("disallowed license" in err for err in errors)


def test_wrong_backdrop_resolution_fails_validation(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    _write_png(repo / "assets/backdrops/room.png", 1280, 720)
    catalog_path = repo / "assets/backdrops/catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog["entries"] = [
        {
            "id": "living_room",
            "file": "room.png",
            "category": "home",
            "mood": "warm_cozy",
            "safe_zone": [0.1, 0.2, 0.8, 0.6],
            "license": "CC0",
            "source_url": "internal",
            "author": "story_factory",
        }
    ]
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")

    _, errors = build_manifest(repo)
    assert any("1280x720" in err and "1920x1080" in err for err in errors)


def test_orphan_files_in_banks_fail_validation(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    _write_png(repo / "assets/backdrops/unindexed.png", 1920, 1080)
    _write_png(repo / "assets/media_bank/stray.png", 64, 40)

    _, errors = build_manifest(repo)
    assert any("Orphan unindexed file in assets/backdrops" in err for err in errors)
    assert any("Orphan unindexed file in assets/media_bank" in err for err in errors)


def test_duplicate_asset_id_and_broken_svg_fail_validation(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    # Duplicate explicit asset id across two valid media_bank entries.
    _write_png(repo / "assets/media_bank/a.png", 64, 40)
    _write_png(repo / "assets/media_bank/b.png", 64, 40)
    (repo / "assets/media_bank/attribution.json").write_text(
        json.dumps(
            {
                "assets": [
                    {
                        "id": "media.dup",
                        "file": "a.png",
                        "source": "https://example.com/a",
                        "license": "CC0",
                        "is_ai_generated": False,
                    },
                    {
                        "id": "media.dup",
                        "file": "b.png",
                        "source": "https://example.com/b",
                        "license": "CC0",
                        "is_ai_generated": False,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    # Broken XML in a stamp SVG.
    (repo / "assets/svg/stamps/broken.svg").write_text("<svg><unclosed></svg>", encoding="utf-8")

    _, errors = build_manifest(repo)
    assert any("Duplicate asset id 'media.dup'" in err for err in errors)
    assert any("Invalid SVG XML" in err for err in errors)


def test_check_detects_stale_manifest(tmp_path: Path) -> None:
    repo = _create_base_repo(tmp_path)
    assert main(["--repo-root", str(repo), "--write"]) == 0
    manifest_path = repo / "assets/manifest.json"
    manifest_path.write_text(manifest_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert main(["--repo-root", str(repo), "--check"]) == 1
