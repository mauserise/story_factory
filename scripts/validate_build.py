import csv
import json
import re
import sys
from pathlib import Path

VALID_SFX = {"none", "rain_loop", "wind_loop", "hiss", "spark", "wood_snap", "fire_whoosh", "footsteps", "heartbeat"}
VALID_CAMERA = {"zoom_in", "zoom_out", "pan_lr", "pan_rl", "static_punch", "static"}
VALID_VISUAL_TYPES = {"grid", "motion"}
RATE_RE = re.compile(r"^[+-]\d+%$")
GRID_SIZE = 4
PANEL_POSITIONS = ("Top-Left", "Top-Right", "Bottom-Left", "Bottom-Right")

POLICY_BLOCKLIST = [
    "naked", "nude", "unclothed", "bare", "shirtless", "topless", "underwear", "bathing",
    "blood", "bleed", "bleeding", "bloody", "gore", "gory", "wound", "wounded", "injury",
    "flesh", "corpse", "dead body", "kill", "killing", "murder", "stab", "shoot", "shooting",
    "gun", "pistol", "rifle", "weapon", "torture", "suicide", "hang", "drown", "drowning",
    "choke", "severed", "burn victim", "violent", "violence", "bruise", "scar",
]
POLICY_PATTERNS = [
    (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE))
    for term in POLICY_BLOCKLIST
]
SAFETY_FOOTER = (
    "Safety: Clean family-friendly PG educational 2D vector illustration, "
    "all characters fully clothed, zero nudity, zero blood, zero gore, no text or watermarks."
)
PACKAGING_MAX_THUMBNAIL_WORDS = 3
PACKAGING_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "if", "in", "into", "is",
    "it", "its", "of", "on", "or", "our", "so", "that", "the", "their", "them",
    "they", "this", "to", "us", "was", "we", "were", "what", "when", "where",
    "who", "why", "will", "with", "you", "your",
}
NO_TEXT_PLACEHOLDERS = {"", "none", "no text", "n/a", "na", "zero text"}
BACKTICK_RE = re.compile(r"`([^`]+)`")
PACK_TITLE_RE = re.compile(r"^\s*-\s*\*\*Exact Title:\*\*\s*(.+)$", re.IGNORECASE)
PACK_THUMB_RE = re.compile(r"^\s*-\s*\*\*Thumbnail Text:\*\*\s*(.+)$", re.IGNORECASE)
PACK_RANK_RE = re.compile(r"^\s*###\s*(.+)$")


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_compare(text: str) -> str:
    text = sanitize_text(text).lower()
    text = re.sub(r"[^\w'\s]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_packaging_keywords(text: str) -> set:
    tokens = normalize_for_compare(text).split()
    return {
        tok for tok in tokens
        if tok not in PACKAGING_STOPWORDS and (len(tok) >= 2 or tok.isdigit())
    }


def _extract_markdown_field_value(raw_value: str) -> str:
    match = BACKTICK_RE.search(raw_value)
    if match:
        return sanitize_text(match.group(1))
    cleaned = re.sub(r"\*\([^)]*\)\*", "", raw_value)
    cleaned = re.sub(r"\([^)]*\b(?:words?|chars?)\b[^)]*\)", "", cleaned, flags=re.IGNORECASE)
    return sanitize_text(cleaned).strip("\"' ")


def parse_upload_pack_pairs(pack_path: Path) -> list:
    pairs = []
    if not pack_path.exists():
        return pairs
    current_label = "youtube_upload_pack.md"
    current_title = ""
    current_thumb = ""
    for line in pack_path.read_text(encoding="utf-8").splitlines():
        rank_m = PACK_RANK_RE.match(line)
        if rank_m:
            if current_title and current_thumb:
                pairs.append((current_label, current_title, current_thumb))
            current_label = f"youtube_upload_pack.md / {sanitize_text(rank_m.group(1))}"
            current_title = ""
            current_thumb = ""
            continue
        title_m = PACK_TITLE_RE.match(line)
        if title_m:
            current_title = _extract_markdown_field_value(title_m.group(1))
            continue
        thumb_m = PACK_THUMB_RE.match(line)
        if thumb_m:
            current_thumb = _extract_markdown_field_value(thumb_m.group(1))
            if current_title and current_thumb:
                pairs.append((current_label, current_title, current_thumb))
                current_title = ""
                current_thumb = ""
    if current_title and current_thumb:
        pairs.append((current_label, current_title, current_thumb))
    return pairs


def collect_optional_packaging_pairs(ep_dir: Path, bible: dict, warnings: list) -> list:
    pairs = []

    def _collect_from_obj(obj, label: str):
        if isinstance(obj, dict):
            thumb = obj.get("thumbnail_text")
            title = obj.get("title") or obj.get("exact_title") or obj.get("youtube_title")
            if thumb is not None and title:
                pairs.append((label, str(title), str(thumb)))
        elif isinstance(obj, list):
            for i, item in enumerate(obj, start=1):
                _collect_from_obj(item, f"{label}[{i}]")

    if "packaging" in bible:
        _collect_from_obj(bible["packaging"], "03_story_bible.json:packaging")
    if "thumbnail_text" in bible:
        top_title = bible.get("packaging_title") or bible.get("youtube_title") or bible.get("title")
        if top_title and bible.get("thumbnail_text") is not None:
            pairs.append(("03_story_bible.json", str(top_title), str(bible["thumbnail_text"])))

    packaging_json = ep_dir / "packaging.json"
    if packaging_json.exists():
        try:
            _collect_from_obj(json.loads(packaging_json.read_text(encoding="utf-8")), "packaging.json")
        except (OSError, json.JSONDecodeError) as exc:
            warnings.append(f"Packaging (packaging.json): could not parse optional file ({exc})")

    pairs.extend(parse_upload_pack_pairs(ep_dir / "youtube_upload_pack.md"))
    return pairs


def validate_packaging_metadata(ep_dir: Path, bible: dict, warnings: list) -> None:
    """Optional, non-breaking check for Rule_2_Non_Redundancy (<=3 thumbnail words, no keyword overlap)."""
    for label, raw_title, raw_thumb in collect_optional_packaging_pairs(ep_dir, bible, warnings):
        title = sanitize_text(raw_title)
        thumb = sanitize_text(raw_thumb)
        if not title or thumb.lower() in NO_TEXT_PLACEHOLDERS:
            continue
        thumb_words = thumb.split()
        if len(thumb_words) > PACKAGING_MAX_THUMBNAIL_WORDS:
            warnings.append(
                f"Packaging ({label}): thumbnail text '{thumb}' has {len(thumb_words)} words "
                f"(max {PACKAGING_MAX_THUMBNAIL_WORDS} words per Rule_2_Non_Redundancy)"
            )
        overlap = sorted(extract_packaging_keywords(title) & extract_packaging_keywords(thumb))
        if overlap:
            warnings.append(
                f"Packaging ({label}): thumbnail text '{thumb}' overlaps with title keywords {overlap} "
                "(violates Rule_2_Non_Redundancy)"
            )


def expected_lighting(scene_num: int, timeline: list):
    for block in timeline:
        if block["start_scene"] <= scene_num <= block["end_scene"]:
            return block["lighting"].strip().lower()
    return None


def find_policy_matches(text: str) -> list:
    if not text:
        return []
    return [term for term, pattern in POLICY_PATTERNS if pattern.search(text)]


def scan_bible_policy(obj, path: str = "") -> list:
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            hits.extend(scan_bible_policy(v, sub_path))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(scan_bible_policy(v, f"{path}[{i}]"))
    elif isinstance(obj, str):
        for term in find_policy_matches(obj):
            hits.append((path, term))
    return hits


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/validate_build.py episodes/ep02_topic")
        sys.exit(1)

    ep_dir = Path(sys.argv[1])
    story_path = ep_dir / "02_story_final.md"
    bible_path = ep_dir / "03_story_bible.json"
    csv_path = ep_dir / "04_scenes.csv"
    grids_out = ep_dir / "05_2x2_grids.md"

    for p in (story_path, bible_path, csv_path):
        if not p.exists():
            print(f"[ERROR] Missing required file: {p}")
            sys.exit(1)

    story_text = story_path.read_text(encoding="utf-8")
    bible = json.loads(bible_path.read_text(encoding="utf-8"))

    style_lock = sanitize_text(
        bible.get("style_lock", "2D minimalist stick-figure explainer illustration, crisp black ink outlines, flat muted colors")
    )
    char_ref_handle = sanitize_text(str(bible.get("character_ref_handle") or ""))
    char_sheet_prompt = sanitize_text(str(bible.get("character_sheet_prompt") or ""))
    forbidden = [w.strip().lower() for w in bible.get("forbidden_anachronisms", []) if w.strip()]
    timeline = bible.get("lighting_timeline", [])

    errors, warnings, rows = [], [], []

    if not char_ref_handle:
        errors.append("03_story_bible.json: missing required field 'character_ref_handle' (expected '@CHAR_REF')")
    elif char_ref_handle != "@CHAR_REF":
        warnings.append(f"03_story_bible.json: character_ref_handle is '{char_ref_handle}' (expected '@CHAR_REF')")
    if not char_sheet_prompt:
        errors.append("03_story_bible.json: missing required field 'character_sheet_prompt'")

    ref_handle = char_ref_handle or "@CHAR_REF"

    for field_path, term in scan_bible_policy(bible):
        errors.append(
            f"03_story_bible.json ({field_path}): policy trigger word '{term}' — "
            "rewrite using PG-13 cartoon/explainer metaphors"
        )

    required_cols = {
        "global_scene_number", "narration_part", "visual_prompt",
        "has_main_character", "lighting", "pause_ms", "tts_rate", "sfx_tag", "camera_motion"
    }

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        field_set = set(reader.fieldnames or [])
        missing_cols = required_cols - field_set
        if missing_cols:
            print(f"[ERROR] CSV missing columns: {sorted(missing_cols)}")
            sys.exit(1)
        has_visual_type = "visual_type" in field_set

        seen_nums, seen_narr = set(), {}

        for idx, row in enumerate(reader, start=1):
            raw_num = (row.get("global_scene_number") or "").strip()
            if not raw_num.isdigit():
                errors.append(f"Row {idx}: invalid global_scene_number '{raw_num}'")
                continue
            s_num = int(raw_num)
            if s_num in seen_nums:
                errors.append(f"Scene {s_num}: duplicate global_scene_number")
            seen_nums.add(s_num)

            narr = sanitize_text(row.get("narration_part", ""))
            v_prompt = sanitize_text(row.get("visual_prompt", ""))
            has_mc = str(row.get("has_main_character", "false")).strip().lower() in {"true", "1", "yes"}
            lighting = sanitize_text(row.get("lighting", "")).lower()
            pause_ms = (row.get("pause_ms") or "0").strip()
            tts_rate = (row.get("tts_rate") or "+5%").strip()
            sfx_tag = (row.get("sfx_tag") or "none").strip().lower()
            cam = (row.get("camera_motion") or "zoom_in").strip().lower()
            if has_visual_type:
                v_type = (row.get("visual_type") or "").strip().lower() or "grid"
            else:
                v_type = "grid"

            if not narr:
                errors.append(f"Scene {s_num}: empty narration_part")
            else:
                norm_n = normalize_for_compare(narr)
                if norm_n in seen_narr:
                    errors.append(f"Scene {s_num}: duplicate narration (same as Scene {seen_narr[norm_n]})")
                seen_narr[norm_n] = s_num
                wc = len(narr.split())
                if wc < 3 or wc > 15:
                    warnings.append(f"Scene {s_num}: word count = {wc} (target 5-12)")

            prompt_low = v_prompt.lower()
            for bad in forbidden:
                if re.search(rf"\b{re.escape(bad)}\b", prompt_low):
                    errors.append(f"Scene {s_num}: forbidden anachronism '{bad}' in visual_prompt")

            for term in find_policy_matches(v_prompt):
                errors.append(
                    f"Scene {s_num}: policy trigger word '{term}' in visual_prompt — "
                    "rewrite using PG-13 cartoon/explainer metaphors"
                )

            if has_mc and ref_handle not in v_prompt:
                errors.append(
                    f"Scene {s_num}: has_main_character=true but '{ref_handle}' is missing from visual_prompt"
                )
            elif not has_mc and ref_handle.lower() in prompt_low:
                errors.append(
                    f"Scene {s_num}: has_main_character=false but '{ref_handle}' appears in visual_prompt"
                )

            exp_light = expected_lighting(s_num, timeline)
            if exp_light and exp_light not in lighting and exp_light not in prompt_low:
                errors.append(f"Scene {s_num}: lighting mismatch (expected '{exp_light}', got '{lighting}')")

            if not pause_ms.isdigit() or int(pause_ms) > 2000:
                errors.append(f"Scene {s_num}: invalid pause_ms '{pause_ms}' (use 0-2000)")
            if not RATE_RE.match(tts_rate):
                errors.append(f"Scene {s_num}: invalid tts_rate '{tts_rate}' (e.g. +5%, +9%, +0%)")
            if sfx_tag not in VALID_SFX:
                warnings.append(f"Scene {s_num}: unknown sfx_tag '{sfx_tag}'")
            if cam not in VALID_CAMERA:
                errors.append(f"Scene {s_num}: invalid camera_motion '{cam}'")
            if has_visual_type and v_type not in VALID_VISUAL_TYPES:
                errors.append(f"Scene {s_num}: invalid visual_type '{v_type}' (use 'grid' or 'motion')")
            elif v_type == "motion" and has_mc:
                warnings.append(
                    f"Scene {s_num}: visual_type='motion' has has_main_character=true (avoid @CHAR_REF in motion scenes)"
                )

            row.update({
                "narration_part": narr,
                "visual_prompt": v_prompt,
                "has_main_character": "true" if has_mc else "false",
                "lighting": lighting,
                "pause_ms": pause_ms,
                "tts_rate": tts_rate,
                "sfx_tag": sfx_tag,
                "camera_motion": cam,
            })
            if has_visual_type:
                row["visual_type"] = v_type
            rows.append((s_num, row, has_mc, v_type))

    rows.sort(key=lambda x: x[0])

    if [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        errors.append(f"Scene numbering gap/mismatch: expected 1..{len(rows)}")

    norm_story = normalize_for_compare(story_text)
    norm_joined = normalize_for_compare(" ".join(r[1]["narration_part"] for r in rows))
    if norm_story != norm_joined:
        s_words, c_words = set(norm_story.split()), set(norm_joined.split())
        warnings.append(
            f"Story vs CSV mismatch (story={len(norm_story.split())}w, csv={len(norm_joined.split())}w). "
            f"Missing: {list(s_words - c_words)[:10]} | Extra: {list(c_words - s_words)[:10]}"
        )

    fieldnames = [
        "global_scene_number", "narration_part", "visual_prompt",
        "has_main_character", "lighting", "pause_ms", "tts_rate", "sfx_tag", "camera_motion"
    ]
    if has_visual_type:
        fieldnames.append("visual_type")
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for _, r, _, _ in rows:
            writer.writerow({k: r.get(k, "") for k in fieldnames})

    grid_00 = "\n".join([
        f"## Grid 00 — Character Reference Sheet (Generate ONCE & upload to Flow as {ref_handle})",
        "```text",
        char_sheet_prompt if char_sheet_prompt else "[MISSING character_sheet_prompt in 03_story_bible.json]",
        "",
        SAFETY_FOOTER,
        "```",
        "",
    ])

    grid_rows = [(s_num, r, has_mc) for s_num, r, has_mc, v_type in rows if v_type == "grid"]
    motion_count = sum(1 for _, _, _, v_type in rows if v_type == "motion")

    grid_blocks = []
    style_str = style_lock.rstrip(".")
    for g_idx in range(0, len(grid_rows), GRID_SIZE):
        chunk = list(grid_rows[g_idx:g_idx + GRID_SIZE])
        grid_num = g_idx // GRID_SIZE + 1
        any_mc = any(has_mc for _, _, has_mc in chunk)
        scene_nums = [s_num for s_num, _, _ in chunk]
        if len(scene_nums) == 1 or scene_nums == list(range(scene_nums[0], scene_nums[-1] + 1)):
            scene_label = f"Scenes {scene_nums[0]}–{scene_nums[-1]}"
        else:
            scene_label = f"Scenes {', '.join(str(s) for s in scene_nums)}"
        lines = [
            f"## Grid {grid_num:02d} ({scene_label})",
            "```text",
        ]
        if any_mc:
            lines.append(
                f"CHARACTER REFERENCE: Strictly match {ref_handle} for the protagonist "
                "(identical head shape, face, proportions, and outfit from the reference sheet)."
            )
        lines.append(
            f"Create a clean borderless 2x2 storyboard collage (4 equal 16:9 panels: Top-Left, Top-Right, Bottom-Left, Bottom-Right; edge-to-edge seamless layout, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers). Style: {style_str}."
        )
        lines.append("")
        for p_idx, (s_num, r, has_mc) in enumerate(chunk, start=1):
            pos = PANEL_POSITIONS[p_idx - 1]
            panel_prompt = r["visual_prompt"]
            if has_mc and ref_handle not in panel_prompt:
                panel_prompt = f"{ref_handle} {panel_prompt}"
            lines.append(f"Panel {p_idx} {pos} (Scene {s_num}, Lighting: {r['lighting']}): {panel_prompt}")
        while len(chunk) < GRID_SIZE:
            p_idx = len(chunk) + 1
            pos = PANEL_POSITIONS[p_idx - 1]
            lines.append(f"Panel {p_idx} {pos}: Solid matte dark neutral background, empty frame.")
            chunk.append((0, {}, False))
        lines.append("")
        lines.append(SAFETY_FOOTER)
        lines.append("```")
        lines.append("")
        grid_blocks.append("\n".join(lines))

    grids_out.write_text("\n".join([grid_00] + grid_blocks), encoding="utf-8")

    validate_packaging_metadata(ep_dir, bible, warnings)

    print(f"=== VALIDATION REPORT ({ep_dir.name}) ===")
    if motion_count:
        print(
            f"Total scenes: {len(rows)} (grid={len(grid_rows)}, motion={motion_count}) | "
            f"Grids generated: Grid 00 + {len(grid_blocks)} 2x2 grids -> {grids_out}"
        )
    else:
        print(f"Total scenes: {len(rows)} | Grids generated: Grid 00 + {len(grid_blocks)} 2x2 grids -> {grids_out}")
    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for w in warnings:
            print("  -", w)
    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for e in errors:
            print("  -", e)
        print(f"\nSTATUS: FAIL ({len(errors)} errors)")
        sys.exit(2)
    print("\nSTATUS: PASS (0 errors)")


if __name__ == "__main__":
    main()