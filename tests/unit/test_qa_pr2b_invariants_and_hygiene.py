"""Unit tests for PR 2B retention invariants, lazy DOM imports, and rule/skill hygiene."""

from __future__ import annotations

import copy
import dataclasses
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

from scripts.audit_visuals import (
    RETENTION_V2_CODES,
    audit_episode_visuals,
    audit_episode_visuals_with_warnings,
)
from scripts.audit_visuals import main as audit_main
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (
    EpisodeScript,
    IncrementalLayerEvent,
    LayoutListItem,
    LayoutPayload,
    SpeechNoteSpec,
    VisualInvariants,
    WordByWordTitleSpec,
)

_ALLOWED_RULE_TRIGGERS = frozenset({"always_on", "model_decision", "glob", "manual"})
_VIS_CODE_RE = re.compile(r'"(VIS-[A-Z0-9-]+)"')
_MAX_RULE_BYTES = 16 * 1024


def _load_ep12():
    root = find_repo_root()
    cfg = load_channel_config(repo_root=root)
    inv = load_visual_invariants(repo_root=root)
    ep = load_episode_script(
        root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=root,
    )
    return root, cfg, inv, ep


def _parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    assert lines and lines[0].strip() == "---", "Missing opening YAML frontmatter delimiter"
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    assert end_idx is not None, "Missing closing YAML frontmatter delimiter"
    meta: dict[str, str] = {}
    for raw in lines[1:end_idx]:
        if ":" not in raw or raw.startswith(" ") or raw.startswith("\t"):
            continue
        key, val = raw.split(":", 1)
        meta[key.strip()] = val.strip()
    return meta


def test_visual_invariants_retention_defaults_and_validation() -> None:
    root = find_repo_root()
    inv = load_visual_invariants(repo_root=root)
    assert inv.max_rapid_word_flash_sec == 3.2
    assert inv.max_rendered_hold_sec == 3.5
    assert inv.max_semantic_overlap_ratio == 0.55

    base = {
        "schema_version": "1.0.0",
        "forbid_duplicate_prop_add": True,
        "max_arrow_scene_ratio": 0.25,
        "max_single_prop_ratio": 0.30,
        "max_typography_card_ratio": 0.25,
        "require_zero_slot_overlap": True,
        "bracing_pull_requires_left_char": True,
        "max_consecutive_same_layout": 2,
    }
    for bad_field, bad_val in (
        ("max_rapid_word_flash_sec", 0),
        ("max_rapid_word_flash_sec", True),
        ("max_rendered_hold_sec", -1.0),
        ("max_semantic_overlap_ratio", 1.5),
        ("max_semantic_overlap_ratio", False),
    ):
        payload = {**base, bad_field: bad_val}
        try:
            VisualInvariants.from_dict(payload)
        except ValueError:
            continue
        raise AssertionError(f"Expected ValueError for {bad_field}={bad_val!r}")


def test_four_retention_invariants_hard_on_v2_and_advisory_on_legacy(tmp_path: Path) -> None:
    root, cfg, inv, ep12 = _load_ep12()

    # Active ep12 is sticky_academy_v2 and passes --strict-v2 with 0 violations and 0 warnings
    v_ep12, w_ep12 = audit_episode_visuals_with_warnings(ep12, cfg, inv)
    assert v_ep12 == []
    assert w_ep12 == []
    assert audit_episode_visuals(ep12, cfg, inv) == []
    assert audit_main(
        ["--episode", str(root / "episodes" / "ep012_limit_12_quantity_anchor")]
    ) == 0
    assert (
        audit_main(
            [
                "--episode",
                str(root / "episodes" / "ep012_limit_12_quantity_anchor"),
                "--strict-v2",
            ]
        )
        == 0
    )

    # Legacy sticky_academy episode stays 0 blocking violations with advisory warnings
    legacy_sc_rwf = dataclasses.replace(
        ep12.scenes[3],
        scene_number=1,
        layout_template="rapid_word_flash",
        duration_sec=5.0,
        flash_words=("LIMIT", "TWELVE", "ANCHORS"),
        word_by_word_title=None,
        speech_notes=(),
        incremental_layers=(),
        kinetic_callouts=(),
    )
    legacy_sc_dup = dataclasses.replace(
        ep12.scenes[3],
        scene_number=2,
        layout_template="standard",
        character_style="bobble",
        character_pose="standing_explain",
        duration_sec=6.0,
        prop_ids=(),
        kinetic_callouts=("LIMIT 12",),
        speech_notes=(),
        word_by_word_title=None,
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=0.5,
                layer_type="prop_add",
                description="Limit 12 sign",
                prop_id="sign_board",
                label="LIMIT 12",
            ),
        ),
    )
    legacy_fillers = tuple(
        dataclasses.replace(
            ep12.scenes[3],
            scene_number=10 + i,
            layout_template="standard" if i % 2 == 0 else "mirrored",
            character_style="bobble",
            character_pose="standing_explain",
            duration_sec=6.0,
            prop_ids=(),
            word_by_word_title=None,
            speech_notes=(),
            kinetic_callouts=(),
            incremental_layers=(
                IncrementalLayerEvent(
                    offset_sec=2.0,
                    layer_type="pose_expression_change",
                    description="Mid-scene beat",
                    target_pose="pointing_callout",
                    target_expression="curious",
                ),
            ),
        )
        for i in range(4)
    )
    legacy_ep = dataclasses.replace(
        ep12,
        visual_preset="sticky_academy",
        is_smoke_fixture=True,
        scenes=(legacy_sc_rwf, legacy_sc_dup) + legacy_fillers,
    )
    v_legacy, w_legacy = audit_episode_visuals_with_warnings(legacy_ep, cfg, inv)
    assert v_legacy == []
    assert audit_episode_visuals(legacy_ep, cfg, inv) == []
    assert len(w_legacy) > 0
    assert all(w.severity == "warning" and w.code in RETENTION_V2_CODES for w in w_legacy)
    warn_codes = {w.code for w in w_legacy}
    assert "VIS-RAPID-FLASH-DURATION" in warn_codes
    assert "VIS-DUP-CALLOUT-TEXT" in warn_codes

    # Synthetic episode triggering all 4 retention codes explicitly
    base_scene = ep12.scenes[3]
    sc_rwf = dataclasses.replace(
        base_scene,
        scene_number=1,
        layout_template="rapid_word_flash",
        duration_sec=5.0,
        flash_words=("LIMIT", "TWELVE", "ANCHORS"),
        word_by_word_title=None,
        speech_notes=(),
        incremental_layers=(),
        kinetic_callouts=(),
    )
    sc_hold = dataclasses.replace(
        base_scene,
        scene_number=2,
        layout_template="numbered_list_stage",
        duration_sec=10.0,
        word_by_word_title=None,
        speech_notes=(),
        kinetic_callouts=(),
        layout_payload=LayoutPayload(
            title="STEPS",
            items=(
                LayoutListItem(text="First", offset_sec=0.5),
                LayoutListItem(text="Second", offset_sec=7.0),
            ),
        ),
        # Unrendered incremental layers spaced tightly must NOT mask the payload static hold!
        incremental_layers=(
            IncrementalLayerEvent(offset_sec=2.0, layer_type="kinetic_callout", description="a"),
            IncrementalLayerEvent(offset_sec=4.0, layer_type="kinetic_callout", description="b"),
        ),
    )
    sc_dup = dataclasses.replace(
        base_scene,
        scene_number=3,
        layout_template="character_prop_stage",
        duration_sec=6.0,
        prop_ids=("storefront",),
        word_by_word_title=WordByWordTitleSpec(text="Limit Twelve Sign", start_offset_sec=0.2),
        speech_notes=(SpeechNoteSpec(text="Wait... why grab more?", offset_sec=0.5),),
        kinetic_callouts=("LIMIT TWELVE",),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.5,
                layer_type="kinetic_callout",
                description="No-op repeat of callout 0",
                label="LIMIT TWELVE",
            ),
        ),
    )
    sc_echo = dataclasses.replace(
        base_scene,
        scene_number=4,
        layout_template="character_prop_stage",
        duration_sec=6.0,
        narration="She only wants three cans of soup for quick dinners tonight.",
        prop_ids=("product_can",),
        word_by_word_title=WordByWordTitleSpec(text="Quick Soup Dinners", start_offset_sec=0.2),
        speech_notes=(SpeechNoteSpec(text="three cans of soup", offset_sec=0.5),),
        kinetic_callouts=("QUICK PLAN",),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=2.5,
                layer_type="prop_add",
                description="Add wallet",
                prop_id="wallet",
            ),
        ),
    )

    synth_legacy = dataclasses.replace(
        ep12,
        visual_preset="sticky_academy",
        is_smoke_fixture=True,
        scenes=(sc_rwf, sc_hold, sc_dup, sc_echo),
    )
    v_leg, w_leg = audit_episode_visuals_with_warnings(synth_legacy, cfg, inv)
    assert v_leg == []
    assert {w.code for w in w_leg} == RETENTION_V2_CODES

    synth_classic = dataclasses.replace(synth_legacy, visual_preset="classic_stick")
    v_cls, w_cls = audit_episode_visuals_with_warnings(synth_classic, cfg, inv)
    assert v_cls == []
    assert {w.code for w in w_cls} == RETENTION_V2_CODES

    synth_v2 = dataclasses.replace(synth_legacy, visual_preset="sticky_academy_v2")
    v_v2, w_v2 = audit_episode_visuals_with_warnings(synth_v2, cfg, inv)
    assert w_v2 == []
    assert {v.code for v in v_v2} == RETENTION_V2_CODES
    assert all(v.severity == "error" for v in v_v2)

    # strict_v2=True escalates legacy preset to hard violations
    v_forced, w_forced = audit_episode_visuals_with_warnings(
        synth_legacy, cfg, inv, strict_v2=True
    )
    assert w_forced == []
    assert {v.code for v in v_forced} == RETENTION_V2_CODES

    # Clean sticky_academy_v2 episode passes with 0 violations and 0 warnings
    clean_scene = dataclasses.replace(
        base_scene,
        scene_number=1,
        layout_template="character_prop_stage",
        duration_sec=5.0,
        narration="Shoppers often grab extra items near a bold display sign.",
        prop_ids=("storefront",),
        word_by_word_title=WordByWordTitleSpec(text="Bold Sign Trap", start_offset_sec=0.2),
        speech_notes=(SpeechNoteSpec(text="Wait... why seven?", offset_sec=0.6),),
        kinetic_callouts=("CHECK YOUR LIST",),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=2.2,
                layer_type="prop_add",
                description="Add product can",
                prop_id="product_can",
            ),
            IncrementalLayerEvent(
                offset_sec=3.6,
                layer_type="kinetic_callout",
                description="Distinct closing cue",
                label="PAUSE FIRST",
            ),
        ),
    )
    clean_v2 = dataclasses.replace(
        ep12,
        visual_preset="sticky_academy_v2",
        is_smoke_fixture=True,
        scenes=(clean_scene,),
    )
    v_ok, w_ok = audit_episode_visuals_with_warnings(clean_v2, cfg, inv)
    assert v_ok == []
    assert w_ok == []

    # JSON schema accepts sticky_academy_v2
    raw = json.loads(
        (root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    mut = copy.deepcopy(raw)
    mut["visual_preset"] = "sticky_academy_v2"
    ep_file = tmp_path / "script.json"
    ep_file.write_text(json.dumps(mut), encoding="utf-8")
    loaded = load_episode_script(ep_file, repo_root=root)
    assert loaded.visual_preset == "sticky_academy_v2"
    assert EpisodeScript.from_dict(mut).visual_preset == "sticky_academy_v2"


def test_audit_dom_lazy_import_and_cli_help(monkeypatch) -> None:
    root = find_repo_root()
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    sys.modules.pop("scripts.audit_dom", None)
    mod = importlib.import_module("scripts.audit_dom")
    assert hasattr(mod, "build_synthetic_matrix")
    assert hasattr(mod, "run_dom_audit")

    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "audit_dom.py"), "--help"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "--matrix" in proc.stdout
    assert "--episode" in proc.stdout
    assert "--scenes" in proc.stdout
    assert "--summary" in proc.stdout


def test_rules_and_skills_hygiene_and_vis_code_sync() -> None:
    root = find_repo_root()

    # 1. All .agents/rules/*.md < 16 KB with valid snake_case trigger + description
    rules = sorted((root / ".agents" / "rules").glob("*.md"))
    assert rules, "Expected rule files under .agents/rules/"
    for rpath in rules:
        size = rpath.stat().st_size
        assert size < _MAX_RULE_BYTES, f"{rpath.name} is {size} bytes (>= {_MAX_RULE_BYTES})"
        meta = _parse_frontmatter(rpath.read_text(encoding="utf-8"))
        assert meta.get("trigger") in _ALLOWED_RULE_TRIGGERS, (
            f"{rpath.name} invalid trigger: {meta.get('trigger')!r}"
        )
        assert meta.get("description"), f"{rpath.name} missing frontmatter description"

    # 2. bug-to-invariant skill exists, <= 150 lines, negative trigger present
    bug_skill = root / ".agents" / "skills" / "bug-to-invariant" / "SKILL.md"
    assert bug_skill.is_file(), "Missing .agents/skills/bug-to-invariant/SKILL.md"
    bug_text = bug_skill.read_text(encoding="utf-8")
    bug_lines = bug_text.splitlines()
    assert len(bug_lines) <= 150, f"bug-to-invariant/SKILL.md has {len(bug_lines)} lines (> 150)"
    bug_meta = _parse_frontmatter(bug_text)
    assert bug_meta.get("name") == "bug-to-invariant"
    assert "Don't use for" in bug_meta.get("description", ""), (
        "bug-to-invariant description must include explicit negative trigger"
    )

    # 3. visual-qa skill <= 500 lines and documents 100% of VIS-* codes emitted in audit_visuals.py
    vqa_skill = root / ".agents" / "skills" / "visual-qa" / "SKILL.md"
    assert vqa_skill.is_file()
    vqa_text = vqa_skill.read_text(encoding="utf-8")
    assert len(vqa_text.splitlines()) <= 500
    audit_src = (root / "scripts" / "audit_visuals.py").read_text(encoding="utf-8")
    emitted_codes = set(_VIS_CODE_RE.findall(audit_src))
    # Also include VIS-CONFIG emitted in stderr message string
    if "[VIS-CONFIG]" in audit_src:
        emitted_codes.add("VIS-CONFIG")
    missing_docs = sorted(code for code in emitted_codes if code not in vqa_text)
    assert not missing_docs, (
        f"visual-qa/SKILL.md is missing VIS-* code(s): {missing_docs}"
    )


def test_always_on_context_budget_and_summary_mode() -> None:
    root = find_repo_root()
    assert (root / "docs" / "CODE_MAP.md").is_file(), "Missing docs/CODE_MAP.md"

    always_on_bytes = (root / "AGENTS.md").stat().st_size
    for rpath in sorted((root / ".agents" / "rules").glob("*.md")):
        meta = _parse_frontmatter(rpath.read_text(encoding="utf-8"))
        if meta.get("trigger") == "always_on":
            always_on_bytes += rpath.stat().st_size
    assert always_on_bytes <= 8500, (
        f"AGENTS.md + always_on rules total {always_on_bytes} bytes (> 8500)"
    )

    ep012 = root / "episodes" / "ep012_limit_12_quantity_anchor"
    proc = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "audit_visuals.py"),
            "--episode",
            str(ep012),
            "--summary",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert 1 <= len(lines) <= 5, f"Expected <= 5 summary lines, got {len(lines)}: {lines}"
    assert "PASSED" in proc.stdout
