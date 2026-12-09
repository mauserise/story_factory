#!/usr/bin/env python3
"""Generate flow_batch_grids.txt for Google Flow's StickGrid Batch Studio.

Parses scene grid prompts from <episode_dir>/05_2x2_grids.md in strict numeric
order (1..N), excluding all Grid 00 / 00A-00E character reference sheets,
stripping wrapper Markdown headings and code fences while preserving @CHAR_REF
tags intact, and writes <episode_dir>/flow_batch_grids.txt.
"""

import argparse
import re
import sys
from pathlib import Path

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


def parse_scene_grids(grids_md_path: Path) -> list[tuple[int, str]]:
    """Parse all scene grids (grid_num >= 1) from 05_2x2_grids.md in numeric order.

    Explicitly excludes all Grid 00 / 00A-00Z character reference sheets.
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
            # Exclude Grid 00 and Grid 00A-00Z character reference sheets.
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
    """Format parsed scene grids into StickGrid Batch Studio text."""
    blocks = [f"--- GRID {num:02d} ---\n{prompt}" for num, prompt in scene_grids]
    return "\n\n".join(blocks) + "\n"


def build_flow_batch(episode_dir: Path, output_path: Path | None = None) -> tuple[Path, int]:
    """Generate flow_batch_grids.txt for the given episode directory."""
    if episode_dir.is_file():
        grids_md_path = episode_dir
        ep_root = episode_dir.parent
    else:
        ep_root = episode_dir
        grids_md_path = ep_root / "05_2x2_grids.md"

    if not grids_md_path.exists():
        raise FileNotFoundError(f"Missing required grid source file: {grids_md_path}")

    scene_grids = parse_scene_grids(grids_md_path)
    out_file = output_path if output_path is not None else (ep_root / "flow_batch_grids.txt")
    out_file.write_text(format_flow_batch(scene_grids), encoding="utf-8")
    return out_file, len(scene_grids)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Build flow_batch_grids.txt for Google Flow StickGrid Batch Studio "
            "from an episode's 05_2x2_grids.md (excluding Grid 00* character sheets)."
        )
    )
    parser.add_argument(
        "episode_dir",
        help="Path to episode directory (e.g. episodes/ep04_why_raises_disappear)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Optional custom output file path (defaults to <episode_dir>/flow_batch_grids.txt)",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    ep_path = Path(args.episode_dir)
    out_path = Path(args.output) if args.output else None
    try:
        written_path, count = build_flow_batch(ep_path, out_path)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    print(f"Generated {written_path} ({count} scene grids: GRID 01..GRID {count:02d})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
