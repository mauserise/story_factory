#!/usr/bin/env python3
"""
scene_schema.py — Backward-Compatible v1/v2 Scene CSV & Motion Payload Ingestion Adapter.

Preserves 100% compatibility with legacy v1 episode manifests (`ep01`–`ep07` `04_scenes.csv`
and existing `motion/*.html` / JSON motion payloads) while normalizing optional v2
minimalist motion fields (`schema_version`, `motion_archetype`, `hero_stat`, `label_short`,
`accent`) for future episodes (`ep08+`).

Zero external dependencies (Python 3.12 standard library only).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_SCHEMA_VERSION = "v1"
SUPPORTED_SCHEMA_VERSIONS = ("v1", "v2", "v3")

V1_REQUIRED_COLUMNS: Tuple[str, ...] = (
    "global_scene_number",
    "narration_part",
    "visual_prompt",
    "has_main_character",
    "lighting",
    "pause_ms",
    "tts_rate",
    "sfx_tag",
    "camera_motion",
)

V1_OPTIONAL_COLUMNS: Tuple[str, ...] = (
    "visual_type",
    "character_refs",
    "secondary_characters",
    "characters",
    "audio_cue",
    "has_background_humans",
    "has_unnamed_humans",
    "unnamed_humans",
    "background_humans",
    "duration_sec",
    "duration_s",
    "est_duration_s",
    "micro_cut",
    "has_micro_cut",
    "overlay_cut",
)

V2_MOTION_FIELD_NAMES: Tuple[str, ...] = (
    "motion_archetype",
    "hero_stat",
    "label_short",
    "accent",
)

V2_OPTIONAL_COLUMNS: Tuple[str, ...] = ("schema_version",) + V2_MOTION_FIELD_NAMES

V3_VISUAL_OVERLAY_COLUMNS: Tuple[str, ...] = (
    "motion_style",
    "progressive_text",
    "overlay_effect",
    "speech_bubble",
)

ALLOWED_MOTION_STYLES = frozenset({"", "static", "pan_x", "drift_diag", "micro_zoom", "auto"})
PROGRESSIVE_TEXT_BEATS_MIN = 2
PROGRESSIVE_TEXT_BEATS_MAX = 4
MAX_SPEECH_BUBBLES_PER_EPISODE = 5
MAX_SPEECH_BUBBLE_WORDS = 3

V2_RECOMMENDED_ARCHETYPES: Tuple[str, ...] = (
    "stat_hero",
    "two_column_compare",
    "bar_compare",
    "equation_card",
    "step_progress",
    "timeline_strip",
    "quote_callout",
    "custom",
)

V2_ACCENT_TOKENS = frozenset(
    {"cobalt", "amber", "crimson", "emerald", "slate", "violet", "teal", "gold", "coral", "navy"}
)

ARCHETYPE_SLUG_RE = re.compile(r"^[a-z][a-z0-9_-]{1,39}$")
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _clean_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def parse_progressive_text(raw: str) -> List[str]:
    """
    Parse pipe-delimited progressive_text beats (e.g. '|WAITLIST|WAITLIST = TROPHY').
    Preserves intentional empty leading beat so beat 0 can show the clean illustration first.
    Returns [] when raw is empty/whitespace.
    """
    cleaned = _clean_str(raw)
    if not cleaned:
        return []
    return [part.strip() for part in cleaned.split("|")]


def parse_overlay_effect(raw: str) -> Optional[Dict[str, str]]:
    """
    Parse optional overlay_effect directive:
      - '' -> None
      - 'punchline:<TEXT>' -> {'type': 'kinetic_punchline', 'text': '<TEXT>'}
      - 'strike:<OLD>-><NEW>' -> {'type': 'strikethrough', 'old': '<OLD>', 'new': '<NEW>'}
      - 'mark:X' / 'mark:CHECK' -> {'type': 'check_x', 'mark': 'X' | 'CHECK'}
    Returns None if empty or unrecognized.
    """
    cleaned = _clean_str(raw)
    if not cleaned or ":" not in cleaned:
        return None
    prefix, payload = cleaned.split(":", 1)
    prefix = prefix.strip().lower()
    payload = payload.strip()
    if not payload:
        return None
    if prefix == "punchline":
        return {"type": "kinetic_punchline", "text": payload}
    if prefix == "strike":
        if "->" in payload:
            old_txt, new_txt = payload.split("->", 1)
            old_txt, new_txt = old_txt.strip(), new_txt.strip()
            if not old_txt:
                return None
            return {"type": "strikethrough", "old": old_txt, "new": new_txt}
        return {"type": "strikethrough", "old": payload, "new": ""}
    if prefix == "mark":
        mark_up = payload.upper()
        if mark_up in {"X", "CROSS"}:
            return {"type": "check_x", "mark": "X"}
        if mark_up in {"CHECK", "✓", "OK", "TICK"}:
            return {"type": "check_x", "mark": "CHECK"}
        return None
    return None


def validate_v3_visual_overlay_fields(
    motion_style: str,
    progressive_text: str,
    overlay_effect: str,
    speech_bubble: str,
    context: str = "row",
    beats_min: int = PROGRESSIVE_TEXT_BEATS_MIN,
    beats_max: int = PROGRESSIVE_TEXT_BEATS_MAX,
    max_speech_words: int = MAX_SPEECH_BUBBLE_WORDS,
) -> List[str]:
    """Validate optional PR #3 visual motion & overlay fields; returns list of errors."""
    errors: List[str] = []
    if motion_style and motion_style not in ALLOWED_MOTION_STYLES:
        errors.append(
            f"{context}: invalid motion_style '{motion_style}' "
            f"(expected one of {sorted(s for s in ALLOWED_MOTION_STYLES if s)})"
        )
    if progressive_text:
        beats = parse_progressive_text(progressive_text)
        if not (beats_min <= len(beats) <= beats_max):
            errors.append(
                f"{context}: progressive_text has {len(beats)} beats "
                f"(expected [{beats_min}, {beats_max}] pipe-delimited beats)"
            )
        elif not any(b for b in beats):
            errors.append(f"{context}: progressive_text must include at least one non-empty beat")
    if overlay_effect:
        if parse_overlay_effect(overlay_effect) is None:
            errors.append(
                f"{context}: invalid overlay_effect '{overlay_effect}' "
                "(expected 'punchline:<TEXT>', 'strike:<OLD>-><NEW>', 'mark:X', or 'mark:CHECK')"
            )
    if speech_bubble:
        words = [w for w in speech_bubble.split() if w]
        if len(words) > max_speech_words:
            errors.append(
                f"{context}: speech_bubble has {len(words)} words "
                f"(max {max_speech_words} words)"
            )
    return errors


def validate_v2_motion_fields(
    motion_archetype: str,
    hero_stat: str,
    label_short: str,
    accent: str,
    context: str = "row",
) -> List[str]:
    """Validate optional v2 motion fields; returns list of error messages (empty = valid)."""
    errors: List[str] = []
    if motion_archetype and not ARCHETYPE_SLUG_RE.match(motion_archetype.lower()):
        errors.append(
            f"{context}: invalid motion_archetype '{motion_archetype}' "
            "(expected lowercase slug like 'stat_hero' or 'bar_compare')"
        )
    if accent:
        if not (HEX_COLOR_RE.match(accent) or accent.lower() in V2_ACCENT_TOKENS):
            errors.append(
                f"{context}: invalid accent '{accent}' "
                f"(expected #RRGGBB hex or one of {sorted(V2_ACCENT_TOKENS)})"
            )
    if len(hero_stat) > 48:
        errors.append(f"{context}: hero_stat exceeds 48 characters ({len(hero_stat)})")
    if len(label_short) > 80:
        errors.append(f"{context}: label_short exceeds 80 characters ({len(label_short)})")
    return errors


def _resolve_schema_version(raw_version: str, has_v2_fields: bool, context: str) -> str:
    ver = raw_version.strip().lower()
    if not ver:
        return "v2" if has_v2_fields else DEFAULT_SCHEMA_VERSION
    if ver in {"1", "2", "3"}:
        ver = f"v{ver}"
    if ver not in SUPPORTED_SCHEMA_VERSIONS:
        raise ValueError(
            f"{context}: unsupported schema_version '{raw_version}' "
            f"(expected one of {SUPPORTED_SCHEMA_VERSIONS})"
        )
    return ver


def normalize_scene_row(
    row: Dict[str, Any],
    default_visual_type: str = "scene",
    strict: bool = True,
) -> Dict[str, Any]:
    """
    Normalize a single `04_scenes*.csv` row while preserving all legacy v1 fields intact.
    Defaults `schema_version` to `"v1"` unless explicitly declared `"v2"`/`"v3"` or any optional v2
    motion field (`motion_archetype`, `hero_stat`, `label_short`, `accent`) is populated.
    """
    raw_num = _clean_str(row.get("global_scene_number"))
    context = f"Scene {raw_num or '?'}"

    motion_archetype = _clean_str(row.get("motion_archetype")).lower()
    hero_stat = _clean_str(row.get("hero_stat"))
    label_short = _clean_str(row.get("label_short"))
    accent = _clean_str(row.get("accent"))

    has_v2_fields = any((motion_archetype, hero_stat, label_short, accent))
    schema_version = _resolve_schema_version(
        _clean_str(row.get("schema_version")),
        has_v2_fields=has_v2_fields,
        context=context,
    )

    motion_style = _clean_str(row.get("motion_style")).lower()
    progressive_text = _clean_str(row.get("progressive_text"))
    overlay_effect = _clean_str(row.get("overlay_effect"))
    speech_bubble = _clean_str(row.get("speech_bubble"))

    v2_errors = validate_v2_motion_fields(
        motion_archetype=motion_archetype,
        hero_stat=hero_stat,
        label_short=label_short,
        accent=accent,
        context=context,
    )
    v3_overlay_errors = validate_v3_visual_overlay_fields(
        motion_style=motion_style,
        progressive_text=progressive_text,
        overlay_effect=overlay_effect,
        speech_bubble=speech_bubble,
        context=context,
    )
    if strict and (v2_errors or v3_overlay_errors):
        raise ValueError("; ".join(v2_errors + v3_overlay_errors))

    visual_type = _clean_str(row.get("visual_type")).lower() or default_visual_type
    pause_raw = _clean_str(row.get("pause_ms"))
    pause_ms = int(pause_raw) if pause_raw.isdigit() else 0

    motion_spec: Optional[Dict[str, str]] = None
    if schema_version in ("v2", "v3") or has_v2_fields:
        motion_spec = {
            "motion_archetype": motion_archetype,
            "hero_stat": hero_stat,
            "label_short": label_short,
            "accent": accent,
        }

    normalized: Dict[str, Any] = dict(row)
    normalized.update(
        {
            "schema_version": schema_version,
            "global_scene_number": raw_num,
            "scene_num": int(raw_num) if raw_num.isdigit() else None,
            "narration_part": _clean_str(row.get("narration_part")),
            "visual_prompt": _clean_str(row.get("visual_prompt")),
            "has_main_character": _clean_str(row.get("has_main_character")).lower() in {"true", "1", "yes"},
            "lighting": _clean_str(row.get("lighting")),
            "pause_ms": pause_ms,
            "tts_rate": _clean_str(row.get("tts_rate")),
            "sfx_tag": _clean_str(row.get("sfx_tag")).lower() or "none",
            "camera_motion": _clean_str(row.get("camera_motion")).lower() or "static",
            "visual_type": visual_type,
            "audio_cue": _clean_str(row.get("audio_cue")).lower(),
            "motion_spec": motion_spec,
            "motion_style": motion_style,
            "progressive_text": progressive_text,
            "progressive_text_beats": parse_progressive_text(progressive_text),
            "overlay_effect": overlay_effect,
            "overlay_effect_parsed": parse_overlay_effect(overlay_effect),
            "speech_bubble": speech_bubble,
            "v2_validation_errors": v2_errors,
            "v3_overlay_validation_errors": v3_overlay_errors,
        }
    )
    return normalized


def normalize_motion_payload(
    payload: Dict[str, Any],
    strict: bool = True,
) -> Dict[str, Any]:
    """
    Normalize a standalone motion JSON payload (v1 legacy or v2 minimalist token schema).
    Preserves all legacy keys untouched while guaranteeing `schema_version` and `motion_spec`.
    """
    if not isinstance(payload, dict):
        raise ValueError("Motion payload must be a JSON object")

    context = f"motion_payload(scene={payload.get('scene_num', payload.get('global_scene_number', '?'))})"
    nested = payload.get("motion_spec") if isinstance(payload.get("motion_spec"), dict) else {}

    motion_archetype = _clean_str(
        payload.get("motion_archetype") or nested.get("motion_archetype")
    ).lower()
    hero_stat = _clean_str(payload.get("hero_stat") or nested.get("hero_stat"))
    label_short = _clean_str(payload.get("label_short") or nested.get("label_short"))
    accent = _clean_str(payload.get("accent") or nested.get("accent"))

    has_v2_fields = any((motion_archetype, hero_stat, label_short, accent))
    schema_version = _resolve_schema_version(
        _clean_str(payload.get("schema_version")),
        has_v2_fields=has_v2_fields,
        context=context,
    )

    v2_errors = validate_v2_motion_fields(
        motion_archetype=motion_archetype,
        hero_stat=hero_stat,
        label_short=label_short,
        accent=accent,
        context=context,
    )
    if strict and v2_errors:
        raise ValueError("; ".join(v2_errors))

    out: Dict[str, Any] = dict(payload)
    out["schema_version"] = schema_version
    if schema_version in ("v2", "v3") or has_v2_fields:
        out["motion_spec"] = {
            "motion_archetype": motion_archetype,
            "hero_stat": hero_stat,
            "label_short": label_short,
            "accent": accent,
        }
    else:
        out.setdefault("motion_spec", None)
    return out


def load_normalized_scenes_csv(
    csv_path: Path,
    default_visual_type: str = "scene",
    strict: bool = True,
) -> Dict[str, Any]:
    """Load and normalize an episode `04_scenes*.csv` file (supports v1 legacy, v2, and v3 columns)."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Scene CSV not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        fieldnames = list(reader.fieldnames or [])
        missing = sorted(set(V1_REQUIRED_COLUMNS) - set(fieldnames))
        if missing:
            raise ValueError(f"{csv_path}: missing required v1 columns {missing}")
        scenes = [
            normalize_scene_row(row, default_visual_type=default_visual_type, strict=strict)
            for row in reader
            if _clean_str(row.get("global_scene_number"))
        ]

    v2_cols_present = [c for c in V2_OPTIONAL_COLUMNS if c in fieldnames]
    v3_overlay_cols_present = [c for c in V3_VISUAL_OVERLAY_COLUMNS if c in fieldnames]
    speech_bubble_count = sum(1 for s in scenes if s.get("speech_bubble"))
    if strict and speech_bubble_count > MAX_SPEECH_BUBBLES_PER_EPISODE:
        raise ValueError(
            f"{csv_path}: speech_bubble count ({speech_bubble_count}) exceeds "
            f"max_per_episode ({MAX_SPEECH_BUBBLES_PER_EPISODE})"
        )
    if any(s["schema_version"] == "v3" for s in scenes):
        effective_version = "v3"
    elif any(s["schema_version"] == "v2" for s in scenes):
        effective_version = "v2"
    else:
        effective_version = DEFAULT_SCHEMA_VERSION
    return {
        "csv_path": str(csv_path),
        "schema_version": effective_version,
        "columns": fieldnames,
        "v2_columns_present": v2_cols_present,
        "v3_overlay_columns_present": v3_overlay_cols_present,
        "speech_bubble_count": speech_bubble_count,
        "scene_count": len(scenes),
        "v2_scene_count": sum(1 for s in scenes if s["schema_version"] in ("v2", "v3")),
        "scenes": scenes,
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="scene_schema.py",
        description=(
            "Inspect and validate v1/v2 backward-compatible 04_scenes*.csv manifests "
            "or motion JSON payloads."
        ),
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--csv", type=Path, help="Path to 04_scenes*.csv manifest.")
    group.add_argument("--motion-json", type=Path, help="Path to motion payload JSON file.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output to stdout.")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        if args.csv is not None:
            result = load_normalized_scenes_csv(args.csv)
            if args.json:
                # Keep CLI JSON concise unless full scenes needed
                summary = {k: v for k, v in result.items() if k != "scenes"}
                summary["sample_scenes"] = result["scenes"][:3]
                print(json.dumps(summary, indent=2))
            else:
                print(
                    f"SCHEMA OK | file={result['csv_path']} | version={result['schema_version']} | "
                    f"scenes={result['scene_count']} | v2_scenes={result['v2_scene_count']} | "
                    f"v2_cols={result['v2_columns_present']}"
                )
        else:
            raw = json.loads(args.motion_json.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                normalized_list = [normalize_motion_payload(item) for item in raw]
                out_obj: Any = {"count": len(normalized_list), "items": normalized_list}
            else:
                out_obj = normalize_motion_payload(raw)
            if args.json:
                print(json.dumps(out_obj, indent=2))
            else:
                ver = out_obj.get("schema_version", "list") if isinstance(out_obj, dict) else "list"
                print(f"MOTION PAYLOAD OK | file={args.motion_json} | version={ver}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
