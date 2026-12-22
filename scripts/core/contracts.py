"""Typed data contracts for story_factory configs, episode scripts, TTS, and manifests."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigValidationError(ValueError):
    """Raised when a JSON configuration or episode script fails schema validation."""

    def __init__(self, path: Path, errors: list[str]) -> None:
        self.path = path
        self.errors = errors
        summary = "; ".join(errors[:5])
        if len(errors) > 5:
            summary += f" (+{len(errors) - 5} more)"
        super().__init__(f"Schema validation failed for {path}: {summary}")


@dataclass(frozen=True)
class NamingConvention:
    episode_id_pattern: str
    episode_dir_pattern: str
    smoke_fixture_dir: str
    purge_glob: str


@dataclass(frozen=True)
class TargetRuntime:
    min_midroll_seconds: int
    ideal_min_seconds: int
    ideal_max_seconds: int


@dataclass(frozen=True)
class ComplianceFirewall:
    framing: str
    allow_ai_financial_advisor_persona: bool
    allow_personalized_financial_advice: bool
    allow_individual_stock_picks: bool
    allow_wealth_management_directives: bool
    require_non_advisory_disclaimer: bool
    require_country_and_year_stamp_on_rules: bool
    paid_promo_checkbox_required_if_sponsored: bool
    not_made_for_kids: bool
    studio_ai_use_default: str
    about_section_methodology_required: bool
    ypp_2027_maintenance_min_longform_per_90d: int
    dedicated_isolated_adsense_2fa: bool


@dataclass(frozen=True)
class DataBanks:
    study_bank_index: str
    topic_roadmap_defaults: str


@dataclass(frozen=True)
class MLARollout:
    manual_review_before_publish: bool
    english_baseline_min_uploads: int
    wave_1_expressive: tuple[str, ...]
    wave_2_expressive: tuple[str, ...]
    wave_3_custom_mla: tuple[str, ...]
    hold_conditional: tuple[str, ...]
    retention_30d_drop_threshold_pct: float


@dataclass(frozen=True)
class ChannelProfile:
    schema_version: str
    channel_name: str
    niche_slug: str
    format: str
    aspect_ratio: str
    optional_vertical_shorts_module: str
    language_level: str
    original_language: str
    target_geos: tuple[str, ...]
    naming_convention: NamingConvention
    target_runtime: TargetRuntime
    compliance_firewall: ComplianceFirewall
    data_banks: DataBanks
    mla_rollout: MLARollout

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ChannelProfile:
        nc = data["naming_convention"]
        tr = data["target_runtime"]
        cf = data["compliance_firewall"]
        db = data["data_banks"]
        mla = data["mla_rollout"]
        return cls(
            schema_version=data["schema_version"],
            channel_name=data["channel_name"],
            niche_slug=data["niche_slug"],
            format=data["format"],
            aspect_ratio=data["aspect_ratio"],
            optional_vertical_shorts_module=data["optional_vertical_shorts_module"],
            language_level=data["language_level"],
            original_language=data["original_language"],
            target_geos=tuple(data["target_geos"]),
            naming_convention=NamingConvention(
                episode_id_pattern=nc["episode_id_pattern"],
                episode_dir_pattern=nc["episode_dir_pattern"],
                smoke_fixture_dir=nc["smoke_fixture_dir"],
                purge_glob=nc["purge_glob"],
            ),
            target_runtime=TargetRuntime(
                min_midroll_seconds=int(tr["min_midroll_seconds"]),
                ideal_min_seconds=int(tr["ideal_min_seconds"]),
                ideal_max_seconds=int(tr["ideal_max_seconds"]),
            ),
            compliance_firewall=ComplianceFirewall(
                framing=cf["framing"],
                allow_ai_financial_advisor_persona=bool(cf["allow_ai_financial_advisor_persona"]),
                allow_personalized_financial_advice=bool(cf["allow_personalized_financial_advice"]),
                allow_individual_stock_picks=bool(cf["allow_individual_stock_picks"]),
                allow_wealth_management_directives=bool(cf["allow_wealth_management_directives"]),
                require_non_advisory_disclaimer=bool(cf["require_non_advisory_disclaimer"]),
                require_country_and_year_stamp_on_rules=bool(
                    cf["require_country_and_year_stamp_on_rules"]
                ),
                paid_promo_checkbox_required_if_sponsored=bool(
                    cf["paid_promo_checkbox_required_if_sponsored"]
                ),
                not_made_for_kids=bool(cf["not_made_for_kids"]),
                studio_ai_use_default=cf["studio_ai_use_default"],
                about_section_methodology_required=bool(cf["about_section_methodology_required"]),
                ypp_2027_maintenance_min_longform_per_90d=int(
                    cf["ypp_2027_maintenance_min_longform_per_90d"]
                ),
                dedicated_isolated_adsense_2fa=bool(cf["dedicated_isolated_adsense_2fa"]),
            ),
            data_banks=DataBanks(
                study_bank_index=db["study_bank_index"],
                topic_roadmap_defaults=db["topic_roadmap_defaults"],
            ),
            mla_rollout=MLARollout(
                manual_review_before_publish=bool(mla["manual_review_before_publish"]),
                english_baseline_min_uploads=int(mla["english_baseline_min_uploads"]),
                wave_1_expressive=tuple(mla["wave_1_expressive"]),
                wave_2_expressive=tuple(mla["wave_2_expressive"]),
                wave_3_custom_mla=tuple(mla["wave_3_custom_mla"]),
                hold_conditional=tuple(mla["hold_conditional"]),
                retention_30d_drop_threshold_pct=float(mla["retention_30d_drop_threshold_pct"]),
            ),
        )


@dataclass(frozen=True)
class CanvasConfig:
    width: int
    height: int
    aspect_ratio: str
    fps: int
    min_fps_exclusive: int
    pixel_format: str


@dataclass(frozen=True)
class EncodingConfig:
    nvenc_codec: str
    nvenc_preset: str
    nvenc_rc: str
    nvenc_cq: int
    cpu_fallback_codec: str
    cpu_fallback_crf: int
    cpu_fallback_preset: str
    movflags: str
    alpha_overlay_format: str


@dataclass(frozen=True)
class PlaywrightConfig:
    channel: str
    launch_args: tuple[str, ...]
    omit_background: bool
    virtual_clock_step_ms: float
    rough_js_seed: int
    allow_line_boil_wobble: bool
    allowed_js_libs: tuple[str, ...]


@dataclass(frozen=True)
class TypographyConfig:
    primary_font: str
    callout_weight: int
    stroke_width_px: float
    callout_size_px: int
    stat_size_px: int
    chart_label_size_px: int
    thumb_title_max_px: int
    thumb_title_min_px: int
    rounded_font: str = (
        '"Fredoka", "Nunito", "Quicksand", "Inter", '
        '"DejaVu Sans", "Liberation Sans", sans-serif'
    )


@dataclass(frozen=True)
class StageLayoutConfig:
    safe_margin_pct: float
    ground_line_y_pct: float
    rough_bowing: float
    rough_roughness: float
    show_debug_metadata: bool
    canvas_surface: str = "paper"
    use_rounded_font: bool = False


@dataclass(frozen=True)
class StickyAcademyLayering:
    allow_static_backgrounds: bool
    intro_micro_update_interval_sec: tuple[float, float]
    body_micro_update_interval_sec: tuple[float, float]
    min_visual_activity_pct: float


@dataclass(frozen=True)
class CharactersConfig:
    core_recurring_min: int
    core_recurring_max: int
    max_per_scene: int
    distinct_visual_traits_per_character: int
    posture_over_facial_detail: bool
    style: str = "stick"


@dataclass(frozen=True)
class MotionTiersConfig:
    type_A_share_pct: float
    type_A_max_frame_highlight_pct: float
    type_B_share_pct: float
    type_B_interpolation: str
    type_B_min_scene_gap: int
    type_C_share_pct: float
    type_C_min_scene_gap: int
    type_C_min_hold_sec: float
    type_D_share_pct: float
    type_D_max_per_episode: int
    type_D_target_per_episode: int
    type_D_min_scene_gap: int
    consecutive_same_heavy_type: int


@dataclass(frozen=True)
class ThumbnailTextStyle:
    font_family: str
    weight: str
    fill: str
    outline: str
    outline_thick: bool
    drop_shadow: bool


@dataclass(frozen=True)
class ThumbnailsConfig:
    width: int
    height: int
    min_legibility_check_px: tuple[int, int]
    required_variants: tuple[str, ...]
    max_words: int
    allow_title_duplication: bool
    max_visual_elements: int
    target_negative_space_pct: float
    bottom_right_empty: bool
    required_spatial_zones: tuple[str, ...]
    max_background_contextual_symbols: int
    text_style: ThumbnailTextStyle
    post_polish_engine: str


@dataclass(frozen=True)
class EndScreenConfig:
    max_clickable_elements: int
    uncluttered_safe_zone: bool


@dataclass(frozen=True)
class VisualStyle:
    schema_version: str
    canvas: CanvasConfig
    encoding: EncodingConfig
    playwright: PlaywrightConfig
    palette_tokens: dict[str, str]
    typography: TypographyConfig
    stage_layout: StageLayoutConfig
    sticky_academy_layering: StickyAcademyLayering
    characters: CharactersConfig
    motion_tiers: MotionTiersConfig
    thumbnails: ThumbnailsConfig
    end_screen: EndScreenConfig

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VisualStyle:
        c = data["canvas"]
        e = data["encoding"]
        pw = data["playwright"]
        t = data["typography"]
        sl = data["stage_layout"]
        sa = data["sticky_academy_layering"]
        ch = data["characters"]
        mt = data["motion_tiers"]
        th = data["thumbnails"]
        ts = th["text_style"]
        es = data["end_screen"]
        return cls(
            schema_version=data["schema_version"],
            canvas=CanvasConfig(
                width=int(c["width"]),
                height=int(c["height"]),
                aspect_ratio=c["aspect_ratio"],
                fps=int(c["fps"]),
                min_fps_exclusive=int(c["min_fps_exclusive"]),
                pixel_format=c["pixel_format"],
            ),
            encoding=EncodingConfig(
                nvenc_codec=e["nvenc_codec"],
                nvenc_preset=e["nvenc_preset"],
                nvenc_rc=e["nvenc_rc"],
                nvenc_cq=int(e["nvenc_cq"]),
                cpu_fallback_codec=e["cpu_fallback_codec"],
                cpu_fallback_crf=int(e["cpu_fallback_crf"]),
                cpu_fallback_preset=e["cpu_fallback_preset"],
                movflags=e["movflags"],
                alpha_overlay_format=e["alpha_overlay_format"],
            ),
            playwright=PlaywrightConfig(
                channel=pw["channel"],
                launch_args=tuple(pw["launch_args"]),
                omit_background=bool(pw["omit_background"]),
                virtual_clock_step_ms=float(pw["virtual_clock_step_ms"]),
                rough_js_seed=int(pw["rough_js_seed"]),
                allow_line_boil_wobble=bool(pw["allow_line_boil_wobble"]),
                allowed_js_libs=tuple(pw["allowed_js_libs"]),
            ),
            palette_tokens=dict(data["palette_tokens"]),
            typography=TypographyConfig(
                primary_font=t["primary_font"],
                callout_weight=int(t["callout_weight"]),
                stroke_width_px=float(t["stroke_width_px"]),
                callout_size_px=int(t["callout_size_px"]),
                stat_size_px=int(t["stat_size_px"]),
                chart_label_size_px=int(t["chart_label_size_px"]),
                thumb_title_max_px=int(t["thumb_title_max_px"]),
                thumb_title_min_px=int(t["thumb_title_min_px"]),
                rounded_font=str(
                    t.get(
                        "rounded_font",
                        '"Fredoka", "Nunito", "Quicksand", "Inter", '
                        '"DejaVu Sans", "Liberation Sans", sans-serif',
                    )
                ),
            ),
            stage_layout=StageLayoutConfig(
                safe_margin_pct=float(sl["safe_margin_pct"]),
                ground_line_y_pct=float(sl["ground_line_y_pct"]),
                rough_bowing=float(sl["rough_bowing"]),
                rough_roughness=float(sl["rough_roughness"]),
                show_debug_metadata=bool(sl["show_debug_metadata"]),
                canvas_surface=str(sl.get("canvas_surface", "paper")),
                use_rounded_font=bool(sl.get("use_rounded_font", False)),
            ),
            sticky_academy_layering=StickyAcademyLayering(
                allow_static_backgrounds=bool(sa["allow_static_backgrounds"]),
                intro_micro_update_interval_sec=(
                    float(sa["intro_micro_update_interval_sec"][0]),
                    float(sa["intro_micro_update_interval_sec"][1]),
                ),
                body_micro_update_interval_sec=(
                    float(sa["body_micro_update_interval_sec"][0]),
                    float(sa["body_micro_update_interval_sec"][1]),
                ),
                min_visual_activity_pct=float(sa["min_visual_activity_pct"]),
            ),
            characters=CharactersConfig(
                core_recurring_min=int(ch["core_recurring_min"]),
                core_recurring_max=int(ch["core_recurring_max"]),
                max_per_scene=int(ch["max_per_scene"]),
                distinct_visual_traits_per_character=int(
                    ch["distinct_visual_traits_per_character"]
                ),
                posture_over_facial_detail=bool(ch["posture_over_facial_detail"]),
                style=str(ch.get("style", "stick")),
            ),
            motion_tiers=MotionTiersConfig(
                type_A_share_pct=float(mt["type_A_share_pct"]),
                type_A_max_frame_highlight_pct=float(mt["type_A_max_frame_highlight_pct"]),
                type_B_share_pct=float(mt["type_B_share_pct"]),
                type_B_interpolation=mt["type_B_interpolation"],
                type_B_min_scene_gap=int(mt["type_B_min_scene_gap"]),
                type_C_share_pct=float(mt["type_C_share_pct"]),
                type_C_min_scene_gap=int(mt["type_C_min_scene_gap"]),
                type_C_min_hold_sec=float(mt["type_C_min_hold_sec"]),
                type_D_share_pct=float(mt["type_D_share_pct"]),
                type_D_max_per_episode=int(mt["type_D_max_per_episode"]),
                type_D_target_per_episode=int(mt["type_D_target_per_episode"]),
                type_D_min_scene_gap=int(mt["type_D_min_scene_gap"]),
                consecutive_same_heavy_type=int(mt["consecutive_same_heavy_type"]),
            ),
            thumbnails=ThumbnailsConfig(
                width=int(th["width"]),
                height=int(th["height"]),
                min_legibility_check_px=(
                    int(th["min_legibility_check_px"][0]),
                    int(th["min_legibility_check_px"][1]),
                ),
                required_variants=tuple(th["required_variants"]),
                max_words=int(th["max_words"]),
                allow_title_duplication=bool(th["allow_title_duplication"]),
                max_visual_elements=int(th["max_visual_elements"]),
                target_negative_space_pct=float(th["target_negative_space_pct"]),
                bottom_right_empty=bool(th["bottom_right_empty"]),
                required_spatial_zones=tuple(th["required_spatial_zones"]),
                max_background_contextual_symbols=int(th["max_background_contextual_symbols"]),
                text_style=ThumbnailTextStyle(
                    font_family=ts["font_family"],
                    weight=ts["weight"],
                    fill=ts["fill"],
                    outline=ts["outline"],
                    outline_thick=bool(ts["outline_thick"]),
                    drop_shadow=bool(ts["drop_shadow"]),
                ),
                post_polish_engine=th["post_polish_engine"],
            ),
            end_screen=EndScreenConfig(
                max_clickable_elements=int(es["max_clickable_elements"]),
                uncluttered_safe_zone=bool(es["uncluttered_safe_zone"]),
            ),
        )


@dataclass(frozen=True)
class WatermarkPolicy:
    provider: str
    preserve_perth_watermark: bool
    allow_watermark_stripping: bool


@dataclass(frozen=True)
class AudioLayering:
    allow_transition_sfx: bool
    allow_pop_thud_sfx: bool
    bgm_mode: str
    bgm_default_enabled: bool
    bgm_require_zero_content_id_risk: bool


@dataclass(frozen=True)
class MasteringConfig:
    method: str
    target_lufs: float
    max_true_peak_dbtp: float
    lra: float
    sample_rate_hz: int
    scene_audio_tail_pad_sec: float


@dataclass(frozen=True)
class SubtitlesConfig:
    burned_in_full_subtitles_longform: bool
    kinetic_callout_max_words: int
    external_soft_subtitle_formats: tuple[str, ...]


@dataclass(frozen=True)
class VoiceProfile:
    schema_version: str
    production_engine: str
    license: str
    voice_type: str
    allow_real_person_voice_cloning: bool
    custom_mla_engine: str
    ci_smoke_engine: str
    worker_num_threads: int
    modulate_emotional_prosody: bool
    watermark_policy: WatermarkPolicy
    audio_layering: AudioLayering
    mastering: MasteringConfig
    subtitles: SubtitlesConfig

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VoiceProfile:
        wp = data["watermark_policy"]
        al = data["audio_layering"]
        ms = data["mastering"]
        sub = data["subtitles"]
        return cls(
            schema_version=data["schema_version"],
            production_engine=data["production_engine"],
            license=data["license"],
            voice_type=data["voice_type"],
            allow_real_person_voice_cloning=bool(data["allow_real_person_voice_cloning"]),
            custom_mla_engine=data["custom_mla_engine"],
            ci_smoke_engine=data["ci_smoke_engine"],
            worker_num_threads=int(data["worker_num_threads"]),
            modulate_emotional_prosody=bool(data["modulate_emotional_prosody"]),
            watermark_policy=WatermarkPolicy(
                provider=wp["provider"],
                preserve_perth_watermark=bool(wp["preserve_perth_watermark"]),
                allow_watermark_stripping=bool(wp["allow_watermark_stripping"]),
            ),
            audio_layering=AudioLayering(
                allow_transition_sfx=bool(al["allow_transition_sfx"]),
                allow_pop_thud_sfx=bool(al["allow_pop_thud_sfx"]),
                bgm_mode=al["bgm_mode"],
                bgm_default_enabled=bool(al["bgm_default_enabled"]),
                bgm_require_zero_content_id_risk=bool(al["bgm_require_zero_content_id_risk"]),
            ),
            mastering=MasteringConfig(
                method=ms["method"],
                target_lufs=float(ms["target_lufs"]),
                max_true_peak_dbtp=float(ms["max_true_peak_dbtp"]),
                lra=float(ms["lra"]),
                sample_rate_hz=int(ms["sample_rate_hz"]),
                scene_audio_tail_pad_sec=float(ms["scene_audio_tail_pad_sec"]),
            ),
            subtitles=SubtitlesConfig(
                burned_in_full_subtitles_longform=bool(sub["burned_in_full_subtitles_longform"]),
                kinetic_callout_max_words=int(sub["kinetic_callout_max_words"]),
                external_soft_subtitle_formats=tuple(sub["external_soft_subtitle_formats"]),
            ),
        )


@dataclass(frozen=True)
class RuntimeConfig:
    hard_min_seconds: int
    ideal_min_seconds: int
    ideal_max_seconds: int


@dataclass(frozen=True)
class NarrationConfig:
    wpm_min: int
    wpm_max: int
    breathing_space_spoken_density: float
    max_ideas_per_sentence: int
    central_questions_per_video: int


@dataclass(frozen=True)
class IntroConfig:
    target_min_seconds: int
    target_max_seconds: int
    auto_fail_over_seconds: int
    target_min_words: int
    target_max_words: int
    title_thumb_mirror_window_seconds: int
    input_bias_window_seconds: tuple[int, int]
    cold_viewer_context_max_sentences: int
    primary_hook_archetypes_per_episode: int
    max_doac_levers: int
    allow_logo_or_sting_in_first_30s: bool
    allow_subscribe_cta_in_first_60s: bool


@dataclass(frozen=True)
class VisualUpdatesConfig:
    intro_0_20s_interval_seconds: tuple[float, float]
    body_interval_seconds: tuple[float, float]
    min_visual_activity_pct: float
    audio_first_visual_lead: bool


@dataclass(frozen=True)
class BodyStructureConfig:
    narrative_arc: str
    allow_selective_recap: bool
    attention_reset_interval_seconds: tuple[int, int]
    midpoint_refresh_pct: int
    silent_section_pause_seconds: float
    ad_pause_opening_safe_zone_seconds: tuple[int, int]
    ad_pause_outro_cutoff_pct: int
    optional_midroll_cta_seconds: tuple[int, int]


@dataclass(frozen=True)
class Act3AndOutroConfig:
    required_beats: tuple[str, ...]
    practical_shift_seconds: int
    allow_checklist_ending: bool
    end_screen_bridge_seconds: tuple[int, int]
    youtube_end_screen_window_seconds: tuple[int, int]
    banned_closing_cues: tuple[str, ...]


@dataclass(frozen=True)
class PacingRules:
    schema_version: str
    runtime: RuntimeConfig
    narration: NarrationConfig
    intro: IntroConfig
    visual_updates: VisualUpdatesConfig
    body_structure: BodyStructureConfig
    act3_and_outro: Act3AndOutroConfig

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PacingRules:
        rt = data["runtime"]
        nr = data["narration"]
        it = data["intro"]
        vu = data["visual_updates"]
        bs = data["body_structure"]
        a3 = data["act3_and_outro"]
        return cls(
            schema_version=data["schema_version"],
            runtime=RuntimeConfig(
                hard_min_seconds=int(rt["hard_min_seconds"]),
                ideal_min_seconds=int(rt["ideal_min_seconds"]),
                ideal_max_seconds=int(rt["ideal_max_seconds"]),
            ),
            narration=NarrationConfig(
                wpm_min=int(nr["wpm_min"]),
                wpm_max=int(nr["wpm_max"]),
                breathing_space_spoken_density=float(nr["breathing_space_spoken_density"]),
                max_ideas_per_sentence=int(nr["max_ideas_per_sentence"]),
                central_questions_per_video=int(nr["central_questions_per_video"]),
            ),
            intro=IntroConfig(
                target_min_seconds=int(it["target_min_seconds"]),
                target_max_seconds=int(it["target_max_seconds"]),
                auto_fail_over_seconds=int(it["auto_fail_over_seconds"]),
                target_min_words=int(it["target_min_words"]),
                target_max_words=int(it["target_max_words"]),
                title_thumb_mirror_window_seconds=int(it["title_thumb_mirror_window_seconds"]),
                input_bias_window_seconds=(
                    int(it["input_bias_window_seconds"][0]),
                    int(it["input_bias_window_seconds"][1]),
                ),
                cold_viewer_context_max_sentences=int(it["cold_viewer_context_max_sentences"]),
                primary_hook_archetypes_per_episode=int(it["primary_hook_archetypes_per_episode"]),
                max_doac_levers=int(it["max_doac_levers"]),
                allow_logo_or_sting_in_first_30s=bool(it["allow_logo_or_sting_in_first_30s"]),
                allow_subscribe_cta_in_first_60s=bool(it["allow_subscribe_cta_in_first_60s"]),
            ),
            visual_updates=VisualUpdatesConfig(
                intro_0_20s_interval_seconds=(
                    float(vu["intro_0_20s_interval_seconds"][0]),
                    float(vu["intro_0_20s_interval_seconds"][1]),
                ),
                body_interval_seconds=(
                    float(vu["body_interval_seconds"][0]),
                    float(vu["body_interval_seconds"][1]),
                ),
                min_visual_activity_pct=float(vu["min_visual_activity_pct"]),
                audio_first_visual_lead=bool(vu["audio_first_visual_lead"]),
            ),
            body_structure=BodyStructureConfig(
                narrative_arc=bs["narrative_arc"],
                allow_selective_recap=bool(bs["allow_selective_recap"]),
                attention_reset_interval_seconds=(
                    int(bs["attention_reset_interval_seconds"][0]),
                    int(bs["attention_reset_interval_seconds"][1]),
                ),
                midpoint_refresh_pct=int(bs["midpoint_refresh_pct"]),
                silent_section_pause_seconds=float(bs["silent_section_pause_seconds"]),
                ad_pause_opening_safe_zone_seconds=(
                    int(bs["ad_pause_opening_safe_zone_seconds"][0]),
                    int(bs["ad_pause_opening_safe_zone_seconds"][1]),
                ),
                ad_pause_outro_cutoff_pct=int(bs["ad_pause_outro_cutoff_pct"]),
                optional_midroll_cta_seconds=(
                    int(bs["optional_midroll_cta_seconds"][0]),
                    int(bs["optional_midroll_cta_seconds"][1]),
                ),
            ),
            act3_and_outro=Act3AndOutroConfig(
                required_beats=tuple(a3["required_beats"]),
                practical_shift_seconds=int(a3["practical_shift_seconds"]),
                allow_checklist_ending=bool(a3["allow_checklist_ending"]),
                end_screen_bridge_seconds=(
                    int(a3["end_screen_bridge_seconds"][0]),
                    int(a3["end_screen_bridge_seconds"][1]),
                ),
                youtube_end_screen_window_seconds=(
                    int(a3["youtube_end_screen_window_seconds"][0]),
                    int(a3["youtube_end_screen_window_seconds"][1]),
                ),
                banned_closing_cues=tuple(a3["banned_closing_cues"]),
            ),
        )


@dataclass(frozen=True)
class ChannelConfig:
    repo_root: Path
    channel_profile: ChannelProfile
    visual_style: VisualStyle
    voice_profile: VoiceProfile
    pacing_rules: PacingRules
    audio_mastering: AudioMasteringConfig | None = None

    @property
    def width(self) -> int:
        return self.visual_style.canvas.width

    @property
    def height(self) -> int:
        return self.visual_style.canvas.height

    @property
    def fps(self) -> int:
        return self.visual_style.canvas.fps

    @property
    def pixel_format(self) -> str:
        return self.visual_style.canvas.pixel_format

    @property
    def virtual_clock_step_ms(self) -> float:
        return 1000.0 / float(self.visual_style.canvas.fps)


@dataclass(frozen=True)
class CharacterDef:
    character_id: str
    distinct_visual_trait: str


@dataclass(frozen=True)
class CharacterRoster:
    core_recurring: tuple[CharacterDef, ...]
    supporting: tuple[CharacterDef, ...]


@dataclass(frozen=True)
class ThumbnailVariant:
    variant_type: str
    title_candidate: str
    thumbnail_text: str
    style_lock_ref: str
    foreground_left: str
    conflict_right: str
    text_zone: str
    bottom_right_empty: bool
    visual_element_count: int
    active_interaction: str


@dataclass(frozen=True)
class ThumbnailPackage:
    expectation_contract: str
    exceed_mechanism: str
    engagement_prediction: str
    variants: tuple[ThumbnailVariant, ...]


@dataclass(frozen=True)
class VisualLock:
    thumb_primary_subject: str
    thumb_color_palette: tuple[str, ...]
    thumb_key_prop: str


@dataclass(frozen=True)
class ContinuityState:
    pending_visual_callback: bool
    visual_callback_resolved_scene: int | None
    has_mid_sentence_guillotine: bool
    guillotine_resolved_scene: int | None


@dataclass(frozen=True)
class ChartSeriesSpec:
    label: str
    tone: str
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class ChartSpec:
    x_label: str
    y_label: str
    series: tuple[ChartSeriesSpec, ...]
    x_ticks: tuple[str, ...] = ()
    y_ticks: tuple[str, ...] = ()
    highlight_gap_label: str | None = None
    subtitle_tag: str | None = None


@dataclass(frozen=True)
class ColumnCardSide:
    title: str
    metric: str | None = None
    prop_id: str | None = None
    points: tuple[str, ...] = ()


@dataclass(frozen=True)
class ColumnCardsSpec:
    left: ColumnCardSide
    right: ColumnCardSide


@dataclass(frozen=True)
class CharacterCastMember:
    character_id: str | None = None
    style: str | None = None
    pose: str | None = None
    expression: str | None = None
    shirt_color: str | None = None
    micro_emotions: tuple[str, ...] = ()
    flip_x: bool | None = None
    hair_style: str | None = None
    accessory: str | None = None


@dataclass(frozen=True)
class MediaCardRow:
    label: str
    value: str = ""
    amount: float | None = None
    highlight: bool = False


@dataclass(frozen=True)
class MediaCardSpec:
    kind: str
    file: str | None = None
    caption: str | None = None
    header: str | None = None
    subheader: str | None = None
    rows: tuple[MediaCardRow, ...] = ()
    total: str | None = None
    stamp: str | None = None
    unit: str | None = None
    delta_label: str | None = None
    highlight: bool = False
    offset_sec: float | None = None


@dataclass(frozen=True)
class SpeechNoteSpec:
    text: str
    target_slot: str = "character"
    offset_sec: float = 0.0
    tone: str = "ink"
    exit_offset_sec: float | None = None


@dataclass(frozen=True)
class WordByWordTitleSpec:
    text: str
    start_offset_sec: float = 0.0
    word_step_sec: float | None = None
    highlight_word: str | None = None
    align: str = "center"
    tone: str = "ink"


@dataclass(frozen=True)
class IncrementalLayerEvent:
    offset_sec: float
    layer_type: str
    description: str
    label: str | None = None
    prop_id: str | None = None
    target_pose: str | None = None
    target_expression: str | None = None
    anchor_word: str | None = None
    stamp_id: str | None = None
    face_overlay: str | None = None
    target_slot: str | None = None
    exit_offset_sec: float | None = None


@dataclass(frozen=True)
class QuantityGridSpec:
    prop_id: str
    count: int
    label: str | None = None
    face_overlay: str | None = None


@dataclass(frozen=True)
class LayoutListItem:
    text: str
    subtext: str | None = None
    number: int | None = None
    stamp_id: str | None = None
    prop_id: str | None = None
    tone: str | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class SplitColumnSpec:
    title: str | None = None
    subtitle: str | None = None
    metric: str | None = None
    tone: str | None = None
    prop_id: str | None = None
    stamp_id: str | None = None
    points: tuple[str, ...] = ()
    quantity_grid: QuantityGridSpec | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class FlowNodeSpec:
    label: str
    id: str | None = None
    sublabel: str | None = None
    prop_id: str | None = None
    stamp_id: str | None = None
    tone: str | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class FlowEdgeSpec:
    from_index: int | None = None
    to_index: int | None = None
    from_id: str | None = None
    to_id: str | None = None
    label: str | None = None
    style: str = "solid_black"
    offset_sec: float | None = None


@dataclass(frozen=True)
class HubCenterSpec:
    label: str | None = None
    sublabel: str | None = None
    prop_id: str | None = None
    use_character: bool = False
    character: CharacterCastMember | None = None
    tone: str | None = None


@dataclass(frozen=True)
class HubSpokeSpec:
    label: str
    sublabel: str | None = None
    prop_id: str | None = None
    stamp_id: str | None = None
    arrow_style: str = "solid_black"
    tone: str | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class EquationTermSpec:
    label: str | None = None
    sublabel: str | None = None
    prop_id: str | None = None
    stamp_id: str | None = None
    tone: str | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class StampBadgeSpec:
    stamp_id: str
    label: str | None = None
    offset_sec: float | None = None


@dataclass(frozen=True)
class EvidenceChartPoint:
    label: str
    value: float


@dataclass(frozen=True)
class LayoutPayload:
    title: str | None = None
    subtitle: str | None = None
    show_character: bool | None = None
    character: CharacterCastMember | None = None
    items: tuple[LayoutListItem, ...] = ()
    divider_label: str | None = None
    left: SplitColumnSpec | None = None
    right: SplitColumnSpec | None = None
    nodes: tuple[FlowNodeSpec, ...] = ()
    edges: tuple[FlowEdgeSpec, ...] = ()
    center: HubCenterSpec | None = None
    spokes: tuple[HubSpokeSpec, ...] = ()
    lhs: tuple[EquationTermSpec, ...] = ()
    lhs_operator: str | None = None
    operator: str | None = None
    rhs: EquationTermSpec | None = None
    stamps: tuple[StampBadgeSpec, ...] = ()
    mode: str | None = None
    source: str | None = None
    date_badge: str | None = None
    headline: str | None = None
    highlight_phrase: str | None = None
    footnote: str | None = None
    chart_type: str | None = None
    chart_points: tuple[EvidenceChartPoint, ...] = ()
    chart_unit: str | None = None
    start_callout: str | None = None
    end_callout: str | None = None
    trend_label: str | None = None
    media_cards: tuple[MediaCardSpec, ...] = ()


@dataclass(frozen=True)
class StageChromeSpec:
    show_ground_line: bool | None = None
    show_prop_card: bool | None = None
    show_focal_halo: bool | None = None
    show_callout_pill: bool | None = None


@dataclass(frozen=True)
class Scene:
    scene_number: int
    block_role: str
    duration_sec: float
    narration: str
    stage_spec: str
    characters_in_scene: tuple[str, ...]
    motion_tier: str
    incremental_layers: tuple[IncrementalLayerEvent, ...]
    kinetic_callouts: tuple[str, ...]
    silent_pause_after_sec: float
    layout_template: str | None = None
    character_pose: str | None = None
    character_expression: str | None = None
    prop_ids: tuple[str, ...] = ()
    chart_spec: ChartSpec | None = None
    column_cards: ColumnCardsSpec | None = None
    canvas_style: str | None = None
    font_style: str | None = None
    character_style: str | None = None
    character_micro_emotions: tuple[str, ...] = ()
    character_cast: tuple[CharacterCastMember, ...] = ()
    prop_face_overlays: dict[str, str] = field(default_factory=dict)
    speech_notes: tuple[SpeechNoteSpec, ...] = ()
    flash_words: tuple[str, ...] = ()
    layout_payload: LayoutPayload | None = None
    word_by_word_title: WordByWordTitleSpec | None = None
    stage_chrome: StageChromeSpec | None = None
    enable_microlife: bool | None = None


def _parse_stage_chrome(raw: dict[str, Any] | None) -> StageChromeSpec | None:
    if raw is None:
        return None
    return StageChromeSpec(
        show_ground_line=bool(raw["show_ground_line"])
        if raw.get("show_ground_line") is not None
        else None,
        show_prop_card=bool(raw["show_prop_card"])
        if raw.get("show_prop_card") is not None
        else None,
        show_focal_halo=bool(raw["show_focal_halo"])
        if raw.get("show_focal_halo") is not None
        else None,
        show_callout_pill=bool(raw["show_callout_pill"])
        if raw.get("show_callout_pill") is not None
        else None,
    )


def _parse_word_by_word_title(raw: str | dict[str, Any] | None) -> WordByWordTitleSpec | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        return WordByWordTitleSpec(text=raw)
    return WordByWordTitleSpec(
        text=str(raw["text"]),
        start_offset_sec=float(raw.get("start_offset_sec", 0.0)),
        word_step_sec=float(raw["word_step_sec"])
        if raw.get("word_step_sec") is not None
        else None,
        highlight_word=raw.get("highlight_word"),
        align=str(raw.get("align", "center")),
        tone=str(raw.get("tone", "ink")),
    )


def _parse_chart_spec(raw: dict[str, Any] | None) -> ChartSpec | None:
    if raw is None:
        return None
    return ChartSpec(
        x_label=raw["x_label"],
        y_label=raw["y_label"],
        series=tuple(
            ChartSeriesSpec(
                label=sr["label"],
                tone=sr["tone"],
                points=tuple((float(pt[0]), float(pt[1])) for pt in sr["points"]),
            )
            for sr in raw["series"]
        ),
        x_ticks=tuple(raw.get("x_ticks", ())),
        y_ticks=tuple(raw.get("y_ticks", ())),
        highlight_gap_label=raw.get("highlight_gap_label"),
        subtitle_tag=raw.get("subtitle_tag"),
    )


def _parse_column_cards(raw: dict[str, Any] | None) -> ColumnCardsSpec | None:
    if raw is None:
        return None
    left_raw = raw["left"]
    right_raw = raw["right"]
    return ColumnCardsSpec(
        left=ColumnCardSide(
            title=left_raw["title"],
            metric=left_raw.get("metric"),
            prop_id=left_raw.get("prop_id"),
            points=tuple(left_raw.get("points", ())),
        ),
        right=ColumnCardSide(
            title=right_raw["title"],
            metric=right_raw.get("metric"),
            prop_id=right_raw.get("prop_id"),
            points=tuple(right_raw.get("points", ())),
        ),
    )


def _parse_character_cast_member(raw: dict[str, Any] | None) -> CharacterCastMember | None:
    if raw is None:
        return None
    return CharacterCastMember(
        character_id=raw.get("character_id"),
        style=raw.get("style"),
        pose=raw.get("pose"),
        expression=raw.get("expression"),
        shirt_color=raw.get("shirt_color"),
        micro_emotions=tuple(raw.get("micro_emotions", ())),
        flip_x=raw.get("flip_x"),
        hair_style=raw.get("hair_style"),
        accessory=raw.get("accessory"),
    )


def _parse_media_cards(raw_cards: Any) -> tuple[MediaCardSpec, ...]:
    cards: list[MediaCardSpec] = []
    for c in raw_cards or ():
        rows = tuple(
            MediaCardRow(
                label=str(r.get("label", "")),
                value=str(r.get("value", "")),
                amount=float(r["amount"]) if r.get("amount") is not None else None,
                highlight=bool(r.get("highlight", False)),
            )
            for r in c.get("rows", ())
        )
        cards.append(
            MediaCardSpec(
                kind=str(c["kind"]),
                file=c.get("file"),
                caption=c.get("caption"),
                header=c.get("header"),
                subheader=c.get("subheader"),
                rows=rows,
                total=c.get("total"),
                stamp=c.get("stamp"),
                unit=c.get("unit"),
                delta_label=c.get("delta_label"),
                highlight=bool(c.get("highlight", False)),
                offset_sec=float(c["offset_sec"]) if c.get("offset_sec") is not None else None,
            )
        )
    return tuple(cards)


def _parse_opt_float(value: Any) -> float | None:
    return float(value) if value is not None else None


def _parse_quantity_grid(raw: dict[str, Any] | None) -> QuantityGridSpec | None:
    if raw is None:
        return None
    return QuantityGridSpec(
        prop_id=str(raw["prop_id"]),
        count=int(raw["count"]),
        label=raw.get("label"),
        face_overlay=raw.get("face_overlay"),
    )


def _parse_split_column(raw: dict[str, Any] | None) -> SplitColumnSpec | None:
    if raw is None:
        return None
    return SplitColumnSpec(
        title=raw.get("title"),
        subtitle=raw.get("subtitle"),
        metric=raw.get("metric"),
        tone=raw.get("tone"),
        prop_id=raw.get("prop_id"),
        stamp_id=raw.get("stamp_id"),
        points=tuple(str(p) for p in raw.get("points", ())),
        quantity_grid=_parse_quantity_grid(raw.get("quantity_grid")),
        offset_sec=_parse_opt_float(raw.get("offset_sec")),
    )


def _parse_equation_term(raw: str | dict[str, Any] | None) -> EquationTermSpec | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        return EquationTermSpec(label=raw)
    return EquationTermSpec(
        label=raw.get("label"),
        sublabel=raw.get("sublabel"),
        prop_id=raw.get("prop_id"),
        stamp_id=raw.get("stamp_id"),
        tone=raw.get("tone"),
        offset_sec=_parse_opt_float(raw.get("offset_sec")),
    )


def _parse_layout_payload(raw: dict[str, Any] | None) -> LayoutPayload | None:
    if raw is None:
        return None

    items: list[LayoutListItem] = []
    for entry in raw.get("items", ()):
        if isinstance(entry, str):
            items.append(LayoutListItem(text=entry))
        else:
            items.append(
                LayoutListItem(
                    text=str(entry["text"]),
                    subtext=entry.get("subtext"),
                    number=int(entry["number"]) if entry.get("number") is not None else None,
                    stamp_id=entry.get("stamp_id"),
                    prop_id=entry.get("prop_id"),
                    tone=entry.get("tone"),
                    offset_sec=_parse_opt_float(entry.get("offset_sec")),
                )
            )

    nodes = tuple(
        FlowNodeSpec(
            id=n.get("id"),
            label=str(n["label"]),
            sublabel=n.get("sublabel"),
            prop_id=n.get("prop_id"),
            stamp_id=n.get("stamp_id"),
            tone=n.get("tone"),
            offset_sec=_parse_opt_float(n.get("offset_sec")),
        )
        for n in raw.get("nodes", ())
    )
    edges = tuple(
        FlowEdgeSpec(
            from_index=int(e["from_index"]) if e.get("from_index") is not None else None,
            to_index=int(e["to_index"]) if e.get("to_index") is not None else None,
            from_id=e.get("from_id"),
            to_id=e.get("to_id"),
            label=e.get("label"),
            style=str(e.get("style", "solid_black")),
            offset_sec=_parse_opt_float(e.get("offset_sec")),
        )
        for e in raw.get("edges", ())
    )

    center_raw = raw.get("center")
    center = (
        HubCenterSpec(
            label=center_raw.get("label"),
            sublabel=center_raw.get("sublabel"),
            prop_id=center_raw.get("prop_id"),
            use_character=bool(center_raw.get("use_character", False)),
            character=_parse_character_cast_member(center_raw.get("character")),
            tone=center_raw.get("tone"),
        )
        if center_raw is not None
        else None
    )
    spokes = tuple(
        HubSpokeSpec(
            label=str(sp["label"]),
            sublabel=sp.get("sublabel"),
            prop_id=sp.get("prop_id"),
            stamp_id=sp.get("stamp_id"),
            arrow_style=str(sp.get("arrow_style", "solid_black")),
            tone=sp.get("tone"),
            offset_sec=_parse_opt_float(sp.get("offset_sec")),
        )
        for sp in raw.get("spokes", ())
    )

    lhs_raw = raw.get("lhs")
    lhs_terms: list[EquationTermSpec] = []
    if isinstance(lhs_raw, list):
        for entry in lhs_raw:
            parsed = _parse_equation_term(entry)
            if parsed is not None:
                lhs_terms.append(parsed)
    elif lhs_raw is not None:
        parsed = _parse_equation_term(lhs_raw)
        if parsed is not None:
            lhs_terms.append(parsed)

    stamps: list[StampBadgeSpec] = []
    for entry in raw.get("stamps", ()):
        if isinstance(entry, str):
            stamps.append(StampBadgeSpec(stamp_id=entry))
        else:
            stamps.append(
                StampBadgeSpec(
                    stamp_id=str(entry["stamp_id"]),
                    label=entry.get("label"),
                    offset_sec=_parse_opt_float(entry.get("offset_sec")),
                )
            )

    chart_points: list[EvidenceChartPoint] = []
    for pt in raw.get("chart_points", ()):
        if isinstance(pt, dict):
            chart_points.append(
                EvidenceChartPoint(label=str(pt["label"]), value=float(pt["value"]))
            )
        else:
            chart_points.append(EvidenceChartPoint(label=str(pt[0]), value=float(pt[1])))

    return LayoutPayload(
        title=raw.get("title"),
        subtitle=raw.get("subtitle"),
        show_character=raw.get("show_character"),
        character=_parse_character_cast_member(raw.get("character")),
        items=tuple(items),
        divider_label=raw.get("divider_label"),
        left=_parse_split_column(raw.get("left")),
        right=_parse_split_column(raw.get("right")),
        nodes=nodes,
        edges=edges,
        center=center,
        spokes=spokes,
        lhs=tuple(lhs_terms),
        lhs_operator=raw.get("lhs_operator"),
        operator=raw.get("operator"),
        rhs=_parse_equation_term(raw.get("rhs")),
        stamps=tuple(stamps),
        mode=raw.get("mode"),
        source=raw.get("source"),
        date_badge=raw.get("date_badge"),
        headline=raw.get("headline"),
        highlight_phrase=raw.get("highlight_phrase"),
        footnote=raw.get("footnote"),
        chart_type=raw.get("chart_type"),
        chart_points=tuple(chart_points),
        chart_unit=raw.get("chart_unit"),
        start_callout=raw.get("start_callout"),
        end_callout=raw.get("end_callout"),
        trend_label=raw.get("trend_label"),
        media_cards=_parse_media_cards(raw.get("media_cards")),
    )


@dataclass(frozen=True)
class Act3Verification:
    has_hidden_layer_twist: bool
    has_opening_character_callback: bool
    has_compressed_45s_practical_shift: bool
    has_selective_recap: bool


@dataclass(frozen=True)
class EndScreenBridge:
    duration_sec: float
    link_line: str
    curiosity_line: str
    promise_line: str
    target_next_episode_id: str


@dataclass(frozen=True)
class ComplianceAttestation:
    educational_non_advisory_only: bool
    zero_photorealistic_ai_and_voice_clones: bool
    studio_ai_use_setting: str
    not_made_for_kids: bool


@dataclass(frozen=True)
class EditorialAuditTrail:
    human_editor_name: str
    approval_timestamp_utc: str
    code_commit_hash: str


@dataclass(frozen=True)
class EpisodeScript:
    schema_version: str
    episode_id: str
    slug: str
    is_smoke_fixture: bool
    status: str
    title: str
    central_question: str
    primary_hook_archetype: str
    doac_levers: tuple[str, ...]
    cited_study_ids: tuple[str, ...]
    characters: CharacterRoster
    packaging: ThumbnailPackage
    visual_lock: VisualLock
    continuity_state: ContinuityState
    scenes: tuple[Scene, ...]
    act3_verification: Act3Verification
    end_screen_bridge: EndScreenBridge
    compliance_attestation: ComplianceAttestation
    editorial_audit_trail: EditorialAuditTrail | None = None
    visual_preset: str | None = None

    @property
    def total_duration_sec(self) -> float:
        return sum(s.duration_sec + s.silent_pause_after_sec for s in self.scenes)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EpisodeScript:
        chars = data["characters"]
        pkg = data["packaging"]
        vl = data["visual_lock"]
        cs = data["continuity_state"]
        a3 = data["act3_verification"]
        es = data["end_screen_bridge"]
        ca = data["compliance_attestation"]
        eat = data.get("editorial_audit_trail")
        return cls(
            schema_version=data["schema_version"],
            episode_id=data["episode_id"],
            slug=data["slug"],
            is_smoke_fixture=bool(data["is_smoke_fixture"]),
            status=data["status"],
            title=data["title"],
            central_question=data["central_question"],
            primary_hook_archetype=data["primary_hook_archetype"],
            doac_levers=tuple(data["doac_levers"]),
            cited_study_ids=tuple(data["cited_study_ids"]),
            characters=CharacterRoster(
                core_recurring=tuple(
                    CharacterDef(
                        character_id=c["character_id"],
                        distinct_visual_trait=c["distinct_visual_trait"],
                    )
                    for c in chars["core_recurring"]
                ),
                supporting=tuple(
                    CharacterDef(
                        character_id=c["character_id"],
                        distinct_visual_trait=c["distinct_visual_trait"],
                    )
                    for c in chars["supporting"]
                ),
            ),
            packaging=ThumbnailPackage(
                expectation_contract=pkg["expectation_contract"],
                exceed_mechanism=pkg["exceed_mechanism"],
                engagement_prediction=pkg["engagement_prediction"],
                variants=tuple(
                    ThumbnailVariant(
                        variant_type=v["variant_type"],
                        title_candidate=v["title_candidate"],
                        thumbnail_text=v["thumbnail_text"],
                        style_lock_ref=v["style_lock_ref"],
                        foreground_left=v["foreground_left"],
                        conflict_right=v["conflict_right"],
                        text_zone=v["text_zone"],
                        bottom_right_empty=bool(v["bottom_right_empty"]),
                        visual_element_count=int(v["visual_element_count"]),
                        active_interaction=v["active_interaction"],
                    )
                    for v in pkg["variants"]
                ),
            ),
            visual_lock=VisualLock(
                thumb_primary_subject=vl["thumb_primary_subject"],
                thumb_color_palette=tuple(vl["thumb_color_palette"]),
                thumb_key_prop=vl["thumb_key_prop"],
            ),
            continuity_state=ContinuityState(
                pending_visual_callback=bool(cs["pending_visual_callback"]),
                visual_callback_resolved_scene=cs.get("visual_callback_resolved_scene"),
                has_mid_sentence_guillotine=bool(cs["has_mid_sentence_guillotine"]),
                guillotine_resolved_scene=cs.get("guillotine_resolved_scene"),
            ),
            scenes=tuple(
                Scene(
                    scene_number=int(s["scene_number"]),
                    block_role=s["block_role"],
                    duration_sec=float(s["duration_sec"]),
                    narration=s["narration"],
                    stage_spec=s["stage_spec"],
                    characters_in_scene=tuple(s["characters_in_scene"]),
                    motion_tier=s["motion_tier"],
                    incremental_layers=tuple(
                        IncrementalLayerEvent(
                            offset_sec=float(ev["offset_sec"]),
                            layer_type=ev["layer_type"],
                            description=ev["description"],
                            label=ev.get("label"),
                            prop_id=ev.get("prop_id"),
                            target_pose=ev.get("target_pose"),
                            target_expression=ev.get("target_expression"),
                            anchor_word=ev.get("anchor_word"),
                            stamp_id=ev.get("stamp_id"),
                            face_overlay=ev.get("face_overlay"),
                            target_slot=ev.get("target_slot"),
                            exit_offset_sec=(
                                float(ev["exit_offset_sec"])
                                if ev.get("exit_offset_sec") is not None
                                else None
                            ),
                        )
                        for ev in s["incremental_layers"]
                    ),
                    kinetic_callouts=tuple(s["kinetic_callouts"]),
                    silent_pause_after_sec=float(s["silent_pause_after_sec"]),
                    layout_template=s.get("layout_template"),
                    character_pose=s.get("character_pose"),
                    character_expression=s.get("character_expression"),
                    prop_ids=tuple(s.get("prop_ids", ())),
                    chart_spec=_parse_chart_spec(s.get("chart_spec")),
                    column_cards=_parse_column_cards(s.get("column_cards")),
                    canvas_style=s.get("canvas_style"),
                    font_style=s.get("font_style"),
                    character_style=s.get("character_style"),
                    character_micro_emotions=tuple(s.get("character_micro_emotions", ())),
                    character_cast=tuple(
                        CharacterCastMember(
                            character_id=m.get("character_id"),
                            style=m.get("style"),
                            pose=m.get("pose"),
                            expression=m.get("expression"),
                            shirt_color=m.get("shirt_color"),
                            micro_emotions=tuple(m.get("micro_emotions", ())),
                            flip_x=m.get("flip_x"),
                            hair_style=m.get("hair_style"),
                            accessory=m.get("accessory"),
                        )
                        for m in s.get("character_cast", ())
                    ),
                    prop_face_overlays=dict(s.get("prop_face_overlays", {})),
                    speech_notes=tuple(
                        SpeechNoteSpec(
                            text=n["text"],
                            target_slot=str(n.get("target_slot", "character")),
                            offset_sec=float(n.get("offset_sec", 0.0)),
                            tone=str(n.get("tone", "ink")),
                            exit_offset_sec=(
                                float(n["exit_offset_sec"])
                                if n.get("exit_offset_sec") is not None
                                else None
                            ),
                        )
                        for n in s.get("speech_notes", ())
                    ),
                    flash_words=tuple(s.get("flash_words", ())),
                    layout_payload=_parse_layout_payload(s.get("layout_payload")),
                    word_by_word_title=_parse_word_by_word_title(s.get("word_by_word_title")),
                    stage_chrome=_parse_stage_chrome(s.get("stage_chrome")),
                    enable_microlife=(
                        bool(s["enable_microlife"])
                        if s.get("enable_microlife") is not None
                        else None
                    ),
                )
                for s in data["scenes"]
            ),
            act3_verification=Act3Verification(
                has_hidden_layer_twist=bool(a3["has_hidden_layer_twist"]),
                has_opening_character_callback=bool(a3["has_opening_character_callback"]),
                has_compressed_45s_practical_shift=bool(a3["has_compressed_45s_practical_shift"]),
                has_selective_recap=bool(a3["has_selective_recap"]),
            ),
            end_screen_bridge=EndScreenBridge(
                duration_sec=float(es["duration_sec"]),
                link_line=es["link_line"],
                curiosity_line=es["curiosity_line"],
                promise_line=es["promise_line"],
                target_next_episode_id=es["target_next_episode_id"],
            ),
            compliance_attestation=ComplianceAttestation(
                educational_non_advisory_only=bool(ca["educational_non_advisory_only"]),
                zero_photorealistic_ai_and_voice_clones=bool(
                    ca["zero_photorealistic_ai_and_voice_clones"]
                ),
                studio_ai_use_setting=ca["studio_ai_use_setting"],
                not_made_for_kids=bool(ca["not_made_for_kids"]),
            ),
            editorial_audit_trail=(
                EditorialAuditTrail(
                    human_editor_name=eat["human_editor_name"],
                    approval_timestamp_utc=eat["approval_timestamp_utc"],
                    code_commit_hash=eat["code_commit_hash"],
                )
                if eat is not None
                else None
            ),
            visual_preset=data.get("visual_preset"),
        )


@dataclass(frozen=True)
class AssetManifest:
    episode_id: str
    kaggle_datasets: dict[str, str] = field(default_factory=dict)
    artifact_sha256: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class WordTimestamp:
    word: str
    start_sec: float
    end_sec: float
    scene_number: int


@dataclass(frozen=True)
class SceneAudioTiming:
    scene_number: int
    start_sec: float
    speech_duration_sec: float
    tail_pad_sec: float
    silent_pause_sec: float
    total_duration_sec: float
    frame_count: int


@dataclass(frozen=True)
class TTSResult:
    wav_path: Path
    word_timestamps: list[WordTimestamp]
    scene_timings: list[SceneAudioTiming]
    total_duration_sec: float


@dataclass(frozen=True)
class VisualInvariants:
    schema_version: str
    forbid_duplicate_prop_add: bool
    max_arrow_scene_ratio: float
    max_single_prop_ratio: float
    max_typography_card_ratio: float
    require_zero_slot_overlap: bool
    bracing_pull_requires_left_char: bool
    max_consecutive_same_layout: int = 2
    max_rapid_word_flash_sec: float = 3.2
    max_rendered_hold_sec: float = 3.5
    max_semantic_overlap_ratio: float = 0.55

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VisualInvariants:
        required_bools = (
            "forbid_duplicate_prop_add",
            "require_zero_slot_overlap",
            "bracing_pull_requires_left_char",
        )
        required_ratios = (
            "max_arrow_scene_ratio",
            "max_single_prop_ratio",
            "max_typography_card_ratio",
        )
        errors: list[str] = []
        if not isinstance(data.get("schema_version"), str) or not data["schema_version"].strip():
            errors.append("schema_version must be a non-empty string")
        for key in required_bools:
            if not isinstance(data.get(key), bool):
                errors.append(f"{key} must be a boolean")
        for key in required_ratios:
            val = data.get(key)
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                errors.append(f"{key} must be a number in [0.0, 1.0]")
            elif not (0.0 <= float(val) <= 1.0):
                errors.append(f"{key} ({val}) must be between 0.0 and 1.0")
        raw_max_layout = data.get("max_consecutive_same_layout", 2)
        if isinstance(raw_max_layout, bool) or not isinstance(raw_max_layout, int):
            errors.append("max_consecutive_same_layout must be a positive integer")
            max_consecutive_same_layout = 2
        elif raw_max_layout < 1:
            errors.append(f"max_consecutive_same_layout ({raw_max_layout}) must be >= 1")
            max_consecutive_same_layout = 2
        else:
            max_consecutive_same_layout = raw_max_layout

        raw_rwf_sec = data.get("max_rapid_word_flash_sec", 3.2)
        if isinstance(raw_rwf_sec, bool) or not isinstance(raw_rwf_sec, (int, float)):
            errors.append("max_rapid_word_flash_sec must be a positive number")
            max_rapid_word_flash_sec = 3.2
        elif float(raw_rwf_sec) <= 0.0:
            errors.append(f"max_rapid_word_flash_sec ({raw_rwf_sec}) must be > 0")
            max_rapid_word_flash_sec = 3.2
        else:
            max_rapid_word_flash_sec = float(raw_rwf_sec)

        raw_hold_sec = data.get("max_rendered_hold_sec", 3.5)
        if isinstance(raw_hold_sec, bool) or not isinstance(raw_hold_sec, (int, float)):
            errors.append("max_rendered_hold_sec must be a positive number")
            max_rendered_hold_sec = 3.5
        elif float(raw_hold_sec) <= 0.0:
            errors.append(f"max_rendered_hold_sec ({raw_hold_sec}) must be > 0")
            max_rendered_hold_sec = 3.5
        else:
            max_rendered_hold_sec = float(raw_hold_sec)

        raw_overlap = data.get("max_semantic_overlap_ratio", 0.55)
        if isinstance(raw_overlap, bool) or not isinstance(raw_overlap, (int, float)):
            errors.append("max_semantic_overlap_ratio must be a number in [0.0, 1.0]")
            max_semantic_overlap_ratio = 0.55
        elif not (0.0 <= float(raw_overlap) <= 1.0):
            errors.append(f"max_semantic_overlap_ratio ({raw_overlap}) must be between 0.0 and 1.0")
            max_semantic_overlap_ratio = 0.55
        else:
            max_semantic_overlap_ratio = float(raw_overlap)

        if errors:
            raise ValueError("; ".join(errors))
        return cls(
            schema_version=data["schema_version"],
            forbid_duplicate_prop_add=data["forbid_duplicate_prop_add"],
            max_arrow_scene_ratio=float(data["max_arrow_scene_ratio"]),
            max_single_prop_ratio=float(data["max_single_prop_ratio"]),
            max_typography_card_ratio=float(data["max_typography_card_ratio"]),
            require_zero_slot_overlap=data["require_zero_slot_overlap"],
            bracing_pull_requires_left_char=data["bracing_pull_requires_left_char"],
            max_consecutive_same_layout=max_consecutive_same_layout,
            max_rapid_word_flash_sec=max_rapid_word_flash_sec,
            max_rendered_hold_sec=max_rendered_hold_sec,
            max_semantic_overlap_ratio=max_semantic_overlap_ratio,
        )


@dataclass(frozen=True)
class AudioMasteringConfig:
    schema_version: str
    bgm_path: str
    bgm_target_lufs: float
    bgm_duck_threshold: float
    bgm_duck_ratio: float
    bgm_duck_attack_ms: float
    bgm_duck_release_ms: float
    bgm_fade_out_sec: float
    voice_target_lufs: float
    max_inter_scene_pause_sec: float
    section_transition_pause_sec: float
    trim_tts_edge_silence_db: float
    trim_tts_edge_pad_sec: float

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AudioMasteringConfig:
        errors: list[str] = []
        if not isinstance(data.get("schema_version"), str) or not data["schema_version"].strip():
            errors.append("schema_version must be a non-empty string")
        if not isinstance(data.get("bgm_path"), str) or not data["bgm_path"].strip():
            errors.append("bgm_path must be a non-empty string")

        numeric_fields = (
            "bgm_target_lufs",
            "bgm_duck_threshold",
            "bgm_duck_ratio",
            "bgm_duck_attack_ms",
            "bgm_duck_release_ms",
            "bgm_fade_out_sec",
            "voice_target_lufs",
            "max_inter_scene_pause_sec",
            "section_transition_pause_sec",
            "trim_tts_edge_silence_db",
            "trim_tts_edge_pad_sec",
        )
        nums: dict[str, float] = {}
        for key in numeric_fields:
            val = data.get(key)
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                errors.append(f"{key} must be a number")
            else:
                nums[key] = float(val)

        if "bgm_duck_threshold" in nums and nums["bgm_duck_threshold"] <= 0.0:
            errors.append("bgm_duck_threshold must be > 0")
        if "bgm_duck_ratio" in nums and nums["bgm_duck_ratio"] < 1.0:
            errors.append("bgm_duck_ratio must be >= 1.0")
        if "bgm_duck_attack_ms" in nums and nums["bgm_duck_attack_ms"] <= 0.0:
            errors.append("bgm_duck_attack_ms must be > 0")
        if "bgm_duck_release_ms" in nums and nums["bgm_duck_release_ms"] <= 0.0:
            errors.append("bgm_duck_release_ms must be > 0")
        if "bgm_fade_out_sec" in nums and nums["bgm_fade_out_sec"] < 0.0:
            errors.append("bgm_fade_out_sec must be >= 0")
        if "max_inter_scene_pause_sec" in nums and nums["max_inter_scene_pause_sec"] < 0.0:
            errors.append("max_inter_scene_pause_sec must be >= 0")
        if "section_transition_pause_sec" in nums and nums["section_transition_pause_sec"] < 0.0:
            errors.append("section_transition_pause_sec must be >= 0")
        if "trim_tts_edge_silence_db" in nums and nums["trim_tts_edge_silence_db"] > 0.0:
            errors.append("trim_tts_edge_silence_db must be <= 0")
        if "trim_tts_edge_pad_sec" in nums and nums["trim_tts_edge_pad_sec"] < 0.0:
            errors.append("trim_tts_edge_pad_sec must be >= 0")

        if errors:
            raise ValueError("; ".join(errors))

        return cls(
            schema_version=data["schema_version"],
            bgm_path=data["bgm_path"],
            bgm_target_lufs=nums["bgm_target_lufs"],
            bgm_duck_threshold=nums["bgm_duck_threshold"],
            bgm_duck_ratio=nums["bgm_duck_ratio"],
            bgm_duck_attack_ms=nums["bgm_duck_attack_ms"],
            bgm_duck_release_ms=nums["bgm_duck_release_ms"],
            bgm_fade_out_sec=nums["bgm_fade_out_sec"],
            voice_target_lufs=nums["voice_target_lufs"],
            max_inter_scene_pause_sec=nums["max_inter_scene_pause_sec"],
            section_transition_pause_sec=nums["section_transition_pause_sec"],
            trim_tts_edge_silence_db=nums["trim_tts_edge_silence_db"],
            trim_tts_edge_pad_sec=nums["trim_tts_edge_pad_sec"],
        )


@dataclass(frozen=True)
class StickerLabelSlot:
    cx: float
    cy: float
    safe_w: float
    max_px: int
    min_px: int
    rotate_deg: float = 0.0

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> StickerLabelSlot:
        if not isinstance(raw, dict):
            raise ValueError("label_slot must be an object")
        for key in ("cx", "cy", "safe_w", "max_px", "min_px"):
            val = raw.get(key)
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ValueError(f"label_slot.{key} must be numeric")
        safe_w = float(raw["safe_w"])
        max_px = int(raw["max_px"])
        min_px = int(raw["min_px"])
        rot_raw = raw.get("rotate_deg", 0.0)
        if isinstance(rot_raw, bool) or not isinstance(rot_raw, (int, float)):
            raise ValueError("label_slot.rotate_deg must be numeric")
        if safe_w <= 0.0:
            raise ValueError("label_slot.safe_w must be > 0")
        if min_px <= 0 or max_px < min_px:
            raise ValueError("label_slot requires 0 < min_px <= max_px")
        return cls(
            cx=float(raw["cx"]),
            cy=float(raw["cy"]),
            safe_w=safe_w,
            max_px=max_px,
            min_px=min_px,
            rotate_deg=float(rot_raw),
        )


@dataclass(frozen=True)
class StickerCatalogEntry:
    sticker_id: str
    path: str
    category: str
    tags: tuple[str, ...]
    view_box: str
    has_label_slot: bool
    recommended_scale: float
    license: str
    label_slot: StickerLabelSlot | None = None

    @classmethod
    def from_dict(cls, sticker_id: str, raw: dict[str, Any]) -> StickerCatalogEntry:
        if not isinstance(sticker_id, str) or not sticker_id.strip():
            raise ValueError("sticker_id must be a non-empty string")
        if not isinstance(raw, dict):
            raise ValueError(f"Sticker entry {sticker_id!r} must be an object")
        for key in ("path", "category", "viewBox", "license"):
            if not isinstance(raw.get(key), str) or not raw[key].strip():
                raise ValueError(f"Sticker {sticker_id!r} missing non-empty {key!r}")
        raw_tags = raw.get("tags", [])
        if not isinstance(raw_tags, list) or not all(
            isinstance(t, str) and t.strip() for t in raw_tags
        ):
            raise ValueError(f"Sticker {sticker_id!r} tags must be a list of non-empty strings")
        has_label_slot = raw.get("has_label_slot")
        if not isinstance(has_label_slot, bool):
            raise ValueError(f"Sticker {sticker_id!r} has_label_slot must be boolean")
        scale = raw.get("recommended_scale", 1.0)
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or float(scale) <= 0.0:
            raise ValueError(f"Sticker {sticker_id!r} recommended_scale must be > 0")
        label_slot: StickerLabelSlot | None = None
        if raw.get("label_slot") is not None:
            label_slot = StickerLabelSlot.from_dict(raw["label_slot"])
        elif has_label_slot:
            raise ValueError(f"Sticker {sticker_id!r} has_label_slot=true requires label_slot")
        return cls(
            sticker_id=sticker_id,
            path=raw["path"].strip(),
            category=raw["category"].strip(),
            tags=tuple(t.strip() for t in raw_tags),
            view_box=raw["viewBox"].strip(),
            has_label_slot=has_label_slot,
            recommended_scale=float(scale),
            license=raw["license"].strip(),
            label_slot=label_slot,
        )
