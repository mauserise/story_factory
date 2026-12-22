#!/usr/bin/env python3
"""Layer-2 headless Chromium DOM auditor for story_factory scenes and layout archetypes.

Playwright is imported lazily inside launch_stage_browser() so importing this module
or running `--help` succeeds cleanly on pure-Python CI runners without Chromium.
"""

from __future__ import annotations

import argparse
import atexit
import json
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.core.config_loader import (  # noqa: E402
    find_repo_root,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import (  # noqa: E402
    Act3Verification,
    ChannelConfig,
    CharacterCastMember,
    CharacterDef,
    CharacterRoster,
    ChartSeriesSpec,
    ChartSpec,
    ColumnCardSide,
    ColumnCardsSpec,
    ComplianceAttestation,
    ConfigValidationError,
    ContinuityState,
    EndScreenBridge,
    EpisodeScript,
    EquationTermSpec,
    EvidenceChartPoint,
    FlowEdgeSpec,
    FlowNodeSpec,
    HubCenterSpec,
    HubSpokeSpec,
    IncrementalLayerEvent,
    LayoutListItem,
    LayoutPayload,
    MediaCardRow,
    MediaCardSpec,
    QuantityGridSpec,
    Scene,
    SpeechNoteSpec,
    SplitColumnSpec,
    StampBadgeSpec,
    ThumbnailPackage,
    ThumbnailVariant,
    VisualLock,
    WordByWordTitleSpec,
)
from scripts.render.contact_sheet import (  # noqa: E402
    compute_representative_timestamp_ms,
    parse_scene_selection,
)
from scripts.render.media_cards import (  # noqa: E402
    is_media_clean_white_opening,
    register_media_root,
    write_synthetic_photo_fixture,
)
from scripts.render.playwright_stage import (  # noqa: E402
    BOBBLE_MOUTH_CADENCE_MS,
    VIRTUAL_CLOCK_INIT_JS,
    PlaywrightStageRenderer,
    _build_base_plate_html,
    _build_impact_text_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _build_section_card_html,
    _build_type_c_html,
    _build_type_d_html,
    _resolve_pose,
    compute_stage_slots,
    launch_stage_browser,
    pose_swap_feasible,
    resolve_layout_variant,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import build_sticky_layout_html  # noqa: E402
from scripts.render.theme_and_assets import (  # noqa: E402
    STICKY_STRUCTURED_LAYOUTS,
    TYPOGRAPHY_CARD_LAYOUTS,
    resolve_scene_theme,
)

FULL_CANVAS_LAYOUTS = STICKY_STRUCTURED_LAYOUTS | TYPOGRAPHY_CARD_LAYOUTS
_OVERLAP_TOL_PX = 2.0
_HALO_TOL_PX = 2.0
_SUBTITLE_SAFE_BOTTOM_RATIO = 0.785


@dataclass(frozen=True)
class DomAuditViolation:
    code: str
    scene: str
    tick_ms: float
    layer: str
    message: str

    def format(self) -> str:
        return (
            f"[{self.code}] {self.scene} (t={self.tick_ms:.0f}ms, {self.layer}): {self.message}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "scene": self.scene,
            "tick_ms": round(self.tick_ms, 2),
            "layer": self.layer,
            "message": self.message,
        }


def _hex_to_rgb_tuple(hex_color: str) -> tuple[int, int, int]:
    raw = hex_color.strip().lstrip("#")
    if len(raw) != 6:
        raise ValueError(f"Expected 6-digit hex color token, got {hex_color!r}")
    return (int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16))


def _rgb_css(rgb: tuple[int, int, int]) -> str:
    return f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"


def _rects_overlap_px(
    a: dict[str, float],
    b: dict[str, float],
    tol: float = _OVERLAP_TOL_PX,
) -> bool:
    ox = min(a["right"], b["right"]) - max(a["left"], b["left"])
    oy = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
    return ox > tol and oy > tol


def _overlap_dims(a: dict[str, float], b: dict[str, float]) -> tuple[float, float]:
    ox = max(0.0, min(a["right"], b["right"]) - max(a["left"], b["left"]))
    oy = max(0.0, min(a["bottom"], b["bottom"]) - max(a["top"], b["top"]))
    return round(ox, 1), round(oy, 1)


def _make_base_episode(
    *,
    episode_id: str = "ep999",
    slug: str = "dom_matrix",
    visual_preset: str | None = "sticky_academy",
    scenes: tuple[Scene, ...],
) -> EpisodeScript:
    variants = (
        ThumbnailVariant(
            variant_type="A_visual_conflict_split_contrast",
            title_candidate="Why a Limit 12 Sign Pulls Your Shopping Cart Higher",
            thumbnail_text="NOT A CAP",
            style_lock_ref="palette_pair1_navy_yellow",
            foreground_left="Maya pulling back from a grocery sign",
            conflict_right="Yellow Limit 12 sign anchored to soup cans",
            text_zone="top_left_high_contrast",
            bottom_right_empty=True,
            visual_element_count=3,
            active_interaction="Maya braces against the iron anchor chained to the sign",
        ),
        ThumbnailVariant(
            variant_type="B_extreme_emotion_mystery_object",
            title_candidate="The Hidden Anchor Inside Every Grocery Limit Sign",
            thumbnail_text="HIDDEN ANCHOR",
            style_lock_ref="palette_pair2_white_forest_green",
            foreground_left="Maya reacting with surprise beside soup cans",
            conflict_right="Glowing iron anchor behind a limit sign",
            text_zone="top_left_high_contrast",
            bottom_right_empty=True,
            visual_element_count=2,
            active_interaction="Maya points directly at the anchor",
        ),
        ThumbnailVariant(
            variant_type="C_contrarian_scale_shock",
            title_candidate="Why Higher Limits Quietly Double What Shoppers Buy",
            thumbnail_text="DOUBLE CART",
            style_lock_ref="palette_pair3_red_white_black",
            foreground_left="Maya holding three cans beside a towering cart",
            conflict_right="Oversized limit sign lifting a stack of soup cans",
            text_zone="top_left_high_contrast",
            bottom_right_empty=True,
            visual_element_count=3,
            active_interaction="Maya strains to hold back the oversized cart",
        ),
    )
    return EpisodeScript(
        schema_version="1.0.0",
        episode_id=episode_id,
        slug=slug,
        is_smoke_fixture=True,
        status="draft",
        title="Why a Limit 12 Sign Pulls Your Shopping Cart Higher",
        central_question="Why does a posted maximum limit quietly raise how many items people buy?",
        primary_hook_archetype="1_curiosity_cliffhanger",
        doac_levers=("self_diagnosis_mirror",),
        cited_study_ids=("PRC-01",),
        characters=CharacterRoster(
            core_recurring=(
                CharacterDef(character_id="maya", distinct_visual_trait="cobalt blue tie"),
                CharacterDef(character_id="leo", distinct_visual_trait="red glasses"),
            ),
            supporting=(
                CharacterDef(character_id="alex", distinct_visual_trait="emerald scarf"),
            ),
        ),
        packaging=ThumbnailPackage(
            expectation_contract="Shows within 5 seconds how Limit 12 anchors shoppers upward.",
            exceed_mechanism="Visualizes field evidence with clear animated comparisons.",
            engagement_prediction="Split contrast thumbnail drives cold click confidence.",
            variants=variants,
        ),
        visual_lock=VisualLock(
            thumb_primary_subject="Maya bracing against an iron anchor beside a Limit 12 sign",
            thumb_color_palette=("deep navy", "bright yellow", "crisp white"),
            thumb_key_prop="iron anchor",
        ),
        continuity_state=ContinuityState(
            pending_visual_callback=False,
            visual_callback_resolved_scene=None,
            has_mid_sentence_guillotine=False,
            guillotine_resolved_scene=None,
        ),
        scenes=scenes,
        act3_verification=Act3Verification(
            has_hidden_layer_twist=True,
            has_opening_character_callback=True,
            has_compressed_45s_practical_shift=True,
            has_selective_recap=False,
        ),
        end_screen_bridge=EndScreenBridge(
            duration_sec=10.0,
            link_line="Limits anchor upward.",
            curiosity_line="Free tags bend logic even faster.",
            promise_line="Watch the next breakdown.",
            target_next_episode_id="ep002",
        ),
        compliance_attestation=ComplianceAttestation(
            educational_non_advisory_only=True,
            zero_photorealistic_ai_and_voice_clones=True,
            studio_ai_use_setting="No",
            not_made_for_kids=True,
        ),
        visual_preset=visual_preset,
    )


def build_synthetic_matrix(cfg: ChannelConfig) -> list[tuple[str, EpisodeScript, Scene]]:
    """Build an in-memory matrix covering every active engine layout archetype."""
    _ = cfg  # Reserved for future config-driven archetype expansion
    photo_root = register_media_root(Path(tempfile.mkdtemp(prefix="sf_dom_media_")))
    atexit.register(shutil.rmtree, photo_root, True)
    photo_file = write_synthetic_photo_fixture(photo_root)
    matrix_scenes: list[tuple[str, Scene, str | None]] = [
        (
            "thumbnail_mirror",
            Scene(
                scene_number=1,
                block_role="hook",
                duration_sec=6.0,
                narration="A Limit 12 sign looks like a cap, yet it pulls your cart higher.",
                stage_spec="Deep navy and crisp white split with bright yellow iron anchor.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="thumbnail_mirror",
                character_pose="bracing_pull",
                character_expression="worried",
                prop_ids=("iron_anchor",),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                speech_notes=(
                    SpeechNoteSpec(
                        text="Wait... why pull?",
                        target_slot="character",
                        offset_sec=0.4,
                        tone="ink",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=0.0,
                        layer_type="prop_add",
                        description="Add Limit 12 sign board",
                        prop_id="sign_board",
                        label="LIMIT 12",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=2.2,
                        layer_type="kinetic_callout",
                        description="Callout double cart",
                        label="2X CART",
                    ),
                ),
                kinetic_callouts=("LIMIT 12", "2X CART"),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "spotlight_card",
            Scene(
                scene_number=2,
                block_role="opening_dilemma",
                duration_sec=6.0,
                narration="You walk in planning to grab three cans for a quick weeknight dinner.",
                stage_spec="Clean white spotlight card focused on product can.",
                characters_in_scene=("maya",),
                motion_tier="type_B",
                layout_template="character_prop_stage",
                character_pose="leaning_inspect",
                character_expression="curious",
                prop_ids=("product_can",),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                speech_notes=(
                    SpeechNoteSpec(
                        text="Just three tonight.",
                        target_slot="character",
                        offset_sec=0.4,
                        tone="positive",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="kinetic_callout",
                        description="Show planned count",
                        label="3 PLANNED",
                    ),
                ),
                kinetic_callouts=("3 PLANNED",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "character_prop_stage_mirrored",
            Scene(
                scene_number=3,
                block_role="value_beat_1",
                duration_sec=6.0,
                narration="The shelf is fully stocked, yet a heavy anchor sits in your mind.",
                stage_spec="Mirrored single-prop stage with delayed iron anchor drop.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="character_prop_stage",
                character_pose="pointing_callout",
                character_expression="curious",
                prop_ids=("store_shelf",),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                word_by_word_title=WordByWordTitleSpec(
                    text="Shelf Anchor Effect",
                    start_offset_sec=0.2,
                    highlight_word="Anchor",
                ),
                speech_notes=(
                    SpeechNoteSpec(
                        text="Plenty left here!",
                        target_slot="character",
                        offset_sec=0.6,
                        tone="ink",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="prop_add",
                        description="Drop iron anchor into secondary slot",
                        prop_id="iron_anchor",
                    ),
                ),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "character_prop_stage_standard",
            Scene(
                scene_number=4,
                block_role="value_beat_1",
                duration_sec=6.0,
                narration="Outside the store you set a firm goal before seeing the bold sign.",
                stage_spec="Standard single-prop stage with delayed prop_add and furrowed brows.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="character_prop_stage",
                character_pose="head_scratch",
                character_expression="worried",
                prop_ids=("storefront",),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                character_micro_emotions=("brows_furrowed",),
                word_by_word_title=WordByWordTitleSpec(
                    text="Set Plan Early",
                    start_offset_sec=0.2,
                    highlight_word="Plan",
                ),
                speech_notes=(
                    SpeechNoteSpec(
                        text="Stick to my list.",
                        target_slot="character",
                        offset_sec=0.5,
                        tone="warning",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="prop_add",
                        description="Add product can beside storefront",
                        prop_id="product_can",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=3.6,
                        layer_type="kinetic_callout",
                        description="Highlight contrast",
                        label="CLEAR TARGET",
                    ),
                ),
                kinetic_callouts=("BEFORE ENTRY", "CLEAR TARGET"),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "sticky_auto_inheritance",
            Scene(
                scene_number=4,
                block_role="value_beat_1",
                duration_sec=5.0,
                narration=(
                    "Omitted scene theme fields inherit clean white, rounded font, and bobble."
                ),
                stage_spec="Auto-inherited sticky_academy scene.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="character_prop_stage",
                character_pose="standing_explain",
                character_expression="calm",
                prop_ids=("wallet",),
                canvas_style=None,
                font_style=None,
                character_style=None,
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=1.5,
                        layer_type="kinetic_callout",
                        description="Show inherited theme badge",
                        label="AUTO THEME",
                    ),
                ),
                kinetic_callouts=("AUTO THEME",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "multi_character",
            Scene(
                scene_number=5,
                block_role="value_beat_2",
                duration_sec=6.0,
                narration="Three shoppers react differently to the exact same aisle display.",
                stage_spec="Multi-character lineup of three bobble characters.",
                characters_in_scene=("maya", "leo", "alex"),
                motion_tier="type_A",
                layout_template="multi_character",
                prop_ids=("store_shelf", "shopping_cart"),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                character_cast=(
                    CharacterCastMember(
                        character_id="maya",
                        style="bobble",
                        pose="standing_explain",
                        expression="curious",
                        shirt_color="bobble_shirt_default",
                    ),
                    CharacterCastMember(
                        character_id="leo",
                        style="bobble",
                        pose="arms_crossed_skeptic",
                        expression="confident",
                        shirt_color="bobble_shirt_coral",
                    ),
                    CharacterCastMember(
                        character_id="alex",
                        style="bobble",
                        pose="pointing_callout",
                        expression="shocked",
                        shirt_color="bobble_shirt_emerald",
                    ),
                ),
                word_by_word_title=WordByWordTitleSpec(
                    text="Same Shelf Reaction",
                    start_offset_sec=0.2,
                    highlight_word="Same",
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="stamp",
                        description="Stamp double question above center",
                        stamp_id="double_question",
                        target_slot="center",
                    ),
                ),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "chalkboard_stage",
            Scene(
                scene_number=6,
                block_role="value_beat_2",
                duration_sec=6.0,
                narration="Remember three short rules before you grab from a promo endcap.",
                stage_spec="Wood-framed chalkboard with bobble character and raised brows.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="chalkboard_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="THREE AISLE RULES",
                    subtitle="Before You Reach",
                    show_character=True,
                    character=CharacterCastMember(
                        character_id="maya",
                        style="bobble",
                        pose="pointing_callout",
                        expression="realization",
                        micro_emotions=("brows_raised",),
                    ),
                    items=(
                        LayoutListItem(
                            text="Ignore store signs",
                            subtext="Check your own list first",
                            stamp_id="cross",
                            offset_sec=0.3,
                        ),
                        LayoutListItem(
                            text="Compare single price",
                            subtext="Bundles are rarely cheaper",
                            prop_id="price_tag",
                            offset_sec=2.0,
                        ),
                        LayoutListItem(
                            text="Pause ten seconds",
                            subtext="Break automatic reaching",
                            stamp_id="check",
                            offset_sec=3.8,
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "numbered_list_stage",
            Scene(
                scene_number=7,
                block_role="value_beat_2",
                duration_sec=6.0,
                narration="Each cue nudges your decision step by step without any force.",
                stage_spec="Numbered list stage with tones, props, stamps, and bobble guide.",
                characters_in_scene=("leo",),
                motion_tier="type_A",
                layout_template="numbered_list_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="DECISION DRIVERS",
                    subtitle="Stacked Checkout Cues",
                    show_character=True,
                    character=CharacterCastMember(
                        character_id="leo",
                        style="bobble",
                        pose="standing_explain",
                        expression="calm",
                    ),
                    items=(
                        LayoutListItem(
                            text="Large reference number",
                            subtext="Resets mental baseline",
                            tone="primary",
                            prop_id="sign_board",
                            offset_sec=0.3,
                        ),
                        LayoutListItem(
                            text="Scarcity framing",
                            subtext="Signals high demand",
                            tone="warning",
                            stamp_id="prohibition",
                            offset_sec=2.0,
                        ),
                        LayoutListItem(
                            text="Pre-selected bundle",
                            subtext="Skips deliberate math",
                            tone="positive",
                            prop_id="shopping_cart",
                            offset_sec=3.8,
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "split_divider_stage",
            Scene(
                scene_number=8,
                block_role="value_beat_2",
                duration_sec=6.0,
                narration="Compare three planned cans with a twelve-can posted limit grid.",
                stage_spec="Split divider comparing quantity grid against single metric column.",
                characters_in_scene=(),
                motion_tier="type_A",
                layout_template="split_divider_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="CONTROL VS LIMIT SIGN",
                    divider_label="VS",
                    left=SplitColumnSpec(
                        title="NO LIMIT",
                        metric="3.3 AVG",
                        tone="primary",
                        prop_id="product_can",
                        offset_sec=0.2,
                    ),
                    right=SplitColumnSpec(
                        title="LIMIT 12",
                        metric="7.0 AVG",
                        tone="warning",
                        quantity_grid=QuantityGridSpec(
                            prop_id="product_can",
                            count=12,
                            label="12 Anchored Slots",
                        ),
                        offset_sec=1.6,
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "flow_diagram_stage",
            Scene(
                scene_number=9,
                block_role="value_beat_3",
                duration_sec=6.0,
                narration="The sign sets a baseline before logic catches up, creating a loop.",
                stage_spec="Three-node flow diagram with labeled dashed_red feedback edge.",
                characters_in_scene=(),
                motion_tier="type_A",
                layout_template="flow_diagram_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="ANCHOR LOOP",
                    nodes=(
                        FlowNodeSpec(
                            id="n1",
                            label="Spot Sign",
                            sublabel="Limit 12 cue",
                            prop_id="sign_board",
                            tone="primary",
                            offset_sec=0.2,
                        ),
                        FlowNodeSpec(
                            id="n2",
                            label="Shift Target",
                            sublabel="Adjust downward",
                            prop_id="brain_icon",
                            tone="accent",
                            offset_sec=1.8,
                        ),
                        FlowNodeSpec(
                            id="n3",
                            label="Fill Cart",
                            sublabel="Buy extra units",
                            prop_id="shopping_cart",
                            tone="warning",
                            offset_sec=3.4,
                        ),
                    ),
                    edges=(
                        FlowEdgeSpec(from_id="n1", to_id="n2", label="CUE", offset_sec=1.4),
                        FlowEdgeSpec(from_id="n2", to_id="n3", label="DRIFT", offset_sec=3.0),
                        FlowEdgeSpec(
                            from_id="n3",
                            to_id="n1",
                            label="REPEAT",
                            style="dashed_red",
                            offset_sec=4.2,
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "hub_spoke_stage",
            Scene(
                scene_number=10,
                block_role="value_beat_3",
                duration_sec=6.0,
                narration="Four everyday cues feed the same anchor effect around the shopper.",
                stage_spec="Hub-and-spoke with center bobble character and four spokes.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="hub_spoke_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="EVERYDAY ANCHORS",
                    center=HubCenterSpec(
                        label="SHOPPER",
                        sublabel="Auto Target",
                        use_character=True,
                        character=CharacterCastMember(
                            character_id="maya",
                            style="bobble",
                            pose="head_scratch",
                            expression="curious",
                        ),
                    ),
                    spokes=(
                        HubSpokeSpec(
                            label="Bulk Limit",
                            prop_id="sign_board",
                            tone="primary",
                            offset_sec=0.4,
                        ),
                        HubSpokeSpec(
                            label="Low Stock",
                            prop_id="hourglass",
                            tone="warning",
                            offset_sec=1.6,
                        ),
                        HubSpokeSpec(
                            label="Bundle Default",
                            prop_id="shopping_cart",
                            tone="positive",
                            offset_sec=2.8,
                        ),
                        HubSpokeSpec(
                            label="High Price Tag",
                            prop_id="price_tag",
                            tone="accent",
                            offset_sec=4.0,
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "equation_stage",
            Scene(
                scene_number=11,
                block_role="value_beat_3",
                duration_sec=6.0,
                narration="A posted number plus scarcity hint equals a bigger basket.",
                stage_spec="Equation layout with two LHS terms, operator, RHS, and stamps.",
                characters_in_scene=(),
                motion_tier="type_A",
                layout_template="equation_stage",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    title="BASKET FORMULA",
                    lhs=(
                        EquationTermSpec(
                            label="Big Number",
                            sublabel="Limit 12",
                            prop_id="sign_board",
                            tone="primary",
                            offset_sec=0.2,
                        ),
                        EquationTermSpec(
                            label="Scarcity Cue",
                            sublabel="Low Stock",
                            prop_id="clock_timer",
                            tone="accent",
                            offset_sec=1.6,
                        ),
                    ),
                    lhs_operator="+",
                    operator="=",
                    rhs=EquationTermSpec(
                        label="Larger Cart",
                        sublabel="2X Volume",
                        prop_id="shopping_cart",
                        tone="warning",
                        offset_sec=3.0,
                    ),
                    stamps=(
                        StampBadgeSpec(stamp_id="check", label="Verified", offset_sec=4.0),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "evidence_card",
            Scene(
                scene_number=12,
                block_role="value_beat_3",
                duration_sec=6.0,
                narration="Field pricing data showed average purchases doubled under Limit 12.",
                stage_spec="Combined evidence card with highlighted quote and line chart.",
                characters_in_scene=(),
                motion_tier="type_A",
                layout_template="evidence_card",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                layout_payload=LayoutPayload(
                    mode="combined",
                    source="FIELD STUDY (PRC-01)",
                    date_badge="1998",
                    headline="Posted limits doubled average soup purchases per shopper.",
                    highlight_phrase="doubled average soup purchases",
                    footnote="Illustrative index summary",
                    chart_type="line",
                    chart_points=(
                        EvidenceChartPoint(label="None", value=3.3),
                        EvidenceChartPoint(label="Lim 4", value=3.5),
                        EvidenceChartPoint(label="Lim 12", value=7.0),
                    ),
                    chart_unit="",
                    start_callout="3.3",
                    end_callout="7.0",
                    trend_label="UP 2.1X",
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "section_card",
            Scene(
                scene_number=13,
                block_role="value_beat_2",
                duration_sec=5.0,
                narration="Now look beneath the surface at what drives the jump.",
                stage_spec="Clean white section divider card.",
                characters_in_scene=(),
                motion_tier="static_layered",
                layout_template="section_card",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=1.5,
                        layer_type="kinetic_callout",
                        description="Reveal subline beat",
                        label="SILENT SOCIAL CUE",
                    ),
                ),
                kinetic_callouts=("THE HIDDEN MECHANISM",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "impact_text",
            Scene(
                scene_number=14,
                block_role="value_beat_3",
                duration_sec=4.5,
                narration="Knowing the bias rarely blocks it inside a fast aisle.",
                stage_spec="Full-canvas impact text card.",
                characters_in_scene=(),
                motion_tier="static_layered",
                layout_template="impact_text",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=0.0,
                        layer_type="kinetic_callout",
                        description="Opening impact beat",
                        label="LOGIC ARRIVES LATE",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="kinetic_callout",
                        description="Second impact beat",
                        label="ANCHORS WIN FIRST",
                    ),
                ),
                kinetic_callouts=("LOGIC ARRIVES LATE",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "rapid_word_flash",
            Scene(
                scene_number=15,
                block_role="value_beat_1",
                duration_sec=3.0,
                narration="Limit 12 anchors your cart right away.",
                stage_spec="Rapid word flash card showing focal phrase immediately.",
                characters_in_scene=(),
                motion_tier="static_layered",
                layout_template="rapid_word_flash",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                flash_words=("LIMIT 12", "ANCHORS", "YOUR CART"),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "type_C",
            Scene(
                scene_number=16,
                block_role="value_beat_3",
                duration_sec=6.0,
                narration="Small weekly shifts compound rapidly across thirty-six months.",
                stage_spec="Progressive chart focus with bobble presenter.",
                characters_in_scene=("maya",),
                motion_tier="type_C",
                layout_template="chart_focus",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                chart_spec=ChartSpec(
                    x_label="Months",
                    y_label="Total Spend",
                    x_ticks=("0", "12", "24", "36"),
                    y_ticks=("Low", "Mid", "High"),
                    highlight_gap_label="ANCHOR GAP",
                    subtitle_tag="36-Month Trend",
                    series=(
                        ChartSeriesSpec(
                            label="Anchored",
                            tone="warning",
                            points=((0.0, 12.0), (18.0, 48.0), (36.0, 90.0)),
                        ),
                        ChartSeriesSpec(
                            label="Planned",
                            tone="positive",
                            points=((0.0, 12.0), (18.0, 28.0), (36.0, 44.0)),
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=("SPEND DRIFT",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "type_D",
            Scene(
                scene_number=17,
                block_role="value_beat_2",
                duration_sec=6.0,
                narration="Compare raw intuition with the actual psychological mechanism.",
                stage_spec="Two-column comparison card.",
                characters_in_scene=(),
                motion_tier="type_D",
                layout_template="split_comparison",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                column_cards=ColumnCardsSpec(
                    left=ColumnCardSide(
                        title="INTUITION",
                        metric="HARD CAP",
                        prop_id="price_tag",
                        points=("Looks like a limit", "Feels protective"),
                    ),
                    right=ColumnCardSide(
                        title="MECHANISM",
                        metric="HIGH TARGET",
                        prop_id="iron_anchor",
                        points=("Resets baseline", "Pulls cart upward"),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "end_screen_safe",
            Scene(
                scene_number=18,
                block_role="end_screen_bridge",
                duration_sec=6.0,
                narration="Spotting the cue protects your wallet before the next trap lands.",
                stage_spec="End-screen safe layout reserving clean right-side card zone.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="end_screen_safe",
                character_pose="pointing_callout",
                character_expression="confident",
                prop_ids=("wallet",),
                canvas_style="clean_white",
                font_style="rounded",
                character_style="bobble",
                speech_notes=(
                    SpeechNoteSpec(
                        text="Next trap ahead!",
                        target_slot="character",
                        offset_sec=0.4,
                        tone="positive",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=2.0,
                        layer_type="kinetic_callout",
                        description="Show calm takeaway",
                        label="PAUSE FIRST",
                    ),
                ),
                kinetic_callouts=("STAY CALM", "PAUSE FIRST"),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy",
        ),
        (
            "sticky_v2_sticker_board",
            Scene(
                scene_number=22,
                block_role="value_beat_1",
                duration_sec=6.0,
                narration="Hidden anchor cues shift what looks like a fair deal.",
                stage_spec="Pure clean white Sticker-Board scene with discrete exits.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="character_prop_stage",
                character_pose="standing_explain",
                character_expression="curious",
                prop_ids=("wallet",),
                canvas_style=None,
                font_style=None,
                character_style=None,
                stage_chrome=None,
                enable_microlife=None,
                word_by_word_title=WordByWordTitleSpec(
                    text="Hidden Fee Cue",
                    start_offset_sec=0.2,
                    highlight_word="Fee",
                ),
                speech_notes=(
                    SpeechNoteSpec(
                        text="Wait... why extra?",
                        target_slot="character",
                        offset_sec=0.5,
                        exit_offset_sec=3.0,
                        tone="ink",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=0.8,
                        exit_offset_sec=3.2,
                        layer_type="prop_add",
                        description="Add product can briefly",
                        prop_id="product_can",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=3.4,
                        exit_offset_sec=5.2,
                        layer_type="pose_expression_change",
                        description="Swap to confident pointing pose",
                        target_pose="pointing_callout",
                        target_expression="confident",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=3.6,
                        exit_offset_sec=5.4,
                        layer_type="stamp",
                        description="Stamp check on wallet",
                        stamp_id="check",
                        target_slot="prop_primary",
                    ),
                ),
                kinetic_callouts=("SHOULD BE HIDDEN",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy_v2",
        ),
        (
            "sticky_v2_pill_bobble_stickers",
            Scene(
                scene_number=25,
                block_role="value_beat_1",
                duration_sec=6.0,
                narration="A limit sign nudges shoppers to grab more cans.",
                stage_spec=(
                    "Pure clean white Sticker-Board scene with pill_bobble and catalog stickers."
                ),
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="character_prop_stage",
                character_pose="thinking",
                character_expression="curious",
                prop_ids=("soup_can_stack",),
                canvas_style=None,
                font_style=None,
                character_style="pill_bobble",
                stage_chrome=None,
                enable_microlife=None,
                word_by_word_title=WordByWordTitleSpec(
                    text="Limit Twelve Cue",
                    start_offset_sec=0.2,
                    highlight_word="Twelve",
                ),
                speech_notes=(
                    SpeechNoteSpec(
                        text="Why buy twelve?",
                        target_slot="character",
                        offset_sec=0.5,
                        exit_offset_sec=3.0,
                        tone="ink",
                    ),
                ),
                incremental_layers=(
                    IncrementalLayerEvent(
                        offset_sec=0.8,
                        exit_offset_sec=3.2,
                        layer_type="prop_add",
                        description="Show limit placard briefly",
                        prop_id="badge_limit_sign",
                        label="LIMIT 12",
                    ),
                    IncrementalLayerEvent(
                        offset_sec=3.4,
                        exit_offset_sec=5.2,
                        layer_type="pose_expression_change",
                        description="Swap to shocked pill_bobble pose",
                        target_pose="shocked",
                        target_expression="shocked",
                    ),
                ),
                kinetic_callouts=("SHOULD BE HIDDEN",),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy_v2",
        ),
        (
            "sticky_v2_media_aisle_sign",
            Scene(
                scene_number=21,
                block_role="value_beat_1",
                duration_sec=5.0,
                narration="Maya spots the shelf sign that says limit twelve per customer.",
                stage_spec="Media spotlight retail aisle sign with ponytail pill_bobble.",
                characters_in_scene=("maya",),
                motion_tier="type_A",
                layout_template="media_spotlight",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="pill_bobble",
                enable_microlife=False,
                layout_payload=LayoutPayload(
                    character=CharacterCastMember(
                        character_id="maya",
                        style="pill_bobble",
                        pose="shocked",
                        expression="shocked",
                        shirt_color=cfg.visual_style.palette_tokens["bobble_shirt_emerald"],
                        hair_style="ponytail",
                    ),
                    media_cards=(
                        MediaCardSpec(
                            kind="retail_aisle_sign",
                            header="LIMIT 12 PER CUSTOMER",
                            subheader="$0.79 / CAN",
                            highlight=True,
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy_v2",
        ),
        (
            "sticky_v2_media_chart_photo",
            Scene(
                scene_number=22,
                block_role="value_beat_2",
                duration_sec=5.0,
                narration="Shoppers planned three cans but walked out with seven.",
                stage_spec="Media spotlight mini stat chart plus CC0 photo side card.",
                characters_in_scene=("leo",),
                motion_tier="type_A",
                layout_template="media_spotlight",
                canvas_style="clean_white",
                font_style="rounded",
                character_style="pill_bobble",
                enable_microlife=False,
                layout_payload=LayoutPayload(
                    character=CharacterCastMember(
                        character_id="leo",
                        style="pill_bobble",
                        pose="thinking",
                        expression="curious",
                        shirt_color=cfg.visual_style.palette_tokens["bobble_shirt_amber"],
                        hair_style="short_spiky",
                        accessory="glasses",
                    ),
                    media_cards=(
                        MediaCardSpec(
                            kind="mini_stat_chart",
                            header="CANS PER SHOPPER",
                            rows=(
                                MediaCardRow(label="Planned", value="3 cans", amount=3.0),
                                MediaCardRow(
                                    label="Actual", value="7 cans", amount=7.0, highlight=True
                                ),
                            ),
                            delta_label="+133%",
                        ),
                        MediaCardSpec(
                            kind="photo_card", file=photo_file, caption="Soup aisle", offset_sec=1.5
                        ),
                    ),
                ),
                incremental_layers=(),
                kinetic_callouts=(),
                silent_pause_after_sec=0.0,
            ),
            "sticky_academy_v2",
        ),
    ]

    entries: list[tuple[str, EpisodeScript, Scene]] = []
    for label, scene, preset in matrix_scenes:
        ep = _make_base_episode(
            episode_id="ep999",
            slug="dom_matrix",
            visual_preset=preset,
            scenes=(scene,),
        )
        entries.append((label, ep, scene))
    expected_variants = {
        "thumbnail_mirror": "thumbnail_mirror",
        "spotlight_card": "spotlight_card",
        "character_prop_stage_mirrored": "mirrored",
        "character_prop_stage_standard": "standard",
        "sticky_auto_inheritance": "standard",
        "multi_character": "multi_character",
        "end_screen_safe": "end_screen_safe",
        "sticky_v2_sticker_board": "standard",
        "sticky_v2_pill_bobble_stickers": "standard",
    }
    for label, _, scene in entries:
        if label in expected_variants:
            got = resolve_layout_variant(scene, _resolve_pose(scene))
            if got != expected_variants[label]:
                raise ValueError(
                    f"Matrix scene {label!r} resolved to {got!r}, "
                    f"expected {expected_variants[label]!r}"
                )
    return entries


_DOM_INSPECT_JS = """
({ checkSurface, expectedWhiteRgb, isThumbMirror, thumbNavyRgb, surfaceRgb,
   isNight, nightRgb, isRoundedExpected, checkSafeBounds, safeX, safeY,
   subtitleSafeBottom, endScreenZone, siblingSelectors, checkHaloCenter,
   checkRwfFrame0, expectedMouthState, checkBrows, isOverlay, isEntranceTick,
   chromeExpect, expectMicrolifeDisabled, tMs, exitChecks }) => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const issues = [];

  function parseRgb(str) {
    if (!str) return null;
    const re = new RegExp(
      'rgba?\\\\((\\\\d+(?:\\\\.\\\\d+)?),\\\\s*(\\\\d+(?:\\\\.\\\\d+)?),'
      + '\\\\s*(\\\\d+(?:\\\\.\\\\d+)?)(?:,\\\\s*([\\\\d.]+))?\\\\)'
    );
    const m = re.exec(str);
    if (!m) return null;
    return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
  }
  function blendRgb(fg, bg) {
    const a = fg[3] === undefined ? 1 : fg[3];
    return [
      fg[0] * a + bg[0] * (1 - a),
      fg[1] * a + bg[1] * (1 - a),
      fg[2] * a + bg[2] * (1 - a),
    ];
  }
  function relLum(rgb) {
    const lin = [rgb[0], rgb[1], rgb[2]].map((v) => {
      const c = Math.max(0, Math.min(255, v)) / 255.0;
      return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  }
  function contrastRatio(rgbA, rgbB) {
    const la = relLum(rgbA);
    const lb = relLum(rgbB);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }
  function isEffectivelyVisible(el) {
    let cur = el;
    let totalOp = 1.0;
    while (cur && cur.nodeType === 1) {
      const cs = getComputedStyle(cur);
      if (cs.display === 'none' || cs.visibility === 'hidden') return { vis: false, op: 0 };
      const op = parseFloat(cs.opacity || '1');
      totalOp *= isNaN(op) ? 1 : op;
      if (totalOp < 0.05) return { vis: false, op: totalOp };
      cur = cur.parentElement;
    }
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return { vis: false, op: totalOp };
    return { vis: true, op: totalOp };
  }
  function rectObj(el) {
    const r = el.getBoundingClientRect();
    return {
      left: r.left,
      top: r.top,
      right: r.right,
      bottom: r.bottom,
      width: r.width,
      height: r.height,
      cx: r.left + r.width / 2,
      cy: r.top + r.height / 2,
    };
  }
  function baseSurfaceAt(cx) {
    if (isThumbMirror) {
      return cx < vw * 0.44 ? thumbNavyRgb : surfaceRgb;
    }
    if (isNight) return nightRgb;
    return surfaceRgb;
  }
  function resolveBackdropRgb(el, cx, cy) {
    // Check SVG backing shapes in paint order before this <text>
    if (el.namespaceURI && el.namespaceURI.includes('svg') && el.tagName.toLowerCase() === 'text') {
      const svg = el.closest('svg');
      if (svg) {
        const shapes = Array.from(svg.querySelectorAll('rect, polygon, circle, ellipse, path'));
        let backing = null;
        for (const sh of shapes) {
          const pos = el.compareDocumentPosition(sh);
          if (!(pos & Node.DOCUMENT_POSITION_PRECEDING)) continue;
          const scs = getComputedStyle(sh);
          if (scs.display === 'none' || scs.visibility === 'hidden') continue;
          const shFill = parseRgb(scs.fill);
          if (!shFill || shFill[3] < 0.25) continue;
          const sOp = parseFloat(scs.opacity || '1');
          const effA = shFill[3] * (isNaN(sOp) ? 1 : sOp);
          if (effA < 0.25) continue;
          const sr = sh.getBoundingClientRect();
          if (sr.width < 2 || sr.height < 2) continue;
          if (cx >= sr.left - 1 && cx <= sr.right + 1 && cy >= sr.top - 1 && cy <= sr.bottom + 1) {
            backing = [shFill[0], shFill[1], shFill[2], effA];
          }
        }
        if (backing) {
          const outer = resolveHtmlBackdrop(svg, cx);
          return blendRgb(backing, outer);
        }
      }
    }
    return resolveHtmlBackdrop(el, cx);
  }
  function resolveHtmlBackdrop(el, cx) {
    const stack = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const cs = getComputedStyle(cur);
      // Support highlighted <mark class="ev-marker"> linear-gradient wipe
      if (cs.backgroundImage && cs.backgroundImage.includes('linear-gradient')) {
        const bw = (cs.backgroundSize || '').split(' ')[0];
        const mHex = parseRgb(cs.backgroundImage);
        if (mHex && bw && !bw.startsWith('0%') && bw !== '0px') {
          stack.push(mHex);
        }
      }
      const rgba = parseRgb(cs.backgroundColor);
      if (rgba && rgba[3] > 0.05) {
        stack.push(rgba);
        if (rgba[3] >= 0.99) break;
      }
      cur = cur.parentElement;
    }
    let acc = baseSurfaceAt(cx).slice(0, 3);
    for (let i = stack.length - 1; i >= 0; i--) {
      acc = blendRgb(stack[i], acc);
    }
    return acc;
  }

  // 1. Collect visible text elements (DOM + SVG <text>)
  const textEntries = [];
  for (const el of document.querySelectorAll('*')) {
    const tag = el.tagName.toUpperCase();
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'TITLE' || tag === 'DESC') continue;
    if (el.getAttribute('aria-hidden') === 'true') continue;
    const isSvgText = el.namespaceURI && el.namespaceURI.includes('svg') && tag === 'TEXT';
    const directText = isSvgText
      ? (el.textContent || '').trim()
      : Array.from(el.childNodes)
          .filter((n) => n.nodeType === 3 && n.textContent.trim().length > 0)
          .map((n) => n.textContent.trim())
          .join(' ');
    if (!directText) continue;
    const vis = isEffectivelyVisible(el);
    if (!vis.vis) continue;
    const r = rectObj(el);
    const cs = getComputedStyle(el);
    textEntries.push({ el, tag, text: directText, rect: r, cs, op: vis.op, isSvgText });
  }
  const hasVisibleText = textEntries.length > 0;

  // 2. Font loading & fallback check (text-bearing layers only)
  const loadedFonts = [];
  if (document.fonts) {
    for (const f of document.fonts) {
      if (f.status === 'loaded') {
        loadedFonts.push((f.family || '').replace(/["']/g, '').trim().toLowerCase());
      }
    }
  }
  if (hasVisibleText) {
    if (isRoundedExpected && !loadedFonts.some((f) => f.includes('fredoka'))) {
      issues.push({
        code: 'DOM-FONT-LOAD',
        message: 'Expected bundled Fredoka font loaded for rounded text, got '
          + JSON.stringify(loadedFonts),
      });
    }
    for (const te of textEntries) {
      const fam = (te.cs.fontFamily || '').toLowerCase();
      const primary = fam.split(',')[0].replace(/["']/g, '').trim();
      if (primary === 'serif' || primary.includes('times new roman') || primary === 'times') {
        issues.push({
          code: 'DOM-FONT-FALLBACK',
          message: `Fallback serif font ${fam} used on "${te.text.slice(0, 32)}"`,
        });
      }
    }
  }

  // 3. Viewport & text/card overflow clipping
  if (document.documentElement.scrollWidth > vw + 2) {
    issues.push({
      code: 'DOM-OVERFLOW',
      message: `document scrollWidth ${document.documentElement.scrollWidth} > ${vw}`,
    });
  }
  if (document.documentElement.scrollHeight > vh + 2) {
    issues.push({
      code: 'DOM-OVERFLOW',
      message: `document scrollHeight ${document.documentElement.scrollHeight} > ${vh}`,
    });
  }
  const overflowSelectors = [
    'h1', 'h2', '.callout-pill', '.stat-label', '.wbw-title', '.speech-note',
    '.chalk-title', '.chalk-row-text', '.chalk-sub',
    '.list-title', '.list-item-text', '.list-item-sub',
    '.split-col-title', '.split-col-sub', '.qty-grid-label', '.split-metric',
    '.flow-node-label', '.flow-node-sub', '.hub-label', '.spoke-label',
    '.eq-label', '.eq-sub', '.eq-stamp-lbl',
    '.ev-source', '.ev-date', '.ev-headline', '.ev-footnote', '.ev-chart-title',
    '.section-pill', '.section-title', '.section-subline',
    '.impact-phrase', '.rapid-flash-word',
    '.chart-title', '.chart-sub', '.col-metric', '.col-point',
  ].join(', ');
  for (const el of document.querySelectorAll(overflowSelectors)) {
    const vis = isEffectivelyVisible(el);
    if (!vis.vis) continue;
    const label = (el.textContent || '').trim().slice(0, 30);
    if (!label) continue;
    const elName = el.id || el.className || el.tagName;
    if (el.scrollWidth > el.clientWidth + 2) {
      issues.push({
        code: 'DOM-OVERFLOW',
        message: `${elName} horizontal overflow ${el.scrollWidth} > ${el.clientWidth} ("${label}")`,
      });
    }
    if (el.scrollHeight > el.clientHeight + 2) {
      issues.push({
        code: 'DOM-OVERFLOW',
        message: `${elName} vertical overflow ${el.scrollHeight} > ${el.clientHeight} ("${label}")`,
      });
    }
  }

  // 4. Surface check (clean_white)
  if (checkSurface) {
    const bodyCs = getComputedStyle(document.body);
    if (isThumbMirror) {
      const bgImg = bodyCs.backgroundImage || '';
      if (!bgImg.includes(expectedWhiteRgb)) {
        issues.push({
          code: 'DOM-SURFACE',
          message: 'thumbnail_mirror backgroundImage missing clean_white '
            + `${expectedWhiteRgb}: ${bgImg.slice(0, 80)}`,
        });
      }
    } else {
      if (bodyCs.backgroundColor !== expectedWhiteRgb) {
        issues.push({
          code: 'DOM-SURFACE',
          message: `body backgroundColor ${bodyCs.backgroundColor} !== ${expectedWhiteRgb}`,
        });
      }
    }
  }

  // 5. WCAG contrast check (skip mid-fade-in card entrances; enforced fully on settled ticks)
  for (const te of textEntries) {
    if (isEntranceTick && te.op < 0.95) continue;
    const clsStr = typeof te.el.className === 'string'
      ? te.el.className
      : (te.el.className && te.el.className.baseVal) || '';
    if (clsStr.includes('ev-quote-mark')) continue;
    const rawFg = parseRgb(te.isSvgText ? te.cs.fill : te.cs.color);
    if (!rawFg) continue;
    const bgRgb = resolveBackdropRgb(te.el, te.rect.cx, te.rect.cy);
    const effFg = blendRgb([rawFg[0], rawFg[1], rawFg[2], rawFg[3] * te.op], bgRgb);
    const ratio = contrastRatio(effFg, bgRgb);
    const fs = parseFloat(te.cs.fontSize) || 16;
    const fw = parseInt(te.cs.fontWeight, 10) || 400;
    const isLarge = fs >= 24 || (fw >= 700 && fs >= 18.66);
    const req = isLarge ? 3.0 : 4.5;
    if (ratio + 1e-6 < req) {
      const tName = te.el.id || clsStr || te.tag;
      const fgStr = effFg.map((v) => Math.round(v)).join(',');
      const bgStr = bgRgb.map((v) => Math.round(v)).join(',');
      issues.push({
        code: 'DOM-CONTRAST',
        message: `${tName} "${te.text.slice(0, 28)}" contrast ${ratio.toFixed(2)}:1 `
          + `< ${req.toFixed(1)}:1 (fs=${fs}px fw=${fw} fg=${fgStr} bg=${bgStr})`,
      });
    }
  }

  // 6. Sibling card/node/SVG text pairwise overlap
  for (const sel of siblingSelectors) {
    const els = Array.from(document.querySelectorAll(sel))
      .filter((el) => isEffectivelyVisible(el).vis);
    for (let i = 0; i < els.length; i++) {
      const ra = rectObj(els[i]);
      const nameA = els[i].id || els[i].className;
      for (let j = i + 1; j < els.length; j++) {
        const rb = rectObj(els[j]);
        const nameB = els[j].id || els[j].className;
        const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (ox > 2 && oy > 2) {
          issues.push({
            code: 'DOM-OVERLAP',
            message: `Siblings ${nameA} and ${nameB} overlap `
              + `by ${ox.toFixed(1)}x${oy.toFixed(1)}px`,
          });
        }
      }
    }
  }
  const svgGroups = Array.from(document.querySelectorAll('svg'));
  for (const svg of svgGroups) {
    const svText = Array.from(svg.querySelectorAll('text')).filter((t) => {
      if (!(t.textContent || '').trim()) return false;
      return isEffectivelyVisible(t).vis;
    });
    for (let i = 0; i < svText.length; i++) {
      const ra = rectObj(svText[i]);
      const txtA = svText[i].textContent.trim();
      for (let j = i + 1; j < svText.length; j++) {
        const rb = rectObj(svText[j]);
        const txtB = svText[j].textContent.trim();
        const ox = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
        const oy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
        if (ox > 2 && oy > 2) {
          issues.push({
            code: 'DOM-OVERLAP',
            message: `SVG <text> "${txtA}" overlaps "${txtB}" `
              + `by ${ox.toFixed(1)}x${oy.toFixed(1)}px`,
          });
        }
      }
    }
  }

  // 7. Safe zone checks (full-canvas scenes and overlay text)
  if (checkSafeBounds) {
    const safeSelectors = isOverlay
      ? '#callout-banner, .ov-stat, #wbw-title, .speech-note'
      : [
          'h1', 'h2', '.section-pill', '.section-subline', '.impact-phrase',
          '.rapid-flash-word', '.chalk-title', '.list-title', '.split-col-title',
          '.flow-node-label', '.spoke-label', '.eq-label', '.ev-source',
          '.ev-headline', '.chart-title', '.chart-sub', '.col-metric',
        ].join(', ');
    for (const el of document.querySelectorAll(safeSelectors)) {
      const vis = isEffectivelyVisible(el);
      if (!vis.vis || !(el.textContent || '').trim()) continue;
      const r = rectObj(el);
      const elName = el.id || el.className || el.tagName;
      const safeTol = (el.classList && el.classList.contains('speech-note')) ? 6 : 2;
      if (
        r.left < safeX - safeTol
        || r.right > vw - safeX + safeTol
        || r.top < safeY - safeTol
      ) {
        const bStr = [r.left, r.top, r.right, r.bottom].map((v) => Math.round(v)).join(',');
        issues.push({
          code: 'DOM-SAFE-ZONE',
          message: `${elName} [${bStr}] outside safe margins (${safeX},${safeY})`,
        });
      }
      if (r.bottom > subtitleSafeBottom + 2) {
        issues.push({
          code: 'DOM-SAFE-ZONE',
          message: `${elName} bottom ${Math.round(r.bottom)} `
            + `> subtitle_safe_y ${subtitleSafeBottom}`,
        });
      }
      const inEndZone = endScreenZone
        && r.right > endScreenZone.x + 2
        && r.left < endScreenZone.x + endScreenZone.w - 2
        && r.bottom > endScreenZone.y + 2
        && r.top < endScreenZone.y + endScreenZone.h - 2;
      if (inEndZone) {
        issues.push({
          code: 'DOM-SAFE-ZONE',
          message: `${elName} enters end_screen_zone`,
        });
      }
    }
  }

  // 8. Global invariants: halo centering, rapid_word_flash frame 0, bobble mouth, brows <= 2
  if (checkHaloCenter) {
    const halo = document.getElementById('focal-halo');
    const p1 = document.querySelector('.prop-primary');
    const p2 = document.querySelector('.prop-secondary');
    if (halo && halo.getAttribute('data-halo-mode') === 'primary_centered' && p1 && !p2) {
      const hr = rectObj(halo);
      const pr = rectObj(p1);
      const dx = Math.abs(hr.cx - pr.cx);
      if (dx > 2.0) {
        issues.push({
          code: 'DOM-HALO-CENTER',
          message: `|halo.cx (${hr.cx.toFixed(1)}) - primaryProp.cx (${pr.cx.toFixed(1)})| `
            + `= ${dx.toFixed(2)}px > 2.0px`,
        });
      }
    }
  }

  if (checkRwfFrame0) {
    const rwf = document.getElementById('rapid-flash-word');
    if (!rwf) {
      issues.push({ code: 'DOM-RWF-FRAME0', message: 'Missing #rapid-flash-word element' });
    } else {
      const op = getComputedStyle(rwf).opacity;
      if (op !== '1') {
        issues.push({
          code: 'DOM-RWF-FRAME0',
          message: `rapid_word_flash Beat 0 opacity=${op} !== "1" at t=0ms`,
        });
      }
      if (!(rwf.textContent || '').trim()) {
        issues.push({
          code: 'DOM-RWF-FRAME0',
          message: 'rapid_word_flash Beat 0 text is empty at t=0ms',
        });
      }
    }
  }

  let bobbleMouthObserved = [];
  if (expectedMouthState) {
    const mlSel = '[data-bobble-microlife="true"][data-character-index="0"]';
    const mlNodes = Array.from(document.querySelectorAll(mlSel));
    for (const el of mlNodes) {
      if (!isEffectivelyVisible(el).vis) continue;
      const st = el.getAttribute('data-mouth-state') || el.getAttribute('data-ml-mouth');
      bobbleMouthObserved.push(st);
      if (st !== expectedMouthState) {
        issues.push({
          code: 'DOM-BOBBLE-MOUTH',
          message: `Bobble character 0 mouth state="${st}", expected "${expectedMouthState}"`,
        });
      }
    }
  }

  if (checkBrows) {
    const browSel = [
      '.bobble-brows path',
      '[data-micro-emotion="brows_raised"] path',
      '[data-micro-emotion="brows_furrowed"] path',
    ].join(', ');
    const heads = Array.from(
      document.querySelectorAll('[data-bobble-head="round_base"], [data-bobble-head="pill_bobble"]')
    );
    for (let hi = 0; hi < heads.length; hi++) {
      const browCount = heads[hi].querySelectorAll(browSel).length;
      if (browCount > 2) {
        issues.push({
          code: 'DOM-BOBBLE-BROWS',
          message: `Bobble head ${hi} has ${browCount} brow paths (> 2 stacking)`,
        });
      }
    }
  }

  if (chromeExpect) {
    if (!isOverlay) {
      if (
        !chromeExpect.showGroundLine
        && document.querySelector('svg.stage-ground, #ground-path, #ground-path-2')
      ) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden ground line still present on base plate',
        });
      }
      if (!chromeExpect.showPropCard && document.querySelector('.prop-stage-card')) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden .prop-stage-card still present on base plate',
        });
      }
      if (!chromeExpect.showFocalHalo && document.querySelector('#focal-halo, .focal-halo')) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden #focal-halo still present on base plate',
        });
      }
    } else {
      if (
        !chromeExpect.showGroundLine
        && document.querySelector('.ov-char-ground, .ov-ground-path-1, .ov-ground-path-2')
      ) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden overlay ground path still present',
        });
      }
      if (
        !chromeExpect.showFocalHalo
        && document.querySelector('#ov-secondary-halo, .ov-secondary-halo')
      ) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden #ov-secondary-halo still present',
        });
      }
      if (
        !chromeExpect.showCalloutPill
        && document.querySelector('#callout-banner, .callout-pill')
      ) {
        issues.push({
          code: 'DOM-STAGE-CHROME',
          message: 'Hidden #callout-banner still present',
        });
      }
    }
  }

  if (expectMicrolifeDisabled) {
    if (typeof window.__SF_APPLY_BOBBLE_MICROLIFE === 'function') {
      issues.push({
        code: 'DOM-MICROLIFE-DISABLED',
        message: 'window.__SF_APPLY_BOBBLE_MICROLIFE must be absent when enable_microlife=false',
      });
    }
    if (document.querySelector('.ov-char-microlife')) {
      issues.push({
        code: 'DOM-MICROLIFE-DISABLED',
        message: '.ov-char-microlife overlay must not be emitted when enable_microlife=false',
      });
    }
    for (const mlEl of document.querySelectorAll('[data-bobble-microlife="true"]')) {
      const mState = mlEl.getAttribute('data-mouth-state');
      const bState = mlEl.getAttribute('data-blink-state');
      if (mState === 'open' || bState === 'closed') {
        issues.push({
          code: 'DOM-MICROLIFE-DISABLED',
          message: 'Bobble character toggled mouth/blink state while enable_microlife=false',
        });
      }
    }
  }

  if (isOverlay && Array.isArray(exitChecks) && exitChecks.length > 0) {
    for (const chk of exitChecks) {
      const el = document.getElementById(chk.id);
      if (!el) {
        issues.push({
          code: 'DOM-EXIT-LIFECYCLE',
          message: `Missing timed overlay element #${chk.id}`,
        });
        continue;
      }
      const op = parseFloat(getComputedStyle(el).opacity || '0');
      if (tMs < chk.offsetMs - 1.0) {
        if (op >= 0.05) {
          issues.push({
            code: 'DOM-EXIT-LIFECYCLE',
            message:
              `#${chk.id} visible early (t=${tMs}ms < ${chk.offsetMs}ms, op=${op.toFixed(2)})`,
          });
        }
      } else if (tMs >= chk.offsetMs + 150.0 && tMs < chk.exitMs - 1.0) {
        if (op < 0.99) {
          issues.push({
            code: 'DOM-EXIT-LIFECYCLE',
            message:
              `#${chk.id} not visible (t=${tMs}ms in [${chk.offsetMs + 150},${chk.exitMs}), `
              + `op=${op.toFixed(2)})`,
          });
        }
      } else if (tMs >= chk.exitMs) {
        if (op >= 0.05) {
          issues.push({
            code: 'DOM-EXIT-LIFECYCLE',
            message: `#${chk.id} visible late (t=${tMs}ms >= ${chk.exitMs}ms, op=${op.toFixed(2)})`,
          });
        }
      }
    }
  }

  // Extract rects for cross-layer composited overlap checks
  const outRects = {
    textBlocks: [],
    speechNotes: [],
    stageEntities: [],
    heads: [],
    ovProps: [],
    stamps: [],
  };
  for (const el of document.querySelectorAll('#callout-banner, .ov-stat, #wbw-title')) {
    if (isEffectivelyVisible(el).vis && (el.textContent || '').trim()) {
      outRects.textBlocks.push({ name: el.id || el.className, rect: rectObj(el) });
    }
  }
  for (const el of document.querySelectorAll('.speech-note')) {
    if (isEffectivelyVisible(el).vis && (el.textContent || '').trim()) {
      outRects.speechNotes.push({ name: el.id || el.className, rect: rectObj(el) });
    }
  }
  for (const el of document.querySelectorAll('.char-stage, .prop-primary, .prop-secondary')) {
    if (isEffectivelyVisible(el).vis) {
      outRects.stageEntities.push({ name: el.className || el.id, rect: rectObj(el) });
    }
  }
  const headSel = (
    '[data-bobble-head="round_base"], [data-bobble-head="pill_bobble"], [data-slot="head"]'
  );
  for (const el of document.querySelectorAll(headSel)) {
    if (isEffectivelyVisible(el).vis) {
      const hName = el.getAttribute('data-bobble-head') || 'head';
      outRects.heads.push({ name: hName, rect: rectObj(el) });
    }
  }
  for (const el of document.querySelectorAll('.ov-prop')) {
    if (isEffectivelyVisible(el).vis) {
      outRects.ovProps.push({ name: el.id || 'ov-prop', rect: rectObj(el) });
    }
  }
  for (const el of document.querySelectorAll('.ov-stamp')) {
    if (isEffectivelyVisible(el).vis) {
      outRects.stamps.push({ name: el.id || 'ov-stamp', rect: rectObj(el) });
    }
  }

  return { issues, hasVisibleText, loadedFonts, bobbleMouthObserved, rects: outRects };
}
"""


def _build_full_canvas_doc(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    speech_dur: float,
) -> str:
    theme = resolve_scene_theme(episode, scene, cfg)
    if scene.layout_template == "section_card":
        return _build_section_card_html(episode, scene, cfg, colors)
    if scene.layout_template == "impact_text":
        return _build_impact_text_html(episode, scene, cfg, colors)
    if scene.layout_template == "rapid_word_flash":
        return _build_rapid_word_flash_html(
            episode, scene, cfg, colors, duration_sec=scene.duration_sec
        )
    if scene.layout_template in STICKY_STRUCTURED_LAYOUTS:
        return build_sticky_layout_html(
            episode,
            scene,
            cfg,
            colors,
            duration_sec=scene.duration_sec,
            speech_duration_sec=speech_dur,
            enable_microlife=theme.enable_microlife,
        )
    if scene.motion_tier == "type_C":
        return _build_type_c_html(
            scene,
            cfg,
            colors,
            episode=episode,
            duration_sec=scene.duration_sec,
            speech_duration_sec=speech_dur,
            enable_microlife=theme.enable_microlife,
        )
    return _build_type_d_html(
        scene, cfg, colors, episode=episode, duration_sec=scene.duration_sec
    )


def _sibling_selectors_for_scene(scene: Scene) -> list[str]:
    if scene.layout_template == "chalkboard_stage":
        return [".chalk-row"]
    if scene.layout_template == "numbered_list_stage":
        return [".list-item"]
    if scene.layout_template == "split_divider_stage":
        return [".split-panel"]
    if scene.layout_template == "flow_diagram_stage":
        return [".flow-node"]
    if scene.layout_template == "hub_spoke_stage":
        return [".spoke-chip, .hub-center"]
    if scene.layout_template == "equation_stage":
        return [".eq-card, .eq-operator"]
    if scene.layout_template == "media_spotlight":
        return [".media-focal, .media-char, .media-side"]
    if scene.motion_tier == "type_D":
        return [".col"]
    return []


def _key_ticks_for_scene(scene: Scene, cfg: ChannelConfig, speech_end_ms: float) -> list[float]:
    peak_raw = compute_representative_timestamp_ms(scene, cfg, beat_mode="peak")
    peak_ms = min(peak_raw, max(500.0, scene.duration_sec * 1000.0 - 100.0))
    dur_ms = max(0.0, scene.duration_sec * 1000.0)
    ticks: list[float] = [0.0, 500.0, peak_ms]
    if speech_end_ms > BOBBLE_MOUTH_CADENCE_MS:
        ticks.append(240.0)
        ticks.append(speech_end_ms + 250.0)
    for ev in scene.incremental_layers:
        if ev.exit_offset_sec is not None:
            ticks.append((ev.offset_sec + ev.exit_offset_sec) * 500.0)
            ticks.append(min(dur_ms, ev.exit_offset_sec * 1000.0 + 150.0))
    for note in scene.speech_notes:
        if note.exit_offset_sec is not None:
            ticks.append((note.offset_sec + note.exit_offset_sec) * 500.0)
            ticks.append(min(dur_ms, note.exit_offset_sec * 1000.0 + 150.0))
    # Deduplicate preserving ascending order
    return sorted({round(t, 2) for t in ticks if t >= 0.0})


def _build_overlay_exit_checks(scene: Scene, show_callout_pill: bool) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for idx, ev in enumerate(scene.incremental_layers):
        if ev.exit_offset_sec is None:
            continue
        dom_id: str | None = None
        if ev.layer_type == "prop_add":
            dom_id = f"ov-prop-{idx}"
        elif ev.layer_type == "stamp":
            dom_id = f"ov-stamp-{idx}"
        elif ev.layer_type == "speech_note":
            if ev.label and ev.label.strip():
                dom_id = f"ov-note-{idx}"
        elif ev.layer_type == "icon":
            dom_id = f"ov-stat-{idx}"
        elif ev.layer_type == "arrow_rough":
            dom_id = f"ov-arrow-{idx}-shaft"
        elif ev.layer_type == "pose_expression_change":
            if pose_swap_feasible(scene, ev):
                dom_id = f"ov-char-{idx}"
        elif show_callout_pill:
            continue
        if dom_id is not None:
            off_ms = max(0.0, float(ev.offset_sec) * 1000.0)
            checks.append(
                {
                    "id": dom_id,
                    "offsetMs": off_ms,
                    "exitMs": max(off_ms, float(ev.exit_offset_sec) * 1000.0),
                }
            )
    for n_idx, note in enumerate(scene.speech_notes):
        if note.text.strip() and note.exit_offset_sec is not None:
            off_ms = max(0.0, float(note.offset_sec) * 1000.0)
            checks.append(
                {
                    "id": f"ov-snote-{n_idx}",
                    "offsetMs": off_ms,
                    "exitMs": max(off_ms, float(note.exit_offset_sec) * 1000.0),
                }
            )
    return checks


def _audit_single_scene(
    browser: Any,
    renderer: PlaywrightStageRenderer,
    tmp_dir: Path,
    label: str,
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
) -> list[DomAuditViolation]:
    violations: list[DomAuditViolation] = []
    colors = resolve_palette_colors(episode, cfg)
    theme = resolve_scene_theme(episode, scene, cfg)
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(cfg.width * sl.safe_margin_pct / 100.0))
    safe_y = int(round(cfg.height * sl.safe_margin_pct / 100.0))
    subtitle_safe_bottom = int(round(cfg.height * _SUBTITLE_SAFE_BOTTOM_RATIO))
    if scene.layout_template == "rapid_word_flash":
        subtitle_safe_bottom = int(round(cfg.height * 0.90))

    white_rgb = _hex_to_rgb_tuple(colors["clean_white"])
    paper_rgb = _hex_to_rgb_tuple(colors["bg"])
    navy_rgb = _hex_to_rgb_tuple(colors["thumb_navy"])
    night_rgb = _hex_to_rgb_tuple(colors["night"])
    expected_white_css = _rgb_css(white_rgb)

    pose = _resolve_pose(scene)
    variant = resolve_layout_variant(scene, pose)
    slots = compute_stage_slots(
        cfg.width,
        cfg.height,
        variant,
        character_count=max(1, len(scene.character_cast) or len(scene.characters_in_scene)),
    )
    end_zone = slots["end_screen_zone"]
    is_thumb_mirror = variant == "thumbnail_mirror" and not is_media_clean_white_opening(
        episode, scene, cfg
    )
    is_clean_white = theme.canvas_style == "clean_white"
    is_night = scene.motion_tier == "type_B" and not is_clean_white
    surface_rgb = list(white_rgb if is_clean_white else paper_rgb)

    speech_dur = scene.duration_sec if scene.narration.strip() else 0.0
    speech_end_ms = speech_dur * 1000.0
    ticks = _key_ticks_for_scene(scene, cfg, speech_end_ms)
    expect_bobble_mouth = (
        theme.enable_microlife
        and renderer._count_live_bobble_characters(episode, scene) > 0
        and speech_end_ms > BOBBLE_MOUTH_CADENCE_MS
    )
    is_full_canvas = (
        scene.layout_template in FULL_CANVAS_LAYOUTS
        or scene.motion_tier in {"type_C", "type_D"}
    )
    sibling_selectors = _sibling_selectors_for_scene(scene)
    has_delayed_prop_add = any(
        ev.layer_type == "prop_add" and ev.offset_sec > 0.5 for ev in scene.incremental_layers
    )
    is_single_prop_base = (
        not is_full_canvas
        and is_clean_white
        and len(scene.prop_ids) == 1
        and (not scene.incremental_layers or has_delayed_prop_add)
    )
    chrome_expect = {
        "showGroundLine": theme.show_ground_line,
        "showPropCard": theme.show_prop_card,
        "showFocalHalo": theme.show_focal_halo,
        "showCalloutPill": theme.show_callout_pill,
    }
    overlay_exit_checks = _build_overlay_exit_checks(scene, theme.show_callout_pill)

    base_ctx_args = {
        "expectedWhiteRgb": expected_white_css,
        "isThumbMirror": is_thumb_mirror,
        "thumbNavyRgb": list(navy_rgb),
        "surfaceRgb": surface_rgb,
        "isNight": is_night,
        "nightRgb": list(night_rgb),
        "isRoundedExpected": theme.font_style == "rounded",
        "safeX": safe_x,
        "safeY": safe_y,
        "subtitleSafeBottom": subtitle_safe_bottom,
        "endScreenZone": end_zone,
        "siblingSelectors": sibling_selectors,
        "checkBrows": True,
        "chromeExpect": chrome_expect,
        "expectMicrolifeDisabled": not theme.enable_microlife,
    }

    slug_safe = label.replace("/", "_").replace(":", "_")
    if is_full_canvas:
        doc = _build_full_canvas_doc(episode, scene, cfg, colors, speech_dur)
        ctx, page = renderer._new_page(browser, cfg.width, cfg.height)
        try:
            renderer._load_html(page, tmp_dir / f"{slug_safe}_full.html", doc)
            mouth_seen: dict[float, list[str | None]] = {}
            for t_ms in ticks:
                page.evaluate(f"window.__SF_STEP_TO({t_ms:.4f})")
                exp_mouth: str | None = None
                if expect_bobble_mouth and t_ms == 240.0:
                    exp_mouth = "open"
                elif expect_bobble_mouth and t_ms > speech_end_ms:
                    exp_mouth = "closed"
                res = page.evaluate(
                    _DOM_INSPECT_JS,
                    {
                        **base_ctx_args,
                        "checkSurface": is_clean_white,
                        "checkSafeBounds": t_ms > 0.0
                        or scene.layout_template == "rapid_word_flash",
                        "checkHaloCenter": False,
                        "checkRwfFrame0": scene.layout_template == "rapid_word_flash"
                        and t_ms == 0.0,
                        "expectedMouthState": exp_mouth,
                        "isOverlay": False,
                        "isEntranceTick": t_ms < 1000.0,
                        "tMs": t_ms,
                        "exitChecks": [],
                    },
                )
                if exp_mouth is not None:
                    mouth_seen[t_ms] = res["bobbleMouthObserved"]
                for iss in res["issues"]:
                    violations.append(
                        DomAuditViolation(iss["code"], label, t_ms, "full", iss["message"])
                    )
            if expect_bobble_mouth and not mouth_seen.get(240.0):
                violations.append(
                    DomAuditViolation(
                        "DOM-BOBBLE-MOUTH",
                        label,
                        240.0,
                        "full",
                        "No live bobble microlife element found at speech tick t=240ms",
                    )
                )
        finally:
            ctx.close()
        return violations

    # Stage scene: inspect composited base + overlay pages inside one browser context
    base_doc = _build_base_plate_html(
        episode,
        scene,
        cfg,
        colors,
        speech_duration_sec=speech_dur,
        enable_microlife=theme.enable_microlife,
    )
    ov_doc = _build_overlay_html(
        episode,
        scene,
        cfg,
        colors,
        duration_sec=scene.duration_sec,
        speech_duration_sec=speech_dur,
        enable_microlife=theme.enable_microlife,
    )
    ctx, base_page = renderer._new_page(browser, cfg.width, cfg.height)
    try:
        ov_page = ctx.new_page()
        ov_page.add_init_script(VIRTUAL_CLOCK_INIT_JS)
        renderer._load_html(base_page, tmp_dir / f"{slug_safe}_base.html", base_doc)
        renderer._load_html(ov_page, tmp_dir / f"{slug_safe}_ov.html", ov_doc)

        mouth_open_seen = False
        mouth_closed_seen = False
        for t_ms in ticks:
            base_page.evaluate(f"window.__SF_STEP_TO({t_ms:.4f})")
            ov_page.evaluate(f"window.__SF_STEP_TO({t_ms:.4f})")

            base_exp_mouth: str | None = None
            ov_exp_mouth: str | None = None
            if expect_bobble_mouth and t_ms == 240.0:
                base_exp_mouth = "open"
                ov_exp_mouth = "open"
            elif expect_bobble_mouth and t_ms > speech_end_ms:
                base_exp_mouth = "closed"
                ov_exp_mouth = "closed"

            b_res = base_page.evaluate(
                _DOM_INSPECT_JS,
                {
                    **base_ctx_args,
                    "checkSurface": is_clean_white,
                    "checkSafeBounds": False,
                    "checkHaloCenter": (
                        is_single_prop_base and theme.show_focal_halo and t_ms == 500.0
                    ),
                    "checkRwfFrame0": False,
                    "expectedMouthState": base_exp_mouth,
                    "isOverlay": False,
                    "isEntranceTick": t_ms < 1000.0,
                    "tMs": t_ms,
                    "exitChecks": [],
                },
            )
            o_res = ov_page.evaluate(
                _DOM_INSPECT_JS,
                {
                    **base_ctx_args,
                    "checkSurface": False,
                    "checkSafeBounds": True,
                    "checkHaloCenter": False,
                    "checkRwfFrame0": False,
                    "expectedMouthState": ov_exp_mouth,
                    "isOverlay": True,
                    "isEntranceTick": t_ms < 1000.0,
                    "tMs": t_ms,
                    "exitChecks": overlay_exit_checks,
                },
            )
            if t_ms == 240.0 and (
                "open" in b_res["bobbleMouthObserved"] or "open" in o_res["bobbleMouthObserved"]
            ):
                mouth_open_seen = True
            if t_ms > speech_end_ms and (
                "closed" in b_res["bobbleMouthObserved"] or "closed" in o_res["bobbleMouthObserved"]
            ):
                mouth_closed_seen = True

            for iss in b_res["issues"]:
                violations.append(
                    DomAuditViolation(iss["code"], label, t_ms, "base", iss["message"])
                )
            for iss in o_res["issues"]:
                violations.append(
                    DomAuditViolation(iss["code"], label, t_ms, "overlay", iss["message"])
                )

            # Composited pairwise overlap checks across base + overlay rects
            b_rects = b_res["rects"]
            o_rects = o_res["rects"]
            all_text = [*o_rects["textBlocks"], *o_rects["speechNotes"]]
            for i in range(len(all_text)):
                for j in range(i + 1, len(all_text)):
                    if _rects_overlap_px(all_text[i]["rect"], all_text[j]["rect"]):
                        ox, oy = _overlap_dims(all_text[i]["rect"], all_text[j]["rect"])
                        violations.append(
                            DomAuditViolation(
                                "DOM-OVERLAP",
                                label,
                                t_ms,
                                "composited",
                                f"{all_text[i]['name']} overlaps {all_text[j]['name']} "
                                f"by {ox}x{oy}px",
                            )
                        )

            all_props = [
                *(e for e in b_rects["stageEntities"] if "prop" in e["name"]),
                *o_rects["ovProps"],
            ]
            for tb in o_rects["textBlocks"]:
                for ent in [*b_rects["stageEntities"], *o_rects["ovProps"]]:
                    if _rects_overlap_px(tb["rect"], ent["rect"]):
                        ox, oy = _overlap_dims(tb["rect"], ent["rect"])
                        violations.append(
                            DomAuditViolation(
                                "DOM-OVERLAP",
                                label,
                                t_ms,
                                "composited",
                                f"{tb['name']} overlaps {ent['name']} by {ox}x{oy}px",
                            )
                        )
            for sn in o_rects["speechNotes"]:
                for ent in [*all_props, *b_rects["heads"]]:
                    if _rects_overlap_px(sn["rect"], ent["rect"]):
                        ox, oy = _overlap_dims(sn["rect"], ent["rect"])
                        violations.append(
                            DomAuditViolation(
                                "DOM-OVERLAP",
                                label,
                                t_ms,
                                "composited",
                                f"{sn['name']} overlaps {ent['name']} by {ox}x{oy}px",
                            )
                        )

            if end_zone is not None:
                ez = {
                    "left": float(end_zone["x"]),
                    "top": float(end_zone["y"]),
                    "right": float(end_zone["x"] + end_zone["w"]),
                    "bottom": float(end_zone["y"] + end_zone["h"]),
                }
                for ent in [*b_rects["stageEntities"], *o_rects["ovProps"], *o_rects["stamps"]]:
                    if _rects_overlap_px(ent["rect"], ez):
                        ox, oy = _overlap_dims(ent["rect"], ez)
                        violations.append(
                            DomAuditViolation(
                                "DOM-SAFE-ZONE",
                                label,
                                t_ms,
                                "composited",
                                f"{ent['name']} enters end_screen_zone by {ox}x{oy}px",
                            )
                        )

        if expect_bobble_mouth and not (mouth_open_seen and mouth_closed_seen):
            violations.append(
                DomAuditViolation(
                    "DOM-BOBBLE-MOUTH",
                    label,
                    speech_end_ms,
                    "composited",
                    f"Bobble mouth did not toggle open->closed (open_seen={mouth_open_seen}, "
                    f"closed_seen={mouth_closed_seen})",
                )
            )
    finally:
        ctx.close()
    return violations


def run_dom_audit(
    entries: Sequence[tuple[str, EpisodeScript, Scene]],
    cfg: ChannelConfig,
) -> list[DomAuditViolation]:
    """Run headless Chromium DOM audit across entries reusing ONE browser instance."""
    renderer = PlaywrightStageRenderer(cfg)
    all_violations: list[DomAuditViolation] = []
    with tempfile.TemporaryDirectory(prefix="sf_dom_audit_") as tmp_str:
        tmp_dir = Path(tmp_str)
        with launch_stage_browser(cfg) as browser:
            for label, episode, scene in entries:
                all_violations.extend(
                    _audit_single_scene(browser, renderer, tmp_dir, label, episode, scene, cfg)
                )
    return all_violations


def _resolve_episode_script_path(target: Path) -> Path:
    if target.is_file() and target.name == "script.json":
        return target
    return target / "script.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Layer-2 headless Chromium DOM auditor for story_factory scenes and layout archetypes. "
            "Imports Playwright lazily so pure-Python environments can run --help cleanly."
        )
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--matrix",
        action="store_true",
        help="Audit the in-memory synthetic layout matrix covering all active engine archetypes.",
    )
    target.add_argument(
        "--episode",
        type=Path,
        default=None,
        help="Path to an episode directory or script.json file.",
    )
    parser.add_argument(
        "--scenes",
        type=str,
        default=None,
        help="Optional scene selector (e.g. '1,2,4-6') when auditing --episode.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root override.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON report instead of plain text.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Suppress non-error chatter; print only violations (if any) and final summary line.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    start_path = args.repo_root or (args.episode if args.episode is not None else Path.cwd())
    root = (args.repo_root or find_repo_root(start_path)).resolve()

    try:
        cfg = load_channel_config(repo_root=root)
        if args.matrix:
            mode = "matrix"
            entries = build_synthetic_matrix(cfg)
        else:
            mode = "episode"
            ep_path = (
                args.episode if args.episode.is_absolute() else (Path.cwd() / args.episode)
            ).resolve()
            script_path = _resolve_episode_script_path(ep_path)
            episode = load_episode_script(script_path, repo_root=root)
            selected = parse_scene_selection(args.scenes, len(episode.scenes))
            chosen = [
                s for s in episode.scenes if selected is None or s.scene_number in selected
            ]
            entries = [
                (
                    f"{episode.episode_id}:scene_{s.scene_number}"
                    f"({s.layout_template or s.motion_tier})",
                    episode,
                    s,
                )
                for s in chosen
            ]
    except (ConfigValidationError, ValueError) as exc:
        print(f"FAIL [DOM-CONFIG] {exc}", file=sys.stderr)
        return 1

    violations = run_dom_audit(entries, cfg)
    if args.json:
        payload = {
            "mode": mode,
            "audited_scenes": len(entries),
            "violation_count": len(violations),
            "violations": [v.to_dict() for v in violations],
        }
        print(json.dumps(payload, indent=2))
        return 1 if violations else 0

    if args.summary:
        if violations:
            for v in violations:
                print(f"FAIL {v.format()}", file=sys.stderr)
            print(
                f"DOM audit FAILED ({mode}, {len(entries)} scene(s), "
                f"{len(violations)} violation(s)).",
                file=sys.stderr,
            )
            return 1
        print(f"DOM audit PASSED ({mode}, {len(entries)} scene(s), 0 violations).")
        return 0

    if violations:
        for v in violations:
            print(f"FAIL {v.format()}", file=sys.stderr)
        print(
            f"DOM audit FAILED ({mode}, {len(entries)} scene(s), {len(violations)} violation(s)).",
            file=sys.stderr,
        )
        return 1

    print(f"DOM audit PASSED ({mode}, {len(entries)} scene(s), 0 violations).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
