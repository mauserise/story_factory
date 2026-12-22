#!/usr/bin/env python3
"""Canonical deterministic validator for story_factory v2 configs, banks, engine, and episodes."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.audit_visuals import audit_episode_visuals  # noqa: E402
from scripts.core.config_loader import (  # noqa: E402
    StudyBankIndex,
    TopicRoadmapIndex,
    find_repo_root,
    load_audio_mastering_config,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (  # noqa: E402
    ChannelConfig,
    ConfigValidationError,
    EpisodeScript,
    VisualInvariants,
)

MAX_SHARD_OR_RULE_BYTES = 16 * 1024
BINARY_SUFFIXES = frozenset(
    {".mp4", ".wav", ".mp3", ".webm", ".png", ".pt", ".onnx", ".safetensors"}
)
HEAVY_MOTION_TIERS = frozenset({"type_A", "type_B", "type_C", "type_D"})
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
FPS_LITERAL_RE = re.compile(r"\b(?:24|25|29\.97|30|60)\s*fps\b", re.IGNORECASE)
INTRO_FORBIDDEN_TOKENS_RE = re.compile(
    r"\b(?:logo|intro_bumper|brand_sting|channel_sting|micro_title_card|bumper|sting)\b",
    re.IGNORECASE,
)
SUBSCRIBE_CTA_RE = re.compile(
    r"\b(?:subscribe|subscribe_cta|hit the bell|like and subscribe|ring the bell)\b",
    re.IGNORECASE,
)
BURNED_SUBTITLES_RE = re.compile(
    r"\b(?:burned_in_full_subtitles|full_sentence_subtitles|hardcoded_subtitles)\b",
    re.IGNORECASE,
)
ADVISOR_PERSONA_RE = re.compile(
    r"\b(?:"
    r"i am your financial advisor|"
    r"as your financial advisor|"
    r"personalized investment advice|"
    r"buy this stock now|"
    r"guaranteed returns|"
    r"wealth management directive|"
    r"recommend buying etf"
    r")\b",
    re.IGNORECASE,
)
BANNED_TOPIC_PHRASES: dict[str, tuple[str, ...]] = {
    "raises_disappearing_lifestyle_creep": (
        "raise disappears",
        "raises disappearing",
        "lifestyle creep",
    ),
    "tap_to_pay_contactless_spending": (
        "tap to pay",
        "tap-to-pay",
        "contactless spending",
    ),
    "decoy_menus_and_popcorn_pricing": (
        "decoy menu",
        "popcorn pricing",
    ),
    "fifty_percent_off_retail_sales": (
        "50% off",
        "fifty percent off",
        "fake discount",
    ),
    "supermarket_bread_and_milk_placement": (
        "supermarket bread",
        "bread and milk",
    ),
    "luxury_brand_waitlists": (
        "luxury brand waitlist",
        "luxury waitlist",
    ),
}


@dataclass(frozen=True)
class ValidationViolation:
    code: str
    target: str
    message: str

    def format(self) -> str:
        return f"[{self.code}] {self.target}: {self.message}"


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", text.lower())).strip()


def _merge_intervals(intervals: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    ordered = sorted((s, e) for s, e in intervals if e > s)
    if not ordered:
        return []
    merged: list[list[float]] = [[ordered[0][0], ordered[0][1]]]
    for start, end in ordered[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(s, e) for s, e in merged]


def check_engine_hygiene(repo_root: Path, cfg: ChannelConfig) -> list[ValidationViolation]:
    """Ensure scripts/ modules contain zero hardcoded canvas/thumbnail dimensions, FPS, or hexes."""
    violations: list[ValidationViolation] = []
    scripts_dir = repo_root / "scripts"
    forbidden_ints = {
        cfg.width,
        cfg.height,
        cfg.visual_style.thumbnails.width,
        cfg.visual_style.thumbnails.height,
    }
    res_pattern = re.compile(
        rf"\b(?:{cfg.width}|{cfg.visual_style.thumbnails.width})x"
        rf"(?:{cfg.height}|{cfg.visual_style.thumbnails.height})\b"
    )
    palette_hexes = {v.lower() for v in cfg.visual_style.palette_tokens.values()}
    palette_hexes.add(cfg.visual_style.thumbnails.text_style.fill.lower())
    palette_hexes.add(cfg.visual_style.thumbnails.text_style.outline.lower())

    for py_path in sorted(scripts_dir.rglob("*.py")):
        rel = py_path.relative_to(repo_root).as_posix()
        try:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        except SyntaxError as exc:
            violations.append(ValidationViolation("HYGIENE-SYNTAX", rel, f"Syntax error: {exc}"))
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                val = node.value
                if isinstance(val, int) and not isinstance(val, bool) and val in forbidden_ints:
                    violations.append(
                        ValidationViolation(
                            "HYGIENE-MAGIC-INT",
                            f"{rel}:{node.lineno}",
                            f"Forbidden hardcoded geometry constant {val}; read via ChannelConfig.",
                        )
                    )
                elif isinstance(val, str):
                    if res_pattern.search(val):
                        violations.append(
                            ValidationViolation(
                                "HYGIENE-MAGIC-RES",
                                f"{rel}:{node.lineno}",
                                f"Forbidden hardcoded resolution literal in {val!r}.",
                            )
                        )
                    if FPS_LITERAL_RE.search(val):
                        violations.append(
                            ValidationViolation(
                                "HYGIENE-MAGIC-FPS",
                                f"{rel}:{node.lineno}",
                                f"Forbidden hardcoded FPS literal in {val!r}.",
                            )
                        )
                    if val.lower() in palette_hexes or HEX_COLOR_RE.fullmatch(val.strip()):
                        violations.append(
                            ValidationViolation(
                                "HYGIENE-MAGIC-HEX",
                                f"{rel}:{node.lineno}",
                                f"Forbidden hex color literal {val!r}; read via ChannelConfig.",
                            )
                        )
    return violations


def check_configs_and_data_banks(
    repo_root: Path,
    cfg: ChannelConfig,
) -> tuple[list[ValidationViolation], StudyBankIndex | None, TopicRoadmapIndex | None]:
    """Validate rules size caps, legacy .agent absence, study bank shards, and topic roadmap."""
    violations: list[ValidationViolation] = []

    if (repo_root / ".agent").exists():
        violations.append(
            ValidationViolation(
                "RULE-LEGACY-DIR", ".agent/", "Legacy .agent/ directory must not exist"
            )
        )

    rules_dir = repo_root / ".agents" / "rules"
    for rule_path in sorted(rules_dir.glob("*.md")):
        size = rule_path.stat().st_size
        if size >= MAX_SHARD_OR_RULE_BYTES:
            violations.append(
                ValidationViolation(
                    "RULE-SIZE-CAP",
                    rule_path.relative_to(repo_root).as_posix(),
                    f"Rule file size {size} bytes exceeds < {MAX_SHARD_OR_RULE_BYTES} byte limit",
                )
            )

    study_bank = StudyBankIndex(repo_root, cfg.channel_profile.data_banks.study_bank_index)
    if study_bank.index_path.stat().st_size >= MAX_SHARD_OR_RULE_BYTES:
        violations.append(
            ValidationViolation(
                "BANK-SIZE-CAP",
                cfg.channel_profile.data_banks.study_bank_index,
                f"Index exceeds < {MAX_SHARD_OR_RULE_BYTES} byte limit",
            )
        )

    indexed_ids: dict[str, str] = {}
    for entry in study_bank.index_entries():
        sid = entry["study_id"]
        if sid in indexed_ids:
            violations.append(
                ValidationViolation(
                    "BANK-DUPLICATE-ID", sid, "Duplicate study_id in study_bank index"
                )
            )
        indexed_ids[sid] = entry["shard_file"]

    actual_ids: set[str] = set()
    for shard_rel in study_bank.shard_rel_paths():
        shard_path = (repo_root / shard_rel).resolve()
        if not shard_path.is_file():
            violations.append(
                ValidationViolation(
                    "BANK-MISSING-SHARD", shard_rel, "Study bank shard does not exist"
                )
            )
            continue
        if shard_path.stat().st_size >= MAX_SHARD_OR_RULE_BYTES:
            violations.append(
                ValidationViolation(
                    "BANK-SIZE-CAP",
                    shard_rel,
                    f"Study bank shard exceeds < {MAX_SHARD_OR_RULE_BYTES} byte limit",
                )
            )
        shard_data = json.loads(shard_path.read_text(encoding="utf-8"))
        for record in study_bank.extract_shard_records(shard_data):
            sid = record.get("study_id", "")
            if sid in actual_ids:
                violations.append(
                    ValidationViolation("BANK-DUPLICATE-ID", shard_rel, f"Duplicate study_id {sid}")
                )
            actual_ids.add(sid)
            expected_shard = indexed_ids.get(sid)
            if expected_shard is None:
                violations.append(
                    ValidationViolation(
                        "BANK-UNINDEXED-ID", shard_rel, f"Study {sid} missing from index.json"
                    )
                )
            elif expected_shard != shard_rel:
                violations.append(
                    ValidationViolation(
                        "BANK-SHARD-MISMATCH",
                        shard_rel,
                        f"Study {sid} located in {shard_rel} but index points to {expected_shard}",
                    )
                )

    missing_in_shards = set(indexed_ids.keys()) - actual_ids
    for sid in sorted(missing_in_shards):
        violations.append(
            ValidationViolation(
                "BANK-MISSING-STUDY",
                indexed_ids[sid],
                f"Indexed study {sid} missing from declared shard",
            )
        )

    roadmap = TopicRoadmapIndex(repo_root, cfg.channel_profile.data_banks.topic_roadmap_defaults)
    if roadmap.defaults_path.stat().st_size >= MAX_SHARD_OR_RULE_BYTES:
        violations.append(
            ValidationViolation(
                "ROADMAP-SIZE-CAP",
                cfg.channel_profile.data_banks.topic_roadmap_defaults,
                f"Topic roadmap defaults exceed < {MAX_SHARD_OR_RULE_BYTES} byte limit",
            )
        )

    id_re = re.compile(cfg.channel_profile.naming_convention.episode_id_pattern)
    dir_re = re.compile(cfg.channel_profile.naming_convention.episode_dir_pattern)
    seen_ep_ids: set[str] = set()
    for shard_rel in roadmap.shard_rel_paths():
        shard_path = (repo_root / shard_rel).resolve()
        if not shard_path.is_file():
            violations.append(
                ValidationViolation(
                    "ROADMAP-MISSING-SHARD", shard_rel, "Roadmap shard does not exist"
                )
            )
            continue
        if shard_path.stat().st_size >= MAX_SHARD_OR_RULE_BYTES:
            violations.append(
                ValidationViolation(
                    "ROADMAP-SIZE-CAP",
                    shard_rel,
                    f"Roadmap shard exceeds < {MAX_SHARD_OR_RULE_BYTES} byte limit",
                )
            )
        shard_data = json.loads(shard_path.read_text(encoding="utf-8"))
        for ep in shard_data.get("episodes", []):
            ep_id = ep.get("episode_id", "")
            dir_slug = ep.get("dir_slug", "")
            if not id_re.fullmatch(ep_id):
                violations.append(
                    ValidationViolation(
                        "ROADMAP-BAD-ID", shard_rel, f"Invalid episode_id {ep_id!r}"
                    )
                )
            if not dir_re.fullmatch(dir_slug):
                violations.append(
                    ValidationViolation(
                        "ROADMAP-BAD-DIR", shard_rel, f"Invalid dir_slug {dir_slug!r}"
                    )
                )
            if ep_id in seen_ep_ids:
                violations.append(
                    ValidationViolation("ROADMAP-DUPLICATE-ID", shard_rel, f"Duplicate {ep_id}")
                )
            seen_ep_ids.add(ep_id)
            for sid in ep.get("required_study_ids", []):
                if sid not in actual_ids:
                    violations.append(
                        ValidationViolation(
                            "ROADMAP-BAD-STUDY",
                            shard_rel,
                            f"{ep_id} references unknown study_id {sid!r}",
                        )
                    )

    return violations, study_bank, roadmap


def check_no_episode_binaries(episodes_root: Path) -> list[ValidationViolation]:
    """Ensure zero media binaries or weights live under episodes/ (excluding _archive/)."""
    violations: list[ValidationViolation] = []
    if not episodes_root.exists():
        return violations
    for path in sorted(episodes_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(episodes_root)
        if rel.parts and rel.parts[0] == "_archive":
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            violations.append(
                ValidationViolation(
                    "EPISODE-BINARY-FORBIDDEN",
                    str(path),
                    f"Binary file ({path.suffix}) is prohibited inside episodes/",
                )
            )
    return violations


def validate_episode_dir(
    ep_dir: Path,
    cfg: ChannelConfig,
    study_bank: StudyBankIndex,
    roadmap: TopicRoadmapIndex,
    invariants: VisualInvariants | None = None,
) -> tuple[list[ValidationViolation], EpisodeScript | None]:
    """Validate a single episode directory (naming, brief, schema, editorial, visual, packaging)."""
    violations: list[ValidationViolation] = []
    target_label = ep_dir.name
    script_path = ep_dir / "script.json"
    if not script_path.is_file():
        violations.append(
            ValidationViolation("EP-MISSING-SCRIPT", str(ep_dir), "Missing script.json")
        )
        return violations, None

    try:
        ep = load_episode_script(script_path, repo_root=cfg.repo_root)
    except ConfigValidationError as exc:
        for err in exc.errors:
            violations.append(ValidationViolation("EP-SCHEMA-INVALID", str(script_path), err))
        return violations, None

    id_re = re.compile(cfg.channel_profile.naming_convention.episode_id_pattern)
    dir_re = re.compile(cfg.channel_profile.naming_convention.episode_dir_pattern)
    smoke_dir_name = Path(cfg.channel_profile.naming_convention.smoke_fixture_dir).name

    # 1. Naming & provenance checks
    if ep.is_smoke_fixture:
        if ep.episode_id != smoke_dir_name or ep_dir.name != smoke_dir_name:
            violations.append(
                ValidationViolation(
                    "EP-SMOKE-NAMING",
                    target_label,
                    f"Smoke fixture must use dir and episode_id {smoke_dir_name!r}",
                )
            )
    else:
        if not id_re.fullmatch(ep.episode_id):
            violations.append(
                ValidationViolation(
                    "EP-BAD-ID", target_label, f"Invalid episode_id {ep.episode_id!r}"
                )
            )
        if not dir_re.fullmatch(ep_dir.name):
            pat = cfg.channel_profile.naming_convention.episode_dir_pattern
            violations.append(
                ValidationViolation(
                    "EP-BAD-DIR-NAME",
                    target_label,
                    f"Directory {ep_dir.name!r} must match {pat}",
                )
            )
        expected_dir_name = f"{ep.episode_id}_{ep.slug}"
        if ep_dir.name != expected_dir_name:
            violations.append(
                ValidationViolation(
                    "EP-DIR-SLUG-MISMATCH",
                    target_label,
                    f"Directory {ep_dir.name!r} must match {expected_dir_name!r}",
                )
            )
        brief_path = ep_dir / "brief.md"
        if not brief_path.is_file() or not brief_path.read_text(encoding="utf-8").strip():
            violations.append(
                ValidationViolation(
                    "EP-MISSING-BRIEF",
                    target_label,
                    "Non-smoke episode requires non-empty brief.md",
                )
            )

    # 2. Study provenance
    valid_studies = study_bank.all_study_ids()
    for sid in ep.cited_study_ids:
        if sid not in valid_studies:
            violations.append(
                ValidationViolation("EP-UNKNOWN-STUDY", target_label, f"Unknown study_id {sid!r}")
            )

    # 3. Banned cliches & compliance firewall
    cliche_haystack = f"{ep.slug} {ep.title} {ep.central_question}".lower()
    for banned_slug in roadmap.banned_topics_blocklist:
        if banned_slug in ep.slug.lower():
            violations.append(
                ValidationViolation(
                    "EP-BANNED-CLICHE",
                    target_label,
                    f"Slug overlaps banned topic {banned_slug!r}",
                )
            )
        for phrase in BANNED_TOPIC_PHRASES.get(banned_slug, ()):
            if phrase in cliche_haystack:
                violations.append(
                    ValidationViolation(
                        "EP-BANNED-CLICHE",
                        target_label,
                        f"Topic overlaps banned cliche {banned_slug!r} via phrase {phrase!r}",
                    )
                )

    all_text_fields = [
        ep.title,
        ep.central_question,
        ep.packaging.expectation_contract,
        ep.packaging.exceed_mechanism,
        *(s.narration for s in ep.scenes),
        *(s.stage_spec for s in ep.scenes),
    ]
    for txt in all_text_fields:
        match = ADVISOR_PERSONA_RE.search(txt)
        if match:
            violations.append(
                ValidationViolation(
                    "EP-ADVISOR-PERSONA",
                    target_label,
                    f"Prohibited financial advisor / stock-pick phrasing: {match.group(0)!r}",
                )
            )

    if ep.status in {"ready_to_publish", "published"}:
        if ep.editorial_audit_trail is None:
            violations.append(
                ValidationViolation(
                    "GATE-10-AUDIT-MISSING",
                    target_label,
                    f"status={ep.status!r} requires editorial_audit_trail",
                )
            )
        else:
            raw_ts = ep.editorial_audit_trail.approval_timestamp_utc
            ts_str = raw_ts.replace("Z", "+00:00")
            try:
                datetime.fromisoformat(ts_str)
            except ValueError:
                violations.append(
                    ValidationViolation(
                        "GATE-10-BAD-TIMESTAMP",
                        target_label,
                        f"Invalid approval_timestamp_utc: {raw_ts!r}",
                    )
                )
            commit_hash = ep.editorial_audit_trail.code_commit_hash
            if not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit_hash):
                violations.append(
                    ValidationViolation(
                        "GATE-10-BAD-COMMIT",
                        target_label,
                        f"Invalid code_commit_hash: {commit_hash!r}",
                    )
                )

    # 4. Storyboard, intro, Sticky Academy layering & motion anti-clustering
    intro_cfg = cfg.pacing_rules.intro
    visual_cfg = cfg.visual_style
    pacing_visual = cfg.pacing_rules.visual_updates
    voice_cfg = cfg.voice_profile

    if len(ep.doac_levers) > intro_cfg.max_doac_levers:
        violations.append(
            ValidationViolation(
                "EP-DOAC-LEVERS-CAP",
                target_label,
                f"Max {intro_cfg.max_doac_levers} DOAC levers allowed, got {len(ep.doac_levers)}",
            )
        )

    hook_duration = 0.0
    t_cursor = 0.0
    visual_event_times: list[float] = [0.0]
    active_intervals: list[tuple[float, float]] = []
    scene_numbers: list[int] = []
    type_d_scenes: list[int] = []
    type_c_scenes: list[int] = []
    type_b_scenes: list[int] = []
    prev_motion_tier: str | None = None
    total_runtime = ep.total_duration_sec

    intro_window_end = float(intro_cfg.target_max_seconds)
    subscribe_safe_end = float(
        cfg.pacing_rules.body_structure.ad_pause_opening_safe_zone_seconds[0]
    )
    intro_micro_cutoff = float(intro_cfg.target_min_seconds)
    intro_max_gap = float(pacing_visual.intro_0_20s_interval_seconds[1])
    body_max_gap = float(pacing_visual.body_interval_seconds[1])
    ad_safe_min = float(cfg.pacing_rules.body_structure.ad_pause_opening_safe_zone_seconds[0])
    ad_cutoff_max = total_runtime * (
        float(cfg.pacing_rules.body_structure.ad_pause_outro_cutoff_pct) / 100.0
    )

    for idx, scene in enumerate(ep.scenes, start=1):
        scene_numbers.append(scene.scene_number)
        if scene.scene_number != idx:
            violations.append(
                ValidationViolation(
                    "SB-SCENE-NUMBERING",
                    target_label,
                    f"Expected contiguous scene_number {idx}, got {scene.scene_number}",
                )
            )

        scene_start = t_cursor
        scene_end = scene_start + scene.duration_sec
        if scene.block_role == "hook":
            hook_duration += scene.duration_sec

        # Intro 0:00-0:30 logo/sting ban
        if scene_start < intro_window_end:
            combined_intro_text = " ".join(
                [
                    scene.stage_spec,
                    scene.narration,
                    *(ev.description for ev in scene.incremental_layers),
                ]
            )
            match_sting = INTRO_FORBIDDEN_TOKENS_RE.search(combined_intro_text)
            if match_sting:
                tok = match_sting.group(0)
                violations.append(
                    ValidationViolation(
                        "SB-INTRO-STING-FORBIDDEN",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Forbidden logo/sting token {tok!r} in opening {intro_window_end}s",
                    )
                )

        # First 60s subscribe CTA ban
        if scene_start < subscribe_safe_end:
            if scene.block_role == "midroll_cta_optional":
                violations.append(
                    ValidationViolation(
                        "SB-EARLY-SUBSCRIBE-CTA",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"midroll_cta_optional cannot start before {subscribe_safe_end}s",
                    )
                )
            sub_match = SUBSCRIBE_CTA_RE.search(f"{scene.narration} {scene.stage_spec}")
            if sub_match:
                tok = sub_match.group(0)
                violations.append(
                    ValidationViolation(
                        "SB-EARLY-SUBSCRIBE-CTA",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Subscribe CTA {tok!r} forbidden in first {subscribe_safe_end}s",
                    )
                )

        # Scene 1 Thumbnail Mirror Lock
        if scene.scene_number == 1:
            s1_text = scene.stage_spec.lower()
            if ep.visual_lock.thumb_key_prop.lower() not in s1_text:
                violations.append(
                    ValidationViolation(
                        "SB-SCENE1-THUMB-PROP",
                        target_label,
                        f"Scene 1 must mirror thumb_key_prop ({ep.visual_lock.thumb_key_prop!r})",
                    )
                )
            for color in ep.visual_lock.thumb_color_palette:
                if color.lower() not in s1_text:
                    violations.append(
                        ValidationViolation(
                            "SB-SCENE1-THUMB-PALETTE",
                            target_label,
                            f"Scene 1 must mirror thumb_color_palette color {color!r}",
                        )
                    )

        # Character cap per scene
        max_chars = visual_cfg.characters.max_per_scene
        if len(scene.characters_in_scene) > max_chars:
            violations.append(
                ValidationViolation(
                    "SB-CHARACTER-CAP",
                    f"{target_label}:scene_{scene.scene_number}",
                    f"Scene has {len(scene.characters_in_scene)} chars; max is {max_chars}",
                )
            )

        # Kinetic callout word cap & burned-in full subtitle check
        max_callout_words = voice_cfg.subtitles.kinetic_callout_max_words
        for callout in scene.kinetic_callouts:
            words = [w for w in callout.strip().split() if w]
            if len(words) > max_callout_words:
                violations.append(
                    ValidationViolation(
                        "SB-CALLOUT-WORDS",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Kinetic callout {callout!r} exceeds {max_callout_words} words",
                    )
                )
        if BURNED_SUBTITLES_RE.search(scene.stage_spec):
            violations.append(
                ValidationViolation(
                    "SB-BURNED-SUBTITLES",
                    f"{target_label}:scene_{scene.scene_number}",
                    "Burned-in full-sentence subtitles are forbidden in long-form MP4s",
                )
            )

        # Motion anti-clustering
        tier = scene.motion_tier
        if (
            visual_cfg.motion_tiers.consecutive_same_heavy_type == 0
            and prev_motion_tier == tier
            and tier in HEAVY_MOTION_TIERS
        ):
            violations.append(
                ValidationViolation(
                    "SB-CONSECUTIVE-MOTION",
                    f"{target_label}:scene_{scene.scene_number}",
                    f"Consecutive identical motion tier {tier!r} violates anti-clustering",
                )
            )
        prev_motion_tier = tier

        if tier == "type_B":
            type_b_scenes.append(scene.scene_number)
            active_intervals.append((scene_start, scene_end))
        elif tier == "type_C":
            type_c_scenes.append(scene.scene_number)
            min_hold = visual_cfg.motion_tiers.type_C_min_hold_sec
            if scene.duration_sec < min_hold:
                violations.append(
                    ValidationViolation(
                        "SB-TYPE-C-HOLD",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Type C duration {scene.duration_sec}s < min {min_hold}s",
                    )
                )
            active_intervals.append((scene_start, scene_end))
        elif tier == "type_D":
            type_d_scenes.append(scene.scene_number)
            active_intervals.append((scene_start, scene_end))
        elif tier == "type_A":
            active_intervals.append((scene_start, min(scene_end, scene_start + 1.5)))

        visual_event_times.append(scene_start)
        for ev in scene.incremental_layers:
            if ev.offset_sec < 0 or ev.offset_sec > scene.duration_sec:
                violations.append(
                    ValidationViolation(
                        "SB-LAYER-OFFSET",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Layer offset {ev.offset_sec}s outside [0, {scene.duration_sec}s]",
                    )
                )
            if ev.exit_offset_sec is not None:
                if ev.exit_offset_sec <= ev.offset_sec or ev.exit_offset_sec > scene.duration_sec:
                    violations.append(
                        ValidationViolation(
                            "SB-LAYER-OFFSET",
                            f"{target_label}:scene_{scene.scene_number}",
                            f"Layer exit_offset_sec {ev.exit_offset_sec}s must satisfy "
                            f"{ev.offset_sec}s < exit_offset_sec <= {scene.duration_sec}s",
                        )
                    )
                else:
                    visual_event_times.append(scene_start + ev.exit_offset_sec)
            ev_t = scene_start + ev.offset_sec
            visual_event_times.append(ev_t)
            if tier in {"static_layered", "type_A"}:
                active_intervals.append((ev_t, min(scene_end, ev_t + 2.0)))

        for n_idx, note in enumerate(scene.speech_notes):
            if note.offset_sec < 0 or note.offset_sec > scene.duration_sec:
                violations.append(
                    ValidationViolation(
                        "SB-LAYER-OFFSET",
                        f"{target_label}:scene_{scene.scene_number}:speech_note_{n_idx}",
                        f"Speech note offset {note.offset_sec}s outside "
                        f"[0, {scene.duration_sec}s]",
                    )
                )
            if note.exit_offset_sec is not None and (
                note.exit_offset_sec <= note.offset_sec
                or note.exit_offset_sec > scene.duration_sec
            ):
                violations.append(
                    ValidationViolation(
                        "SB-LAYER-OFFSET",
                        f"{target_label}:scene_{scene.scene_number}:speech_note_{n_idx}",
                        f"Speech note exit_offset_sec {note.exit_offset_sec}s must satisfy "
                        f"{note.offset_sec}s < exit_offset_sec <= {scene.duration_sec}s",
                    )
                )

        # Banned closing cues check in narration
        nar_lower = scene.narration.lower()
        for cue in cfg.pacing_rules.act3_and_outro.banned_closing_cues:
            if re.search(rf"\b{re.escape(cue.lower())}\b", nar_lower):
                violations.append(
                    ValidationViolation(
                        "EP-BANNED-CLOSING-CUE",
                        f"{target_label}:scene_{scene.scene_number}",
                        f"Banned closing cue {cue!r} found in narration",
                    )
                )

        # Silent ad-break pause placement check (non-smoke episodes)
        if (
            not ep.is_smoke_fixture
            and scene.silent_pause_after_sec
            >= cfg.pacing_rules.body_structure.silent_section_pause_seconds
        ):
            if scene_end < ad_safe_min or scene_end > ad_cutoff_max:
                violations.append(
                    ValidationViolation(
                        "EP-PAUSE-OUTSIDE-ZONE",
                        f"{target_label}:scene_{scene.scene_number}",
                        (
                            f"Silent pause at {scene_end:.1f}s outside "
                            f"[{ad_safe_min:.1f}s, {ad_cutoff_max:.1f}s]"
                        ),
                    )
                )

        t_cursor = scene_end + scene.silent_pause_after_sec

    if hook_duration > float(intro_cfg.auto_fail_over_seconds):
        violations.append(
            ValidationViolation(
                "SB-INTRO-TOO-LONG",
                target_label,
                (
                    f"Intro duration {hook_duration:.1f}s exceeds "
                    f"{intro_cfg.auto_fail_over_seconds}s fail threshold"
                ),
            )
        )

    # Motion tier spacing & count checks
    max_d = visual_cfg.motion_tiers.type_D_max_per_episode
    if len(type_d_scenes) > max_d:
        violations.append(
            ValidationViolation(
                "SB-TYPE-D-CAP",
                target_label,
                f"Type D scene count {len(type_d_scenes)} exceeds max {max_d}",
            )
        )
    gap_d = visual_cfg.motion_tiers.type_D_min_scene_gap
    for prev_s, curr_s in zip(type_d_scenes, type_d_scenes[1:]):
        if (curr_s - prev_s) < gap_d:
            violations.append(
                ValidationViolation(
                    "SB-TYPE-D-GAP",
                    target_label,
                    f"Type D scenes {prev_s}->{curr_s} gap < {gap_d}",
                )
            )
    gap_c = visual_cfg.motion_tiers.type_C_min_scene_gap
    for prev_s, curr_s in zip(type_c_scenes, type_c_scenes[1:]):
        if (curr_s - prev_s) < gap_c:
            violations.append(
                ValidationViolation(
                    "SB-TYPE-C-GAP",
                    target_label,
                    f"Type C scenes {prev_s}->{curr_s} gap < {gap_c}",
                )
            )
    gap_b = visual_cfg.motion_tiers.type_B_min_scene_gap
    for prev_s, curr_s in zip(type_b_scenes, type_b_scenes[1:]):
        if (curr_s - prev_s) < gap_b:
            violations.append(
                ValidationViolation(
                    "SB-TYPE-B-GAP",
                    target_label,
                    f"Type B scenes {prev_s}->{curr_s} gap < {gap_b}",
                )
            )

    # Sticky Academy incremental micro-update gaps & activity floor
    sorted_events = sorted(set(round(x, 6) for x in visual_event_times))
    timeline_points = sorted_events + ([total_runtime] if sorted_events[-1] < total_runtime else [])
    for t_a, t_b in zip(timeline_points, timeline_points[1:]):
        gap = t_b - t_a
        if t_a < intro_micro_cutoff:
            if gap > intro_max_gap + 1e-6:
                violations.append(
                    ValidationViolation(
                        "SB-INTRO-STATIC-GAP",
                        target_label,
                        (
                            f"Opening micro-update gap {gap:.2f}s at "
                            f"{t_a:.2f}s..{t_b:.2f}s exceeds {intro_max_gap}s"
                        ),
                    )
                )
        else:
            if gap > body_max_gap + 1e-6:
                violations.append(
                    ValidationViolation(
                        "SB-BODY-STATIC-GAP",
                        target_label,
                        (
                            f"Body micro-update gap {gap:.2f}s at "
                            f"{t_a:.2f}s..{t_b:.2f}s exceeds {body_max_gap}s"
                        ),
                    )
                )

    merged_active = _merge_intervals(active_intervals)
    active_sec = sum(e - s for s, e in merged_active)
    activity_pct = (active_sec / total_runtime * 100.0) if total_runtime > 0 else 0.0
    if activity_pct + 1e-6 < pacing_visual.min_visual_activity_pct:
        violations.append(
            ValidationViolation(
                "GATE-03-VISUAL-ACTIVITY",
                target_label,
                (
                    f"Visual activity {activity_pct:.1f}% is below "
                    f"{pacing_visual.min_visual_activity_pct}% floor"
                ),
            )
        )

    # Continuity state checks ("Cat in a Wig" & Mid-Sentence Guillotine)
    valid_scene_set = set(scene_numbers)
    if ep.continuity_state.pending_visual_callback:
        res_scene = ep.continuity_state.visual_callback_resolved_scene
        if res_scene is None or res_scene not in valid_scene_set or res_scene <= 1:
            violations.append(
                ValidationViolation(
                    "SB-UNCLOSED-CALLBACK",
                    target_label,
                    "pending_visual_callback requires visual_callback_resolved_scene > 1",
                )
            )
    if (
        ep.continuity_state.has_mid_sentence_guillotine
        or "mid_sentence_guillotine" in ep.doac_levers
    ):
        g_scene = ep.continuity_state.guillotine_resolved_scene
        if g_scene is None or g_scene not in valid_scene_set or g_scene <= 1:
            violations.append(
                ValidationViolation(
                    "SB-UNCLOSED-GUILLOTINE",
                    target_label,
                    "mid_sentence_guillotine requires valid guillotine_resolved_scene > 1",
                )
            )

    # Banned closing cues in end_screen_bridge
    bridge_text = " ".join(
        [
            ep.end_screen_bridge.link_line,
            ep.end_screen_bridge.curiosity_line,
            ep.end_screen_bridge.promise_line,
        ]
    ).lower()
    for cue in cfg.pacing_rules.act3_and_outro.banned_closing_cues:
        if re.search(rf"\b{re.escape(cue.lower())}\b", bridge_text):
            violations.append(
                ValidationViolation(
                    "EP-BANNED-CLOSING-CUE",
                    target_label,
                    f"Banned closing cue {cue!r} found in end_screen_bridge",
                )
            )

    # Full-episode runtime & Act-3 checks (bypassed only for frozen smoke fixture)
    if not ep.is_smoke_fixture:
        min_rt = cfg.pacing_rules.runtime.hard_min_seconds
        if total_runtime < float(min_rt):
            violations.append(
                ValidationViolation(
                    "EP-RUNTIME-FLOOR",
                    target_label,
                    f"Runtime {total_runtime:.1f}s is below {min_rt}s floor",
                )
            )
        if (
            not (
                ep.act3_verification.has_hidden_layer_twist
                and ep.act3_verification.has_opening_character_callback
                and ep.act3_verification.has_compressed_45s_practical_shift
            )
            or ep.act3_verification.has_selective_recap
        ):
            violations.append(
                ValidationViolation(
                    "EP-ACT3-INCOMPLETE",
                    target_label,
                    "Act-3 requires twist, callback, and 45s shift with has_selective_recap=false",
                )
            )
        roles = {s.block_role for s in ep.scenes}
        for req_role in (
            "act3_hidden_layer_twist",
            "act3_opening_character_callback",
            "act3_practical_shift",
            "end_screen_bridge",
        ):
            if req_role not in roles:
                violations.append(
                    ValidationViolation(
                        "EP-MISSING-BLOCK-ROLE",
                        target_label,
                        f"Long-form episode missing required scene block_role {req_role!r}",
                    )
                )
        es_min, es_max = cfg.pacing_rules.act3_and_outro.end_screen_bridge_seconds
        if not (es_min <= ep.end_screen_bridge.duration_sec <= es_max):
            violations.append(
                ValidationViolation(
                    "EP-ENDSCREEN-DURATION",
                    target_label,
                    (
                        f"end_screen_bridge duration {ep.end_screen_bridge.duration_sec}s "
                        f"outside [{es_min}, {es_max}]s"
                    ),
                )
            )
        if not (
            ep.end_screen_bridge.link_line.strip()
            and ep.end_screen_bridge.curiosity_line.strip()
            and ep.end_screen_bridge.promise_line.strip()
        ):
            violations.append(
                ValidationViolation(
                    "EP-ENDSCREEN-LINES",
                    target_label,
                    "end_screen_bridge requires link_line, curiosity_line, and promise_line",
                )
            )

    # 5. 3-Variant Programmatic Packaging checks
    req_variants = set(visual_cfg.thumbnails.required_variants)
    got_variants = {v.variant_type for v in ep.packaging.variants}
    if got_variants != req_variants or len(ep.packaging.variants) != len(req_variants):
        violations.append(
            ValidationViolation(
                "PKG-VARIANTS-SET",
                target_label,
                f"Expected variants {sorted(req_variants)}, got {sorted(got_variants)}",
            )
        )

    norm_ep_title = _normalize_text(ep.title)
    max_thumb_words = visual_cfg.thumbnails.max_words
    for var in ep.packaging.variants:
        thumb_words = [w for w in var.thumbnail_text.strip().split() if w]
        if len(thumb_words) > max_thumb_words:
            violations.append(
                ValidationViolation(
                    "PKG-THUMB-WORD-CAP",
                    f"{target_label}:{var.variant_type}",
                    f"thumbnail_text {var.thumbnail_text!r} has {len(thumb_words)} words "
                    f"(max {max_thumb_words})",
                )
            )
        norm_thumb = _normalize_text(var.thumbnail_text)
        norm_cand = _normalize_text(var.title_candidate)
        if norm_thumb and (norm_thumb == norm_ep_title or norm_thumb == norm_cand):
            violations.append(
                ValidationViolation(
                    "PKG-THUMB-TITLE-DUP",
                    f"{target_label}:{var.variant_type}",
                    "thumbnail_text must never duplicate episode title or title_candidate verbatim",
                )
            )

    # 6. Pre-render visual invariants (single-source config/visual_invariants.json)
    for vis_err in audit_episode_visuals(ep, cfg, invariants):
        violations.append(
            ValidationViolation(
                vis_err.code,
                f"{target_label}:{vis_err.location}",
                vis_err.message,
            )
        )

    return violations, ep


def validate_repository_and_episodes(
    target: Path,
    repo_root: Path | None = None,
) -> list[ValidationViolation]:
    """Run full deterministic v2 validation on repo configs, engine, and target episodes."""
    root = (repo_root or find_repo_root()).resolve()
    violations: list[ValidationViolation] = []

    try:
        cfg = load_channel_config(repo_root=root)
        invariants = load_visual_invariants(repo_root=root)
        load_audio_mastering_config(repo_root=root)
    except ConfigValidationError as exc:
        for err in exc.errors:
            violations.append(ValidationViolation("CFG-SCHEMA-INVALID", str(exc.path), err))
        return violations

    violations.extend(check_engine_hygiene(root, cfg))
    bank_violations, study_bank, roadmap = check_configs_and_data_banks(root, cfg)
    violations.extend(bank_violations)
    if study_bank is None or roadmap is None:
        return violations

    resolved_target = target if target.is_absolute() else (root / target)
    resolved_target = resolved_target.resolve()

    if not resolved_target.exists():
        violations.append(
            ValidationViolation(
                "TARGET-NOT-FOUND", str(target), "Validation target path does not exist"
            )
        )
        return violations

    ep_dirs: list[Path] = []
    if resolved_target.is_file() and resolved_target.name == "script.json":
        ep_dirs.append(resolved_target.parent)
    elif (resolved_target / "script.json").is_file():
        ep_dirs.append(resolved_target)
    else:
        violations.extend(check_no_episode_binaries(resolved_target))
        dir_pat = cfg.channel_profile.naming_convention.episode_dir_pattern
        dir_re = re.compile(dir_pat)
        for child in sorted(resolved_target.iterdir()):
            if not child.is_dir():
                continue
            if child.name == "_archive":
                continue
            if child.name == "_fixtures":
                smoke_candidate = (
                    child / Path(cfg.channel_profile.naming_convention.smoke_fixture_dir).name
                )
                if smoke_candidate.is_dir():
                    ep_dirs.append(smoke_candidate)
                continue
            if not dir_re.fullmatch(child.name):
                violations.append(
                    ValidationViolation(
                        "EP-BAD-DIR-NAME",
                        child.name,
                        f"Episode directory {child.name!r} violates {dir_pat}",
                    )
                )
            if (child / "script.json").is_file():
                ep_dirs.append(child)

    non_smoke_episodes: list[tuple[Path, EpisodeScript]] = []
    for ep_dir in ep_dirs:
        ep_violations, ep_obj = validate_episode_dir(ep_dir, cfg, study_bank, roadmap, invariants)
        violations.extend(ep_violations)
        if ep_obj is not None and not ep_obj.is_smoke_fixture:
            non_smoke_episodes.append((ep_dir, ep_obj))

    # Consecutive non-smoke episodes cannot duplicate hook structure
    non_smoke_episodes.sort(key=lambda pair: pair[1].episode_id)
    for (prev_dir, prev_ep), (curr_dir, curr_ep) in zip(non_smoke_episodes, non_smoke_episodes[1:]):
        if prev_ep.primary_hook_archetype == curr_ep.primary_hook_archetype and sorted(
            prev_ep.doac_levers
        ) == sorted(curr_ep.doac_levers):
            levers_list = list(curr_ep.doac_levers)
            violations.append(
                ValidationViolation(
                    "EP-DUPLICATE-HOOK-CONSECUTIVE",
                    curr_dir.name,
                    f"Hook ({curr_ep.primary_hook_archetype}, {levers_list}) "
                    f"duplicates preceding episode {prev_dir.name}",
                )
            )

    return violations


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Canonical deterministic v2 validator for story_factory."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default="episodes/",
        help="Path to episodes/ directory, a single episode directory, or script.json.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Read-only deterministic validation pass (default behavior).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root override.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    violations = validate_repository_and_episodes(Path(args.target), repo_root=args.repo_root)
    if violations:
        for v in violations:
            print(f"FAIL {v.format()}", file=sys.stderr)
        print(f"Validation FAILED with {len(violations)} violation(s).", file=sys.stderr)
        return 1
    print(f"Validation PASSED for {args.target} (0 violations).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
