#!/usr/bin/env python3
"""Unified CLI for story_factory v2 compiler (--dry-run, --smoke, tts, preview, full render)."""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import shutil
import sys
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.core.config_loader import (  # noqa: E402
    find_repo_root,
    load_audio_mastering_config,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import (  # noqa: E402
    ChannelConfig,
    EpisodeScript,
    Scene,
    SceneAudioTiming,
    WordTimestamp,
)
from scripts.render.ffmpeg_muxer import (  # noqa: E402
    composite_alpha_overlay_on_video,
    composite_alpha_overlay_to_mp4,
    concat_scene_mp4s,
    detect_video_encoder,
    encode_png_sequence_to_mp4,
    master_audio_ebu_r128,
    mux_video_and_audio,
    probe_audio_max_volume_db,
    probe_media,
    verify_rendered_media,
)
from scripts.render.scene_cache import (  # noqa: E402
    CacheStats,
    SceneCache,
    compute_scene_cache_hash,
    parse_reroll_scenes,
)
from scripts.tts.base import (  # noqa: E402
    export_srt,
    export_vtt,
    write_audio_timings_json,
    write_timestamps_json,
)
from scripts.tts.chatterbox_adapter import create_tts_adapter  # noqa: E402
from scripts.validate_build import validate_repository_and_episodes  # noqa: E402

LOGGER = logging.getLogger(__name__)


def _resolve_script_path(episode_arg: Path, cfg: ChannelConfig) -> Path:
    candidate = episode_arg if episode_arg.is_absolute() else (cfg.repo_root / episode_arg)
    if candidate.is_file():
        return candidate.resolve()
    return (candidate / "script.json").resolve()


def _summarize_timeline(episode: EpisodeScript, cfg: ChannelConfig) -> dict[str, Any]:
    tier_counts: dict[str, int] = {}
    layer_count = 0
    for scene in episode.scenes:
        tier_counts[scene.motion_tier] = tier_counts.get(scene.motion_tier, 0) + 1
        layer_count += len(scene.incremental_layers)
    return {
        "episode_id": episode.episode_id,
        "is_smoke_fixture": episode.is_smoke_fixture,
        "canvas": f"{cfg.width}x{cfg.height}@{cfg.fps}",
        "pixel_format": cfg.pixel_format,
        "scene_count": len(episode.scenes),
        "incremental_layer_count": layer_count,
        "total_duration_sec": round(episode.total_duration_sec, 3),
        "motion_tier_counts": tier_counts,
        "thumbnail_variants": [v.variant_type for v in episode.packaging.variants],
    }


def slice_episode_for_preview(
    episode: EpisodeScript,
    preview_seconds: float | None,
) -> tuple[EpisodeScript, dict[str, Any]]:
    """Slice opening scenes in memory up to preview_seconds without mutating disk files.

    Matches TTSAdapter ``max_duration_sec`` semantics: always keeps Scene 1 when present,
    then stops before adding the next scene once elapsed duration reaches preview_seconds.
    When ``preview_seconds`` is None, returns the original episode unchanged.
    """
    full_count = len(episode.scenes)
    full_dur = round(episode.total_duration_sec, 3)
    if preview_seconds is None:
        return episode, {
            "enabled": False,
            "requested_sec": None,
            "selected_scene_count": full_count,
            "selected_duration_sec": full_dur,
            "full_scene_count": full_count,
            "full_duration_sec": full_dur,
        }
    cap = float(preview_seconds)
    if cap <= 0.0:
        raise ValueError(f"--preview-seconds must be > 0 (got {preview_seconds})")

    selected: list[Scene] = []
    elapsed = 0.0
    for scene in episode.scenes:
        if selected and elapsed >= cap:
            break
        selected.append(scene)
        elapsed += max(0.0, float(scene.duration_sec))

    sliced = dataclasses.replace(episode, scenes=selected)
    meta = {
        "enabled": True,
        "requested_sec": cap,
        "selected_scene_count": len(selected),
        "selected_scene_numbers": [s.scene_number for s in selected],
        "selected_duration_sec": round(elapsed, 3),
        "full_scene_count": full_count,
        "full_duration_sec": full_dur,
    }
    return sliced, meta


def remap_scene_timeline(
    scene: Scene,
    timing: SceneAudioTiming,
    scene_words: Sequence[WordTimestamp],
    *,
    margin: float = 0.4,
) -> Scene:
    """Remap and clamp ALL timed scene beat sources to real TTS audio duration."""
    speech_plus_pad = timing.speech_duration_sec + timing.tail_pad_sec
    base_dur = max(0.05, scene.duration_sec)
    eff_target_dur = speech_plus_pad if speech_plus_pad > 0 else timing.total_duration_sec
    scale = eff_target_dur / base_dur if eff_target_dur > 0 else 1.0
    max_offset = max(0.0, timing.total_duration_sec - margin)

    def _clamp(val: float) -> float:
        return round(min(max_offset, max(0.0, float(val))), 4)

    def _scale_and_clamp(raw_sec: float) -> float:
        return _clamp(float(raw_sec) * scale)

    remapped_layers = []
    for ev in scene.incremental_layers:
        resolved: float | None = None
        if ev.anchor_word and scene_words:
            needle = ev.anchor_word.strip().lower()
            if needle:
                # Pass 1: exact token match across all words before substring fallback
                for wt in scene_words:
                    cleaned = wt.word.strip(".,!?;:\"'()-").lower()
                    if cleaned == needle:
                        resolved = max(0.0, (wt.start_sec - timing.start_sec) - 0.15)
                        break
                if resolved is None:
                    for wt in scene_words:
                        cleaned = wt.word.strip(".,!?;:\"'()-").lower()
                        if needle in cleaned:
                            resolved = max(0.0, (wt.start_sec - timing.start_sec) - 0.15)
                            break
        anchor_matched = resolved is not None
        if resolved is None:
            resolved = ev.offset_sec * scale
        new_offset = _clamp(resolved)
        if ev.exit_offset_sec is not None:
            if anchor_matched:
                scaled_span = max(0.05, (float(ev.exit_offset_sec) - ev.offset_sec) * scale)
                scaled_exit = new_offset + scaled_span
            else:
                scaled_exit = float(ev.exit_offset_sec) * scale
            clamped_exit = round(min(timing.total_duration_sec, max(0.0, scaled_exit)), 4)
            new_exit: float | None = clamped_exit if clamped_exit > new_offset else None
        else:
            new_exit = None
        remapped_layers.append(
            dataclasses.replace(ev, offset_sec=new_offset, exit_offset_sec=new_exit)
        )

    remapped_notes_list = []
    for note in scene.speech_notes:
        new_n_off = _scale_and_clamp(note.offset_sec)
        if note.exit_offset_sec is not None:
            clamped_n_exit = round(
                min(timing.total_duration_sec, max(0.0, float(note.exit_offset_sec) * scale)),
                4,
            )
            new_n_exit: float | None = clamped_n_exit if clamped_n_exit > new_n_off else None
        else:
            new_n_exit = None
        remapped_notes_list.append(
            dataclasses.replace(note, offset_sec=new_n_off, exit_offset_sec=new_n_exit)
        )
    remapped_notes = tuple(remapped_notes_list)

    remapped_wbw = scene.word_by_word_title
    if remapped_wbw is not None:
        new_start = _scale_and_clamp(remapped_wbw.start_offset_sec)
        new_step = remapped_wbw.word_step_sec
        if new_step is not None:
            n_words = len([w for w in remapped_wbw.text.strip().split() if w])
            scaled_step = max(0.06, float(new_step) * scale)
            if n_words > 1:
                if max_offset > new_start:
                    max_step = (max_offset - new_start) / float(n_words - 1)
                    scaled_step = min(scaled_step, max_step)
                else:
                    scaled_step = 0.0
            new_step = round(scaled_step, 4)
        remapped_wbw = dataclasses.replace(
            remapped_wbw,
            start_offset_sec=new_start,
            word_step_sec=new_step,
        )

    remapped_payload = scene.layout_payload
    if remapped_payload is not None:
        remapped_payload = dataclasses.replace(
            remapped_payload,
            items=tuple(
                dataclasses.replace(it, offset_sec=_scale_and_clamp(it.offset_sec))
                if it.offset_sec is not None
                else it
                for it in remapped_payload.items
            ),
            nodes=tuple(
                dataclasses.replace(nd, offset_sec=_scale_and_clamp(nd.offset_sec))
                if nd.offset_sec is not None
                else nd
                for nd in remapped_payload.nodes
            ),
            edges=tuple(
                dataclasses.replace(ed, offset_sec=_scale_and_clamp(ed.offset_sec))
                if ed.offset_sec is not None
                else ed
                for ed in remapped_payload.edges
            ),
            spokes=tuple(
                dataclasses.replace(sp, offset_sec=_scale_and_clamp(sp.offset_sec))
                if sp.offset_sec is not None
                else sp
                for sp in remapped_payload.spokes
            ),
            stamps=tuple(
                dataclasses.replace(st, offset_sec=_scale_and_clamp(st.offset_sec))
                if st.offset_sec is not None
                else st
                for st in remapped_payload.stamps
            ),
            left=(
                dataclasses.replace(
                    remapped_payload.left,
                    offset_sec=_scale_and_clamp(remapped_payload.left.offset_sec),
                )
                if remapped_payload.left is not None
                and remapped_payload.left.offset_sec is not None
                else remapped_payload.left
            ),
            right=(
                dataclasses.replace(
                    remapped_payload.right,
                    offset_sec=_scale_and_clamp(remapped_payload.right.offset_sec),
                )
                if remapped_payload.right is not None
                and remapped_payload.right.offset_sec is not None
                else remapped_payload.right
            ),
            lhs=tuple(
                dataclasses.replace(tm, offset_sec=_scale_and_clamp(tm.offset_sec))
                if tm.offset_sec is not None
                else tm
                for tm in remapped_payload.lhs
            ),
            rhs=(
                dataclasses.replace(
                    remapped_payload.rhs,
                    offset_sec=_scale_and_clamp(remapped_payload.rhs.offset_sec),
                )
                if remapped_payload.rhs is not None
                and remapped_payload.rhs.offset_sec is not None
                else remapped_payload.rhs
            ),
        )

    return dataclasses.replace(
        scene,
        incremental_layers=tuple(remapped_layers),
        speech_notes=remapped_notes,
        word_by_word_title=remapped_wbw,
        layout_payload=remapped_payload,
    )


def _remap_layer_offsets(
    scene: Scene,
    timing: SceneAudioTiming,
    scene_words: Sequence[WordTimestamp],
) -> list[float]:
    """Compatibility wrapper returning remapped incremental layer offsets."""
    remapped = remap_scene_timeline(scene, timing, scene_words)
    return [ev.offset_sec for ev in remapped.incremental_layers]


def compute_capped_scene_pauses(episode: EpisodeScript, cfg: ChannelConfig) -> dict[int, float]:
    """Compute per-scene capped pauses without mutating EpisodeScript or script.json."""
    audio_cfg = cfg.audio_mastering or load_audio_mastering_config(repo_root=cfg.repo_root)
    pauses: dict[int, float] = {}
    scenes = episode.scenes
    for idx, scene in enumerate(scenes):
        next_scene = scenes[idx + 1] if idx + 1 < len(scenes) else None
        cap = (
            audio_cfg.section_transition_pause_sec
            if (next_scene is not None and next_scene.layout_template == "section_card")
            else audio_cfg.max_inter_scene_pause_sec
        )
        pauses[scene.scene_number] = round(min(max(0.0, scene.silent_pause_after_sec), cap), 6)
    return pauses


def _resolve_bgm_path(cfg: ChannelConfig, *, use_bgm: bool) -> Path | None:
    if not use_bgm:
        return None
    audio_cfg = cfg.audio_mastering or load_audio_mastering_config(repo_root=cfg.repo_root)
    candidate = Path(audio_cfg.bgm_path)
    if not candidate.is_absolute():
        candidate = (cfg.repo_root / candidate).resolve()
    if candidate.is_file():
        return candidate
    LOGGER.warning(
        "Configured BGM file missing at %s; continuing with voice-only audio.", candidate
    )
    return None


def run_tts_pipeline(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    output_dir: Path,
    *,
    tts_engine: str,
    language: str = "en",
    max_duration_sec: float | None = None,
    use_bgm: bool = True,
) -> dict[str, Any]:
    """Synthesize voiceover, master via 2-pass EBU R128 (+ ducked BGM), and export subtitles."""
    if max_duration_sec is not None and max_duration_sec <= 0:
        raise ValueError(f"--preview-seconds must be > 0 (got {max_duration_sec})")
    audio_dir = output_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    pause_overrides = compute_capped_scene_pauses(episode, cfg)
    adapter = create_tts_adapter(tts_engine, cfg)
    tts_result = adapter.synthesize_with_timings(
        episode,
        audio_dir,
        language=language,
        max_duration_sec=max_duration_sec,
        pause_overrides=pause_overrides,
    )
    raw_wav = tts_result.wav_path
    timestamps = tts_result.word_timestamps
    scene_timings = tts_result.scene_timings

    bgm_wav = _resolve_bgm_path(cfg, use_bgm=use_bgm)
    mastered_wav = audio_dir / f"{episode.episode_id}_{language}_master.wav"
    loudness_stats = master_audio_ebu_r128(raw_wav, mastered_wav, cfg, bgm_wav=bgm_wav)

    ts_json = write_timestamps_json(
        timestamps, audio_dir / f"{episode.episode_id}_{language}_timestamps.json"
    )
    timings_json = write_audio_timings_json(
        scene_timings, audio_dir / f"{episode.episode_id}_{language}_scene_timings.json"
    )
    sub_files: list[str] = []
    for fmt in cfg.voice_profile.subtitles.external_soft_subtitle_formats:
        sub_path = output_dir / f"{episode.episode_id}_{language}.{fmt}"
        if fmt == "srt":
            export_srt(timestamps, sub_path)
        elif fmt == "vtt":
            export_vtt(timestamps, sub_path)
        sub_files.append(str(sub_path))

    return {
        "raw_wav": str(raw_wav),
        "mastered_wav": str(mastered_wav),
        "timestamps_json": str(ts_json),
        "scene_timings_json": str(timings_json),
        "subtitles": sub_files,
        "loudness_stats": loudness_stats,
        "word_count": len(timestamps),
        "word_timestamps": timestamps,
        "scene_timings": scene_timings,
        "total_audio_duration_sec": tts_result.total_duration_sec,
    }


def run_compile_pipeline(
    episode_path: Path,
    output_dir: Path,
    cfg: ChannelConfig,
    *,
    tts_engine: str,
    preview_seconds: float | None = None,
    skip_thumbnails: bool = False,
    use_bgm: bool = True,
    reroll_scenes: str | None = None,
    use_scene_cache: bool = True,
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate, synthesize audio, compile all 4 motion tiers, mux MP4, and polish thumbnails."""
    if preview_seconds is not None and preview_seconds <= 0:
        raise ValueError(f"--preview-seconds must be > 0 (got {preview_seconds})")
    script_path = _resolve_script_path(episode_path, cfg)
    violations = validate_repository_and_episodes(script_path.parent, repo_root=cfg.repo_root)
    if violations:
        formatted = "\n".join(v.format() for v in violations)
        raise RuntimeError(f"Pre-render validation failed:\n{formatted}")

    episode = load_episode_script(script_path, repo_root=cfg.repo_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    reroll_set = parse_reroll_scenes(reroll_scenes, len(episode.scenes))
    eff_cache_dir = cache_dir if cache_dir is not None else (output_dir / ".scene_cache")
    scene_cache = SceneCache(eff_cache_dir, enabled=use_scene_cache)

    # 1. Audio-First Synthesis & 2-pass EBU R128 Mastering
    audio_info = run_tts_pipeline(
        episode,
        cfg,
        output_dir,
        tts_engine=tts_engine,
        max_duration_sec=preview_seconds,
        use_bgm=use_bgm,
    )
    mastered_wav = Path(audio_info["mastered_wav"])
    scene_timings: list[SceneAudioTiming] = audio_info["scene_timings"]
    all_words: list[WordTimestamp] = audio_info["word_timestamps"]
    words_by_scene: dict[int, list[WordTimestamp]] = {}
    for wt in all_words:
        words_by_scene.setdefault(wt.scene_number, []).append(wt)

    # 2. Lazy-load Playwright & OpenCV render stack (allows pure-Python --dry-run / tts)
    try:
        from scripts.render.opencv_compositor import render_ken_burns_clip
        from scripts.render.playwright_stage import (
            FULL_CANVAS_ANIMATED_LAYOUTS,
            PlaywrightStageRenderer,
            launch_stage_browser,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Rendering requires Playwright, OpenCV, Pillow, and NumPy "
            "(install requirements-render.txt)."
        ) from exc

    # 3. Encoder NVENC Preflight (with clean CPU libx264 fallback)
    encoder_args = detect_video_encoder(cfg)

    # 4. Pre-compute deterministic Type B directions & hash cache lookups before launching Chromium
    scene_by_num = {s.scene_number: s for s in episode.scenes}
    ken_burns_flip = False
    scene_mp4_by_num: dict[int, Path] = {}
    render_queue: list[
        tuple[SceneAudioTiming, Scene, list[float], list[WordTimestamp], str, str | None, bool]
    ] = []
    cached_count = 0
    rerolled_count = 0

    for timing in scene_timings:
        scene = scene_by_num[timing.scene_number]
        kb_dir: str | None = None
        if (
            scene.layout_template not in FULL_CANVAS_ANIMATED_LAYOUTS
            and scene.motion_tier == "type_B"
        ):
            kb_dir = "pull_out" if ken_burns_flip else "push_in"
            ken_burns_flip = not ken_burns_flip

        scene_words = words_by_scene.get(scene.scene_number, [])
        remapped_scene = remap_scene_timeline(scene, timing, scene_words)
        remapped_offsets = [ev.offset_sec for ev in remapped_scene.incremental_layers]
        scene_hash = compute_scene_cache_hash(
            episode,
            remapped_scene,
            cfg,
            timing=timing,
            remapped_offsets=remapped_offsets,
            scene_words=scene_words,
            encoder_args=encoder_args,
            ken_burns_direction=kb_dir,
        )
        force_reroll = scene.scene_number in reroll_set
        cached_mp4 = scene_cache.lookup(
            episode.episode_id,
            scene.scene_number,
            scene_hash,
            expected_frame_count=timing.frame_count,
            force_reroll=force_reroll,
        )
        if cached_mp4 is not None:
            scene_mp4_by_num[scene.scene_number] = cached_mp4
            cached_count += 1
        else:
            render_queue.append(
                (
                    timing,
                    remapped_scene,
                    remapped_offsets,
                    scene_words,
                    scene_hash,
                    kb_dir,
                    force_reroll,
                )
            )

    # 5. Per-Scene 4-Tier Visual Rendering for cache misses only
    scenes_work_dir = output_dir / "_scenes_tmp"
    scenes_work_dir.mkdir(parents=True, exist_ok=True)
    renderer = PlaywrightStageRenderer(cfg, recycle_every=5)
    rendered_count = 0

    try:
        if render_queue:
            batch_size = renderer.recycle_every
            for batch_start in range(0, len(render_queue), batch_size):
                batch = render_queue[batch_start : batch_start + batch_size]
                with launch_stage_browser(cfg) as browser:
                    for (
                        timing,
                        scene,
                        remapped_offsets,
                        scene_words,
                        scene_hash,
                        kb_dir,
                        is_reroll,
                    ) in batch:
                        clip_dur = timing.total_duration_sec
                        frame_count = timing.frame_count
                        s_dir = scenes_work_dir / f"scene_{scene.scene_number:03d}"
                        s_dir.mkdir(parents=True, exist_ok=True)
                        scene_mp4 = scenes_work_dir / f"scene_{scene.scene_number:03d}.mp4"

                        if scene.layout_template in FULL_CANVAS_ANIMATED_LAYOUTS:
                            frames_dir, _ = renderer.render_scene_frames(
                                browser,
                                episode,
                                scene,
                                s_dir / "frames",
                                duration_sec=clip_dur,
                                num_frames=frame_count,
                                layer_offsets_sec=remapped_offsets,
                                speech_duration_sec=timing.speech_duration_sec,
                                word_timestamps=scene_words,
                                scene_start_sec=timing.start_sec,
                            )
                            encode_png_sequence_to_mp4(frames_dir, scene_mp4, cfg, encoder_args)
                        elif scene.motion_tier in {"type_A", "static_layered"}:
                            base_png = renderer.render_scene_base_plate(
                                browser, episode, scene, s_dir / "base_plate.png"
                            )
                            ov_dir, _ = renderer.render_scene_frames(
                                browser,
                                episode,
                                scene,
                                s_dir / "overlay",
                                duration_sec=clip_dur,
                                num_frames=frame_count,
                                layer_offsets_sec=remapped_offsets,
                                speech_duration_sec=timing.speech_duration_sec,
                                word_timestamps=scene_words,
                                scene_start_sec=timing.start_sec,
                            )
                            composite_alpha_overlay_to_mp4(
                                base_png,
                                ov_dir,
                                clip_dur,
                                scene_mp4,
                                cfg,
                                encoder_args,
                                num_frames=frame_count,
                            )
                        elif scene.motion_tier == "type_B":
                            base_png = renderer.render_scene_base_plate(
                                browser, episode, scene, s_dir / "ken_burns_base.png"
                            )
                            direction = kb_dir or "push_in"
                            needs_type_b_ov = bool(
                                scene.incremental_layers
                                or scene.kinetic_callouts
                                or scene.speech_notes
                                or scene.word_by_word_title is not None
                            )
                            if needs_type_b_ov:
                                kb_raw_mp4 = s_dir / "kb_raw.mp4"
                                render_ken_burns_clip(
                                    base_png,
                                    clip_dur,
                                    kb_raw_mp4,
                                    cfg,
                                    encoder_args,
                                    direction=direction,
                                    num_frames=frame_count,
                                )
                                ov_dir, _ = renderer.render_scene_frames(
                                    browser,
                                    episode,
                                    scene,
                                    s_dir / "overlay",
                                    duration_sec=clip_dur,
                                    num_frames=frame_count,
                                    force_overlay=True,
                                    layer_offsets_sec=remapped_offsets,
                                    speech_duration_sec=timing.speech_duration_sec,
                                    word_timestamps=scene_words,
                                    scene_start_sec=timing.start_sec,
                                )
                                composite_alpha_overlay_on_video(
                                    kb_raw_mp4,
                                    ov_dir,
                                    frame_count,
                                    scene_mp4,
                                    cfg,
                                    encoder_args,
                                )
                            else:
                                render_ken_burns_clip(
                                    base_png,
                                    clip_dur,
                                    scene_mp4,
                                    cfg,
                                    encoder_args,
                                    direction=direction,
                                    num_frames=frame_count,
                                )
                        else:
                            frames_dir, _ = renderer.render_scene_frames(
                                browser,
                                episode,
                                scene,
                                s_dir / "frames",
                                duration_sec=clip_dur,
                                num_frames=frame_count,
                                layer_offsets_sec=remapped_offsets,
                                speech_duration_sec=timing.speech_duration_sec,
                                word_timestamps=scene_words,
                                scene_start_sec=timing.start_sec,
                            )
                            encode_png_sequence_to_mp4(frames_dir, scene_mp4, cfg, encoder_args)

                        stored_mp4 = scene_cache.store(
                            episode.episode_id,
                            scene.scene_number,
                            scene_hash,
                            scene_mp4,
                            frame_count=frame_count,
                            duration_sec=clip_dur,
                            encoder_args=encoder_args,
                        )
                        scene_mp4_by_num[scene.scene_number] = stored_mp4
                        rendered_count += 1
                        if is_reroll:
                            rerolled_count += 1
                        # Immediately purge temporary RGBA PNGs to protect 20 GB Kaggle disk cap
                        shutil.rmtree(s_dir, ignore_errors=True)

        scene_mp4s = [scene_mp4_by_num[t.scene_number] for t in scene_timings]
        silent_video_mp4 = output_dir / f"{episode.episode_id}_video_only.mp4"
        concat_scene_mp4s(scene_mp4s, silent_video_mp4)

        final_mp4 = output_dir / f"{episode.episode_id}.mp4"
        mux_video_and_audio(
            silent_video_mp4,
            mastered_wav,
            final_mp4,
            cfg,
            encoder_args=encoder_args,
        )
        if silent_video_mp4.exists():
            silent_video_mp4.unlink()
    finally:
        shutil.rmtree(scenes_work_dir, ignore_errors=True)

    cache_stats = CacheStats(
        cached=cached_count,
        rendered=rendered_count,
        rerolled=rerolled_count,
        enabled=use_scene_cache,
        cache_dir=str(eff_cache_dir),
    )
    print(f"Scene cache: {cache_stats.summary_line()}", file=sys.stderr)

    thumb_results: list[dict[str, Any]] = []
    if not skip_thumbnails:
        thumb_results = renderer.render_thumbnails(episode, output_dir / "thumbnails")

    probe = probe_media(final_mp4)
    srt_candidates = [
        Path(p) for p in audio_info.get("subtitles", []) if str(p).lower().endswith(".srt")
    ]
    srt_path = srt_candidates[0] if srt_candidates else None
    media_verification = verify_rendered_media(
        final_mp4,
        scene_timings,
        srt_path,
        cfg,
        probe=probe,
        audio_max_volume_db=probe_audio_max_volume_db(final_mp4),
    )
    # Strip large in-memory dataclass objects from JSON-serializable CLI return payload
    audio_summary = {
        k: v for k, v in audio_info.items() if k not in {"word_timestamps", "scene_timings"}
    }
    return {
        "episode_id": episode.episode_id,
        "output_mp4": str(final_mp4),
        "encoder_args": encoder_args,
        "scene_cache": cache_stats.to_dict(),
        "audio": audio_summary,
        "thumbnails": thumb_results,
        "ffprobe": probe,
        "media_verification": media_verification,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m scripts.cli",
        description="story_factory v2 deterministic 2D media compiler CLI.",
    )
    subparsers = parser.add_subparsers(dest="subcommand")

    tts_parser = subparsers.add_parser(
        "tts",
        help="Run Audio-First TTS synthesis, 2-pass EBU R128 mastering, and .srt/.vtt export.",
    )
    tts_parser.add_argument(
        "--episode", type=Path, required=True, help="Episode dir or script.json."
    )
    tts_parser.add_argument(
        "--out-dir", "--output-dir", dest="output_dir", type=Path, required=True
    )
    tts_parser.add_argument("--tts", choices=["smoke", "chatterbox"], default="chatterbox")
    tts_parser.add_argument("--lang", default="en")
    tts_parser.add_argument(
        "--preview-seconds", "--preview-sec", dest="preview_seconds", type=float, default=None
    )
    tts_parser.add_argument(
        "--no-bgm",
        action="store_true",
        help="Disable background music bed and master voice-only audio.",
    )

    cs_parser = subparsers.add_parser(
        "contact-sheet",
        help="Generate a self-contained offline contact_sheet.html preview (zero TTS/GPU/FFmpeg).",
    )
    cs_parser.add_argument(
        "--episode", type=Path, required=True, help="Episode dir or script.json."
    )
    cs_parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output HTML file path (or directory).",
    )
    cs_parser.add_argument(
        "--out-dir",
        "--output-dir",
        dest="output_dir",
        type=Path,
        default=Path("/tmp/story_factory_out"),
    )
    cs_parser.add_argument("--thumb-width", type=int, default=480)
    cs_parser.add_argument("--image-format", choices=["jpeg", "png"], default="jpeg")
    cs_parser.add_argument("--beat", choices=["peak", "mid", "start"], default="peak")
    cs_parser.add_argument("--scenes", type=str, default=None, help="Scene slice e.g. '1-3,8'.")
    cs_parser.add_argument("--max-scenes", type=int, default=None)
    cs_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate HTML with SVG placeholder thumbnails (zero Chromium/Pillow).",
    )

    parser.add_argument(
        "--episode", type=Path, default=None, help="Episode directory or script.json."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output HTML path when using --contact-sheet.",
    )
    parser.add_argument(
        "--out-dir",
        "--output-dir",
        dest="output_dir",
        type=Path,
        default=Path("/tmp/story_factory_out"),
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Validate schema and print timeline math only."
    )
    parser.add_argument(
        "--contact-sheet",
        action="store_true",
        help="Generate offline contact_sheet.html preview (zero TTS/GPU/FFmpeg).",
    )
    parser.add_argument("--thumb-width", type=int, default=480)
    parser.add_argument("--image-format", choices=["jpeg", "png"], default="jpeg")
    parser.add_argument("--beat", choices=["peak", "mid", "start"], default="peak")
    parser.add_argument("--scenes", type=str, default=None, help="Scene slice e.g. '1-3,8'.")
    parser.add_argument("--max-scenes", type=int, default=None)
    parser.add_argument(
        "--smoke", action="store_true", help="Run 10s CI smoke render using SmokeTTSAdapter."
    )
    parser.add_argument("--tts", choices=["smoke", "chatterbox"], default="chatterbox")
    parser.add_argument(
        "--preview-seconds", "--preview-sec", dest="preview_seconds", type=float, default=None
    )
    parser.add_argument(
        "--skip-thumbnails", action="store_true", help="Skip 3-variant thumbnail export."
    )
    parser.add_argument(
        "--no-bgm",
        action="store_true",
        help="Disable background music bed and master voice-only audio.",
    )
    parser.add_argument(
        "--reroll-scenes",
        type=str,
        default=None,
        help="Comma/range list of scenes to force re-render (e.g. '2,5' or '1-5').",
    )
    parser.add_argument(
        "--no-scene-cache",
        action="store_true",
        help="Disable per-scene hash cache reads and writes for a clean full build.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional persistent scene cache directory (default: <out_dir>/.scene_cache).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "preview_seconds", None) is not None and args.preview_seconds <= 0:
        raise ValueError(f"--preview-seconds must be > 0 (got {args.preview_seconds})")
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    if args.subcommand == "tts":
        script_path = _resolve_script_path(args.episode, cfg)
        episode = load_episode_script(script_path, repo_root=repo_root)
        info = run_tts_pipeline(
            episode,
            cfg,
            args.output_dir,
            tts_engine=args.tts,
            language=args.lang,
            max_duration_sec=args.preview_seconds,
            use_bgm=not args.no_bgm,
        )
        print(json.dumps(info, indent=2))
        return 0

    if args.subcommand == "contact-sheet" or args.contact_sheet:
        from scripts.render.contact_sheet import generate_contact_sheet

        ep_arg = args.episode
        if ep_arg is None and getattr(args, "smoke", False):
            ep_arg = Path(cfg.channel_profile.naming_convention.smoke_fixture_dir)
        if ep_arg is None:
            parser.error("--episode is required for contact-sheet generation.")
        target = args.out if args.out is not None else args.output_dir
        summary = generate_contact_sheet(
            ep_arg,
            target,
            cfg,
            beat_mode=args.beat,
            thumb_width=args.thumb_width,
            image_format=args.image_format,
            scenes_spec=args.scenes,
            max_scenes=args.max_scenes,
            dry_run=args.dry_run,
        )
        print(json.dumps(summary, indent=2))
        return 0

    ep_arg = args.episode
    if ep_arg is None and args.smoke:
        ep_arg = Path(cfg.channel_profile.naming_convention.smoke_fixture_dir)
    if ep_arg is None:
        parser.error("--episode is required unless --smoke is set.")

    script_path = _resolve_script_path(ep_arg, cfg)
    if args.dry_run:
        violations = validate_repository_and_episodes(script_path.parent, repo_root=cfg.repo_root)
        if violations:
            for v in violations:
                print(f"FAIL {v.format()}", file=sys.stderr)
            return 1
        episode = load_episode_script(script_path, repo_root=repo_root)
        if args.preview_seconds is not None:
            episode, preview_meta = slice_episode_for_preview(episode, args.preview_seconds)
            summary = _summarize_timeline(episode, cfg)
            summary["preview"] = preview_meta
        else:
            summary = _summarize_timeline(episode, cfg)
        print(json.dumps(summary, indent=2))
        return 0

    tts_engine = "smoke" if args.smoke else args.tts
    result = run_compile_pipeline(
        script_path,
        args.output_dir,
        cfg,
        tts_engine=tts_engine,
        preview_seconds=args.preview_seconds,
        skip_thumbnails=args.skip_thumbnails,
        use_bgm=not args.no_bgm,
        reroll_scenes=args.reroll_scenes,
        use_scene_cache=not args.no_scene_cache,
        cache_dir=args.cache_dir,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
