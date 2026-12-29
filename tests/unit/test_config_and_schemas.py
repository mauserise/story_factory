"""Unit tests for v2 config schemas, sharded data banks, and zero-magic-number hygiene."""

from __future__ import annotations

import copy
import json

import pytest

from scripts.core.config_loader import (
    CONFIG_SCHEMA_MAP,
    StudyBankIndex,
    TopicRoadmapIndex,
    find_repo_root,
    load_channel_config,
    validate_against_schema,
)
from scripts.validate_build import check_engine_hygiene


def test_all_four_configs_validate_cleanly() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    assert cfg.width == 1920
    assert cfg.height == 1080
    assert cfg.fps > 25
    assert cfg.pixel_format == "yuv420p"
    assert cfg.voice_profile.watermark_policy.preserve_perth_watermark is True
    assert cfg.voice_profile.audio_layering.allow_transition_sfx is False
    assert cfg.voice_profile.subtitles.burned_in_full_subtitles_longform is False


@pytest.mark.parametrize(
    ("config_file", "schema_file", "mutator"),
    [
        (
            "channel_profile.json",
            "channel_profile.schema.json",
            lambda d: d.__setitem__("unexpected_extra_key", True),
        ),
        (
            "visual_style.json",
            "visual_style.schema.json",
            lambda d: d["canvas"].__setitem__("fps", 24),
        ),
        (
            "voice_profile.json",
            "voice_profile.schema.json",
            lambda d: d["subtitles"].__setitem__("burned_in_full_subtitles_longform", True),
        ),
        (
            "voice_profile.json",
            "voice_profile.schema.json",
            lambda d: d["watermark_policy"].__setitem__("preserve_perth_watermark", False),
        ),
        (
            "voice_profile.json",
            "voice_profile.schema.json",
            lambda d: d["audio_layering"].__setitem__("allow_transition_sfx", True),
        ),
        (
            "pacing_rules.json",
            "pacing_rules.schema.json",
            lambda d: d["body_structure"].__setitem__("allow_selective_recap", True),
        ),
    ],
)
def test_schema_rejects_invalid_config_mutations(
    config_file: str, schema_file: str, mutator
) -> None:
    repo_root = find_repo_root()
    data = json.loads((repo_root / "config" / config_file).read_text(encoding="utf-8"))
    mutated = copy.deepcopy(data)
    mutator(mutated)
    errors = validate_against_schema(mutated, repo_root / "config" / "schemas" / schema_file)
    assert errors, f"Expected schema violation for mutated {config_file}"


def test_config_schema_map_has_all_four_configs() -> None:
    assert len(CONFIG_SCHEMA_MAP) == 4


def test_sharded_study_bank_and_topic_roadmap_under_16kb() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    study_bank = StudyBankIndex(repo_root, cfg.channel_profile.data_banks.study_bank_index)
    assert study_bank.index_path.stat().st_size < 16_384
    all_studies = study_bank.load_all_studies()
    # 49 main studies + 2 supplemental notes = 51 indexed records
    assert len(study_bank.all_study_ids()) == 51
    assert len(all_studies) == 51
    for shard_path in study_bank.shard_paths():
        assert shard_path.stat().st_size < 16_384
    assert study_bank.get_study("PRC-01") is not None
    assert study_bank.get_study("SUP-STS-01") is not None
    assert study_bank.get_study("SUP-INV-01") is not None

    roadmap = TopicRoadmapIndex(repo_root, cfg.channel_profile.data_banks.topic_roadmap_defaults)
    assert roadmap.defaults_path.stat().st_size < 16_384
    assert len(roadmap.banned_topics_blocklist) == 6
    episodes = roadmap.load_all_episodes()
    assert len(episodes) == 25
    for shard_path in roadmap.shard_paths():
        assert shard_path.stat().st_size < 16_384


def test_rules_under_16kb_and_zero_hardcoded_constants_in_scripts() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    assert not (repo_root / ".agent").exists()
    rules = list((repo_root / ".agents" / "rules").glob("*.md"))
    assert len(rules) >= 6
    for rule in rules:
        assert rule.stat().st_size < 16_384, f"{rule} exceeds 16 KB cap"

    hygiene_violations = check_engine_hygiene(repo_root, cfg)
    assert not hygiene_violations, [v.format() for v in hygiene_violations]
