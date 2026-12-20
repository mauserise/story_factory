"""Schema-validated configuration and lazy sharded data-bank loaders."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from scripts.core.contracts import (
    AudioMasteringConfig,
    ChannelConfig,
    ChannelProfile,
    ConfigValidationError,
    EpisodeScript,
    PacingRules,
    VisualInvariants,
    VisualStyle,
    VoiceProfile,
)

CONFIG_SCHEMA_MAP: tuple[tuple[str, str], ...] = (
    ("channel_profile.json", "channel_profile.schema.json"),
    ("visual_style.json", "visual_style.schema.json"),
    ("voice_profile.json", "voice_profile.schema.json"),
    ("pacing_rules.json", "pacing_rules.schema.json"),
)


def find_repo_root(start: Path | None = None) -> Path:
    """Locate repository root containing config/schemas/."""
    origin = (start or Path(__file__).resolve()).resolve()
    for candidate in (origin, *origin.parents):
        if (candidate / "config" / "schemas").is_dir():
            return candidate
    return Path(__file__).resolve().parents[2]


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_against_schema(data: Any, schema_path: Path) -> list[str]:
    """Validate arbitrary JSON payload against a Draft 2020-12 JSON Schema."""
    schema = _load_json(schema_path)
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    errors = sorted(validator.iter_errors(data), key=lambda err: list(err.absolute_path))
    formatted: list[str] = []
    for err in errors:
        loc = ".".join(str(p) for p in err.absolute_path) or "<root>"
        formatted.append(f"{loc}: {err.message}")
    return formatted


def load_json_validated(json_path: Path, schema_path: Path) -> dict[str, Any]:
    """Load JSON file and validate against Draft 2020-12 schema."""
    try:
        data = _load_json(json_path)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigValidationError(json_path, [f"Failed to read/parse JSON: {exc}"]) from exc
    if not isinstance(data, dict):
        raise ConfigValidationError(json_path, ["Top-level JSON value must be an object"])
    errors = validate_against_schema(data, schema_path)
    if errors:
        raise ConfigValidationError(json_path, errors)
    return data


def load_channel_config(
    repo_root: Path | None = None,
    config_dir: Path | None = None,
    schemas_dir: Path | None = None,
) -> ChannelConfig:
    """Validate and load all 4 core config JSON files into a typed ChannelConfig."""
    root = (repo_root or find_repo_root()).resolve()
    cfg_dir = (config_dir or (root / "config")).resolve()
    sch_dir = (schemas_dir or (root / "config" / "schemas")).resolve()

    loaded: dict[str, dict[str, Any]] = {}
    for cfg_name, schema_name in CONFIG_SCHEMA_MAP:
        cfg_path = cfg_dir / cfg_name
        schema_path = sch_dir / schema_name
        loaded[cfg_name] = load_json_validated(cfg_path, schema_path)

    channel_profile = ChannelProfile.from_dict(loaded["channel_profile.json"])
    visual_style = VisualStyle.from_dict(loaded["visual_style.json"])
    voice_profile = VoiceProfile.from_dict(loaded["voice_profile.json"])
    pacing_rules = PacingRules.from_dict(loaded["pacing_rules.json"])

    semantic_errors: list[str] = []
    if visual_style.canvas.fps <= visual_style.canvas.min_fps_exclusive:
        semantic_errors.append(
            f"visual_style.canvas.fps ({visual_style.canvas.fps}) must exceed "
            f"min_fps_exclusive ({visual_style.canvas.min_fps_exclusive})"
        )
    if (
        channel_profile.target_runtime.ideal_min_seconds
        < channel_profile.target_runtime.min_midroll_seconds
    ):
        semantic_errors.append(
            "channel_profile.target_runtime.ideal_min_seconds must be >= min_midroll_seconds"
        )
    if pacing_rules.runtime.ideal_max_seconds < pacing_rules.runtime.ideal_min_seconds:
        semantic_errors.append(
            "pacing_rules.runtime.ideal_max_seconds must be >= ideal_min_seconds"
        )
    if semantic_errors:
        raise ConfigValidationError(cfg_dir / "visual_style.json", semantic_errors)

    audio_cfg_path = cfg_dir / "audio_mastering.json"
    if not audio_cfg_path.is_file():
        audio_cfg_path = root / "config" / "audio_mastering.json"
    audio_mastering = load_audio_mastering_config(repo_root=root, config_path=audio_cfg_path)

    return ChannelConfig(
        repo_root=root,
        channel_profile=channel_profile,
        visual_style=visual_style,
        voice_profile=voice_profile,
        pacing_rules=pacing_rules,
        audio_mastering=audio_mastering,
    )


def load_episode_script(script_path: Path, repo_root: Path | None = None) -> EpisodeScript:
    """Validate and load an episode script.json against episode_script.schema.json."""
    root = (repo_root or find_repo_root(script_path)).resolve()
    schema_path = root / "config" / "schemas" / "episode_script.schema.json"
    data = load_json_validated(script_path, schema_path)
    return EpisodeScript.from_dict(data)


def load_visual_invariants(
    repo_root: Path | None = None,
    config_path: Path | None = None,
) -> VisualInvariants:
    """Load and validate config/visual_invariants.json without altering CONFIG_SCHEMA_MAP."""
    root = (repo_root or find_repo_root(config_path)).resolve()
    inv_path = (config_path or (root / "config" / "visual_invariants.json")).resolve()
    try:
        data = _load_json(inv_path)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigValidationError(inv_path, [f"Failed to read/parse JSON: {exc}"]) from exc
    if not isinstance(data, dict):
        raise ConfigValidationError(inv_path, ["Top-level JSON value must be an object"])
    try:
        return VisualInvariants.from_dict(data)
    except ValueError as exc:
        raise ConfigValidationError(inv_path, [str(exc)]) from exc


def load_audio_mastering_config(
    repo_root: Path | None = None,
    config_path: Path | None = None,
) -> AudioMasteringConfig:
    """Load and validate config/audio_mastering.json without altering CONFIG_SCHEMA_MAP."""
    root = (repo_root or find_repo_root(config_path)).resolve()
    audio_path = (config_path or (root / "config" / "audio_mastering.json")).resolve()
    try:
        data = _load_json(audio_path)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigValidationError(audio_path, [f"Failed to read/parse JSON: {exc}"]) from exc
    if not isinstance(data, dict):
        raise ConfigValidationError(audio_path, ["Top-level JSON value must be an object"])
    try:
        return AudioMasteringConfig.from_dict(data)
    except ValueError as exc:
        raise ConfigValidationError(audio_path, [str(exc)]) from exc


class StudyBankIndex:
    """Lazy loader for config/study_bank/index.json and sharded studies_0X.json files."""

    def __init__(self, repo_root: Path, index_rel_path: str) -> None:
        self.repo_root = repo_root.resolve()
        self.index_path = (self.repo_root / index_rel_path).resolve()
        self.raw_index: dict[str, Any] = _load_json(self.index_path)
        self._shard_cache: dict[str, dict[str, Any]] = {}
        self._study_to_shard: dict[str, str] = {
            entry["study_id"]: entry["shard_file"] for entry in self.raw_index.get("index", [])
        }

    def index_entries(self) -> list[dict[str, Any]]:
        return list(self.raw_index.get("index", []))

    def shard_rel_paths(self) -> list[str]:
        return list(self.raw_index.get("shards", []))

    def shard_paths(self) -> list[Path]:
        return [(self.repo_root / rel).resolve() for rel in self.shard_rel_paths()]

    def all_study_ids(self) -> set[str]:
        return set(self._study_to_shard.keys())

    def _load_shard(self, shard_rel_path: str) -> dict[str, Any]:
        if shard_rel_path not in self._shard_cache:
            shard_path = (self.repo_root / shard_rel_path).resolve()
            self._shard_cache[shard_rel_path] = _load_json(shard_path)
        return self._shard_cache[shard_rel_path]

    @staticmethod
    def extract_shard_records(shard_data: dict[str, Any]) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        records.extend(shard_data.get("studies", []))
        records.extend(shard_data.get("supplemental_notes", []))
        return records

    def get_study(self, study_id: str) -> dict[str, Any] | None:
        shard_rel = self._study_to_shard.get(study_id)
        if not shard_rel:
            return None
        shard_data = self._load_shard(shard_rel)
        for item in self.extract_shard_records(shard_data):
            if item.get("study_id") == study_id:
                return item
        return None

    def load_all_studies(self) -> dict[str, dict[str, Any]]:
        studies: dict[str, dict[str, Any]] = {}
        for shard_rel in self.shard_rel_paths():
            shard_data = self._load_shard(shard_rel)
            for item in self.extract_shard_records(shard_data):
                sid = item["study_id"]
                studies[sid] = item
        return studies


class TopicRoadmapIndex:
    """Lazy loader for config/topic_roadmap/defaults.json and sharded episode roadmaps."""

    def __init__(self, repo_root: Path, defaults_rel_path: str) -> None:
        self.repo_root = repo_root.resolve()
        self.defaults_path = (self.repo_root / defaults_rel_path).resolve()
        self.raw_defaults: dict[str, Any] = _load_json(self.defaults_path)
        self._shard_cache: dict[str, dict[str, Any]] = {}

    @property
    def banned_topics_blocklist(self) -> tuple[str, ...]:
        return tuple(self.raw_defaults.get("banned_topics_blocklist", []))

    @property
    def compliance_defaults(self) -> dict[str, Any]:
        return dict(self.raw_defaults.get("compliance_defaults", {}))

    def shard_rel_paths(self) -> list[str]:
        return list(self.raw_defaults.get("shards", []))

    def shard_paths(self) -> list[Path]:
        return [(self.repo_root / rel).resolve() for rel in self.shard_rel_paths()]

    def _load_shard(self, shard_rel_path: str) -> dict[str, Any]:
        if shard_rel_path not in self._shard_cache:
            shard_path = (self.repo_root / shard_rel_path).resolve()
            self._shard_cache[shard_rel_path] = _load_json(shard_path)
        return self._shard_cache[shard_rel_path]

    def load_all_episodes(self) -> list[dict[str, Any]]:
        episodes: list[dict[str, Any]] = []
        for shard_rel in self.shard_rel_paths():
            shard_data = self._load_shard(shard_rel)
            episodes.extend(shard_data.get("episodes", []))
        return episodes

    def get_episode(self, episode_id: str) -> dict[str, Any] | None:
        for ep in self.load_all_episodes():
            if ep.get("episode_id") == episode_id:
                return ep
        return None
