#!/usr/bin/env python3
"""
validate_shorts.py — Standalone deterministic validator for native 9:16 Shorts (PR 2).

Validates shorts/shXX_<slug>/ projects against:
  - config/shorts_specs.json
  - config/locked_preferences.json
  - config/character_cast.json

Read-only CLI (--check <short_dir>): exits 0 on PASS, 1 on FAIL.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SPECS_PATH = REPO_ROOT / "config" / "shorts_specs.json"
DEFAULT_LOCKED_PREFS_PATH = REPO_ROOT / "config" / "locked_preferences.json"
DEFAULT_CAST_PATH = REPO_ROOT / "config" / "character_cast.json"

WORD_RE = re.compile(r"[A-Za-z0-9']+")
SENTENCE_SPLIT_RE = re.compile(r"[.!?]+(?:\s+|$)")
DOLLAR_RE = re.compile(r"\$\s*\d[\d,.]*")
CHAR_HANDLE_RE = re.compile(r"@CHAR_REF(?:_[A-Z0-9_]+)?")
FORBIDDEN_SFX_RE = re.compile(
    r"\b(whoosh|swoosh|transition\s+sfx|alert\s+chime|pop\s+sfx|micro[- ]?sfx)\b",
    re.IGNORECASE,
)
FORBIDDEN_SHAKE_RE = re.compile(
    r"\b(screen[_ ]shake|camera[_ ]shake|camera[_ ]wobble|wobble|jitter)\b",
    re.IGNORECASE,
)
MARCUS_RE = re.compile(r"\bmarcus\b|@CHAR_REF_MARCUS\b", re.IGNORECASE)


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    groups = re.findall(r"[aeiouy]{1,2}", w)
    return max(1, len(groups))


def flesch_kincaid_grade(text: str) -> float:
    sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if WORD_RE.search(s)]
    words = WORD_RE.findall(text)
    if not sentences or not words:
        return 0.0
    syllables = sum(_count_syllables(w) for w in words)
    return 0.39 * (len(words) / len(sentences)) + 11.8 * (syllables / len(words)) - 15.59


def _load_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Required config/file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def _check_sentences(
    text: str,
    max_words: int,
    source_label: str,
    errors: List[str],
) -> None:
    for idx, sent in enumerate(SENTENCE_SPLIT_RE.split(text), start=1):
        words = WORD_RE.findall(sent)
        if not words:
            continue
        if len(words) > max_words:
            errors.append(
                f"{source_label} sentence {idx} has {len(words)} words "
                f"(must be < {max_words + 1}): \"{sent.strip()[:70]}\""
            )


def _check_safe_box(safe_box: dict, specs_sz: dict, errors: List[str]) -> None:
    if not isinstance(safe_box, dict):
        errors.append("short_meta.json: safe_box must be a JSON object")
        return
    for key in ("x_min", "x_max", "y_min", "y_max"):
        if key not in safe_box or not isinstance(safe_box[key], (int, float)):
            errors.append(f"short_meta.json: safe_box missing numeric '{key}'")
            return
    if safe_box["x_min"] < specs_sz["x_min"]:
        errors.append(f"safe_box.x_min={safe_box['x_min']} < {specs_sz['x_min']}")
    if safe_box["x_max"] > specs_sz["x_max"]:
        errors.append(f"safe_box.x_max={safe_box['x_max']} > {specs_sz['x_max']}")
    if safe_box["y_min"] < specs_sz["y_min"]:
        errors.append(f"safe_box.y_min={safe_box['y_min']} < {specs_sz['y_min']}")
    if safe_box["y_max"] > specs_sz["y_max"]:
        errors.append(f"safe_box.y_max={safe_box['y_max']} > {specs_sz['y_max']}")
    if safe_box["x_min"] >= safe_box["x_max"] or safe_box["y_min"] >= safe_box["y_max"]:
        errors.append(f"safe_box has degenerate bounds: {safe_box}")


def validate_short_dir(
    short_dir: Path,
    specs_path: Path = DEFAULT_SPECS_PATH,
    locked_prefs_path: Path = DEFAULT_LOCKED_PREFS_PATH,
    cast_path: Path = DEFAULT_CAST_PATH,
) -> Tuple[List[str], List[str], Dict[str, object]]:
    """Validate a standalone Short directory (short_meta.json + 04_scenes.csv + optional 02_story_final.md)."""
    errors: List[str] = []
    warnings: List[str] = []

    specs = _load_json(specs_path)
    _locked_prefs = _load_json(locked_prefs_path)
    cast = _load_json(cast_path)

    if not short_dir.is_dir():
        return [f"Short directory does not exist: {short_dir}"], warnings, {}

    meta_path = short_dir / "short_meta.json"
    scenes_path = short_dir / "04_scenes.csv"
    story_path = short_dir / "02_story_final.md"

    if not meta_path.is_file():
        errors.append(f"Missing required file: {meta_path}")
    if not scenes_path.is_file():
        errors.append(f"Missing required file: {scenes_path}")
    if errors:
        return errors, warnings, {"short_dir": str(short_dir)}

    meta = _load_json(meta_path)
    pkg_cfg = specs["packaging"]
    sz_cfg = specs["safe_zone"]
    pace_cfg = specs["script_and_pacing"]
    inv_cfg = specs["invariants"]

    # 1. Title checks
    title = str(meta.get("title") or "").strip()
    if not title:
        errors.append("short_meta.json: missing non-empty 'title'")
    else:
        max_title = int(pkg_cfg["max_title_chars"])
        if len(title) > max_title:
            errors.append(f"Title too long: {len(title)} chars (max {max_title}): '{title}'")
        for tag in pkg_cfg.get("forbidden_title_tags", ["#shorts", "#short"]):
            if re.search(rf"(?<!\w){re.escape(tag)}\b", title, re.IGNORECASE):
                errors.append(f"Title contains forbidden tag '{tag}': '{title}'")
        if DOLLAR_RE.search(title):
            errors.append(f"Title contains disallowed assumed dollar amount: '{title}'")
        if MARCUS_RE.search(title):
            errors.append(f"Title references legacy_only character Marcus: '{title}'")

    # 2. Frame-1 hook text (3-5 words)
    hook_text = str(meta.get("frame1_hook_text") or "").strip()
    if not hook_text:
        errors.append("short_meta.json: missing non-empty 'frame1_hook_text'")
    else:
        hook_words = WORD_RE.findall(hook_text)
        w_min = int(sz_cfg["hook_text_words_min"])
        w_max = int(sz_cfg["hook_text_words_max"])
        if not (w_min <= len(hook_words) <= w_max):
            errors.append(
                f"frame1_hook_text must be {w_min}-{w_max} words (got {len(hook_words)}): '{hook_text}'"
            )
        if DOLLAR_RE.search(hook_text):
            errors.append(f"frame1_hook_text contains disallowed dollar amount: '{hook_text}'")

    # 3. Duration & Content ID warning (>60s warn, >180s error)
    dur_val = meta.get("target_duration_s", meta.get("duration_s"))
    if dur_val is None or not isinstance(dur_val, (int, float)) or dur_val <= 0:
        errors.append("short_meta.json: missing positive numeric 'target_duration_s' (or 'duration_s')")
    else:
        dur_s = float(dur_val)
        if dur_s > float(pace_cfg["max_duration_s"]):
            errors.append(
                f"Duration {dur_s:.1f}s exceeds hard maximum {pace_cfg['max_duration_s']}s"
            )
        if dur_s > float(pace_cfg["content_id_warning_threshold_s"]):
            warnings.append(
                f"CONTENT ID GLOBAL-BLOCK WARNING: Short duration {dur_s:.1f}s > 60s. "
                "Any active Content ID claim blocks >60s Shorts globally; use royalty-free or "
                "YouTube Audio Library tracks only."
            )

    # 4. Optional watermark_free / safe_box / wpm_target checks
    if "watermark_free" in meta and meta["watermark_free"] is not True:
        errors.append("short_meta.json: watermark_free must be true")
    if "safe_box" in meta:
        _check_safe_box(meta["safe_box"], sz_cfg, errors)
    if "wpm_target" in meta and isinstance(meta["wpm_target"], (int, float)):
        wpm = float(meta["wpm_target"])
        if not (float(pace_cfg["wpm_min"]) <= wpm <= float(pace_cfg["wpm_max"])):
            errors.append(
                f"wpm_target={wpm} outside {pace_cfg['wpm_min']}-{pace_cfg['wpm_max']} WPM range"
            )

    # 5. Cast allowlist from config/character_cast.json
    cast_lock = cast.get("ep06_plus_cast_lock", {})
    allowed_handles = set(cast_lock.get("canonical_active_handles", []))
    allowed_handles.update(cast_lock.get("alias_handles", []))
    bg_handle = cast_lock.get("background_blueprint_handle", "@CHAR_REF_BG")
    if bg_handle:
        allowed_handles.add(bg_handle)

    allowed_sfx = {s.lower() for s in inv_cfg.get("allowed_sfx_tags", ["", "none", "off"])}
    allowed_motions = {m.lower() for m in inv_cfg.get("allowed_camera_motions", ["static", "gentle_push_in", "gentle_pan"])}
    allowed_motions.update({"push_in", "pan"})
    forbidden_effects = {e.lower() for e in inv_cfg.get("forbidden_camera_effects", [])}
    max_words_sent = int(pace_cfg["max_words_per_sentence"])

    # 6. Validate 04_scenes.csv
    all_narration: List[str] = []
    scene_duration_sum = 0.0
    has_scene_durations = False
    scene_count = 0

    with scenes_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            errors.append("04_scenes.csv is empty or missing header row")
        else:
            required_cols = {"global_scene_number", "narration_part", "visual_prompt"}
            missing_cols = required_cols - set(reader.fieldnames)
            if missing_cols:
                errors.append(f"04_scenes.csv missing required columns: {sorted(missing_cols)}")

            for row_idx, row in enumerate(reader, start=1):
                scene_count += 1
                sc_num = (row.get("global_scene_number") or str(row_idx)).strip()
                narr = (row.get("narration_part") or "").strip()
                vis = (row.get("visual_prompt") or "").strip()
                sfx = (row.get("sfx_tag") or "").strip()
                cam = (row.get("camera_motion") or "").strip()
                refs = (row.get("character_refs") or "").strip()
                audio_cue = (row.get("audio_cue") or "").strip()

                if not narr:
                    errors.append(f"Scene {sc_num}: empty narration_part")
                else:
                    all_narration.append(narr)
                    _check_sentences(narr, max_words_sent, f"Scene {sc_num}", errors)
                    if DOLLAR_RE.search(narr):
                        errors.append(f"Scene {sc_num}: narration_part contains disallowed dollar figure: '{narr}'")
                    if FORBIDDEN_SFX_RE.search(narr):
                        errors.append(f"Scene {sc_num}: narration_part references forbidden transition SFX")
                    if MARCUS_RE.search(narr):
                        errors.append(f"Scene {sc_num}: narration_part references legacy_only Marcus")

                if sfx.lower() not in allowed_sfx:
                    errors.append(f"Scene {sc_num}: forbidden sfx_tag '{sfx}' (RL-2 zero transition SFX)")
                for field_name, field_val in (("sfx_tag", sfx), ("audio_cue", audio_cue), ("visual_prompt", vis)):
                    if field_val and FORBIDDEN_SFX_RE.search(field_val):
                        errors.append(f"Scene {sc_num}: {field_name} contains forbidden transition SFX directive")

                cam_norm = cam.lower().replace(" ", "_")
                if cam_norm and (cam_norm in forbidden_effects or cam_norm not in allowed_motions):
                    errors.append(
                        f"Scene {sc_num}: forbidden/invalid camera_motion '{cam}' "
                        f"(0% shake/wobble; allowed: {sorted(allowed_motions)})"
                    )
                if vis and FORBIDDEN_SHAKE_RE.search(vis):
                    errors.append(f"Scene {sc_num}: visual_prompt contains forbidden screen shake/wobble")

                for field_name, field_val in (("character_refs", refs), ("visual_prompt", vis)):
                    if field_val and MARCUS_RE.search(field_val):
                        errors.append(f"Scene {sc_num}: {field_name} references legacy_only Marcus")
                    for handle in CHAR_HANDLE_RE.findall(field_val):
                        if handle not in allowed_handles:
                            errors.append(f"Scene {sc_num}: disallowed character handle '{handle}' in {field_name}")

                dur_raw = (row.get("duration_s") or "").strip()
                if dur_raw:
                    try:
                        d = float(dur_raw)
                        has_scene_durations = True
                        scene_duration_sum += d
                        if d > float(pace_cfg["max_static_hold_s"]) and cam_norm in ("", "static"):
                            warnings.append(
                                f"Scene {sc_num}: static hold {d:.2f}s > {pace_cfg['max_static_hold_s']}s reset cap"
                            )
                    except ValueError:
                        errors.append(f"Scene {sc_num}: non-numeric duration_s '{dur_raw}'")

    if scene_count == 0:
        errors.append("04_scenes.csv contains 0 scenes")

    if has_scene_durations:
        if scene_duration_sum > float(pace_cfg["max_duration_s"]):
            errors.append(
                f"Scene duration sum {scene_duration_sum:.1f}s exceeds {pace_cfg['max_duration_s']}s"
            )
        elif scene_duration_sum > float(pace_cfg["content_id_warning_threshold_s"]) and not any(
            "CONTENT ID GLOBAL-BLOCK WARNING" in w for w in warnings
        ):
            warnings.append(
                f"CONTENT ID GLOBAL-BLOCK WARNING: Scene duration sum {scene_duration_sum:.1f}s > 60s."
            )

    # 7. Readability check on combined narration
    combined_text = " ".join(all_narration)
    fk_grade = flesch_kincaid_grade(combined_text) if len(WORD_RE.findall(combined_text)) >= 15 else 0.0
    if fk_grade > 6.5:
        errors.append(f"Readability Flesch-Kincaid grade {fk_grade:.2f} too high for B1/5th-grade target")
    elif fk_grade > float(pace_cfg["max_grade_level"]) + 0.5:
        warnings.append(f"Readability Flesch-Kincaid grade {fk_grade:.2f} slightly above 5th-grade target (<=5.0)")

    # 8. Optional 02_story_final.md check
    if story_path.is_file():
        story_text = story_path.read_text(encoding="utf-8")
        _check_sentences(story_text, max_words_sent, "02_story_final.md", errors)
        if DOLLAR_RE.search(story_text):
            errors.append("02_story_final.md contains disallowed dollar figure")
        if MARCUS_RE.search(story_text):
            errors.append("02_story_final.md references legacy_only Marcus")

    summary = {
        "short_dir": str(short_dir),
        "title": title,
        "scenes": scene_count,
        "fk_grade": round(fk_grade, 2),
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
    }
    return errors, warnings, summary


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="validate_shorts.py",
        description=(
            "Standalone deterministic validator for native 9:16 Shorts (shorts/shXX_<slug>/). "
            "Checks title <=40 chars, zero #shorts, <15-word sentences, B1 readability, "
            "<=180s hard cap (>60s Content ID warning), zero transition SFX, 0% screen shake, "
            "no assumed dollar figures, locked 9-character cast, and 3-5 word Frame-1 hook text."
        ),
    )
    parser.add_argument(
        "short_dir",
        nargs="?",
        type=Path,
        default=None,
        help="Path to Short directory (e.g. shorts/sh01_example).",
    )
    parser.add_argument(
        "--check",
        type=Path,
        default=None,
        help="Read-only validation target Short directory (e.g. --check shorts/sh01_example).",
    )
    parser.add_argument(
        "--specs",
        type=Path,
        default=DEFAULT_SPECS_PATH,
        help=f"Path to shorts_specs.json (default: {DEFAULT_SPECS_PATH}).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON validation report.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    target = args.check or args.short_dir
    if target is None:
        parse_args(["--help"])
        return 2

    try:
        errors, warnings, summary = validate_short_dir(target, specs_path=args.specs)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for w in warnings:
            print(f"WARN: {w}", file=sys.stderr)
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        print(f"STATUS: {summary['status']} ({len(errors)} errors, {len(warnings)} warnings)")

    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
