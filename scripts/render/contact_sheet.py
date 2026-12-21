#!/usr/bin/env python3
"""Standalone offline contact_sheet.html preview generator (zero TTS/GPU/FFmpeg required)."""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.core.config_loader import (  # noqa: E402
    find_repo_root,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import ChannelConfig, EpisodeScript, Scene  # noqa: E402
from scripts.render.playwright_stage import (  # noqa: E402
    STICKY_STRUCTURED_LAYOUTS,
    PlaywrightStageRenderer,
    _build_base_plate_html,
    _build_font_face_css,
    _build_impact_text_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _build_section_card_html,
    _build_type_c_html,
    _build_type_d_html,
    _format_css_font_family,
    _resolve_rapid_word_flash_beats,
    launch_stage_browser,
    resolve_layout_variant,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import build_sticky_layout_html  # noqa: E402

DEFAULT_THUMB_WIDTH = 480
DEFAULT_JPEG_QUALITY = 82
DEFAULT_BEAT_MODE = "peak"
DEFAULT_IMAGE_FORMAT = "jpeg"
NARRATION_SNIPPET_MAX_CHARS = 140
_VALID_BEAT_MODES = frozenset({"peak", "final", "mid", "start"})
_VALID_IMAGE_FORMATS = frozenset({"jpeg", "png"})


@dataclass(frozen=True)
class ContactSheetCard:
    scene_number: int
    badge: str
    layout_template: str
    motion_tier: str
    block_role: str
    duration_sec: float
    cumulative_start_sec: float
    sample_time_ms: float
    speech_notes_summary: tuple[str, ...]
    callouts_summary: tuple[str, ...]
    props_used: tuple[str, ...]
    narration_snippet: str
    narration_full: str
    thumb_data_uri: str


def _resolve_script_path(episode_arg: Path, cfg: ChannelConfig) -> Path:
    candidate = episode_arg if episode_arg.is_absolute() else (cfg.repo_root / episode_arg)
    if candidate.is_file():
        return candidate.resolve()
    return (candidate / "script.json").resolve()


def _resolve_output_html_path(output_path: Path) -> Path:
    if output_path.suffix.lower() in {".html", ".htm"}:
        return output_path
    return output_path / "contact_sheet.html"


def _compute_thumb_height(thumb_width: int, cfg: ChannelConfig) -> int:
    return max(1, int(round(thumb_width * cfg.height / float(cfg.width))))


def _truncate_text(text: str, max_chars: int = NARRATION_SNIPPET_MAX_CHARS) -> str:
    clean = " ".join(text.strip().split())
    if len(clean) <= max_chars:
        return clean
    cutoff = clean[: max_chars - 3].rsplit(" ", 1)[0]
    if not cutoff or len(cutoff) < max_chars // 2:
        cutoff = clean[: max_chars - 3]
    return f"{cutoff}..."


def _format_mmss(total_sec: float) -> str:
    secs = max(0, int(round(total_sec)))
    mins, rem = divmod(secs, 60)
    return f"{mins:02d}:{rem:02d}"


def _dedupe_keep_order(items: Sequence[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        clean = " ".join(raw.strip().split())
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return tuple(out)


def parse_scene_selection(spec: str | None, total_scenes: int) -> set[int] | None:
    """Parse 1-based scene selection expressions like '1-3' or '1,4,7-9'."""
    if spec is None or not spec.strip():
        return None
    selected: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            pieces = token.split("-", 1)
            start_s, end_s = pieces[0].strip(), pieces[1].strip()
            if not start_s.isdigit() or not end_s.isdigit():
                raise ValueError(f"Invalid scene range token: {token!r}")
            start, end = int(start_s), int(end_s)
            if start < 1 or end < start:
                raise ValueError(f"Invalid scene range bounds: {token!r}")
            for num in range(start, min(end, total_scenes) + 1):
                selected.add(num)
        else:
            if not token.isdigit():
                raise ValueError(f"Invalid scene number token: {token!r}")
            num = int(token)
            if num < 1:
                raise ValueError(f"Scene number must be >= 1: {token!r}")
            if num <= total_scenes:
                selected.add(num)
    if not selected:
        raise ValueError(f"Scene selection {spec!r} matched zero scenes (total={total_scenes}).")
    return selected


def compute_representative_timestamp_ms(
    scene: Scene,
    cfg: ChannelConfig,
    beat_mode: str = DEFAULT_BEAT_MODE,
) -> float:
    """Pick a deterministic representative frame timestamp (ms) for a scene preview."""
    mode = beat_mode.strip().lower()
    if mode not in _VALID_BEAT_MODES:
        raise ValueError(
            f"Unsupported beat_mode {beat_mode!r}; expected {sorted(_VALID_BEAT_MODES)}"
        )
    dur_ms = max(0.0, scene.duration_sec * 1000.0)
    if mode == "start":
        return 0.0
    if mode == "mid":
        return round(dur_ms * 0.5, 2)

    max_offset_ms = 0.0
    for ev in scene.incremental_layers:
        max_offset_ms = max(max_offset_ms, ev.offset_sec * 1000.0)
    for note in scene.speech_notes:
        max_offset_ms = max(max_offset_ms, note.offset_sec * 1000.0)
    if scene.layout_template == "rapid_word_flash":
        for beat in _resolve_rapid_word_flash_beats(scene, duration_sec=scene.duration_sec):
            max_offset_ms = max(max_offset_ms, float(beat["offset_ms"]))
    if scene.motion_tier == "type_C":
        hold_ms = cfg.visual_style.motion_tiers.type_C_min_hold_sec * 1000.0
        max_offset_ms = max(max_offset_ms, max(0.0, dur_ms - hold_ms))
    peak_ms = max_offset_ms + 500.0
    return round(min(dur_ms, max(dur_ms * 0.92, peak_ms)), 2)


def _collect_scene_props(scene: Scene) -> tuple[str, ...]:
    props: list[str] = list(scene.prop_ids)
    for ev in scene.incremental_layers:
        if ev.prop_id:
            props.append(ev.prop_id)
    if scene.column_cards is not None:
        if scene.column_cards.left.prop_id:
            props.append(scene.column_cards.left.prop_id)
        if scene.column_cards.right.prop_id:
            props.append(scene.column_cards.right.prop_id)
    if scene.layout_payload is not None:
        lp = scene.layout_payload
        for item in lp.items:
            if item.prop_id:
                props.append(item.prop_id)
        for col in (lp.left, lp.right):
            if col is None:
                continue
            if col.prop_id:
                props.append(col.prop_id)
            if col.quantity_grid is not None and col.quantity_grid.prop_id:
                props.append(col.quantity_grid.prop_id)
        for node in lp.nodes:
            if node.prop_id:
                props.append(node.prop_id)
        if lp.center is not None and lp.center.prop_id:
            props.append(lp.center.prop_id)
        for spoke in lp.spokes:
            if spoke.prop_id:
                props.append(spoke.prop_id)
        for term in (*lp.lhs, *((lp.rhs,) if lp.rhs is not None else ())):
            if term.prop_id:
                props.append(term.prop_id)
    return _dedupe_keep_order(props)


def _collect_speech_notes(scene: Scene) -> tuple[str, ...]:
    notes: list[str] = [n.text for n in scene.speech_notes if n.text.strip()]
    for ev in scene.incremental_layers:
        if ev.layer_type == "speech_note":
            note_txt = (ev.label or ev.description).strip()
            if note_txt:
                notes.append(note_txt)
    return _dedupe_keep_order(notes)


def _collect_callouts(scene: Scene) -> tuple[str, ...]:
    callouts: list[str] = list(scene.kinetic_callouts)
    for ev in scene.incremental_layers:
        if ev.layer_type == "kinetic_callout" and ev.label:
            callouts.append(ev.label)
    if scene.flash_words:
        callouts.extend(scene.flash_words[:4])
    if scene.layout_payload is not None and scene.layout_payload.title:
        callouts.append(scene.layout_payload.title)
    return _dedupe_keep_order(callouts)


def build_placeholder_thumbnail_uri(
    card: ContactSheetCard,
    colors: dict[str, str],
    width: int,
    height: int,
) -> str:
    """Build a crisp offline SVG data URI placeholder for Chromium-free dry-run previews."""
    bg = colors["bg"]
    ink = colors["ink"]
    primary = colors["primary"]
    accent = colors["accent"]
    card_border = colors.get("surface_card_border", ink)
    muted = colors.get("ink_muted", ink)
    label = card.callouts_summary[0] if card.callouts_summary else (
        card.speech_notes_summary[0] if card.speech_notes_summary else card.block_role
    )
    label_esc = html.escape(_truncate_text(label, 34))
    layout_esc = html.escape(_truncate_text(card.layout_template, 28))
    role_esc = html.escape(_truncate_text(card.block_role, 30))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<rect width="{width}" height="{height}" fill="{bg}"/>'
        f'<rect x="12" y="12" width="{width - 24}" height="{height - 24}" rx="14" '
        f'fill="{colors["clean_white"]}" stroke="{card_border}" stroke-width="3"/>'
        f'<rect x="28" y="28" width="76" height="32" rx="8" fill="{ink}"/>'
        f'<text x="66" y="49" text-anchor="middle" font-family="sans-serif" font-size="16" '
        f'font-weight="800" fill="{colors["thumb_white"]}">{html.escape(card.badge)}</text>'
        f'<rect x="{width - 104}" y="28" width="76" height="32" rx="8" fill="{accent}"/>'
        f'<text x="{width - 66}" y="49" text-anchor="middle" font-family="sans-serif" '
        f'font-size="14" font-weight="800" fill="{ink}">{card.duration_sec:.1f}s</text>'
        f'<text x="{width // 2}" y="{int(height * 0.48)}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="22" font-weight="800" fill="{ink}">'
        f"{label_esc}</text>"
        f'<text x="{width // 2}" y="{int(height * 0.64)}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="15" font-weight="700" fill="{primary}">'
        f"{layout_esc}</text>"
        f'<text x="{width // 2}" y="{int(height * 0.78)}" text-anchor="middle" '
        f'font-family="sans-serif" font-size="13" font-weight="600" fill="{muted}">'
        f"{role_esc} | DRY-RUN</text>"
        f"</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def extract_scene_cards(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    *,
    beat_mode: str = DEFAULT_BEAT_MODE,
    scene_numbers: set[int] | None = None,
    max_scenes: int | None = None,
    thumb_width: int = DEFAULT_THUMB_WIDTH,
    thumb_uris: dict[int, str] | None = None,
) -> list[ContactSheetCard]:
    """Extract ordered ContactSheetCard metadata preserving full-episode cumulative timing."""
    if max_scenes is not None and max_scenes < 1:
        raise ValueError(f"max_scenes must be >= 1, got {max_scenes}")
    colors = resolve_palette_colors(episode, cfg)
    thumb_height = _compute_thumb_height(thumb_width, cfg)

    cum_sec = 0.0
    cards: list[ContactSheetCard] = []
    for scene in episode.scenes:
        start_sec = cum_sec
        cum_sec += scene.duration_sec + scene.silent_pause_after_sec
        if scene_numbers is not None and scene.scene_number not in scene_numbers:
            continue
        layout_name = scene.layout_template or resolve_layout_variant(scene)
        sample_ms = compute_representative_timestamp_ms(scene, cfg, beat_mode=beat_mode)
        draft = ContactSheetCard(
            scene_number=scene.scene_number,
            badge=f"S{scene.scene_number:02d}",
            layout_template=layout_name,
            motion_tier=scene.motion_tier,
            block_role=scene.block_role,
            duration_sec=scene.duration_sec,
            cumulative_start_sec=round(start_sec, 2),
            sample_time_ms=sample_ms,
            speech_notes_summary=_collect_speech_notes(scene),
            callouts_summary=_collect_callouts(scene),
            props_used=_collect_scene_props(scene),
            narration_snippet=_truncate_text(scene.narration),
            narration_full=scene.narration.strip(),
            thumb_data_uri="",
        )
        uri = (
            thumb_uris[scene.scene_number]
            if (thumb_uris is not None and scene.scene_number in thumb_uris)
            else build_placeholder_thumbnail_uri(draft, colors, thumb_width, thumb_height)
        )
        cards.append(
            ContactSheetCard(
                scene_number=draft.scene_number,
                badge=draft.badge,
                layout_template=draft.layout_template,
                motion_tier=draft.motion_tier,
                block_role=draft.block_role,
                duration_sec=draft.duration_sec,
                cumulative_start_sec=draft.cumulative_start_sec,
                sample_time_ms=draft.sample_time_ms,
                speech_notes_summary=draft.speech_notes_summary,
                callouts_summary=draft.callouts_summary,
                props_used=draft.props_used,
                narration_snippet=draft.narration_snippet,
                narration_full=draft.narration_full,
                thumb_data_uri=uri,
            )
        )
        if max_scenes is not None and len(cards) >= max_scenes:
            break
    return cards


def _encode_image_data_uri(
    img: Any,
    thumb_width: int,
    thumb_height: int,
    *,
    image_format: str,
    jpeg_quality: int,
    resampling: Any,
) -> str:
    resized = img.resize((thumb_width, thumb_height), resampling)
    buf = io.BytesIO()
    fmt = image_format.lower()
    if fmt == "png":
        resized.save(buf, format="PNG", optimize=True)
        mime = "png"
    else:
        resized.convert("RGB").save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
        mime = "jpeg"
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/{mime};base64,{b64}"


def _build_full_canvas_scene_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    if scene.layout_template == "section_card":
        return _build_section_card_html(episode, scene, cfg, colors)
    if scene.layout_template == "impact_text":
        return _build_impact_text_html(episode, scene, cfg, colors)
    if scene.layout_template == "rapid_word_flash":
        return _build_rapid_word_flash_html(
            episode,
            scene,
            cfg,
            colors,
            duration_sec=scene.duration_sec,
        )
    if scene.layout_template in STICKY_STRUCTURED_LAYOUTS:
        return build_sticky_layout_html(
            episode,
            scene,
            cfg,
            colors,
            duration_sec=scene.duration_sec,
            enable_microlife=False,
        )
    if scene.motion_tier == "type_C":
        return _build_type_c_html(
            scene,
            cfg,
            colors,
            episode=episode,
            duration_sec=scene.duration_sec,
        )
    return _build_type_d_html(scene, cfg, colors)


def _capture_scene_thumbnails_chromium(
    episode: EpisodeScript,
    scenes: Sequence[Scene],
    cfg: ChannelConfig,
    *,
    beat_mode: str = DEFAULT_BEAT_MODE,
    thumb_width: int = DEFAULT_THUMB_WIDTH,
    image_format: str = DEFAULT_IMAGE_FORMAT,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    recycle_every: int = 12,
) -> dict[int, str]:
    """Capture 1 representative composited frame per scene using headless Chromium + Pillow."""
    from PIL import Image

    colors = resolve_palette_colors(episode, cfg)
    thumb_height = _compute_thumb_height(thumb_width, cfg)
    renderer = PlaywrightStageRenderer(cfg, recycle_every=recycle_every)
    uris: dict[int, str] = {}
    batch_size = max(1, recycle_every)

    with tempfile.TemporaryDirectory(prefix="sf_contact_sheet_") as tmp_str:
        tmp_dir = Path(tmp_str)
        for batch_start in range(0, len(scenes), batch_size):
            batch = scenes[batch_start : batch_start + batch_size]
            with launch_stage_browser(cfg) as browser:
                for scene in batch:
                    sample_ms = compute_representative_timestamp_ms(
                        scene, cfg, beat_mode=beat_mode
                    )
                    is_full_canvas = (
                        scene.layout_template == "section_card"
                        or scene.layout_template == "impact_text"
                        or scene.layout_template == "rapid_word_flash"
                        or scene.layout_template in STICKY_STRUCTURED_LAYOUTS
                        or scene.motion_tier in {"type_C", "type_D"}
                    )
                    if is_full_canvas:
                        html_doc = _build_full_canvas_scene_html(episode, scene, cfg, colors)
                        html_path = tmp_dir / f"s{scene.scene_number:03d}_full.html"
                        ctx, page = renderer._new_page(browser, cfg.width, cfg.height)
                        try:
                            renderer._load_html(page, html_path, html_doc)
                            page.evaluate(f"window.__SF_STEP_TO({sample_ms:.4f})")
                            raw_bytes = page.screenshot(type="png", omit_background=False)
                        finally:
                            ctx.close()
                        with Image.open(io.BytesIO(raw_bytes)) as img:
                            uris[scene.scene_number] = _encode_image_data_uri(
                                img.convert("RGB"),
                                thumb_width,
                                thumb_height,
                                image_format=image_format,
                                jpeg_quality=jpeg_quality,
                                resampling=Image.Resampling.LANCZOS,
                            )
                    else:
                        base_html = _build_base_plate_html(episode, scene, cfg, colors)
                        base_path = tmp_dir / f"s{scene.scene_number:03d}_base.html"
                        ctx_b, page_b = renderer._new_page(browser, cfg.width, cfg.height)
                        try:
                            renderer._load_html(page_b, base_path, base_html)
                            page_b.evaluate("window.__SF_STEP_TO(0)")
                            base_bytes = page_b.screenshot(type="png", omit_background=False)
                        finally:
                            ctx_b.close()

                        needs_overlay = bool(
                            scene.incremental_layers
                            or scene.kinetic_callouts
                            or scene.speech_notes
                            or scene.word_by_word_title is not None
                        )
                        if needs_overlay:
                            ov_html = _build_overlay_html(
                                episode,
                                scene,
                                cfg,
                                colors,
                                enable_microlife=False,
                            )
                            ov_path = tmp_dir / f"s{scene.scene_number:03d}_ov.html"
                            ctx_o, page_o = renderer._new_page(browser, cfg.width, cfg.height)
                            try:
                                renderer._load_html(page_o, ov_path, ov_html)
                                page_o.evaluate(f"window.__SF_STEP_TO({sample_ms:.4f})")
                                ov_bytes = page_o.screenshot(type="png", omit_background=True)
                            finally:
                                ctx_o.close()
                            with (
                                Image.open(io.BytesIO(base_bytes)) as base_img,
                                Image.open(io.BytesIO(ov_bytes)) as ov_img,
                            ):
                                composited = Image.alpha_composite(
                                    base_img.convert("RGBA"),
                                    ov_img.convert("RGBA"),
                                )
                                uris[scene.scene_number] = _encode_image_data_uri(
                                    composited,
                                    thumb_width,
                                    thumb_height,
                                    image_format=image_format,
                                    jpeg_quality=jpeg_quality,
                                    resampling=Image.Resampling.LANCZOS,
                                )
                        else:
                            with Image.open(io.BytesIO(base_bytes)) as base_img:
                                uris[scene.scene_number] = _encode_image_data_uri(
                                    base_img.convert("RGB"),
                                    thumb_width,
                                    thumb_height,
                                    image_format=image_format,
                                    jpeg_quality=jpeg_quality,
                                    resampling=Image.Resampling.LANCZOS,
                                )
    return uris


def _build_contact_sheet_root_vars(colors: dict[str, str]) -> str:
    return (
        f"--cs-bg: {colors['bg']};"
        f"--cs-card: {colors['clean_white']};"
        f"--cs-border: {colors['surface_card_border']};"
        f"--cs-ink: {colors['ink']};"
        f"--cs-muted: {colors['ink_muted']};"
        f"--cs-night: {colors['night']};"
        f"--cs-cobalt: {colors['cobalt']};"
        f"--cs-accent: {colors['highlight']};"
        f"--cs-accent-soft: {colors['highlight_soft_yellow']};"
        f"--cs-positive: {colors['positive']};"
        f"--cs-warning: {colors['warning']};"
        f"--cs-white: {colors['thumb_white']};"
    )


def build_contact_sheet_html(
    episode: EpisodeScript,
    cards: Sequence[ContactSheetCard],
    cfg: ChannelConfig,
    *,
    dry_run: bool = False,
) -> str:
    """Assemble a self-contained offline contact_sheet.html string (zero external resources)."""
    colors = resolve_palette_colors(episode, cfg)
    root_vars = _build_contact_sheet_root_vars(colors)
    font_family = _format_css_font_family(cfg.visual_style.typography.primary_font)
    font_face_css = _build_font_face_css(cfg)
    preset = html.escape(episode.visual_preset or "default")
    mode_label = "DRY-RUN" if dry_run else "CHROMIUM PREVIEW"
    mode_cls = "mode-dry" if dry_run else "mode-live"

    layout_counts = Counter(c.layout_template for c in cards)
    filter_buttons: list[str] = [
        f'<button type="button" class="filter-btn active" data-filter-layout="all">'
        f"All ({len(cards)})</button>"
    ]
    for layout_name, count in sorted(layout_counts.items()):
        esc = html.escape(layout_name)
        filter_buttons.append(
            f'<button type="button" class="filter-btn" data-filter-layout="{esc}">'
            f"{esc} ({count})</button>"
        )

    card_html_parts: list[str] = []
    lb_records: list[dict[str, Any]] = []
    for idx, card in enumerate(cards):
        search_blob = " ".join(
            [
                card.badge,
                card.layout_template,
                card.block_role,
                card.motion_tier,
                " ".join(card.speech_notes_summary),
                " ".join(card.callouts_summary),
                " ".join(card.props_used),
                card.narration_full,
            ]
        ).lower()
        callout_items = [
            f'<span class="tag-note">NOTE: {html.escape(n)}</span>'
            for n in card.speech_notes_summary[:2]
        ]
        callout_items.extend(
            f'<span class="tag-callout">{html.escape(c)}</span>'
            for c in card.callouts_summary[:3]
        )
        callout_html = (
            "".join(callout_items)
            if callout_items
            else '<span class="tag-empty">No notes or callouts</span>'
        )
        props_html = "".join(
            f'<span class="prop-chip">{html.escape(p)}</span>' for p in card.props_used[:5]
        )
        props_row = f'<div class="card-props">{props_html}</div>' if props_html else ""
        card_html_parts.append(
            f'<article class="scene-card" tabindex="0" role="button" '
            f'data-card-index="{idx}" '
            f'data-scene-number="{card.scene_number}" '
            f'data-layout="{html.escape(card.layout_template)}" '
            f'data-search="{html.escape(search_blob)}">'
            f'<div class="thumb-wrap">'
            f'<img class="card-thumb" src="{card.thumb_data_uri}" '
            f'alt="{html.escape(card.badge)} {html.escape(card.layout_template)}" loading="lazy"/>'
            f'<span class="scene-badge">{html.escape(card.badge)}</span>'
            f'<span class="scene-duration">{card.duration_sec:.1f}s</span>'
            f"</div>"
            f'<div class="card-body">'
            f'<div class="pill-row">'
            f'<span class="pill-layout">{html.escape(card.layout_template)}</span>'
            f'<span class="pill-role">{html.escape(card.block_role)}</span>'
            f"</div>"
            f'<div class="card-callouts">{callout_html}</div>'
            f'<p class="card-narration">{html.escape(card.narration_snippet)}</p>'
            f"{props_row}"
            f"</div>"
            f"</article>"
        )
        lb_records.append(
            {
                "badge": card.badge,
                "scene_number": card.scene_number,
                "layout_template": card.layout_template,
                "motion_tier": card.motion_tier,
                "block_role": card.block_role,
                "duration_sec": card.duration_sec,
                "start_mmss": _format_mmss(card.cumulative_start_sec),
                "sample_time_ms": card.sample_time_ms,
                "speech_notes": list(card.speech_notes_summary),
                "callouts": list(card.callouts_summary),
                "props": list(card.props_used),
                "narration": card.narration_full,
                "src": card.thumb_data_uri,
            }
        )

    lb_json = json.dumps(lb_records).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{html.escape(episode.episode_id)} Contact Sheet - {html.escape(episode.title)}</title>
<style>
  {font_face_css}
  :root {{
    {root_vars}
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    background: var(--cs-bg); color: var(--cs-ink);
    font-family: {font_family};
    line-height: 1.4;
  }}
  .cs-header {{
    background: var(--cs-night); color: var(--cs-white);
    padding: 20px 24px;
    border-bottom: 4px solid var(--cs-accent);
  }}
  .cs-header-top {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 12px;
    justify-content: space-between;
  }}
  .cs-title {{
    margin: 0; font-size: 22px; font-weight: 800; letter-spacing: -0.01em;
  }}
  .cs-meta {{
    margin-top: 8px; display: flex; flex-wrap: wrap; gap: 10px;
    font-size: 13px; opacity: 0.92;
  }}
  .meta-pill {{
    background: rgba(255, 255, 255, 0.14);
    padding: 3px 10px; border-radius: 999px; font-weight: 700;
  }}
  .mode-pill {{
    padding: 4px 12px; border-radius: 999px;
    font-size: 12px; font-weight: 800; letter-spacing: 0.04em;
  }}
  .mode-live {{ background: var(--cs-positive); color: var(--cs-white); }}
  .mode-dry {{ background: var(--cs-accent); color: var(--cs-ink); }}
  .cs-toolbar {{
    position: sticky; top: 0; z-index: 20;
    background: var(--cs-card);
    border-bottom: 2px solid var(--cs-border);
    padding: 12px 24px;
    display: flex; flex-wrap: wrap; gap: 10px;
    align-items: center; justify-content: space-between;
  }}
  #layout-filter-bar {{
    display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
  }}
  .filter-btn {{
    border: 2px solid var(--cs-border); background: var(--cs-bg);
    color: var(--cs-ink); font-family: inherit;
    font-size: 12px; font-weight: 700;
    padding: 5px 10px; border-radius: 999px; cursor: pointer;
  }}
  .filter-btn:hover {{ border-color: var(--cs-cobalt); }}
  .filter-btn.active {{
    background: var(--cs-cobalt); color: var(--cs-white);
    border-color: var(--cs-cobalt);
  }}
  .toolbar-right {{
    display: flex; align-items: center; gap: 10px;
  }}
  #scene-search {{
    padding: 6px 12px; border: 2px solid var(--cs-border);
    border-radius: 8px; font-family: inherit; font-size: 13px;
    min-width: 210px; background: var(--cs-bg); color: var(--cs-ink);
  }}
  #visible-count {{
    font-size: 12px; font-weight: 700; color: var(--cs-muted);
    white-space: nowrap;
  }}
  #contact-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 18px;
    padding: 20px 24px 48px;
    max-width: 1680px;
    margin: 0 auto;
  }}
  .scene-card {{
    background: var(--cs-card);
    border: 2.5px solid var(--cs-ink);
    border-radius: 14px;
    overflow: hidden;
    display: flex; flex-direction: column;
    cursor: pointer;
    box-shadow: 0 4px 0 rgba(26, 29, 36, 0.14);
    transition: transform 0.12s ease, box-shadow 0.12s ease;
  }}
  .scene-card:hover, .scene-card:focus-visible {{
    transform: translateY(-2px);
    box-shadow: 0 7px 0 rgba(43, 89, 195, 0.28);
    outline: 3px solid var(--cs-cobalt);
    outline-offset: 2px;
  }}
  .scene-card.hidden {{ display: none; }}
  .thumb-wrap {{
    position: relative; aspect-ratio: 16 / 9;
    background: var(--cs-night); overflow: hidden;
    border-bottom: 2px solid var(--cs-ink);
  }}
  .card-thumb {{
    width: 100%; height: 100%; object-fit: cover; display: block;
  }}
  .scene-badge {{
    position: absolute; left: 8px; top: 8px;
    background: var(--cs-ink); color: var(--cs-white);
    font-size: 12px; font-weight: 800;
    padding: 2px 8px; border-radius: 6px;
  }}
  .scene-duration {{
    position: absolute; right: 8px; bottom: 8px;
    background: var(--cs-accent); color: var(--cs-ink);
    font-size: 12px; font-weight: 800;
    padding: 2px 8px; border-radius: 6px;
    border: 1.5px solid var(--cs-ink);
  }}
  .card-body {{
    padding: 10px 12px 12px;
    display: flex; flex-direction: column; gap: 7px; flex: 1;
  }}
  .pill-row {{
    display: flex; flex-wrap: wrap; gap: 5px;
  }}
  .pill-layout {{
    background: var(--cs-cobalt); color: var(--cs-white);
    font-size: 11px; font-weight: 800;
    padding: 2px 8px; border-radius: 999px;
  }}
  .pill-role {{
    background: var(--cs-accent-soft); color: var(--cs-ink);
    border: 1px solid var(--cs-border);
    font-size: 11px; font-weight: 700;
    padding: 2px 8px; border-radius: 999px;
  }}
  .card-callouts {{
    display: flex; flex-wrap: wrap; gap: 4px; font-size: 11px;
  }}
  .tag-callout {{
    background: var(--cs-bg); color: var(--cs-ink);
    border: 1px solid var(--cs-border);
    padding: 2px 6px; border-radius: 5px; font-weight: 700;
  }}
  .tag-note {{
    background: var(--cs-accent-soft); color: var(--cs-ink);
    border: 1px solid var(--cs-accent);
    padding: 2px 6px; border-radius: 5px; font-weight: 800;
  }}
  .tag-empty {{ color: var(--cs-muted); font-style: italic; }}
  .card-narration {{
    margin: 0; font-size: 12.5px; color: var(--cs-ink); flex: 1;
  }}
  .card-props {{
    display: flex; flex-wrap: wrap; gap: 4px;
    padding-top: 4px; border-top: 1px dashed var(--cs-border);
  }}
  .prop-chip {{
    font-size: 10.5px; font-weight: 700; color: var(--cs-muted);
    background: var(--cs-bg); padding: 1px 6px; border-radius: 4px;
  }}
  #lightbox {{
    position: fixed; inset: 0; z-index: 100;
    background: rgba(11, 19, 43, 0.86);
    display: none; align-items: center; justify-content: center;
    padding: 24px;
  }}
  #lightbox.open {{ display: flex; }}
  .lb-dialog {{
    background: var(--cs-card); color: var(--cs-ink);
    border: 3px solid var(--cs-ink); border-radius: 16px;
    max-width: 960px; width: 100%; max-height: 92vh;
    overflow: auto; padding: 16px 20px 20px;
  }}
  .lb-top {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    margin-bottom: 12px;
  }}
  .lb-title {{ margin: 0; font-size: 18px; font-weight: 800; }}
  .lb-actions {{ display: flex; gap: 6px; }}
  .lb-btn {{
    border: 2px solid var(--cs-ink); background: var(--cs-bg);
    color: var(--cs-ink); font-family: inherit;
    font-size: 12px; font-weight: 800;
    padding: 5px 10px; border-radius: 8px; cursor: pointer;
  }}
  .lb-btn:hover {{ background: var(--cs-accent); }}
  #lb-img {{
    width: 100%; height: auto; border-radius: 10px;
    border: 2px solid var(--cs-ink); display: block;
    background: var(--cs-night);
  }}
  .lb-meta {{
    margin-top: 12px; display: flex; flex-wrap: wrap; gap: 6px;
  }}
  .lb-narration {{
    margin: 10px 0 0; font-size: 14.5px; color: var(--cs-ink);
  }}
  .lb-details {{
    margin-top: 10px; font-size: 12.5px; color: var(--cs-muted);
    display: flex; flex-direction: column; gap: 4px;
  }}
</style>
</head>
<body>
  <header class="cs-header">
    <div class="cs-header-top">
      <h1 class="cs-title">{html.escape(episode.episode_id)} — {html.escape(episode.title)}</h1>
      <span class="mode-pill {mode_cls}">{mode_label}</span>
    </div>
    <div class="cs-meta">
      <span class="meta-pill">slug: {html.escape(episode.slug)}</span>
      <span class="meta-pill">preset: {preset}</span>
      <span class="meta-pill">scenes: {len(cards)} / {len(episode.scenes)}</span>
      <span class="meta-pill">runtime: {_format_mmss(episode.total_duration_sec)}</span>
    </div>
  </header>
  <nav class="cs-toolbar" aria-label="Contact sheet filters">
    <div id="layout-filter-bar">
      {"".join(filter_buttons)}
    </div>
    <div class="toolbar-right">
      <input id="scene-search" type="search" placeholder="Filter text, props, roles..." />
      <span id="visible-count">Showing {len(cards)} of {len(cards)}</span>
    </div>
  </nav>
  <main id="contact-grid">
    {"".join(card_html_parts)}
  </main>
  <div id="lightbox" role="dialog" aria-modal="true" aria-hidden="true">
    <div class="lb-dialog" id="lb-dialog">
      <div class="lb-top">
        <h2 class="lb-title" id="lb-title"></h2>
        <div class="lb-actions">
          <button type="button" class="lb-btn" id="lb-prev">Prev</button>
          <button type="button" class="lb-btn" id="lb-next">Next</button>
          <button type="button" class="lb-btn" id="lb-close">Close</button>
        </div>
      </div>
      <img id="lb-img" alt="Zoomed scene preview" />
      <div class="lb-meta" id="lb-meta"></div>
      <p class="lb-narration" id="lb-narration"></p>
      <div class="lb-details" id="lb-details"></div>
    </div>
  </div>
  <script>
    const CARDS = {lb_json};
    const filterBar = document.getElementById('layout-filter-bar');
    const searchInput = document.getElementById('scene-search');
    const visibleCountEl = document.getElementById('visible-count');
    const cardEls = Array.from(document.querySelectorAll('.scene-card'));
    const lightbox = document.getElementById('lightbox');
    const lbImg = document.getElementById('lb-img');
    const lbTitle = document.getElementById('lb-title');
    const lbMeta = document.getElementById('lb-meta');
    const lbNarration = document.getElementById('lb-narration');
    const lbDetails = document.getElementById('lb-details');
    const lbClose = document.getElementById('lb-close');
    const lbPrev = document.getElementById('lb-prev');
    const lbNext = document.getElementById('lb-next');

    let activeLayout = 'all';
    let activeIdx = -1;

    function applyFilters() {{
      const q = (searchInput.value || '').trim().toLowerCase();
      let shown = 0;
      for (const el of cardEls) {{
        const matchLayout = activeLayout === 'all' || el.dataset.layout === activeLayout;
        const matchSearch = !q || (el.dataset.search || '').includes(q);
        const visible = matchLayout && matchSearch;
        el.classList.toggle('hidden', !visible);
        if (visible) shown++;
      }}
      visibleCountEl.textContent = `Showing ${{shown}} of ${{cardEls.length}}`;
    }}

    function visibleIndices() {{
      return cardEls
        .filter((el) => !el.classList.contains('hidden'))
        .map((el) => Number(el.dataset.cardIndex));
    }}

    function openLightbox(idx) {{
      const item = CARDS[idx];
      if (!item) return;
      activeIdx = idx;
      lbImg.src = item.src;
      lbImg.alt = `${{item.badge}} ${{item.layout_template}}`;
      lbTitle.textContent = (
        `${{item.badge}} — ${{item.layout_template}} (${{item.duration_sec.toFixed(1)}}s)`
      );
      lbMeta.innerHTML = '';
      for (const [cls, txt] of [
        ['pill-layout', item.layout_template],
        ['pill-role', item.block_role],
        ['tag-callout', `tier: ${{item.motion_tier}}`],
        ['tag-callout', `at ${{item.start_mmss}} (sample ${{Math.round(item.sample_time_ms)}}ms)`],
      ]) {{
        const sp = document.createElement('span');
        sp.className = cls;
        sp.textContent = txt;
        lbMeta.appendChild(sp);
      }}
      lbNarration.textContent = item.narration;
      const lines = [];
      if (item.speech_notes.length) lines.push(`Speech notes: ${{item.speech_notes.join(' | ')}}`);
      if (item.callouts.length) lines.push(`Callouts: ${{item.callouts.join(' | ')}}`);
      if (item.props.length) lines.push(`Props: ${{item.props.join(', ')}}`);
      lbDetails.innerHTML = '';
      for (const line of lines) {{
        const div = document.createElement('div');
        div.textContent = line;
        lbDetails.appendChild(div);
      }}
      lightbox.classList.add('open');
      lightbox.setAttribute('aria-hidden', 'false');
    }}

    function closeLightbox() {{
      lightbox.classList.remove('open');
      lightbox.setAttribute('aria-hidden', 'true');
      activeIdx = -1;
    }}

    function stepLightbox(delta) {{
      const vis = visibleIndices();
      if (!vis.length) return;
      const pos = vis.indexOf(activeIdx);
      const nextPos = pos === -1 ? 0 : (pos + delta + vis.length) % vis.length;
      openLightbox(vis[nextPos]);
    }}

    filterBar.addEventListener('click', (ev) => {{
      const btn = ev.target.closest('.filter-btn');
      if (!btn) return;
      activeLayout = btn.dataset.filterLayout || 'all';
      for (const b of filterBar.querySelectorAll('.filter-btn')) {{
        b.classList.toggle('active', b === btn);
      }}
      applyFilters();
    }});

    searchInput.addEventListener('input', applyFilters);

    for (const el of cardEls) {{
      el.addEventListener('click', () => openLightbox(Number(el.dataset.cardIndex)));
      el.addEventListener('keydown', (ev) => {{
        if (ev.key === 'Enter' || ev.key === ' ') {{
          ev.preventDefault();
          openLightbox(Number(el.dataset.cardIndex));
        }}
      }});
    }}

    lbClose.addEventListener('click', closeLightbox);
    lbPrev.addEventListener('click', () => stepLightbox(-1));
    lbNext.addEventListener('click', () => stepLightbox(1));
    lightbox.addEventListener('click', (ev) => {{
      if (ev.target === lightbox) closeLightbox();
    }});
    document.addEventListener('keydown', (ev) => {{
      if (!lightbox.classList.contains('open')) return;
      if (ev.key === 'Escape') closeLightbox();
      else if (ev.key === 'ArrowLeft') stepLightbox(-1);
      else if (ev.key === 'ArrowRight') stepLightbox(1);
    }});
  </script>
</body>
</html>
"""


def generate_contact_sheet(
    episode_path: Path,
    output_path: Path,
    cfg: ChannelConfig,
    *,
    beat_mode: str = DEFAULT_BEAT_MODE,
    thumb_width: int = DEFAULT_THUMB_WIDTH,
    image_format: str = DEFAULT_IMAGE_FORMAT,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    scenes_spec: str | None = None,
    max_scenes: int | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Generate a self-contained offline contact_sheet.html for an episode script."""
    t0 = time.monotonic()
    if thumb_width < 64:
        raise ValueError(f"thumb_width must be >= 64, got {thumb_width}")
    fmt = image_format.strip().lower()
    if fmt not in _VALID_IMAGE_FORMATS:
        raise ValueError(f"Unsupported image_format {image_format!r}; use jpeg or png.")

    script_path = _resolve_script_path(episode_path, cfg)
    episode = load_episode_script(script_path, repo_root=cfg.repo_root)
    scene_nums = parse_scene_selection(scenes_spec, len(episode.scenes))
    selected_scenes = [
        s for s in episode.scenes if scene_nums is None or s.scene_number in scene_nums
    ]
    if max_scenes is not None:
        if max_scenes < 1:
            raise ValueError(f"max_scenes must be >= 1, got {max_scenes}")
        selected_scenes = selected_scenes[:max_scenes]

    thumb_uris: dict[int, str] | None = None
    if not dry_run:
        thumb_uris = _capture_scene_thumbnails_chromium(
            episode,
            selected_scenes,
            cfg,
            beat_mode=beat_mode,
            thumb_width=thumb_width,
            image_format=fmt,
            jpeg_quality=jpeg_quality,
        )

    cards = extract_scene_cards(
        episode,
        cfg,
        beat_mode=beat_mode,
        scene_numbers=scene_nums,
        max_scenes=max_scenes,
        thumb_width=thumb_width,
        thumb_uris=thumb_uris,
    )
    html_doc = build_contact_sheet_html(episode, cards, cfg, dry_run=dry_run)
    out_html = _resolve_output_html_path(output_path)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html_doc, encoding="utf-8")
    elapsed = round(time.monotonic() - t0, 3)

    return {
        "episode_id": episode.episode_id,
        "output_html": str(out_html),
        "scene_count": len(cards),
        "total_episode_scenes": len(episode.scenes),
        "dry_run": dry_run,
        "beat_mode": beat_mode,
        "thumb_width": thumb_width,
        "thumb_height": _compute_thumb_height(thumb_width, cfg),
        "image_format": fmt,
        "layouts": dict(sorted(Counter(c.layout_template for c in cards).items())),
        "html_bytes": out_html.stat().st_size,
        "elapsed_sec": elapsed,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m scripts.render.contact_sheet",
        description="Generate a self-contained offline contact_sheet.html preview (no TTS/FFmpeg).",
    )
    parser.add_argument("--episode", type=Path, required=True, help="Episode dir or script.json.")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output HTML file path (or directory).",
    )
    parser.add_argument(
        "--out-dir",
        "--output-dir",
        dest="output_dir",
        type=Path,
        default=Path("/tmp/story_factory_out"),
        help="Output directory if --out is omitted.",
    )
    parser.add_argument("--thumb-width", type=int, default=DEFAULT_THUMB_WIDTH)
    parser.add_argument(
        "--image-format", choices=sorted(_VALID_IMAGE_FORMATS), default=DEFAULT_IMAGE_FORMAT
    )
    parser.add_argument("--beat", choices=["peak", "mid", "start"], default=DEFAULT_BEAT_MODE)
    parser.add_argument("--scenes", type=str, default=None, help="Scene slice e.g. '1-3,8'.")
    parser.add_argument("--max-scenes", type=int, default=None)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Generate HTML using SVG placeholder thumbnails (zero Chromium/Pillow).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_channel_config(repo_root=find_repo_root())
    target = args.out if args.out is not None else args.output_dir
    summary = generate_contact_sheet(
        args.episode,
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


if __name__ == "__main__":
    raise SystemExit(main())
