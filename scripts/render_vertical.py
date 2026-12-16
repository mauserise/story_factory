#!/usr/bin/env python3
"""Optional 9:16 vertical Shorts recomposition module (zero blind 16:9 crop)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.core.config_loader import find_repo_root, load_channel_config, load_episode_script  # noqa: E402
from scripts.core.contracts import ChannelConfig, EpisodeScript  # noqa: E402


def compute_vertical_plan(episode: EpisodeScript, cfg: ChannelConfig) -> dict[str, object]:
    """Compute native 9:16 recomposition layout without blind-cropping 16:9 frames."""
    vertical_w = cfg.height
    vertical_h = cfg.width
    candidate_scenes = [
        s
        for s in episode.scenes
        if s.block_role in {"hook", "value_beat_1", "act3_practical_shift"}
    ]
    if not candidate_scenes:
        candidate_scenes = list(episode.scenes[:1])

    selected_duration = sum(s.duration_sec for s in candidate_scenes)
    return {
        "episode_id": episode.episode_id,
        "target_dimensions": [vertical_w, vertical_h],
        "fps": cfg.fps,
        "recomposition_mode": "native_vertical_recompose_no_blind_crop",
        "selected_scene_numbers": [s.scene_number for s in candidate_scenes],
        "estimated_duration_sec": round(selected_duration, 2),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Optional 9:16 vertical Shorts recomposition planner/renderer (no blind crop)."
    )
    parser.add_argument(
        "--episode", type=Path, required=True, help="Episode directory or script.json."
    )
    parser.add_argument("--out-dir", "--output-dir", dest="output_dir", type=Path, default=None)
    parser.add_argument(
        "--dry-run", action="store_true", help="Print vertical recomposition plan only."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep_path = args.episode if args.episode.is_file() else (args.episode / "script.json")
    episode = load_episode_script(ep_path, repo_root=repo_root)
    plan = compute_vertical_plan(episode, cfg)
    print(
        f"Vertical recomposition plan for {plan['episode_id']}: "
        f"{plan['target_dimensions'][0]}x{plan['target_dimensions'][1]} @ {plan['fps']}fps "
        f"({plan['recomposition_mode']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
