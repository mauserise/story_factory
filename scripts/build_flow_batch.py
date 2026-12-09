#!/usr/bin/env python3
"""Generate ready-to-paste Google Flow batch files for standalone scenes or legacy 2x2 grids.

Primary (ep04+ standalone 16:9 scenes):
  Auto-detects <episode_dir>/05_scene_prompts.md, parses `## Scene NNN` prompts in order,
  strictly excludes all `## Grid 00` / `## Grid 00B-00Z` character reference sheets, strips
  wrapper Markdown headings and code fences while preserving all @CHAR_REF* handles verbatim,
  verifies 1-to-1 match against <episode_dir>/04_scenes.csv static rows if present, and
  writes <episode_dir>/flow_batch_scenes.txt.

Legacy fallback (ep01-ep03 or --legacy):
  Parses `## Grid NN` prompts from <episode_dir>/05_2x2_grids.md in strict numeric order
  (1..N), excluding Grid 00 / 00B-00Z character reference sheets, and writes
  <episode_dir>/flow_batch_grids.txt.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

STATIC_VISUAL_TYPES = {"grid", "scene"}
SCENE_HEADING_RE = re.compile(
    r"^\s*#{1,6}\s+Scene\s+(\d+)([A-Za-z]*)\b.*$",
    re.IGNORECASE,
)
GRID_HEADING_RE = re.compile(
    r"^\s*#{1,6}\s+Grid\s+(\d+)([A-Za-z]*)\b.*$",
    re.IGNORECASE,
)
ANY_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
FENCE_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)\n?[ \t]*```", re.DOTALL)
FENCE_LINE_RE = re.compile(r"^\s*```")


def extract_clean_prompt(section_body: str) -> str:
    """Strip Markdown headings and code fences, returning raw prompt text."""
    fence_match = FENCE_BLOCK_RE.search(section_body)
    if fence_match:
        raw = fence_match.group(1)
    else:
        kept_lines = [
            line
            for line in section_body.splitlines()
            if not ANY_HEADING_RE.match(line) and not FENCE_LINE_RE.match(line)
        ]
        raw = "\n".join(kept_lines)
    return raw.strip()


def load_expected_static_scenes(csv_path: Path) -> list[int]:
    """Read static ('grid'/'scene') global_scene_numbers from 04_scenes.csv."""
    seen_all: set[int] = set()
    static_nums: list[int] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        has_visual_type = "visual_type" in (reader.fieldnames or [])
        for idx, row in enumerate(reader, start=1):
            raw_num = (row.get("global_scene_number") or "").strip()
            if not raw_num.isdigit():
                raise ValueError(f"Invalid global_scene_number '{raw_num}' at row {idx} in {csv_path}")
            s_num = int(raw_num)
            if s_num <= 0:
                raise ValueError(f"Non-positive global_scene_number '{s_num}' at row {idx} in {csv_path}")
            if s_num in seen_all:
                raise ValueError(f"Duplicate global_scene_number '{s_num}' in {csv_path}")
            seen_all.add(s_num)
            v_type = (row.get("visual_type") or "").strip().lower() if has_visual_type else "grid"
            if not v_type:
                v_type = "grid"
            if v_type in STATIC_VISUAL_TYPES:
                static_nums.append(s_num)
    return sorted(static_nums)


def parse_standalone_scenes(
    scenes_md_path: Path,
    csv_path: Path | None = None,
) -> list[tuple[int, str]]:
    """Parse standalone `## Scene NNN` prompts in order from 05_scene_prompts.md.

    Strictly excludes all `## Grid 00` / `## Grid 00B-00Z` character reference sheets.
    When csv_path exists, verifies a strict 1-to-1 match with static CSV scene numbers.
    """
    text = scenes_md_path.read_text(encoding="utf-8")
    sections: list[tuple[int, str, list[str]]] = []
    current_num: int | None = None
    current_suffix = ""
    current_lines: list[str] = []
    in_scene_section = False

    for line in text.splitlines():
        if GRID_HEADING_RE.match(line):
            # Strictly exclude Grid 00 / Grid 00B-00Z character reference sheets (and any grid section).
            if in_scene_section and current_num is not None:
                sections.append((current_num, current_suffix, current_lines))
                in_scene_section = False
                current_num = None
                current_suffix = ""
                current_lines = []
            continue

        scene_match = SCENE_HEADING_RE.match(line)
        if scene_match:
            if in_scene_section and current_num is not None:
                sections.append((current_num, current_suffix, current_lines))
            current_num = int(scene_match.group(1))
            current_suffix = scene_match.group(2)
            current_lines = []
            in_scene_section = True
            continue

        if ANY_HEADING_RE.match(line):
            if in_scene_section and current_num is not None:
                sections.append((current_num, current_suffix, current_lines))
                in_scene_section = False
                current_num = None
                current_suffix = ""
                current_lines = []
            continue

        if in_scene_section:
            current_lines.append(line)

    if in_scene_section and current_num is not None:
        sections.append((current_num, current_suffix, current_lines))

    parsed: list[tuple[int, str]] = []
    seen_nums: set[int] = set()
    for scene_num, suffix, body_lines in sections:
        if scene_num == 0:
            raise ValueError(
                f"Forbidden zero scene heading 'Scene {scene_num:03d}{suffix}' in {scenes_md_path} "
                "(character sheets must use Grid 00 / 00B-00Z and are excluded from batch export)"
            )
        if suffix:
            raise ValueError(
                f"Unexpected suffixed scene heading 'Scene {scene_num:03d}{suffix}' in {scenes_md_path}"
            )
        if scene_num in seen_nums:
            raise ValueError(f"Duplicate scene heading 'Scene {scene_num:03d}' in {scenes_md_path}")
        seen_nums.add(scene_num)

        prompt_text = extract_clean_prompt("\n".join(body_lines))
        if not prompt_text:
            raise ValueError(f"Empty prompt body for 'Scene {scene_num:03d}' in {scenes_md_path}")
        if any(FENCE_LINE_RE.match(ln) for ln in prompt_text.splitlines()):
            raise ValueError(
                f"Leftover Markdown code fence inside 'Scene {scene_num:03d}' prompt in {scenes_md_path}"
            )
        if any(ANY_HEADING_RE.match(ln) for ln in prompt_text.splitlines()):
            raise ValueError(
                f"Leftover Markdown heading inside 'Scene {scene_num:03d}' prompt in {scenes_md_path}"
            )
        parsed.append((scene_num, prompt_text))

    if not parsed:
        raise ValueError(f"No standalone scenes ('## Scene NNN') found in {scenes_md_path}")

    parsed_nums = [num for num, _ in parsed]
    if parsed_nums != sorted(parsed_nums):
        raise ValueError(
            f"Out-of-order standalone scene headings in {scenes_md_path}: "
            f"found {parsed_nums[:10]}{'...' if len(parsed_nums) > 10 else ''}"
        )

    if csv_path is not None and csv_path.exists():
        expected_nums = load_expected_static_scenes(csv_path)
        if parsed_nums != expected_nums:
            missing = sorted(set(expected_nums) - set(parsed_nums))
            extra = sorted(set(parsed_nums) - set(expected_nums))
            raise ValueError(
                f"Scene list mismatch between {scenes_md_path.name} ({len(parsed_nums)} scenes) "
                f"and {csv_path.name} ({len(expected_nums)} static scenes): "
                f"missing={missing[:10]}, extra={extra[:10]}"
            )

    return parsed


def format_flow_batch_scenes(scenes: list[tuple[int, str]]) -> str:
    """Format parsed standalone scenes into Google Flow batch text."""
    blocks = [f"--- SCENE {num:03d} ---\n{prompt}" for num, prompt in scenes]
    return "\n\n".join(blocks) + "\n"


def parse_scene_grids(grids_md_path: Path) -> list[tuple[int, str]]:
    """Parse all legacy scene grids (grid_num >= 1) from 05_2x2_grids.md in numeric order.

    Explicitly excludes all Grid 00 / 00B-00Z character reference sheets.
    """
    text = grids_md_path.read_text(encoding="utf-8")
    sections: list[tuple[int | None, str, list[str]]] = []
    current_num: int | None = None
    current_suffix = ""
    current_lines: list[str] = []
    in_grid_section = False

    for line in text.splitlines():
        grid_match = GRID_HEADING_RE.match(line)
        if grid_match:
            if in_grid_section:
                sections.append((current_num, current_suffix, current_lines))
            current_num = int(grid_match.group(1))
            current_suffix = grid_match.group(2)
            current_lines = []
            in_grid_section = True
            continue
        if ANY_HEADING_RE.match(line):
            if in_grid_section:
                sections.append((current_num, current_suffix, current_lines))
                in_grid_section = False
                current_num = None
                current_suffix = ""
                current_lines = []
            continue
        if in_grid_section:
            current_lines.append(line)

    if in_grid_section:
        sections.append((current_num, current_suffix, current_lines))

    scene_grids: dict[int, str] = {}
    for grid_num, suffix, body_lines in sections:
        if grid_num is None or grid_num == 0:
            # Exclude Grid 00 and Grid 00B-00Z character reference sheets.
            continue
        if suffix:
            raise ValueError(
                f"Unexpected non-zero suffixed grid heading 'Grid {grid_num:02d}{suffix}' in {grids_md_path}"
            )
        if grid_num in scene_grids:
            raise ValueError(f"Duplicate scene grid 'Grid {grid_num:02d}' in {grids_md_path}")
        prompt_text = extract_clean_prompt("\n".join(body_lines))
        if not prompt_text:
            raise ValueError(f"Empty prompt body for 'Grid {grid_num:02d}' in {grids_md_path}")
        scene_grids[grid_num] = prompt_text

    if not scene_grids:
        raise ValueError(f"No scene grids (Grid 01..NN) found in {grids_md_path}")

    ordered_nums = sorted(scene_grids.keys())
    expected_nums = list(range(1, len(ordered_nums) + 1))
    if ordered_nums != expected_nums:
        raise ValueError(
            f"Non-sequential scene grids in {grids_md_path}: "
            f"found {ordered_nums}, expected {expected_nums}"
        )

    return [(num, scene_grids[num]) for num in ordered_nums]


def format_flow_batch(scene_grids: list[tuple[int, str]]) -> str:
    """Format parsed legacy scene grids into StickGrid Batch Studio text."""
    blocks = [f"--- GRID {num:02d} ---\n{prompt}" for num, prompt in scene_grids]
    return "\n\n".join(blocks) + "\n"


def build_flow_batch(
    episode_dir: Path,
    output_path: Path | None = None,
    legacy: bool = False,
) -> tuple[Path, int, str, int, int]:
    """Generate flow_batch_scenes.txt (ep04+ primary) or legacy flow_batch_grids.txt.

    Returns (written_path, count, mode, first_num, last_num) where mode is 'scene' or 'grid'.
    """
    if episode_dir.is_file():
        source_path = episode_dir
        ep_root = episode_dir.parent
        use_legacy = legacy or (source_path.name == "05_2x2_grids.md")
    else:
        ep_root = episode_dir
        scenes_md = ep_root / "05_scene_prompts.md"
        grids_md = ep_root / "05_2x2_grids.md"
        if not legacy and scenes_md.exists():
            source_path = scenes_md
            use_legacy = False
        elif grids_md.exists():
            source_path = grids_md
            use_legacy = True
        else:
            expected_name = "05_2x2_grids.md" if legacy else "05_scene_prompts.md (or legacy 05_2x2_grids.md)"
            raise FileNotFoundError(f"Missing required prompt source file in {ep_root}: expected {expected_name}")

    if not source_path.exists():
        raise FileNotFoundError(f"Missing required prompt source file: {source_path}")

    if use_legacy:
        scene_grids = parse_scene_grids(source_path)
        out_file = output_path if output_path is not None else (ep_root / "flow_batch_grids.txt")
        out_file.write_text(format_flow_batch(scene_grids), encoding="utf-8")
        return out_file, len(scene_grids), "grid", scene_grids[0][0], scene_grids[-1][0]

    csv_path = ep_root / "04_scenes.csv"
    scenes = parse_standalone_scenes(source_path, csv_path=csv_path if csv_path.exists() else None)
    out_file = output_path if output_path is not None else (ep_root / "flow_batch_scenes.txt")
    out_file.write_text(format_flow_batch_scenes(scenes), encoding="utf-8")
    return out_file, len(scenes), "scene", scenes[0][0], scenes[-1][0]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Build flow_batch_scenes.txt for Google Flow from 05_scene_prompts.md "
            "(ep04+ standalone 16:9 scenes), or fallback to legacy flow_batch_grids.txt "
            "from 05_2x2_grids.md (excluding Grid 00 / 00B-00Z character sheets)."
        )
    )
    parser.add_argument(
        "episode_dir",
        help="Path to episode directory (e.g. episodes/ep04_why_raises_disappear) or source .md file",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Optional custom output file path (defaults to flow_batch_scenes.txt or legacy flow_batch_grids.txt)",
    )
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="Force legacy 2x2 grid mode (read 05_2x2_grids.md -> write flow_batch_grids.txt).",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    ep_path = Path(args.episode_dir)
    out_path = Path(args.output) if args.output else None
    try:
        written_path, count, mode, first_num, last_num = build_flow_batch(
            ep_path,
            out_path,
            legacy=args.legacy,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    if mode == "scene":
        print(
            f"Generated {written_path} ({count} standalone scenes: "
            f"SCENE {first_num:03d}..SCENE {last_num:03d})"
        )
    else:
        print(f"Generated {written_path} ({count} scene grids: GRID {first_num:02d}..GRID {last_num:02d})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
