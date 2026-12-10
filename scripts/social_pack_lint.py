#!/usr/bin/env python3
"""social_pack_lint.py — Deterministic 3-platform vertical social pack linter ($0 stdlib).

Validates episodes/<ep>/07_vertical_clips.json (and optional 07_social_repurpose_pack.md)
against story_factory 2026 vertical packaging & safe-zone invariants:
  - 2026 Universal 9:16 Safe Box (1080x1920): x in [65, 888], y in [288, 1248]
  - Strict duration window: 35s <= duration_s <= 55s (consistent with end_s - start_s)
  - Valid framing_mode: center_crop | split_stack | vertical_native
  - Full 3-platform coverage: yt_shorts, ig_reels, fb_reels
  - Strict Instagram hashtag cap: <= 5 hashtags
  - Watermark-free master requirement: watermark_free == true
  - Strict $0.00/month DM automation policy: bans paid DM bots (ManyChat, Inro, etc.)

Exit codes:
  0 = PASS (0 errors)
  2 = FAIL (>= 1 errors, invalid JSON, or missing target)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# 2026 Universal 9:16 Safe Box (1080x1920 canvas)
# Clears YouTube Shorts top 288px / right 192px and Meta bottom 35% (672px) + 65px left margin.
SAFE_X_MIN = 65
SAFE_X_MAX = 888
SAFE_Y_MIN = 288
SAFE_Y_MAX = 1248

MIN_DURATION_S = 35.0
MAX_DURATION_S = 55.0
MAX_IG_HASHTAGS = 5

VALID_FRAMING_MODES = frozenset({"center_crop", "split_stack", "vertical_native"})
REQUIRED_PLATFORMS = frozenset({"yt_shorts", "ig_reels", "fb_reels"})

BANNED_DM_BOT_RE = re.compile(
    r"\b(manychat|inro|chatfuel|mobilemonkey|linkdm)\b",
    re.IGNORECASE,
)
HASHTAG_TOKEN_RE = re.compile(r"(?<!\w)#[A-Za-z][A-Za-z0-9_]*")
IG_HASHTAG_LINE_RE = re.compile(r"(instagram|ig)\s*(reels?)?\s*hashtags?", re.IGNORECASE)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _add_issue(
    bucket: list[dict[str, Any]],
    code: str,
    message: str,
    clip_id: str | None = None,
) -> None:
    bucket.append({"code": code, "clip_id": clip_id, "message": message})


def _scan_banned_dm_bots(
    text: str,
    source_label: str,
    errors: list[dict[str, Any]],
    clip_id: str | None = None,
) -> None:
    matches = sorted({m.group(0).lower() for m in BANNED_DM_BOT_RE.finditer(text)})
    for term in matches:
        _add_issue(
            errors,
            "PAID_DM_BOT_MENTION",
            (
                f"Banned paid DM bot reference '{term}' found in {source_label}. "
                "Strict $0.00/month policy requires Meta Business Suite native "
                "'Comment to message' + Pinned Comment / Bio Link fallback only."
            ),
            clip_id=clip_id,
        )


def _validate_box(
    box: Any,
    label: str,
    clip_id: str,
    errors: list[dict[str, Any]],
) -> None:
    if not isinstance(box, dict):
        _add_issue(
            errors,
            "INVALID_SAFE_BOX",
            f"{label} must be an object with numeric keys x_min, x_max, y_min, y_max.",
            clip_id=clip_id,
        )
        return

    required_keys = ("x_min", "x_max", "y_min", "y_max")
    missing = [k for k in required_keys if k not in box]
    if missing:
        _add_issue(
            errors,
            "INVALID_SAFE_BOX",
            f"{label} missing required key(s): {', '.join(missing)}.",
            clip_id=clip_id,
        )
        return

    for key in required_keys:
        if not _is_number(box[key]):
            _add_issue(
                errors,
                "INVALID_SAFE_BOX",
                f"{label}.{key} must be a number (got {type(box[key]).__name__}).",
                clip_id=clip_id,
            )
            return

    x_min = float(box["x_min"])
    x_max = float(box["x_max"])
    y_min = float(box["y_min"])
    y_max = float(box["y_max"])

    if x_min >= x_max:
        _add_issue(
            errors,
            "SAFE_BOX_GEOMETRY",
            f"{label}: x_min ({x_min:g}) must be strictly less than x_max ({x_max:g}).",
            clip_id=clip_id,
        )
    if y_min >= y_max:
        _add_issue(
            errors,
            "SAFE_BOX_GEOMETRY",
            f"{label}: y_min ({y_min:g}) must be strictly less than y_max ({y_max:g}).",
            clip_id=clip_id,
        )

    if x_min < SAFE_X_MIN:
        _add_issue(
            errors,
            "SAFE_BOX_VIOLATION",
            f"{label}.x_min={x_min:g} violates 2026 Universal Safe Box (must be >= {SAFE_X_MIN}).",
            clip_id=clip_id,
        )
    if x_max > SAFE_X_MAX:
        _add_issue(
            errors,
            "SAFE_BOX_VIOLATION",
            f"{label}.x_max={x_max:g} violates 2026 Universal Safe Box (must be <= {SAFE_X_MAX}; clears 192px right rail).",
            clip_id=clip_id,
        )
    if y_min < SAFE_Y_MIN:
        _add_issue(
            errors,
            "SAFE_BOX_VIOLATION",
            f"{label}.y_min={y_min:g} violates 2026 Universal Safe Box (must be >= {SAFE_Y_MIN}; clears 288px top chrome).",
            clip_id=clip_id,
        )
    if y_max > SAFE_Y_MAX:
        _add_issue(
            errors,
            "SAFE_BOX_VIOLATION",
            f"{label}.y_max={y_max:g} violates 2026 Universal Safe Box (must be <= {SAFE_Y_MAX}; clears Meta bottom 35% / 672px).",
            clip_id=clip_id,
        )


def _validate_clip(
    clip: Any,
    index: int,
    seen_ids: set[str],
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
) -> str:
    fallback_id = f"clip[{index}]"
    if not isinstance(clip, dict):
        _add_issue(errors, "INVALID_CLIP_TYPE", f"Clip entry at index {index} must be an object.", clip_id=fallback_id)
        return fallback_id

    raw_id = clip.get("clip_id")
    if not isinstance(raw_id, str) or not raw_id.strip():
        _add_issue(errors, "MISSING_CLIP_ID", "clip_id must be a non-empty string.", clip_id=fallback_id)
        clip_id = fallback_id
    else:
        clip_id = raw_id.strip()
        if clip_id in seen_ids:
            _add_issue(errors, "DUPLICATE_CLIP_ID", f"Duplicate clip_id '{clip_id}'.", clip_id=clip_id)
        seen_ids.add(clip_id)

    # Timing & duration (35-55s)
    start_s = clip.get("start_s")
    end_s = clip.get("end_s")
    duration_s = clip.get("duration_s")

    timing_ok = True
    if not _is_number(start_s) or float(start_s) < 0:
        _add_issue(errors, "INVALID_TIMING", f"start_s must be a number >= 0 (got {start_s!r}).", clip_id=clip_id)
        timing_ok = False
    if not _is_number(end_s) or float(end_s) <= 0:
        _add_issue(errors, "INVALID_TIMING", f"end_s must be a number > 0 (got {end_s!r}).", clip_id=clip_id)
        timing_ok = False
    if not _is_number(duration_s):
        _add_issue(errors, "INVALID_DURATION", f"duration_s must be a number in [{MIN_DURATION_S:g}, {MAX_DURATION_S:g}] (got {duration_s!r}).", clip_id=clip_id)
        timing_ok = False
    else:
        dur = float(duration_s)
        if dur < MIN_DURATION_S or dur > MAX_DURATION_S:
            _add_issue(
                errors,
                "DURATION_OUT_OF_RANGE",
                f"duration_s={dur:g} is outside strict vertical window [{MIN_DURATION_S:g}s, {MAX_DURATION_S:g}s].",
                clip_id=clip_id,
            )

    if timing_ok:
        span = float(end_s) - float(start_s)
        if span <= 0:
            _add_issue(errors, "INVALID_TIMING", f"end_s ({end_s}) must be greater than start_s ({start_s}).", clip_id=clip_id)
        elif abs(span - float(duration_s)) > 1.0:
            _add_issue(
                errors,
                "DURATION_MISMATCH",
                f"end_s - start_s ({span:g}s) does not match duration_s ({duration_s}s).",
                clip_id=clip_id,
            )

    # Framing mode
    framing_mode = clip.get("framing_mode")
    if not isinstance(framing_mode, str) or framing_mode not in VALID_FRAMING_MODES:
        _add_issue(
            errors,
            "INVALID_FRAMING_MODE",
            f"framing_mode={framing_mode!r} is invalid; expected one of {sorted(VALID_FRAMING_MODES)}.",
            clip_id=clip_id,
        )

    # Safe box (2026 Universal Safe Box)
    _validate_box(clip.get("safe_box"), "safe_box", clip_id, errors)

    # Optional overlay / element coordinate arrays
    for extra_key in ("overlays", "elements", "boxes"):
        extra_items = clip.get(extra_key)
        if extra_items is None:
            continue
        if not isinstance(extra_items, list):
            _add_issue(errors, "INVALID_OVERLAY_LIST", f"{extra_key} must be a list when present.", clip_id=clip_id)
            continue
        for idx, item in enumerate(extra_items):
            if isinstance(item, dict) and {"x_min", "x_max", "y_min", "y_max"}.issubset(item.keys()):
                _validate_box(item, f"{extra_key}[{idx}]", clip_id, errors)
            elif isinstance(item, dict) and {"x", "y", "w", "h"}.issubset(item.keys()):
                if all(_is_number(item[k]) for k in ("x", "y", "w", "h")):
                    derived = {
                        "x_min": item["x"],
                        "x_max": float(item["x"]) + float(item["w"]),
                        "y_min": item["y"],
                        "y_max": float(item["y"]) + float(item["h"]),
                    }
                    _validate_box(derived, f"{extra_key}[{idx}]", clip_id, errors)
                else:
                    _add_issue(errors, "INVALID_SAFE_BOX", f"{extra_key}[{idx}] has non-numeric x/y/w/h.", clip_id=clip_id)

    # Platforms (all 3 required)
    platforms = clip.get("platforms")
    if not isinstance(platforms, list) or not all(isinstance(p, str) for p in platforms):
        _add_issue(
            errors,
            "INVALID_PLATFORMS",
            f"platforms must be a list of strings containing {sorted(REQUIRED_PLATFORMS)}.",
            clip_id=clip_id,
        )
    else:
        plat_set = set(platforms)
        missing_plats = sorted(REQUIRED_PLATFORMS - plat_set)
        unknown_plats = sorted(plat_set - REQUIRED_PLATFORMS)
        if missing_plats:
            _add_issue(
                errors,
                "MISSING_PLATFORM_COVERAGE",
                f"platforms missing required 3-platform coverage: {', '.join(missing_plats)}.",
                clip_id=clip_id,
            )
        if unknown_plats:
            _add_issue(
                errors,
                "UNKNOWN_PLATFORM",
                f"platforms contains unsupported platform identifier(s): {', '.join(unknown_plats)}.",
                clip_id=clip_id,
            )

    # Instagram hashtags (strict <= 5)
    ig_hashtags = clip.get("ig_hashtags")
    if not isinstance(ig_hashtags, list) or not all(isinstance(t, str) for t in ig_hashtags):
        _add_issue(errors, "INVALID_IG_HASHTAGS", "ig_hashtags must be a list of hashtag strings.", clip_id=clip_id)
    else:
        if len(ig_hashtags) > MAX_IG_HASHTAGS:
            _add_issue(
                errors,
                "IG_HASHTAG_LIMIT_EXCEEDED",
                f"ig_hashtags has {len(ig_hashtags)} tags; strict 2026 Instagram Reels cap is <= {MAX_IG_HASHTAGS}.",
                clip_id=clip_id,
            )
        if len(ig_hashtags) == 0:
            _add_issue(warnings, "EMPTY_IG_HASHTAGS", "ig_hashtags is empty (recommended 3-5 focused IG hashtags).", clip_id=clip_id)
        seen_tags: set[str] = set()
        for tag in ig_hashtags:
            clean = tag.strip()
            if not clean.startswith("#") or len(clean) < 2 or any(ch.isspace() for ch in clean):
                _add_issue(
                    errors,
                    "INVALID_IG_HASHTAG_FORMAT",
                    f"Malformed IG hashtag {tag!r} (must start with '#' with no whitespace).",
                    clip_id=clip_id,
                )
            lower = clean.lower()
            if lower in seen_tags:
                _add_issue(
                    errors,
                    "DUPLICATE_IG_HASHTAG",
                    f"Duplicate IG hashtag {clean!r}.",
                    clip_id=clip_id,
                )
            seen_tags.add(lower)

    # Meta Business Suite native DM keyword
    dm_keyword = clip.get("dm_keyword")
    if not isinstance(dm_keyword, str) or not dm_keyword.strip():
        _add_issue(
            errors,
            "MISSING_DM_KEYWORD",
            "dm_keyword must be a non-empty string for Meta Business Suite native 'Comment to message' CTA.",
            clip_id=clip_id,
        )

    # Mute-first visual hook
    mute_first_hook = clip.get("mute_first_hook")
    if not isinstance(mute_first_hook, str) or not mute_first_hook.strip():
        _add_issue(
            errors,
            "MISSING_MUTE_FIRST_HOOK",
            "mute_first_hook must be a non-empty string (2-5 words for 0-3s mute autoplay).",
            clip_id=clip_id,
        )
    else:
        words = mute_first_hook.strip().split()
        if len(words) > 6:
            _add_issue(
                warnings,
                "LONG_MUTE_FIRST_HOOK",
                f"mute_first_hook has {len(words)} words (recommended 2-5 punchy words for instant mute scan).",
                clip_id=clip_id,
            )

    # Watermark-free invariant
    watermark_free = clip.get("watermark_free")
    if not isinstance(watermark_free, bool) or watermark_free is not True:
        _add_issue(
            errors,
            "WATERMARK_FREE_REQUIRED",
            f"watermark_free must be strictly boolean true (got {watermark_free!r}).",
            clip_id=clip_id,
        )

    return clip_id


def _validate_pack_markdown(
    pack_path: Path,
    clip_ids: list[str],
    errors: list[dict[str, Any]],
    warnings: list[dict[str, Any]],
) -> None:
    try:
        text = pack_path.read_text(encoding="utf-8")
    except OSError as exc:
        _add_issue(errors, "PACK_READ_ERROR", f"Cannot read pack markdown {pack_path}: {exc}")
        return

    if not text.strip():
        _add_issue(errors, "EMPTY_PACK_MARKDOWN", f"Pack markdown {pack_path} is empty.")
        return

    _scan_banned_dm_bots(text, str(pack_path), errors)

    for line_no, line in enumerate(text.splitlines(), start=1):
        if IG_HASHTAG_LINE_RE.search(line):
            tags = HASHTAG_TOKEN_RE.findall(line)
            if len(tags) > MAX_IG_HASHTAGS:
                _add_issue(
                    errors,
                    "PACK_IG_HASHTAG_LIMIT_EXCEEDED",
                    f"{pack_path}:{line_no} lists {len(tags)} IG hashtags (strict cap <= {MAX_IG_HASHTAGS}).",
                )

    for cid in clip_ids:
        if cid not in text:
            _add_issue(
                warnings,
                "PACK_MISSING_CLIP_ID",
                f"Clip ID '{cid}' was not referenced in {pack_path.name}.",
                clip_id=cid,
            )


def lint_social_pack(
    target_path: Path,
    pack_path: Path | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    clips_path = target_path
    resolved_pack = pack_path

    if target_path.is_dir():
        clips_path = target_path / "07_vertical_clips.json"
        if resolved_pack is None:
            candidate_pack = target_path / "07_social_repurpose_pack.md"
            if candidate_pack.exists():
                resolved_pack = candidate_pack
    elif resolved_pack is None and target_path.name == "07_vertical_clips.json":
        candidate_pack = target_path.parent / "07_social_repurpose_pack.md"
        if candidate_pack.exists():
            resolved_pack = candidate_pack

    clips_checked = 0
    clip_ids: list[str] = []

    if not clips_path.exists():
        _add_issue(errors, "FILE_NOT_FOUND", f"Clips JSON file not found: {clips_path}")
    else:
        try:
            raw_text = clips_path.read_text(encoding="utf-8")
        except OSError as exc:
            _add_issue(errors, "FILE_READ_ERROR", f"Cannot read {clips_path}: {exc}")
            raw_text = ""

        if raw_text:
            _scan_banned_dm_bots(raw_text, str(clips_path), errors)
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError as exc:
                _add_issue(errors, "INVALID_JSON", f"JSON syntax error in {clips_path}: {exc}")
                payload = None

            clips_list: Any = None
            if isinstance(payload, dict):
                clips_list = payload.get("clips")
                if not isinstance(clips_list, list):
                    _add_issue(errors, "MISSING_CLIPS_ARRAY", "Top-level object must contain a 'clips' array.")
            elif isinstance(payload, list):
                clips_list = payload
            elif payload is not None:
                _add_issue(errors, "INVALID_ROOT_TYPE", "JSON root must be an object with 'clips' or a list of clip objects.")

            if isinstance(clips_list, list):
                if len(clips_list) == 0:
                    _add_issue(errors, "EMPTY_CLIPS_ARRAY", "clips array must contain at least 1 clip.")
                else:
                    seen_ids: set[str] = set()
                    for idx, clip in enumerate(clips_list):
                        cid = _validate_clip(clip, idx, seen_ids, errors, warnings)
                        clip_ids.append(cid)
                        clips_checked += 1

    if resolved_pack is not None:
        _validate_pack_markdown(resolved_pack, clip_ids, errors, warnings)

    status = "PASS" if not errors else "FAIL"
    return {
        "status": status,
        "target": str(clips_path),
        "pack": str(resolved_pack) if resolved_pack is not None else None,
        "clips_checked": clips_checked,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "safe_box_spec": {
            "canvas": "1080x1920",
            "x_min": SAFE_X_MIN,
            "x_max": SAFE_X_MAX,
            "y_min": SAFE_Y_MIN,
            "y_max": SAFE_Y_MAX,
        },
    }


def _print_human_report(report: dict[str, Any]) -> None:
    print(f"social_pack_lint.py — target: {report['target']}")
    if report["pack"]:
        print(f"pack markdown: {report['pack']}")
    print(
        f"clips checked: {report['clips_checked']} | "
        f"safe box: x={SAFE_X_MIN}..{SAFE_X_MAX}, y={SAFE_Y_MIN}..{SAFE_Y_MAX} (1080x1920)"
    )

    for err in report["errors"]:
        prefix = f"[{err['clip_id']}] " if err["clip_id"] else ""
        print(f"  ERROR ({err['code']}): {prefix}{err['message']}")
    for warn in report["warnings"]:
        prefix = f"[{warn['clip_id']}] " if warn["clip_id"] else ""
        print(f"  WARN  ({warn['code']}): {prefix}{warn['message']}")

    print(
        f"STATUS: {report['status']} "
        f"({report['error_count']} errors, {report['warning_count']} warnings)"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="social_pack_lint.py",
        description=(
            "Validate 07_vertical_clips.json (and optional 07_social_repurpose_pack.md) "
            "against 2026 3-platform vertical safe zones (x: 65-888, y: 288-1248), "
            "IG <= 5 hashtags, 35-55s duration, framing modes, watermark-free master, "
            "and strict $0.00/month DM automation rules."
        ),
    )
    parser.add_argument(
        "target",
        type=Path,
        help="Path to 07_vertical_clips.json or an episode directory containing it.",
    )
    parser.add_argument(
        "--pack",
        type=Path,
        default=None,
        help="Optional path to 07_social_repurpose_pack.md (auto-checked if sibling exists).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit deterministic machine-readable JSON report to stdout.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    report = lint_social_pack(args.target, args.pack)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human_report(report)

    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
