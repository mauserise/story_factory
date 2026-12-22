"""Modular HTML/SVG builders for the 7 Sticky Academy structured 2D layouts."""

from __future__ import annotations

import base64
import html
import json
import math
from pathlib import Path
from typing import Any

from scripts.core.contracts import (
    ChannelConfig,
    CharacterCastMember,
    EpisodeScript,
    EquationTermSpec,
    EvidenceChartPoint,
    FlowEdgeSpec,
    FlowNodeSpec,
    HubCenterSpec,
    HubSpokeSpec,
    LayoutListItem,
    LayoutPayload,
    Scene,
    SplitColumnSpec,
    StampBadgeSpec,
)
from scripts.render.theme_and_assets import (
    ALL_VALID_POSES,
    CARD_FRAME_LAYOUTS,
    STICKER_BOARD_PRESETS,
    VALID_CHARACTER_STYLES,
    VALID_EXPRESSIONS,
    apply_sub_beat_progression,
    build_post_font_refit_js,
    compute_sub_beat_active_windows,
    is_static_camera_locked,
    iter_layout_payload_offsets,
    resolve_backdrop_asset,
    resolve_scene_sub_beats,
    resolve_scene_theme,
    resolve_tone_foreground,
)

_GRID_SHAPE_BY_COUNT: dict[int, tuple[int, int]] = {
    1: (1, 1),
    2: (2, 1),
    3: (3, 1),
    4: (2, 2),
    5: (3, 2),
    6: (3, 2),
    7: (4, 2),
    8: (4, 2),
    9: (3, 3),
    10: (4, 3),
    11: (4, 3),
    12: (4, 3),
    13: (4, 4),
    14: (4, 4),
    15: (4, 4),
    16: (4, 4),
    17: (5, 4),
    18: (5, 4),
    19: (5, 4),
    20: (5, 4),
    21: (6, 4),
    22: (6, 4),
    23: (6, 4),
    24: (6, 4),
}

_STAGE_PAD_X = 14
_STAGE_PAD_Y = 12
_SAFE_TOP_RATIO = 0.076
_SAFE_BOTTOM_RATIO = 0.774


def _pw() -> Any:
    """Lazy-import playwright_stage helpers to avoid circular imports."""
    from scripts.render import playwright_stage

    return playwright_stage


def compute_sticky_safe_rect(cfg: ChannelConfig) -> dict[str, int]:
    """Compute subtitle-safe stage rect strictly inside channel safe margins."""
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_top = int(round(h * _SAFE_TOP_RATIO))
    safe_bottom = int(round(h * _SAFE_BOTTOM_RATIO))
    return {
        "x": safe_x,
        "y": safe_top,
        "w": w - 2 * safe_x,
        "h": safe_bottom - safe_top,
        "right": w - safe_x,
        "bottom": safe_bottom,
    }


def compute_quantity_grid_geometry(count: int, avail_w: int, avail_h: int) -> dict[str, int]:
    """Return balanced cols/rows/item_size/gap strictly fitting count items inside avail box."""
    n = max(1, min(24, int(count)))
    cols, rows = _GRID_SHAPE_BY_COUNT[n]
    gap = 12 if n <= 6 else (10 if n <= 12 else 8)
    max_w = max(16, (avail_w - (cols - 1) * gap) // cols)
    max_h = max(16, (avail_h - (rows - 1) * gap) // rows)
    item_size = min(max_w, max_h, 168)
    return {
        "cols": cols,
        "rows": rows,
        "item_size": item_size,
        "gap": gap,
        "grid_w": cols * item_size + (cols - 1) * gap,
        "grid_h": rows * item_size + (rows - 1) * gap,
    }


def _resolve_colors_with_sticky_tokens(colors: dict[str, str]) -> dict[str, str]:
    merged = dict(colors)
    merged.setdefault("chalkboard_surface", colors["night"])
    merged.setdefault("chalkboard_wood_frame", colors["highlight"])
    merged.setdefault("chalkboard_wood_trim", colors["ink"])
    merged.setdefault("chalkboard_chalk_text", colors["thumb_white"])
    merged.setdefault("surface_card_subtle", colors["thumb_white"])
    merged.setdefault("surface_card_border", colors["ink"])
    merged.setdefault("ink_muted", colors["ink"])
    merged.setdefault("highlight_soft_yellow", colors["highlight"])
    return merged


def _build_sticky_root_vars(colors: dict[str, str], trait_color: str) -> str:
    c = _resolve_colors_with_sticky_tokens(colors)
    base = _pw()._css_root_vars(c, trait_color)
    return (
        f"{base}"
        f"--thumb-red: {c['thumb_red']};"
        f"--cobalt: {c['cobalt']};"
        f"--chalkboard-surface: {c['chalkboard_surface']};"
        f"--chalkboard-wood-frame: {c['chalkboard_wood_frame']};"
        f"--chalkboard-wood-trim: {c['chalkboard_wood_trim']};"
        f"--chalkboard-chalk-text: {c['chalkboard_chalk_text']};"
        f"--surface-card-subtle: {c['surface_card_subtle']};"
        f"--surface-card-border: {c['surface_card_border']};"
        f"--ink-muted: {c['ink_muted']};"
        f"--highlight-soft: {c['highlight_soft_yellow']};"
    )


def _tone_css_var(tone: str | None) -> str:
    key = (tone or "primary").strip().lower()
    return {
        "primary": "var(--cobalt)",
        "cobalt": "var(--cobalt)",
        "warning": "var(--warning)",
        "positive": "var(--positive)",
        "accent": "var(--accent)",
        "highlight": "var(--highlight)",
        "yellow": "var(--thumb-yellow)",
        "thumb_yellow": "var(--thumb-yellow)",
        "ink": "var(--ink)",
    }.get(key, "var(--cobalt)")


def _effective_offsets_ms(
    scene: Scene,
    layer_offsets_sec: list[float] | None,
) -> list[float]:
    offsets: list[float] = []
    for idx, ev in enumerate(scene.incremental_layers):
        eff_sec = (
            layer_offsets_sec[idx]
            if (layer_offsets_sec is not None and idx < len(layer_offsets_sec))
            else ev.offset_sec
        )
        offsets.append(round(max(0.0, eff_sec * 1000.0), 2))
    return offsets


def _even_step_ms(duration_sec: float, count: int, *, start_sec: float = 0.25) -> list[float]:
    if count <= 0:
        return []
    usable = max(0.6, duration_sec - start_sec - 0.55)
    step = usable / float(max(1, count))
    return [round((start_sec + idx * step) * 1000.0, 2) for idx in range(count)]


def _pick_beat_ms(
    explicit_sec: float | None,
    idx: int,
    ev_offsets_ms: list[float],
    even_ms: list[float],
    *,
    duration_sec: float | None = None,
) -> float:
    if explicit_sec is not None:
        val = max(0.0, float(explicit_sec) * 1000.0)
    elif idx < len(ev_offsets_ms):
        val = ev_offsets_ms[idx]
    elif idx < len(even_ms):
        val = even_ms[idx]
    else:
        val = idx * 550.0
    if duration_sec is not None:
        max_ms = max(0.0, (float(duration_sec) - 0.35) * 1000.0)
        val = min(max_ms, max(0.0, val))
    return round(val, 2)


def _resolve_surface_and_font(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> tuple[str, str, str, str]:
    theme = resolve_scene_theme(episode, scene, cfg)
    canvas_style = theme.canvas_style
    font_family = theme.font_family
    bg_css = colors["clean_white"] if canvas_style == "clean_white" else colors["bg"]
    grain_html = "" if canvas_style == "clean_white" else '<div class="paper-grain"></div>'
    return canvas_style, font_family, bg_css, grain_html


def _render_char_svg_from_ref(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    char_ref: CharacterCastMember | None = None,
    *,
    default_style: str | None = None,
    default_pose: str | None = None,
    default_expr: str | None = None,
) -> tuple[str, str]:
    pw = _pw()
    theme = resolve_scene_theme(episode, scene, cfg)
    eff_default_style = (
        default_style if default_style in VALID_CHARACTER_STYLES else theme.character_style
    )
    ref = char_ref
    if ref is None and scene.character_cast:
        ref = scene.character_cast[0]

    char_id = (
        ref.character_id
        if (ref is not None and ref.character_id)
        else (scene.characters_in_scene[0] if scene.characters_in_scene else None)
    )
    trait_kind, trait_color = pw._resolve_character_trait_for_id(episode, char_id, colors)
    style = (
        ref.style
        if (ref is not None and ref.style in VALID_CHARACTER_STYLES)
        else eff_default_style
    )
    pose = (
        ref.pose
        if (ref is not None and ref.pose in ALL_VALID_POSES)
        else (default_pose or pw._resolve_pose(scene))
    )
    expr = (
        ref.expression
        if (ref is not None and ref.expression in VALID_EXPRESSIONS)
        else (default_expr or pw._resolve_expression(scene))
    )
    micro = (
        tuple(m for m in ref.micro_emotions if m in pw.VALID_MICRO_EMOTIONS)
        if (ref is not None and ref.micro_emotions)
        else tuple(m for m in scene.character_micro_emotions if m in pw.VALID_MICRO_EMOTIONS)
    )
    shirt_color = pw._resolve_shirt_color(ref.shirt_color if ref is not None else None, 0, colors)
    svg = pw._build_character_svg(
        cfg,
        pose,
        expr,
        trait_kind,
        trait_color,
        style=style,
        shirt_color=shirt_color,
        micro_emotions=micro,
        hair_style=ref.hair_style if ref is not None else None,
        accessory=ref.accessory if ref is not None else None,
    )
    return svg, trait_color


def _resolve_heading_text(scene: Scene, payload: LayoutPayload | None, fallback: str) -> str:
    if payload is not None and payload.title and payload.title.strip():
        return payload.title.strip()
    if scene.kinetic_callouts and scene.kinetic_callouts[0].strip():
        return scene.kinetic_callouts[0].strip()
    return fallback


def _resolve_list_items(
    scene: Scene,
    payload: LayoutPayload | None,
    ev_offsets_ms: list[float],
    duration_sec: float,
) -> list[dict[str, Any]]:
    pw = _pw()
    items_raw: list[LayoutListItem] = list(payload.items) if (payload and payload.items) else []
    if not items_raw:
        skip_first = bool(
            payload is None
            and len(scene.kinetic_callouts) > 1
            and not any(ev.label for ev in scene.incremental_layers)
        )
        callout_pool = list(scene.kinetic_callouts[1:] if skip_first else scene.kinetic_callouts)
        for idx, ev in enumerate(scene.incremental_layers):
            label = ev.label.strip() if (ev.label and ev.label.strip()) else ""
            if not label and idx < len(callout_pool):
                label = callout_pool[idx].strip()
            if not label:
                continue
            eff_sec = ev_offsets_ms[idx] / 1000.0 if idx < len(ev_offsets_ms) else ev.offset_sec
            items_raw.append(
                LayoutListItem(
                    text=label,
                    stamp_id=ev.stamp_id if ev.stamp_id in pw.VALID_STAMPS else None,
                    prop_id=ev.prop_id if pw._is_valid_prop_or_sticker(ev.prop_id) else None,
                    offset_sec=eff_sec,
                )
            )
        if not items_raw:
            for text in callout_pool:
                if text.strip():
                    items_raw.append(LayoutListItem(text=text.strip()))
    if not items_raw:
        items_raw = [LayoutListItem(text="KEY POINT")]

    items_raw = items_raw[:6]
    even_ms = _even_step_ms(duration_sec, len(items_raw), start_sec=0.35)
    resolved: list[dict[str, Any]] = []
    for idx, item in enumerate(items_raw):
        resolved.append(
            {
                "index": idx,
                "number": item.number if item.number is not None else (idx + 1),
                "text": item.text.strip(),
                "subtext": item.subtext.strip() if item.subtext else "",
                "stamp_id": item.stamp_id if item.stamp_id in pw.VALID_STAMPS else None,
                "prop_id": item.prop_id if pw._is_valid_prop_or_sticker(item.prop_id) else None,
                "tone": item.tone or "primary",
                "offset_ms": _pick_beat_ms(
                    item.offset_sec, idx, ev_offsets_ms, even_ms, duration_sec=duration_sec
                ),
            }
        )
    return resolved


def _wrap_sticky_document(
    *,
    layout_name: str,
    canvas_style: str,
    font_family: str,
    bg_css: str,
    grain_html: str,
    root_vars: str,
    w: int,
    h: int,
    safe: dict[str, int],
    extra_css: str,
    body_html: str,
    script_js: str,
    rough_js: str,
    font_face_css: str = "",
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
    open_canvas: bool = False,
    static_camera_lock: bool = False,
) -> str:
    eff_speech_end_ms = max(0.0, float(speech_duration_sec or 0.0) * 1000.0)
    microlife_js = _pw()._build_bobble_microlife_js(eff_speech_end_ms, enabled=enable_microlife)
    use_open_canvas = bool(open_canvas and layout_name not in CARD_FRAME_LAYOUTS)
    v2_css = ""
    body_attrs = ""
    if use_open_canvas:
        body_attrs += ' data-open-canvas="true"'
        v2_css += (
            '\n  body[data-open-canvas="true"] .split-panel,\n'
            '  body[data-open-canvas="true"] .flow-node,\n'
            '  body[data-open-canvas="true"] .hub-center,\n'
            '  body[data-open-canvas="true"] .spoke-chip,\n'
            '  body[data-open-canvas="true"] .eq-card,\n'
            '  body[data-open-canvas="true"] .eq-stamp-chip {\n'
            "    background: transparent;\n"
            "    border: none;\n"
            "    border-radius: 0;\n"
            "    box-shadow: none;\n"
            "  }"
        )
    if static_camera_lock:
        body_attrs += ' data-camera-lock="static"'
        v2_css += "\n" + _pw()._STATIC_CAMERA_LOCK_CSS
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  {font_face_css}
  :root {{ {root_vars} }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    background: {bg_css}; font-family: {font_family}; color: var(--ink);
  }}
  .paper-grain {{
    position: absolute; inset: 0; pointer-events: none;
    background-image: radial-gradient(rgba(0, 0, 0, 0.03) 1px, transparent 1px);
    background-size: 28px 28px;
  }}
  .sticky-stage {{
    position: absolute;
    left: {safe["x"]}px; top: {safe["y"]}px;
    width: {safe["w"]}px; height: {safe["h"]}px;
    padding: {_STAGE_PAD_Y}px {_STAGE_PAD_X}px;
    display: flex; flex-direction: column;
    overflow: hidden;
  }}
  .char-box svg {{ display: block; width: 100%; height: 100%; }}
  .char-box.flipped svg {{ transform: scaleX(-1); }}
  .char-box.flipped svg text {{
    transform-box: fill-box; transform-origin: center; transform: scaleX(-1);
  }}
  .sticky-heading {{
    margin: 0; font-weight: 800; line-height: 1.12; color: var(--ink);
    overflow: hidden; text-overflow: ellipsis;
  }}
  .sticky-subtitle {{
    margin: 4px 0 0 0; font-weight: 700; line-height: 1.18; color: var(--ink-muted);
    overflow: hidden;
  }}
  .heading-underline-track {{
    width: 340px; height: 8px; border-radius: 999px;
    background: var(--surface-card-border); margin-top: 8px; overflow: hidden;
  }}
  .heading-underline-fill {{
    width: 100%; height: 100%; background: var(--thumb-yellow);
    transform-origin: left center; transform: scaleX(0);
  }}
  {extra_css}{v2_css}
</style>
</head>
<body data-layout-variant="{layout_name}" data-canvas-style="{canvas_style}"{body_attrs}>
  {grain_html}
  <main class="sticky-stage"
        data-safe-bounds="{safe["x"]},{safe["y"]},{safe["right"]},{safe["bottom"]}">
    {body_html}
  </main>
  <script>
    {rough_js}
    {microlife_js}
    function sfEaseOut(p) {{
      const c = Math.max(0, Math.min(1, p));
      return 1 - Math.pow(1 - c, 3);
    }}
    function sfRevealEl(el, ms, offsetMs, durMs, shiftY, scaleFrom) {{
      if (!el) return 0;
      const p = sfEaseOut((ms - offsetMs) / (durMs || 280.0));
      el.style.opacity = p.toFixed(3);
      if (p >= 1) {{
        el.style.transform = 'none';
      }} else {{
        const ty = ((shiftY || 0) * (1 - p)).toFixed(2);
        const sc = ((scaleFrom == null ? 1.0 : scaleFrom) +
          (1.0 - (scaleFrom == null ? 1.0 : scaleFrom)) * p).toFixed(3);
        el.style.transform = `translateY(${{ty}}px) scale(${{sc}})`;
      }}
      return p;
    }}
    function sfDrawPath(pathEl, len, ms, offsetMs, durMs) {{
      if (!pathEl || !len) return 0;
      const p = sfEaseOut((ms - offsetMs) / (durMs || 380.0));
      pathEl.style.strokeDashoffset = (len * (1 - p)).toFixed(2);
      return p;
    }}
    function sfInitDashLen(pathEl) {{
      if (!pathEl || typeof pathEl.getTotalLength !== 'function') return 0;
      const len = Math.max(1, Math.ceil(pathEl.getTotalLength()));
      pathEl.style.strokeDasharray = String(len);
      pathEl.style.strokeDashoffset = String(len);
      return len;
    }}
    {script_js}
    const __sfOrigTick = window.__SF_ON_TICK;
    window.__SF_ON_TICK = (ms) => {{
      if (typeof __sfOrigTick === 'function') __sfOrigTick(ms);
      {
        "if (typeof window.__SF_APPLY_BOBBLE_MICROLIFE === 'function') {"
        " window.__SF_APPLY_BOBBLE_MICROLIFE(ms); }"
        if enable_microlife
        else ""
    }
    }};
    if (typeof window.__SF_STEP_TO !== 'function') {{
      window.__SF_STEP_TO = (ms) => {{
        if (typeof window.__SF_ON_TICK === 'function') window.__SF_ON_TICK(ms);
      }};
    }}
    if (typeof window.__SF_ON_TICK === 'function') {{
      window.__SF_ON_TICK(0);
    }}
  </script>
</body>
</html>
"""


def _build_chalkboard_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    title_text = _resolve_heading_text(scene, payload, "KEY RULES")
    items = _resolve_list_items(scene, payload, ev_offsets_ms, duration_sec)
    show_char = (
        bool(payload.show_character)
        if (payload is not None and payload.show_character is not None)
        else bool(scene.characters_in_scene or scene.character_cast)
    )

    char_html = ""
    trait_color = colors["cobalt"]
    if show_char:
        char_svg, trait_color = _render_char_svg_from_ref(
            episode,
            scene,
            cfg,
            colors,
            payload.character if payload is not None else None,
            default_pose="pointing_callout",
        )
        flip = (
            payload.character.flip_x
            if (payload is not None and payload.character and payload.character.flip_x is not None)
            else True
        )
        cls = "char-box chalk-char flipped" if flip else "char-box chalk-char"
        char_html = f'<div class="{cls}" id="chalk-char">{char_svg}</div>'

    subtitle_html = (
        f'<p class="chalk-subtitle">{html.escape(payload.subtitle.strip())}</p>'
        if (payload is not None and payload.subtitle and payload.subtitle.strip())
        else ""
    )

    rows_html: list[str] = []
    for item in items:
        idx = item["index"]
        badge_html = ""
        if item["stamp_id"]:
            badge_html = (
                f'<span class="chalk-badge">{pw._load_stamp_svg(cfg, item["stamp_id"])}</span>'
            )
        elif item["prop_id"]:
            badge_html = (
                f'<span class="chalk-badge">{pw._load_prop_svg(cfg, item["prop_id"])}</span>'
            )
        else:
            badge_html = '<span class="chalk-bullet-dot"></span>'
        sub_html = (
            f'<span class="chalk-sub">{html.escape(item["subtext"])}</span>'
            if item["subtext"]
            else ""
        )
        rows_html.append(
            f'<div class="chalk-row" id="chalk-row-{idx}" data-item-index="{idx}">'
            f'{badge_html}'
            f'<div class="chalk-row-copy">'
            f'<div class="chalk-row-text">{html.escape(item["text"])}</div>{sub_html}'
            f'</div></div>'
        )

    tp = cfg.visual_style.typography
    extra_css = f"""
  .chalk-layout {{
    flex: 1; display: flex; align-items: stretch; gap: 22px; min-height: 0; width: 100%;
  }}
  .chalk-frame {{
    flex: 1; min-width: 0; min-height: 0;
    background: var(--chalkboard-wood-frame);
    border: 6px solid var(--chalkboard-wood-trim);
    border-radius: 26px; padding: 18px;
    display: flex; flex-direction: column;
    box-shadow: 0 8px 0 var(--chalkboard-wood-trim);
  }}
  .chalk-surface {{
    flex: 1; min-height: 0; width: 100%;
    background: var(--chalkboard-surface);
    border-radius: 14px;
    padding: 30px 44px 28px 44px;
    display: flex; flex-direction: column; gap: 16px;
    overflow: hidden;
    position: relative;
  }}
  .chalk-header {{
    flex-shrink: 0; display: flex; flex-direction: column; gap: 8px;
  }}
  .chalk-title {{
    margin: 0; font-size: 56px; font-weight: {tp.callout_weight};
    line-height: 1.1; color: var(--chalkboard-chalk-text);
    white-space: nowrap; overflow: hidden;
  }}
  .chalk-subtitle {{
    margin: 0; font-size: 26px; font-weight: 700;
    color: var(--thumb-yellow); opacity: 0.92;
    white-space: nowrap; overflow: hidden;
  }}
  .chalk-underline-track {{
    width: 320px; height: 6px; border-radius: 999px;
    background: rgba(248, 250, 252, 0.18); overflow: hidden;
  }}
  .chalk-underline-fill {{
    width: 100%; height: 100%; background: var(--thumb-yellow);
    transform-origin: left center; transform: scaleX(0);
  }}
  .chalk-list {{
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    justify-content: center; gap: 14px; overflow: hidden;
  }}
  .chalk-row {{
    display: flex; align-items: center; gap: 18px;
    padding: 8px 14px; border-radius: 12px;
    border-left: 5px solid transparent;
    opacity: 0; transform: translateY(6px);
  }}
  .chalk-row.is-active {{
    background: rgba(255, 214, 10, 0.10);
    border-left-color: var(--thumb-yellow);
  }}
  .chalk-bullet-dot {{
    width: 16px; height: 16px; border-radius: 50%; flex-shrink: 0;
    background: var(--thumb-yellow);
  }}
  .chalk-badge {{
    width: 42px; height: 42px; flex-shrink: 0; display: flex;
    align-items: center; justify-content: center;
  }}
  .chalk-row-copy {{
    flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px;
  }}
  .chalk-row-text {{
    font-size: 38px; font-weight: 700; line-height: 1.18;
    color: var(--chalkboard-chalk-text);
    white-space: nowrap; overflow: hidden;
  }}
  .chalk-sub {{
    font-size: 22px; font-weight: 600; color: rgba(248, 250, 252, 0.78);
    white-space: nowrap; overflow: hidden;
  }}
  .chalk-tray {{
    flex-shrink: 0; height: 14px; margin-top: 10px;
    border-radius: 999px; background: var(--chalkboard-wood-trim);
    display: flex; align-items: center; gap: 12px; padding-left: 28px;
  }}
  .chalk-stick {{
    width: 48px; height: 6px; border-radius: 4px; background: var(--chalkboard-chalk-text);
  }}
  .chalk-stick.accent {{ width: 32px; background: var(--thumb-yellow); }}
  .chalk-char {{
    width: 270px; flex-shrink: 0; display: flex; align-items: flex-end;
    justify-content: center; padding-bottom: 6px;
  }}
"""
    body_html = f"""
    <div class="chalk-layout">
      <section class="chalk-frame" data-frame="wood"
               style="background: {colors['chalkboard_wood_frame']};">
        <div class="chalk-surface" data-surface="chalkboard"
             style="background: {colors['chalkboard_surface']};">
          <div class="chalk-header">
            <h1 class="chalk-title" id="chalk-title">{html.escape(title_text)}</h1>
            {subtitle_html}
            <div class="chalk-underline-track">
              <div class="chalk-underline-fill" id="chalk-underline"></div>
            </div>
          </div>
          <div class="chalk-list">
            {"".join(rows_html)}
          </div>
        </div>
        <div class="chalk-tray">
          <span class="chalk-stick"></span>
          <span class="chalk-stick accent"></span>
        </div>
      </section>
      {char_html}
    </div>
"""
    items_js = json.dumps(
        [{"id": f"chalk-row-{it['index']}", "offset_ms": it["offset_ms"]} for it in items]
    )
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('chalk-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 56, 30);\n"
        "    for (const rowTxt of document.querySelectorAll('.chalk-row-text')) {\n"
        "      window.StoryRough.shrinkToFit(rowTxt, 38, 22);\n"
        "    }",
    )
    script_js = f"""
    const CHALK_ITEMS = {items_js};
    {refit_js}
    const underlineEl = document.getElementById('chalk-underline');
    const rowEls = CHALK_ITEMS.map((it) => document.getElementById(it.id));

    window.__SF_ON_TICK = (ms) => {{
      const up = sfEaseOut((ms - 60) / 420.0);
      if (underlineEl) underlineEl.style.transform = `scaleX(${{up.toFixed(4)}})`;
      let activeIdx = -1;
      for (let i = 0; i < CHALK_ITEMS.length; i++) {{
        if (ms >= CHALK_ITEMS[i].offset_ms) activeIdx = i;
      }}
      for (let i = 0; i < CHALK_ITEMS.length; i++) {{
        sfRevealEl(rowEls[i], ms, CHALK_ITEMS[i].offset_ms, 280.0, 6, 0.98);
        if (rowEls[i]) rowEls[i].classList.toggle('is-active', i === activeIdx);
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="chalkboard_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, trait_color),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS),
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _build_numbered_list_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    title_text = _resolve_heading_text(scene, payload, "KEY STEPS")
    items = _resolve_list_items(scene, payload, ev_offsets_ms, duration_sec)
    show_char = (
        bool(payload.show_character)
        if (payload is not None and payload.show_character is not None)
        else bool(scene.characters_in_scene or scene.character_cast)
    )

    char_html = ""
    trait_color = colors["cobalt"]
    if show_char:
        char_svg, trait_color = _render_char_svg_from_ref(
            episode,
            scene,
            cfg,
            colors,
            payload.character if payload is not None else None,
            default_pose="standing_explain",
        )
        flip = bool(
            payload is not None
            and payload.character is not None
            and payload.character.flip_x is True
        )
        cls = "char-box list-char flipped" if flip else "char-box list-char"
        char_html = f'<div class="{cls}" id="list-char">{char_svg}</div>'

    subtitle_html = (
        f'<p class="sticky-subtitle list-sub">{html.escape(payload.subtitle.strip())}</p>'
        if (payload is not None and payload.subtitle and payload.subtitle.strip())
        else ""
    )

    items_html: list[str] = []
    for item in items:
        idx = item["index"]
        badge_html = ""
        if item["stamp_id"]:
            badge_html = (
                f'<div class="list-badge" data-stamp-id="{item["stamp_id"]}">'
                f'{pw._load_stamp_svg(cfg, item["stamp_id"])}</div>'
            )
        elif item["prop_id"]:
            badge_html = (
                f'<div class="list-badge" data-prop-id="{item["prop_id"]}">'
                f'{pw._load_prop_svg(cfg, item["prop_id"])}</div>'
            )
        sub_html = (
            f'<div class="list-item-sub">{html.escape(item["subtext"])}</div>'
            if item["subtext"]
            else ""
        )
        tone_bg = _tone_css_var(item["tone"])
        tone_fg = resolve_tone_foreground(item["tone"], colors)
        items_html.append(
            f'<div class="list-item" id="list-item-{idx}" data-item-index="{idx}">'
            f'<div class="list-num" style="background: {tone_bg}; color: {tone_fg};">'
            f'{item["number"]}</div>'
            f'<div class="list-copy">'
            f'<div class="list-item-text">{html.escape(item["text"])}</div>{sub_html}'
            f'</div>{badge_html}</div>'
        )

    tp = cfg.visual_style.typography
    extra_css = f"""
  .list-header {{
    flex-shrink: 0; margin-bottom: 18px; padding-left: 4px;
  }}
  .list-title {{
    font-size: 56px; font-weight: {tp.callout_weight}; white-space: nowrap;
  }}
  .list-sub {{ font-size: 26px; white-space: nowrap; }}
  .list-body {{
    flex: 1; min-height: 0; display: flex; align-items: stretch; gap: 28px;
  }}
  .list-char {{
    width: 300px; flex-shrink: 0; display: flex; align-items: flex-end;
    justify-content: center; padding-bottom: 8px;
  }}
  .list-items {{
    flex: 1; min-width: 0; min-height: 0; display: flex; flex-direction: column;
    justify-content: center; gap: 14px; overflow: hidden;
  }}
  .list-item {{
    display: flex; align-items: center; gap: 20px;
    padding: 12px 22px; border-radius: 18px;
    background: var(--surface-card-subtle);
    border: 4px solid var(--surface-card-border);
    box-shadow: 0 5px 0 var(--surface-card-border);
    opacity: 0; transform: translateY(6px);
  }}
  .list-item.is-active {{
    background: var(--highlight-soft);
    border-color: var(--ink);
    box-shadow: 0 6px 0 var(--ink);
  }}
  .list-num {{
    width: 56px; height: 56px; border-radius: 50%; flex-shrink: 0;
    border: 4px solid var(--ink);
    display: flex; align-items: center; justify-content: center;
    font-size: 30px; font-weight: 800; color: var(--white);
  }}
  .list-copy {{
    flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px;
  }}
  .list-item-text {{
    font-size: 36px; font-weight: 800; line-height: 1.15; color: var(--ink);
    white-space: nowrap; overflow: hidden;
  }}
  .list-item-sub {{
    font-size: 22px; font-weight: 600; color: var(--ink-muted);
    white-space: nowrap; overflow: hidden;
  }}
  .list-badge {{
    width: 54px; height: 54px; flex-shrink: 0; display: flex;
    align-items: center; justify-content: center;
  }}
"""
    body_html = f"""
    <header class="list-header">
      <h1 class="sticky-heading list-title" id="list-title">{html.escape(title_text)}</h1>
      {subtitle_html}
      <div class="heading-underline-track">
        <div class="heading-underline-fill" id="list-underline"></div>
      </div>
    </header>
    <div class="list-body">
      {char_html}
      <div class="list-items">
        {"".join(items_html)}
      </div>
    </div>
"""
    items_js = json.dumps(
        [{"id": f"list-item-{it['index']}", "offset_ms": it["offset_ms"]} for it in items]
    )
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('list-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 56, 30);\n"
        "    for (const el of document.querySelectorAll('.list-item-text')) {\n"
        "      window.StoryRough.shrinkToFit(el, 36, 20);\n"
        "    }",
    )
    script_js = f"""
    const LIST_ITEMS = {items_js};
    {refit_js}
    const underlineEl = document.getElementById('list-underline');
    const itemEls = LIST_ITEMS.map((it) => document.getElementById(it.id));

    window.__SF_ON_TICK = (ms) => {{
      const up = sfEaseOut((ms - 40) / 400.0);
      if (underlineEl) underlineEl.style.transform = `scaleX(${{up.toFixed(4)}})`;
      let activeIdx = -1;
      for (let i = 0; i < LIST_ITEMS.length; i++) {{
        if (ms >= LIST_ITEMS[i].offset_ms) activeIdx = i;
      }}
      for (let i = 0; i < LIST_ITEMS.length; i++) {{
        sfRevealEl(itemEls[i], ms, LIST_ITEMS[i].offset_ms, 280.0, 6, 0.97);
        if (itemEls[i]) itemEls[i].classList.toggle('is-active', i === activeIdx);
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="numbered_list_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, trait_color),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=False,
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _resolve_split_column(
    side: SplitColumnSpec | None,
    *,
    fallback_title: str,
    fallback_metric: str | None = None,
    fallback_prop: str | None = None,
    fallback_points: tuple[str, ...] = (),
    fallback_tone: str = "primary",
) -> SplitColumnSpec:
    if side is not None:
        return side
    return SplitColumnSpec(
        title=fallback_title,
        metric=fallback_metric,
        prop_id=fallback_prop,
        points=fallback_points,
        tone=fallback_tone,
    )


def _resolve_split_columns(scene: Scene) -> tuple[SplitColumnSpec, SplitColumnSpec]:
    payload = scene.layout_payload
    if scene.column_cards is not None:
        fb_l_title, fb_r_title = scene.column_cards.left.title, scene.column_cards.right.title
        fb_l_metric, fb_r_metric = scene.column_cards.left.metric, scene.column_cards.right.metric
        fb_l_prop, fb_r_prop = scene.column_cards.left.prop_id, scene.column_cards.right.prop_id
        fb_l_pts, fb_r_pts = scene.column_cards.left.points, scene.column_cards.right.points
    else:
        fb_l_title = scene.kinetic_callouts[0] if len(scene.kinetic_callouts) > 0 else "BEFORE"
        fb_r_title = scene.kinetic_callouts[1] if len(scene.kinetic_callouts) > 1 else "AFTER"
        fb_l_metric, fb_r_metric = None, None
        fb_l_prop = scene.prop_ids[0] if len(scene.prop_ids) > 0 else None
        fb_r_prop = scene.prop_ids[1] if len(scene.prop_ids) > 1 else None
        fb_l_pts, fb_r_pts = (), ()

    left_col = _resolve_split_column(
        payload.left if payload else None,
        fallback_title=fb_l_title,
        fallback_metric=fb_l_metric,
        fallback_prop=fb_l_prop,
        fallback_points=fb_l_pts,
        fallback_tone="primary",
    )
    right_col = _resolve_split_column(
        payload.right if payload else None,
        fallback_title=fb_r_title,
        fallback_metric=fb_r_metric,
        fallback_prop=fb_r_prop,
        fallback_points=fb_r_pts,
        fallback_tone="warning",
    )
    return left_col, right_col


def compute_split_divider_beats(
    scene: Scene,
    *,
    duration_sec: float | None = None,
    layer_offsets_sec: list[float] | None = None,
) -> dict[str, Any]:
    """Compute single-source progressive reveal schedule (ms) for split_divider_stage."""
    dur = float(scene.duration_sec if duration_sec is None else duration_sec)
    dur_ms = max(1000.0, dur * 1000.0)
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    left_col, right_col = _resolve_split_columns(scene)

    left_start_ms = _pick_beat_ms(
        left_col.offset_sec, 0, ev_offsets_ms, [120.0], duration_sec=dur
    )
    right_start_ms = _pick_beat_ms(
        right_col.offset_sec,
        1,
        ev_offsets_ms,
        [round(max(450.0, dur * 360.0), 2)],
        duration_sec=dur,
    )

    grid_anims: list[dict[str, Any]] = []
    sub_anims: list[dict[str, Any]] = []
    end_cap_ms = min(dur_ms * 0.82, max(right_start_ms + 300.0, dur_ms - 550.0))

    for side_name, col, side_start in (
        ("left", left_col, left_start_ms),
        ("right", right_col, right_start_ms),
    ):
        side_grid_end: float | None = None
        if col.quantity_grid is not None:
            qg = col.quantity_grid
            avail_span_ms = max(120.0, dur_ms - side_start - 340.0)
            span_ms = min(1400.0, max(120.0, min(dur * 420.0, avail_span_ms)))
            step_ms = span_ms / float(max(1, qg.count))
            for gi in range(qg.count):
                t_ms = round(side_start + 120.0 + gi * step_ms, 2)
                grid_anims.append({"id": f"qty-{side_name}-{gi}", "offset_ms": t_ms})
                side_grid_end = t_ms

        sub_ids: list[str] = []
        if col.metric:
            sub_ids.append(f"split-{side_name}-metric")
        for pi in range(min(len(col.points), 4)):
            sub_ids.append(f"split-{side_name}-pt-{pi}")
        if sub_ids:
            count_m = len(sub_ids)
            prev_ms = side_grid_end if side_grid_end is not None else side_start
            sub_start_ms = prev_ms + (180.0 if side_grid_end is not None else 240.0)
            boundary_ms = right_start_ms if side_name == "left" else dur_ms
            side_cap_ms = max(
                sub_start_ms,
                (right_start_ms - 140.0) if side_name == "left" else end_cap_ms,
            )
            if side_cap_ms < sub_start_ms:
                sub_start_ms = side_cap_ms
            for idx, el_id in enumerate(sub_ids):
                raw_t = prev_ms + (idx + 1) * max(120.0, boundary_ms - prev_ms) / float(count_m + 1)
                t_ms = round(min(side_cap_ms, max(sub_start_ms, raw_t)), 2)
                sub_anims.append({"id": el_id, "offset_ms": t_ms})

    all_beats_ms = sorted(
        {
            round(float(v), 2)
            for v in (
                0.0,
                120.0,
                left_start_ms,
                right_start_ms,
                *(g["offset_ms"] for g in grid_anims),
                *(s["offset_ms"] for s in sub_anims),
            )
        }
    )
    return {
        "left_start_ms": left_start_ms,
        "right_start_ms": right_start_ms,
        "grid_anims": grid_anims,
        "sub_anims": sub_anims,
        "all_beats_ms": all_beats_ms,
    }


def _build_split_divider_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    is_v2 = bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS)

    has_header = bool(
        payload is not None and ((payload.title and payload.title.strip()) or payload.subtitle)
    )
    title_text = payload.title.strip() if (payload and payload.title) else ""
    subtitle_text = payload.subtitle.strip() if (payload and payload.subtitle) else ""
    divider_label = (
        payload.divider_label.strip().upper()
        if (payload is not None and payload.divider_label and payload.divider_label.strip())
        else "VS"
    )

    left_col, right_col = _resolve_split_columns(scene)
    beat_plan = compute_split_divider_beats(
        scene, duration_sec=duration_sec, layer_offsets_sec=layer_offsets_sec
    )
    left_start_ms = beat_plan["left_start_ms"]
    right_start_ms = beat_plan["right_start_ms"]
    grid_anims = beat_plan["grid_anims"]
    sub_anims = beat_plan["sub_anims"]
    panel_reveal_ms = 110.0 if is_v2 else 280.0
    grid_reveal_ms = 110.0 if is_v2 else 220.0
    sub_reveal_ms = 110.0 if is_v2 else 240.0

    inner_w = safe["w"] - 2 * _STAGE_PAD_X
    inner_h = safe["h"] - 2 * _STAGE_PAD_Y
    header_h = 82 if has_header else 0
    body_h = inner_h - header_h - (12 if has_header else 0)
    divider_w = 76
    col_w = (inner_w - divider_w) // 2
    col_inner_w = max(200, col_w - 48)

    def _render_side(side_name: str, col: SplitColumnSpec) -> str:
        tone_var = _tone_css_var(col.tone)
        tone_fg = resolve_tone_foreground(col.tone, colors)
        col_title_color = "var(--ink)" if tone_fg == "var(--ink)" else tone_var
        parts: list[str] = []
        if col.title:
            parts.append(
                f'<h2 class="split-col-title" style="color: {col_title_color};">'
                f"{html.escape(col.title)}</h2>"
            )
        if col.subtitle:
            parts.append(f'<div class="split-col-sub">{html.escape(col.subtitle)}</div>')
        if col.stamp_id and col.stamp_id in pw.VALID_STAMPS:
            parts.append(
                f'<div class="split-stamp" data-stamp-id="{col.stamp_id}">'
                f"{pw._load_stamp_svg(cfg, col.stamp_id)}</div>"
            )

        if col.quantity_grid is not None:
            qg = col.quantity_grid
            used_h = (60 if col.title else 0) + (34 if col.subtitle else 0)
            used_h += (48 if qg.label else 0) + (68 if col.metric else 0)
            used_h += min(len(col.points), 4) * 34 + 92
            grid_avail_h = max(140, body_h - used_h)
            geom = compute_quantity_grid_geometry(qg.count, col_inner_w, grid_avail_h)
            prop_svg = pw._load_prop_svg(cfg, qg.prop_id, face_overlay=qg.face_overlay)
            items_html: list[str] = []
            for gi in range(qg.count):
                el_id = f"qty-{side_name}-{gi}"
                items_html.append(
                    f'<div class="qty-grid-item" id="{el_id}" '
                    f'data-grid-side="{side_name}" data-grid-index="{gi}" '
                    f'data-prop-id="{qg.prop_id}" '
                    f'style="width: {geom["item_size"]}px; height: {geom["item_size"]}px;">'
                    f"{prop_svg}</div>"
                )
            parts.append(
                f'<div class="qty-grid-box" data-grid-count="{qg.count}" '
                f'data-grid-side="{side_name}" '
                f'style="width: {geom["grid_w"]}px; gap: {geom["gap"]}px; '
                f'grid-template-columns: repeat({geom["cols"]}, {geom["item_size"]}px);">'
                f'{"".join(items_html)}</div>'
            )
            if qg.label:
                parts.append(f'<div class="qty-grid-label">{html.escape(qg.label)}</div>')
        elif col.prop_id and pw._is_valid_prop_or_sticker(col.prop_id):
            parts.append(
                f'<div class="split-prop" data-prop-id="{col.prop_id}">'
                f"{pw._load_prop_svg(cfg, col.prop_id)}</div>"
            )

        if col.metric:
            parts.append(
                f'<div class="split-metric" id="split-{side_name}-metric" '
                f'style="border-color: var(--ink); '
                f'background: {tone_var}; color: {tone_fg};">{html.escape(col.metric)}</div>'
            )
        if col.points:
            pts_li = "".join(
                f'<li id="split-{side_name}-pt-{pi}">{html.escape(p)}</li>'
                for pi, p in enumerate(col.points[:4])
            )
            parts.append(f'<ul class="split-points">{pts_li}</ul>')
        return (
            f'<section class="split-panel split-{side_name}" id="split-{side_name}">'
            f'{"".join(parts)}</section>'
        )

    left_html = _render_side("left", left_col)
    right_html = _render_side("right", right_col)
    header_html = ""
    if has_header:
        sub_tag = (
            f'<p class="sticky-subtitle split-head-sub">{html.escape(subtitle_text)}</p>'
            if subtitle_text
            else ""
        )
        t_tag = (
            f'<h1 class="sticky-heading split-head-title" id="split-title">'
            f"{html.escape(title_text)}</h1>"
            if title_text
            else ""
        )
        header_html = f'<header class="split-header">{t_tag}{sub_tag}</header>'

    tp = cfg.visual_style.typography
    extra_css = f"""
  .split-header {{
    flex-shrink: 0; text-align: center; margin-bottom: 12px;
  }}
  .split-head-title {{
    font-size: 48px; font-weight: {tp.callout_weight}; white-space: nowrap;
  }}
  .split-head-sub {{ font-size: 24px; white-space: nowrap; }}
  .split-grid {{
    flex: 1; min-height: 0; display: grid;
    grid-template-columns: 1fr {divider_w}px 1fr; align-items: stretch;
  }}
  .split-panel {{
    min-width: 0; min-height: 0; border-radius: 24px;
    padding: 20px 24px;
    background: var(--surface-card-subtle);
    border: 4px solid var(--surface-card-border);
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; gap: 12px; text-align: center;
    position: relative; overflow: hidden;
    opacity: 0; transform: translateY(6px);
  }}
  .split-col-title {{
    margin: 0; font-size: 40px; font-weight: {tp.callout_weight};
    line-height: 1.12; white-space: nowrap; max-width: 100%; overflow: hidden;
  }}
  .split-col-sub {{
    font-size: 22px; font-weight: 700; color: var(--ink-muted);
    max-width: 100%; white-space: nowrap; overflow: hidden;
  }}
  .split-stamp {{
    position: absolute; top: 14px; right: 14px; width: 52px; height: 52px;
  }}
  .split-prop {{
    width: 196px; height: 196px; display: flex; align-items: center; justify-content: center;
  }}
  .qty-grid-box {{
    display: grid; justify-content: center; align-items: center;
    max-width: 100%; flex-shrink: 0;
  }}
  .qty-grid-item {{
    display: flex; align-items: center; justify-content: center;
    opacity: 0; transform: scale(0.82);
  }}
  .qty-grid-label {{
    font-size: 28px; font-weight: 800; color: var(--ink);
    white-space: nowrap; max-width: 100%; overflow: hidden;
  }}
  .split-metric {{
    padding: 8px 24px; border-radius: 14px; border: 4px solid var(--ink);
    box-shadow: 0 4px 0 var(--ink);
    font-size: 30px; font-weight: 800; color: var(--white);
    white-space: nowrap; max-width: 100%; overflow: hidden;
    opacity: 0; transform: translateY(8px);
  }}
  .split-points {{
    list-style: none; margin: 0; padding: 0;
    display: flex; flex-direction: column; gap: 6px;
    font-size: 23px; font-weight: 700; color: var(--ink);
  }}
  .split-points li {{
    opacity: 0; transform: translateY(8px);
  }}
  .split-divider-col {{
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    position: relative;
  }}
  .split-divider-line {{
    position: absolute; top: 10px; bottom: 10px; width: 6px; border-radius: 999px;
    background: var(--ink); transform-origin: center top; transform: scaleY(0);
  }}
  .split-divider-pill {{
    position: relative; z-index: 2; padding: 8px 12px; border-radius: 999px;
    background: var(--thumb-yellow); color: var(--ink);
    border: 4px solid var(--ink); font-size: 24px; font-weight: 800;
    opacity: 0; transform: scale(0.85); white-space: nowrap;
  }}
"""
    body_html = f"""
    {header_html}
    <div class="split-grid">
      {left_html}
      <div class="split-divider-col">
        <div class="split-divider-line" id="split-divider-line"></div>
        <div class="split-divider-pill" id="split-divider-pill">{html.escape(divider_label)}</div>
      </div>
      {right_html}
    </div>
"""
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('split-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 48, 28);\n"
        "    for (const el of document.querySelectorAll('.split-col-title')) {\n"
        "      window.StoryRough.shrinkToFit(el, 40, 24);\n"
        "    }\n"
        "    for (const el of document.querySelectorAll('.qty-grid-label')) {\n"
        "      window.StoryRough.shrinkToFit(el, 28, 18);\n"
        "    }",
    )
    script_js = f"""
    const LEFT_MS = {left_start_ms:.2f};
    const RIGHT_MS = {right_start_ms:.2f};
    const GRID_ANIMS = {json.dumps(grid_anims)};
    const SUB_ANIMS = {json.dumps(sub_anims)};
    const PANEL_REVEAL_MS = {panel_reveal_ms:.1f};
    const GRID_REVEAL_MS = {grid_reveal_ms:.1f};
    const SUB_REVEAL_MS = {sub_reveal_ms:.1f};
    {refit_js}
    const leftEl = document.getElementById('split-left');
    const rightEl = document.getElementById('split-right');
    const lineEl = document.getElementById('split-divider-line');
    const pillEl = document.getElementById('split-divider-pill');
    const gridEls = GRID_ANIMS.map((g) => document.getElementById(g.id));
    const subEls = SUB_ANIMS.map((s) => document.getElementById(s.id));

    window.__SF_ON_TICK = (ms) => {{
      const lp = sfEaseOut(ms / 380.0);
      if (lineEl) lineEl.style.transform = `scaleY(${{lp.toFixed(4)}})`;
      sfRevealEl(pillEl, ms, 120.0, 260.0, 0, 0.85);
      sfRevealEl(leftEl, ms, LEFT_MS, PANEL_REVEAL_MS, 6, 0.98);
      sfRevealEl(rightEl, ms, RIGHT_MS, PANEL_REVEAL_MS, 6, 0.98);
      for (let i = 0; i < GRID_ANIMS.length; i++) {{
        sfRevealEl(gridEls[i], ms, GRID_ANIMS[i].offset_ms, GRID_REVEAL_MS, 0, 0.82);
      }}
      for (let i = 0; i < SUB_ANIMS.length; i++) {{
        sfRevealEl(subEls[i], ms, SUB_ANIMS[i].offset_ms, SUB_REVEAL_MS, 8, 0.96);
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="split_divider_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, colors["cobalt"]),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=is_v2,
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _edge_stroke_meta(style: str, colors: dict[str, str]) -> tuple[str, bool]:
    if style == "dashed_red":
        return colors["thumb_red"], True
    if style == "solid_primary":
        return colors["cobalt"], False
    if style == "dashed_black":
        return colors["ink"], True
    return colors["ink"], False


def _build_flow_diagram_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    title_text = _resolve_heading_text(scene, payload, "HOW IT WORKS")

    nodes: list[FlowNodeSpec] = list(payload.nodes) if (payload and payload.nodes) else []
    if not nodes:
        for idx, ev in enumerate(scene.incremental_layers):
            label = ev.label.strip() if (ev.label and ev.label.strip()) else ""
            if not label and idx < len(scene.kinetic_callouts):
                label = scene.kinetic_callouts[idx].strip()
            if label:
                eff_sec = ev_offsets_ms[idx] / 1000.0 if idx < len(ev_offsets_ms) else ev.offset_sec
                nodes.append(
                    FlowNodeSpec(
                        id=f"step_{idx + 1}",
                        label=label,
                        prop_id=ev.prop_id if pw._is_valid_prop_or_sticker(ev.prop_id) else None,
                        stamp_id=ev.stamp_id if ev.stamp_id in pw.VALID_STAMPS else None,
                        offset_sec=eff_sec,
                    )
                )
        if not nodes:
            for idx, txt in enumerate(scene.kinetic_callouts[:4]):
                pid = scene.prop_ids[idx] if idx < len(scene.prop_ids) else None
                nodes.append(FlowNodeSpec(id=f"step_{idx + 1}", label=txt, prop_id=pid))
    while len(nodes) < 2:
        idx = len(nodes)
        nodes.append(FlowNodeSpec(id=f"step_{idx + 1}", label=f"STEP {idx + 1}"))
    nodes = nodes[:4]

    n_count = len(nodes)
    even_ms = _even_step_ms(duration_sec, n_count, start_sec=0.20)
    node_timings = [
        _pick_beat_ms(node.offset_sec, idx, ev_offsets_ms, even_ms, duration_sec=duration_sec)
        for idx, node in enumerate(nodes)
    ]
    id_to_idx = {node.id: idx for idx, node in enumerate(nodes) if node.id}

    edges: list[FlowEdgeSpec] = list(payload.edges) if (payload and payload.edges) else []
    if not edges:
        edges = [
            FlowEdgeSpec(
                from_index=i,
                to_index=i + 1,
                style="solid_black",
                offset_sec=max(0.0, node_timings[i + 1] / 1000.0 - 0.12),
            )
            for i in range(n_count - 1)
        ]

    inner_w = safe["w"] - 2 * _STAGE_PAD_X
    inner_h = safe["h"] - 2 * _STAGE_PAD_Y
    header_h = 84
    canvas_h = inner_h - header_h - 14
    corridor = 82 if n_count >= 3 else 130
    side_pad = 16
    card_w = (inner_w - 2 * side_pad - (n_count - 1) * corridor) // n_count
    card_h = min(340, max(240, int(canvas_h * 0.56)))
    card_y = (canvas_h - card_h) // 2

    node_rects: list[dict[str, int]] = []
    nodes_html: list[str] = []
    for idx, node in enumerate(nodes):
        nx = side_pad + idx * (card_w + corridor)
        rect = {"x": nx, "y": card_y, "w": card_w, "h": card_h}
        node_rects.append(rect)
        icon_html = ""
        if node.prop_id and pw._is_valid_prop_or_sticker(node.prop_id):
            icon_html = f'<div class="flow-icon">{pw._load_prop_svg(cfg, node.prop_id)}</div>'
        elif node.stamp_id and node.stamp_id in pw.VALID_STAMPS:
            icon_html = f'<div class="flow-stamp">{pw._load_stamp_svg(cfg, node.stamp_id)}</div>'
        sub_html = (
            f'<div class="flow-node-sub">{html.escape(node.sublabel)}</div>'
            if node.sublabel
            else ""
        )
        stamp_corner = (
            f'<div class="flow-corner-stamp" data-stamp-id="{node.stamp_id}">'
            f'{pw._load_stamp_svg(cfg, node.stamp_id)}</div>'
            if (node.prop_id and node.stamp_id and node.stamp_id in pw.VALID_STAMPS)
            else ""
        )
        node_bg = _tone_css_var(node.tone)
        node_fg = resolve_tone_foreground(node.tone, colors)
        nodes_html.append(
            f'<div class="flow-node" id="flow-node-{idx}" data-node-index="{idx}" '
            f'style="left: {rect["x"]}px; top: {rect["y"]}px; '
            f'width: {rect["w"]}px; height: {rect["h"]}px; '
            f'border-color: var(--ink);">'
            f'<div class="flow-step-badge" style="background: {node_bg}; color: {node_fg};">'
            f'{idx + 1}</div>'
            f'{stamp_corner}{icon_html}'
            f'<div class="flow-node-label">{html.escape(node.label)}</div>'
            f'{sub_html}</div>'
        )

    defs_parts: list[str] = []
    arrows_parts: list[str] = []
    edge_anims: list[dict[str, Any]] = []
    max_edge_ms = max(0.0, (float(duration_sec) - 0.35) * 1000.0)
    for ei, edge in enumerate(edges):
        src = (
            id_to_idx.get(edge.from_id, ei)
            if edge.from_id is not None
            else (edge.from_index if edge.from_index is not None else ei)
        )
        dst = (
            id_to_idx.get(edge.to_id, src + 1)
            if edge.to_id is not None
            else (edge.to_index if edge.to_index is not None else src + 1)
        )
        if not (0 <= src < n_count and 0 <= dst < n_count and src != dst):
            continue
        r1, r2 = node_rects[src], node_rects[dst]
        stroke_col, is_dashed = _edge_stroke_meta(edge.style, colors)
        if dst == src + 1:
            x1 = r1["x"] + r1["w"] + 6
            y1 = r1["y"] + r1["h"] // 2
            x2 = r2["x"] - 8
            y2 = y1
            shaft_d = f"M {x1} {y1} L {x2} {y2}"
            head_d = f"M {x2 - 16} {y2 - 11} L {x2} {y2} L {x2 - 16} {y2 + 11}"
            lx, ly = (x1 + x2) // 2, y1 - 24
        else:
            # Feedback / non-adjacent arc routed cleanly below or above cards
            go_top = dst < src
            x1 = r1["x"] + r1["w"] // 2
            x2 = r2["x"] + r2["w"] // 2
            y1 = r1["y"] - 8 if go_top else (r1["y"] + r1["h"] + 8)
            y2 = r2["y"] - 8 if go_top else (r2["y"] + r2["h"] + 8)
            arc_y = max(24, y1 - 88) if go_top else min(canvas_h - 24, y1 + 88)
            shaft_d = f"M {x1} {y1} C {x1} {arc_y}, {x2} {arc_y}, {x2} {y2}"
            if go_top:
                head_d = f"M {x2 - 10} {y2 - 16} L {x2} {y2} L {x2 + 10} {y2 - 16}"
            else:
                head_d = f"M {x2 - 10} {y2 + 16} L {x2} {y2} L {x2 + 10} {y2 + 16}"
            lx, ly = (x1 + x2) // 2, (arc_y - 12 if go_top else arc_y + 22)

        raw_t_ms = (
            max(0.0, edge.offset_sec * 1000.0)
            if edge.offset_sec is not None
            else max(0.0, node_timings[dst] - 120.0)
        )
        t_ms = round(min(max_edge_ms, raw_t_ms), 2)
        shaft_id = f"flow-edge-shaft-{ei}"
        head_id = f"flow-edge-head-{ei}"
        lbl_id = f"flow-edge-lbl-{ei}"
        if is_dashed:
            mask_id = f"flow-edge-mask-{ei}"
            mask_path_id = f"flow-edge-mpath-{ei}"
            defs_parts.append(
                f'<mask id="{mask_id}" maskUnits="userSpaceOnUse">'
                f'<path id="{mask_path_id}" d="{shaft_d}" fill="none" '
                f'stroke="{colors["thumb_white"]}" '
                f'stroke-width="16" stroke-linecap="round" /></mask>'
            )
            arrows_parts.append(
                f'<path d="{shaft_d}" fill="none" stroke="{stroke_col}" stroke-width="6" '
                f'stroke-dasharray="14 10" stroke-linecap="round" mask="url(#{mask_id})" '
                f'data-edge-style="{edge.style}" />'
            )
            draw_target_id = mask_path_id
        else:
            arrows_parts.append(
                f'<path id="{shaft_id}" d="{shaft_d}" fill="none" stroke="{stroke_col}" '
                f'stroke-width="6" stroke-linecap="round" data-edge-style="{edge.style}" />'
            )
            draw_target_id = shaft_id

        arrows_parts.append(
            f'<path id="{head_id}" d="{head_d}" fill="none" stroke="{stroke_col}" '
            f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round" opacity="0" />'
        )
        if edge.label:
            arrows_parts.append(
                f'<text id="{lbl_id}" x="{lx}" y="{ly}" text-anchor="middle" '
                f'font-size="22" font-weight="800" fill="{stroke_col}" opacity="0">'
                f"{html.escape(edge.label)}</text>"
            )
        edge_anims.append(
            {
                "draw_id": draw_target_id,
                "head_id": head_id,
                "label_id": lbl_id if edge.label else None,
                "offset_ms": t_ms,
            }
        )

    tp = cfg.visual_style.typography
    extra_css = f"""
  .flow-header {{
    flex-shrink: 0; margin-bottom: 14px;
  }}
  .flow-title {{ font-size: 54px; font-weight: {tp.callout_weight}; white-space: nowrap; }}
  .flow-canvas {{
    position: relative; width: {inner_w}px; height: {canvas_h}px; flex-shrink: 0;
  }}
  .flow-svg {{
    position: absolute; left: 0; top: 0; width: {inner_w}px; height: {canvas_h}px;
    pointer-events: none; overflow: hidden;
  }}
  .flow-node {{
    position: absolute; border-radius: 22px; padding: 26px 18px 18px 18px;
    background: var(--surface-card-subtle);
    border: 4px solid var(--ink);
    box-shadow: 0 7px 0 var(--ink);
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; gap: 10px; text-align: center;
    opacity: 0; transform: scale(0.92);
  }}
  .flow-step-badge {{
    position: absolute; top: -16px; left: 16px;
    width: 38px; height: 38px; border-radius: 50%;
    border: 4px solid var(--ink); color: var(--white);
    font-size: 20px; font-weight: 800;
    display: flex; align-items: center; justify-content: center;
  }}
  .flow-corner-stamp {{
    position: absolute; top: 10px; right: 10px; width: 40px; height: 40px;
  }}
  .flow-icon {{
    width: 112px; height: 112px; display: flex; align-items: center; justify-content: center;
  }}
  .flow-stamp {{
    width: 84px; height: 84px; display: flex; align-items: center; justify-content: center;
  }}
  .flow-node-label {{
    font-size: 32px; font-weight: 800; line-height: 1.16; color: var(--ink);
    max-width: 100%; overflow: hidden;
  }}
  .flow-node-sub {{
    font-size: 26px; font-weight: 700; line-height: 1.2; color: var(--ink-muted);
    max-width: 100%; overflow: hidden;
  }}
"""
    body_html = f"""
    <header class="flow-header">
      <h1 class="sticky-heading flow-title" id="flow-title">{html.escape(title_text)}</h1>
      <div class="heading-underline-track">
        <div class="heading-underline-fill" id="flow-underline"></div>
      </div>
    </header>
    <div class="flow-canvas">
      <svg class="flow-svg" width="{inner_w}" height="{canvas_h}"
           viewBox="0 0 {inner_w} {canvas_h}">
        <defs>{"".join(defs_parts)}</defs>
        {"".join(arrows_parts)}
      </svg>
      {"".join(nodes_html)}
    </div>
"""
    nodes_js = json.dumps(
        [{"id": f"flow-node-{idx}", "offset_ms": ms} for idx, ms in enumerate(node_timings)]
    )
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('flow-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 54, 28);\n"
        "    for (const lbl of document.querySelectorAll('.flow-node-label')) {\n"
        "      window.StoryRough.shrinkToFit(lbl, 32, 18);\n"
        "    }",
    )
    script_js = f"""
    const FLOW_NODES = {nodes_js};
    const FLOW_EDGES = {json.dumps(edge_anims)};
    {refit_js}
    const underlineEl = document.getElementById('flow-underline');
    const nodeEls = FLOW_NODES.map((n) => document.getElementById(n.id));
    const edgeObjs = FLOW_EDGES.map((e) => {{
      const drawEl = document.getElementById(e.draw_id);
      return {{
        drawEl,
        len: sfInitDashLen(drawEl),
        headEl: document.getElementById(e.head_id),
        labelEl: e.label_id ? document.getElementById(e.label_id) : null,
        offset_ms: e.offset_ms,
      }};
    }});

    window.__SF_ON_TICK = (ms) => {{
      const up = sfEaseOut((ms - 40) / 380.0);
      if (underlineEl) underlineEl.style.transform = `scaleX(${{up.toFixed(4)}})`;
      for (let i = 0; i < FLOW_NODES.length; i++) {{
        sfRevealEl(nodeEls[i], ms, FLOW_NODES[i].offset_ms, 280.0, 4, 0.92);
      }}
      for (const ed of edgeObjs) {{
        const p = sfDrawPath(ed.drawEl, ed.len, ms, ed.offset_ms, 340.0);
        if (ed.headEl) {{
          ed.headEl.style.opacity = (p > 0.72 ? Math.min(1, (p - 0.72) / 0.28) : 0).toFixed(3);
        }}
        if (ed.labelEl) {{
          ed.labelEl.style.opacity = (p > 0.45 ? Math.min(1, (p - 0.45) / 0.35) : 0).toFixed(3);
        }}
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="flow_diagram_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, colors["cobalt"]),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS),
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _build_hub_spoke_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    title_text = _resolve_heading_text(scene, payload, "CORE DRIVERS")

    center: HubCenterSpec = (
        payload.center
        if (payload is not None and payload.center is not None)
        else HubCenterSpec(
            label=scene.kinetic_callouts[0] if scene.kinetic_callouts else "CORE",
            prop_id=scene.prop_ids[0] if scene.prop_ids else None,
            use_character=bool(not scene.prop_ids and scene.characters_in_scene),
        )
    )
    spokes: list[HubSpokeSpec] = list(payload.spokes) if (payload and payload.spokes) else []
    if not spokes:
        for idx, ev in enumerate(scene.incremental_layers):
            lbl = ev.label.strip() if (ev.label and ev.label.strip()) else ""
            if lbl:
                eff_sec = ev_offsets_ms[idx] / 1000.0 if idx < len(ev_offsets_ms) else ev.offset_sec
                spokes.append(
                    HubSpokeSpec(
                        label=lbl,
                        prop_id=ev.prop_id if pw._is_valid_prop_or_sticker(ev.prop_id) else None,
                        stamp_id=ev.stamp_id if ev.stamp_id in pw.VALID_STAMPS else None,
                        offset_sec=eff_sec,
                    )
                )
        if not spokes:
            for txt in scene.kinetic_callouts[1:7]:
                if txt.strip():
                    spokes.append(HubSpokeSpec(label=txt.strip()))
    while len(spokes) < 2:
        spokes.append(HubSpokeSpec(label=f"FACTOR {len(spokes) + 1}"))
    spokes = spokes[:6]

    inner_w = safe["w"] - 2 * _STAGE_PAD_X
    inner_h = safe["h"] - 2 * _STAGE_PAD_Y
    header_h = 80
    canvas_h = inner_h - header_h - 10
    cx = inner_w // 2
    cy = canvas_h // 2

    hub_w, hub_h = 330, 320
    hub_x = cx - hub_w // 2
    hub_y = cy - hub_h // 2
    chip_w = 420
    chip_pad_x = 18

    trait_color = colors["cobalt"]
    hub_inner_parts: list[str] = []
    if center.use_character or center.character is not None:
        char_svg, trait_color = _render_char_svg_from_ref(
            episode,
            scene,
            cfg,
            colors,
            center.character,
            default_pose="standing_explain",
        )
        hub_inner_parts.append(f'<div class="char-box hub-char">{char_svg}</div>')
    elif center.prop_id and pw._is_valid_prop_or_sticker(center.prop_id):
        hub_inner_parts.append(
            f'<div class="hub-prop">{pw._load_prop_svg(cfg, center.prop_id)}</div>'
        )
    if center.label:
        hub_inner_parts.append(f'<div class="hub-label">{html.escape(center.label)}</div>')
    if center.sublabel:
        hub_inner_parts.append(f'<div class="hub-sub">{html.escape(center.sublabel)}</div>')

    # Distribute spokes cleanly across left and right columns
    left_count = (len(spokes) + 1) // 2
    right_count = len(spokes) - left_count
    even_ms = _even_step_ms(duration_sec, len(spokes), start_sec=0.35)

    def _side_ys(cnt: int) -> list[int]:
        chip_h = 128 if cnt <= 2 else 118
        gap = 56 if cnt <= 2 else 42
        total_h = cnt * chip_h + max(0, cnt - 1) * gap
        start_y = max(12, (canvas_h - total_h) // 2)
        return [start_y + i * (chip_h + gap) for i in range(cnt)]

    left_ys = _side_ys(left_count)
    right_ys = _side_ys(right_count)
    defs_parts: list[str] = []
    arrows_parts: list[str] = []
    chips_parts: list[str] = []
    spoke_anims: list[dict[str, Any]] = []

    for idx, spoke in enumerate(spokes):
        is_left = idx < left_count
        slot_i = idx if is_left else (idx - left_count)
        side_cnt_tmp = left_count if is_left else right_count
        chip_h = 128 if side_cnt_tmp <= 2 else 118
        sx = chip_pad_x if is_left else (inner_w - chip_pad_x - chip_w)
        sy = left_ys[slot_i] if is_left else right_ys[slot_i]
        chip_cy = sy + chip_h // 2

        if is_left:
            x1 = hub_x - 8
            x2 = sx + chip_w + 10
            dir_x = -1
        else:
            x1 = hub_x + hub_w + 8
            x2 = sx - 10
            dir_x = 1

        side_cnt = left_count if is_left else right_count
        y1_off = 0 if side_cnt == 1 else int((slot_i - (side_cnt - 1) / 2.0) * 64)
        y1 = cy + y1_off
        y2 = chip_cy
        ctrl_x = (x1 + x2) // 2
        shaft_d = f"M {x1} {y1} C {ctrl_x} {y1}, {ctrl_x} {y2}, {x2} {y2}"
        angle = math.atan2(0.0, float(dir_x))
        ax1 = x2 - 15 * math.cos(angle - 0.55)
        ay1 = y2 - 15 * math.sin(angle - 0.55)
        ax2 = x2 - 15 * math.cos(angle + 0.55)
        ay2 = y2 - 15 * math.sin(angle + 0.55)
        head_d = f"M {ax1:.1f} {ay1:.1f} L {x2} {y2} L {ax2:.1f} {ay2:.1f}"

        stroke_col, is_dashed = _edge_stroke_meta(spoke.arrow_style, colors)
        if is_dashed:
            mask_id = f"spoke-mask-{idx}"
            draw_id = f"spoke-mpath-{idx}"
            defs_parts.append(
                f'<mask id="{mask_id}" maskUnits="userSpaceOnUse">'
                f'<path id="{draw_id}" d="{shaft_d}" fill="none" stroke="{colors["thumb_white"]}" '
                f'stroke-width="14" stroke-linecap="round" /></mask>'
            )
            arrows_parts.append(
                f'<path d="{shaft_d}" fill="none" stroke="{stroke_col}" stroke-width="5" '
                f'stroke-dasharray="12 8" stroke-linecap="round" mask="url(#{mask_id})" '
                f'data-arrow-style="{spoke.arrow_style}" />'
            )
        else:
            draw_id = f"spoke-shaft-{idx}"
            arrows_parts.append(
                f'<path id="{draw_id}" d="{shaft_d}" fill="none" stroke="{stroke_col}" '
                f'stroke-width="5" stroke-linecap="round" data-arrow-style="{spoke.arrow_style}" />'
            )
        head_id = f"spoke-head-{idx}"
        arrows_parts.append(
            f'<path id="{head_id}" d="{head_d}" fill="none" stroke="{stroke_col}" '
            f'stroke-width="5" stroke-linecap="round" stroke-linejoin="round" opacity="0" />'
        )

        badge_html = ""
        if spoke.stamp_id and spoke.stamp_id in pw.VALID_STAMPS:
            badge_html = f'<div class="spoke-icon">{pw._load_stamp_svg(cfg, spoke.stamp_id)}</div>'
        elif spoke.prop_id and pw._is_valid_prop_or_sticker(spoke.prop_id):
            badge_html = f'<div class="spoke-icon">{pw._load_prop_svg(cfg, spoke.prop_id)}</div>'

        sub_html = (
            f'<div class="spoke-sub">{html.escape(spoke.sublabel)}</div>'
            if spoke.sublabel
            else ""
        )
        chips_parts.append(
            f'<div class="spoke-chip" id="spoke-chip-{idx}" data-spoke-index="{idx}" '
            f'style="left: {sx}px; top: {sy}px; width: {chip_w}px; height: {chip_h}px; '
            f'border-left: 10px solid {_tone_css_var(spoke.tone)};">'
            f'{badge_html}'
            f'<div class="spoke-copy"><div class="spoke-label">{html.escape(spoke.label)}</div>'
            f'{sub_html}</div></div>'
        )
        t_ms = _pick_beat_ms(
            spoke.offset_sec, idx, ev_offsets_ms, even_ms, duration_sec=duration_sec
        )
        spoke_anims.append(
            {
                "chip_id": f"spoke-chip-{idx}",
                "draw_id": draw_id,
                "head_id": head_id,
                "offset_ms": t_ms,
            }
        )

    tp = cfg.visual_style.typography
    extra_css = f"""
  .hub-header {{ flex-shrink: 0; margin-bottom: 10px; }}
  .hub-title {{ font-size: 52px; font-weight: {tp.callout_weight}; white-space: nowrap; }}
  .hub-canvas {{
    position: relative; width: {inner_w}px; height: {canvas_h}px; flex-shrink: 0;
  }}
  .hub-svg {{
    position: absolute; left: 0; top: 0; width: {inner_w}px; height: {canvas_h}px;
    pointer-events: none; overflow: hidden;
  }}
  .hub-center {{
    position: absolute; left: {hub_x}px; top: {hub_y}px;
    width: {hub_w}px; height: {hub_h}px; border-radius: 32px;
    background: var(--highlight-soft);
    border: 6px solid var(--ink);
    box-shadow: 0 9px 0 var(--ink);
    padding: 16px; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 6px; text-align: center;
    opacity: 0; transform: scale(0.92);
  }}
  .hub-char {{ width: 170px; height: 210px; flex-shrink: 0; }}
  .hub-prop {{ width: 146px; height: 146px; flex-shrink: 0; }}
  .hub-label {{
    font-size: 32px; font-weight: 800; line-height: 1.1; color: var(--ink);
    max-width: 100%; overflow: hidden; white-space: nowrap;
  }}
  .hub-sub {{
    font-size: 20px; font-weight: 700; color: var(--ink-muted);
    max-width: 100%; overflow: hidden; white-space: nowrap;
  }}
  .spoke-chip {{
    position: absolute; border-radius: 18px;
    background: var(--surface-card-subtle);
    border: 4px solid var(--ink);
    box-shadow: 0 5px 0 var(--ink);
    padding: 12px 18px;
    display: flex; align-items: center; gap: 14px;
    opacity: 0; transform: scale(0.94);
  }}
  .spoke-icon {{ width: 54px; height: 54px; flex-shrink: 0; }}
  .spoke-copy {{ flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }}
  .spoke-label {{
    font-size: 29px; font-weight: 800; line-height: 1.15; color: var(--ink);
    white-space: nowrap; overflow: hidden;
  }}
  .spoke-sub {{
    font-size: 19px; font-weight: 600; color: var(--ink-muted);
    white-space: nowrap; overflow: hidden;
  }}
"""
    body_html = f"""
    <header class="hub-header">
      <h1 class="sticky-heading hub-title" id="hub-title">{html.escape(title_text)}</h1>
      <div class="heading-underline-track">
        <div class="heading-underline-fill" id="hub-underline"></div>
      </div>
    </header>
    <div class="hub-canvas">
      <svg class="hub-svg" width="{inner_w}" height="{canvas_h}" viewBox="0 0 {inner_w} {canvas_h}">
        <defs>{"".join(defs_parts)}</defs>
        {"".join(arrows_parts)}
      </svg>
      <div class="hub-center" id="hub-center">{"".join(hub_inner_parts)}</div>
      {"".join(chips_parts)}
    </div>
"""
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('hub-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 52, 28);\n"
        "    const hubLbl = document.querySelector('.hub-label');\n"
        "    if (hubLbl) window.StoryRough.shrinkToFit(hubLbl, 32, 18);\n"
        "    for (const sl of document.querySelectorAll('.spoke-label')) {\n"
        "      window.StoryRough.shrinkToFit(sl, 29, 17);\n"
        "    }",
    )
    script_js = f"""
    const SPOKES = {json.dumps(spoke_anims)};
    {refit_js}
    const underlineEl = document.getElementById('hub-underline');
    const centerEl = document.getElementById('hub-center');
    const spokeObjs = SPOKES.map((s) => {{
      const drawEl = document.getElementById(s.draw_id);
      return {{
        chipEl: document.getElementById(s.chip_id),
        drawEl,
        len: sfInitDashLen(drawEl),
        headEl: document.getElementById(s.head_id),
        offset_ms: s.offset_ms,
      }};
    }});

    window.__SF_ON_TICK = (ms) => {{
      const up = sfEaseOut((ms - 40) / 380.0);
      if (underlineEl) underlineEl.style.transform = `scaleX(${{up.toFixed(4)}})`;
      sfRevealEl(centerEl, ms, 0.0, 280.0, 0, 0.92);
      for (const sp of spokeObjs) {{
        const p = sfDrawPath(sp.drawEl, sp.len, ms, sp.offset_ms, 320.0);
        if (sp.headEl) {{
          sp.headEl.style.opacity = (p > 0.72 ? Math.min(1, (p - 0.72) / 0.28) : 0).toFixed(3);
        }}
        sfRevealEl(sp.chipEl, ms, sp.offset_ms + 120.0, 260.0, 0, 0.94);
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="hub_spoke_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, trait_color),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS),
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _build_equation_stage_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    ev_offsets_ms = _effective_offsets_ms(scene, layer_offsets_sec)
    title_text = (
        payload.title.strip()
        if (payload is not None and payload.title and payload.title.strip())
        else ""
    )

    lhs_terms: list[EquationTermSpec] = list(payload.lhs) if (payload and payload.lhs) else []
    rhs_term: EquationTermSpec | None = payload.rhs if payload else None
    if not lhs_terms:
        lbl_a = scene.kinetic_callouts[0] if len(scene.kinetic_callouts) > 0 else "INPUT"
        lhs_terms = [
            EquationTermSpec(
                label=lbl_a,
                prop_id=scene.prop_ids[0] if len(scene.prop_ids) > 0 else None,
            )
        ]
    lhs_terms = lhs_terms[:2]
    if rhs_term is None:
        lbl_b = scene.kinetic_callouts[1] if len(scene.kinetic_callouts) > 1 else "RESULT"
        rhs_term = EquationTermSpec(
            label=lbl_b,
            prop_id=scene.prop_ids[1] if len(scene.prop_ids) > 1 else None,
            tone="warning",
        )
    lhs_op = (payload.lhs_operator if (payload and payload.lhs_operator) else "+").strip()
    op = (payload.operator if (payload and payload.operator) else "=").strip()
    stamps: list[StampBadgeSpec] = list(payload.stamps) if (payload and payload.stamps) else []
    if not stamps:
        for idx, ev in enumerate(scene.incremental_layers):
            if ev.layer_type == "stamp" and ev.stamp_id in pw.VALID_STAMPS:
                eff_sec = ev_offsets_ms[idx] / 1000.0 if idx < len(ev_offsets_ms) else ev.offset_sec
                stamps.append(
                    StampBadgeSpec(
                        stamp_id=ev.stamp_id,
                        label=ev.label,
                        offset_sec=eff_sec,
                    )
                )

    total_slots = len(lhs_terms) + 1 + (1 if stamps else 0)
    even_ms = _even_step_ms(duration_sec, total_slots, start_sec=0.20)
    anim_items: list[dict[str, Any]] = []

    def _render_term(term: EquationTermSpec, dom_id: str, idx: int, default_tone: str) -> str:
        icon_html = ""
        if term.prop_id and pw._is_valid_prop_or_sticker(term.prop_id):
            icon_html = f'<div class="eq-icon">{pw._load_prop_svg(cfg, term.prop_id)}</div>'
        elif term.stamp_id and term.stamp_id in pw.VALID_STAMPS:
            icon_html = f'<div class="eq-stamp-icon">{pw._load_stamp_svg(cfg, term.stamp_id)}</div>'
        label_html = (
            f'<div class="eq-label">{html.escape(term.label)}</div>' if term.label else ""
        )
        sub_html = (
            f'<div class="eq-sub">{html.escape(term.sublabel)}</div>' if term.sublabel else ""
        )
        t_ms = _pick_beat_ms(
            term.offset_sec, idx, ev_offsets_ms, even_ms, duration_sec=duration_sec
        )
        anim_items.append({"id": dom_id, "offset_ms": t_ms})
        tone_var = _tone_css_var(term.tone or default_tone)
        return (
            f'<div class="eq-card" id="{dom_id}" style="border-top: 12px solid {tone_var};">'
            f"{icon_html}{label_html}{sub_html}</div>"
        )

    eq_parts: list[str] = []
    eq_parts.append(_render_term(lhs_terms[0], "eq-term-0", 0, "primary"))
    if len(lhs_terms) == 2:
        t1_ms = _pick_beat_ms(
            lhs_terms[1].offset_sec, 1, ev_offsets_ms, even_ms, duration_sec=duration_sec
        )
        anim_items.append({"id": "eq-op-lhs", "offset_ms": max(0.0, t1_ms - 100.0)})
        eq_parts.append(f'<div class="eq-operator" id="eq-op-lhs">{html.escape(lhs_op)}</div>')
        eq_parts.append(_render_term(lhs_terms[1], "eq-term-1", 1, "accent"))
        rhs_idx = 2
    else:
        rhs_idx = 1

    rhs_ms = _pick_beat_ms(
        rhs_term.offset_sec, rhs_idx, ev_offsets_ms, even_ms, duration_sec=duration_sec
    )
    anim_items.append({"id": "eq-op-main", "offset_ms": max(0.0, rhs_ms - 100.0)})
    eq_parts.append(
        f'<div class="eq-operator eq-operator-main" id="eq-op-main">{html.escape(op)}</div>'
    )
    eq_parts.append(_render_term(rhs_term, "eq-term-rhs", rhs_idx, "warning"))

    stamps_html = ""
    if stamps:
        stamp_base_ms = _pick_beat_ms(
            None, rhs_idx + 1, ev_offsets_ms, even_ms, duration_sec=duration_sec
        )
        max_stamp_ms = max(0.0, (float(duration_sec) - 0.35) * 1000.0)
        badge_parts: list[str] = []
        for si, st in enumerate(stamps[:4]):
            sid = st.stamp_id if st.stamp_id in pw.VALID_STAMPS else "check"
            dom_id = f"eq-stamp-{si}"
            raw_st_ms = (
                max(0.0, st.offset_sec * 1000.0)
                if st.offset_sec is not None
                else (stamp_base_ms + si * 220.0)
            )
            st_ms = round(min(max_stamp_ms, raw_st_ms), 2)
            anim_items.append({"id": dom_id, "offset_ms": st_ms})
            lbl_html = (
                f'<span class="eq-stamp-lbl">{html.escape(st.label)}</span>' if st.label else ""
            )
            badge_parts.append(
                f'<div class="eq-stamp-chip" id="{dom_id}" data-stamp-id="{sid}">'
                f'<span class="eq-stamp-svg">{pw._load_stamp_svg(cfg, sid)}</span>'
                f"{lbl_html}</div>"
            )
        stamps_html = f'<div class="eq-stamps-row">{"".join(badge_parts)}</div>'

    header_html = (
        f'<header class="eq-header">'
        f'<h1 class="sticky-heading eq-title" id="eq-title">{html.escape(title_text)}</h1>'
        f'<div class="heading-underline-track">'
        f'<div class="heading-underline-fill" id="eq-underline"></div></div></header>'
        if title_text
        else ""
    )

    tp = cfg.visual_style.typography
    extra_css = f"""
  .eq-header {{ flex-shrink: 0; margin-bottom: 14px; text-align: center;
    display: flex; flex-direction: column; align-items: center; }}
  .eq-title {{ font-size: 52px; font-weight: {tp.callout_weight}; white-space: nowrap; }}
  .eq-body {{
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 36px;
  }}
  .eq-row {{
    width: 100%; display: flex; align-items: center; justify-content: center;
    gap: 28px;
  }}
  .eq-card {{
    flex: 1; max-width: 440px; min-width: 240px; min-height: 290px;
    border-radius: 26px; padding: 24px 22px;
    background: var(--surface-card-subtle);
    border: 5px solid var(--ink);
    box-shadow: 0 8px 0 var(--ink);
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; gap: 12px; text-align: center;
    opacity: 0; transform: scale(0.92);
  }}
  .eq-icon {{
    width: 140px; height: 140px; display: flex; align-items: center; justify-content: center;
  }}
  .eq-stamp-icon {{
    width: 112px; height: 112px; display: flex; align-items: center; justify-content: center;
  }}
  .eq-label {{
    font-size: 38px; font-weight: 800; line-height: 1.12; color: var(--ink);
    max-width: 100%; overflow: hidden; white-space: nowrap;
  }}
  .eq-sub {{
    font-size: 22px; font-weight: 700; color: var(--ink-muted);
    max-width: 100%; overflow: hidden; white-space: nowrap;
  }}
  .eq-operator {{
    flex-shrink: 0; font-size: 116px; font-weight: 900; line-height: 1;
    color: var(--ink); opacity: 0; transform: scale(0.84);
  }}
  .eq-operator-main {{ color: var(--warning); }}
  .eq-stamps-row {{
    display: flex; align-items: center; justify-content: center; gap: 26px;
    flex-wrap: nowrap;
  }}
  .eq-stamp-chip {{
    display: flex; align-items: center; gap: 12px;
    padding: 10px 22px; border-radius: 999px;
    background: var(--surface-card-subtle);
    border: 4px solid var(--ink);
    box-shadow: 0 5px 0 var(--ink);
    opacity: 0; transform: scale(0.86);
  }}
  .eq-stamp-svg {{ width: 48px; height: 48px; flex-shrink: 0; }}
  .eq-stamp-lbl {{
    font-size: 26px; font-weight: 800; color: var(--ink); white-space: nowrap;
  }}
"""
    body_html = f"""
    {header_html}
    <div class="eq-body">
      <div class="eq-row">{"".join(eq_parts)}</div>
      {stamps_html}
    </div>
"""
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const titleEl = document.getElementById('eq-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 52, 28);\n"
        "    for (const lbl of document.querySelectorAll('.eq-label')) {\n"
        "      window.StoryRough.shrinkToFit(lbl, 38, 22);\n"
        "    }",
    )
    script_js = f"""
    const EQ_ITEMS = {json.dumps(anim_items)};
    {refit_js}
    const underlineEl = document.getElementById('eq-underline');
    const eqEls = EQ_ITEMS.map((item) => document.getElementById(item.id));

    window.__SF_ON_TICK = (ms) => {{
      const up = sfEaseOut((ms - 40) / 380.0);
      if (underlineEl) underlineEl.style.transform = `scaleX(${{up.toFixed(4)}})`;
      for (let i = 0; i < EQ_ITEMS.length; i++) {{
        sfRevealEl(eqEls[i], ms, EQ_ITEMS[i].offset_ms, 260.0, 0, 0.90);
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="equation_stage",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, colors["cobalt"]),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS),
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def _format_headline_with_highlight(
    headline: str,
    phrase: str | None,
    colors: dict[str, str],
) -> str:
    if not phrase or not phrase.strip():
        return html.escape(headline)
    needle = phrase.strip()
    idx = headline.lower().find(needle.lower())
    if idx == -1:
        return html.escape(headline)
    before = html.escape(headline[:idx])
    match = html.escape(headline[idx : idx + len(needle)])
    after = html.escape(headline[idx + len(needle) :])
    return (
        f'{before}<mark class="ev-marker" id="ev-marker" '
        f'style="--marker-color: {colors["thumb_yellow"]};">{match}</mark>{after}'
    )


def _resolve_evidence_chart_points(
    scene: Scene,
    payload: LayoutPayload | None,
) -> list[EvidenceChartPoint]:
    if payload is not None and payload.chart_points:
        return list(payload.chart_points[:8])
    if scene.chart_spec is not None and scene.chart_spec.series:
        sr = scene.chart_spec.series[0]
        ticks = scene.chart_spec.x_ticks
        pts: list[EvidenceChartPoint] = []
        for idx, (xv, yv) in enumerate(sr.points[:8]):
            lbl = ticks[idx] if idx < len(ticks) else (f"{xv:g}")
            pts.append(EvidenceChartPoint(label=lbl, value=yv))
        return pts
    return []


def _build_evidence_chart_svg(
    pts: list[EvidenceChartPoint],
    chart_type: str,
    unit: str,
    start_callout: str | None,
    end_callout: str | None,
    trend_label: str | None,
    colors: dict[str, str],
    svg_w: int,
    svg_h: int,
) -> tuple[str, dict[str, Any]]:
    pad_l, pad_r, pad_t, pad_b = 76, 68, 66, 62
    plot_x0, plot_x1 = pad_l, svg_w - pad_r
    plot_y0, plot_y1 = pad_t, svg_h - pad_b
    plot_w = max(80, plot_x1 - plot_x0)
    plot_h = max(80, plot_y1 - plot_y0)

    vals = [p.value for p in pts]
    min_v = min(0.0, min(vals)) if chart_type == "bar" else min(vals)
    max_v = max(vals)
    if abs(max_v - min_v) < 1e-6:
        max_v = min_v + 10.0
    span_v = max_v - min_v
    if chart_type != "bar":
        min_v -= span_v * 0.14
        max_v += span_v * 0.16
        span_v = max_v - min_v

    def _to_y(val: float) -> float:
        return round(plot_y1 - ((val - min_v) / span_v) * plot_h, 1)

    grid_lines = "".join(
        f'<line x1="{plot_x0}" y1="{int(plot_y0 + plot_h * f)}" '
        f'x2="{plot_x1}" y2="{int(plot_y0 + plot_h * f)}" '
        f'stroke="{colors["surface_card_border"]}" stroke-width="2" stroke-dasharray="6 6" />'
        for f in (0.0, 0.33, 0.66)
    )
    axes = (
        f'<line x1="{plot_x0}" y1="{plot_y0}" x2="{plot_x0}" y2="{plot_y1}" '
        f'stroke="{colors["ink"]}" stroke-width="4" stroke-linecap="round" />'
        f'<line x1="{plot_x0}" y1="{plot_y1}" x2="{plot_x1}" y2="{plot_y1}" '
        f'stroke="{colors["ink"]}" stroke-width="4" stroke-linecap="round" />'
    )

    n = len(pts)
    coords: list[tuple[float, float]] = []
    bars_html: list[str] = []
    x_labels: list[str] = []
    if chart_type == "bar":
        slot_w = plot_w / float(max(1, n))
        bar_w = min(92.0, slot_w * 0.60)
        for idx, pt in enumerate(pts):
            cx_i = plot_x0 + (idx + 0.5) * slot_w
            by = _to_y(pt.value)
            bh = max(4.0, plot_y1 - by)
            bx = cx_i - bar_w * 0.5
            fill_col = colors["cobalt"] if idx < n - 1 else colors["thumb_red"]
            coords.append((round(cx_i, 1), by))
            bars_html.append(
                f'<rect class="ev-bar" id="ev-bar-{idx}" x="{bx:.1f}" y="{by:.1f}" '
                f'width="{bar_w:.1f}" height="{bh:.1f}" rx="8" fill="{fill_col}" '
                f'stroke="{colors["ink"]}" stroke-width="3" '
                f'style="transform-box: fill-box; transform-origin: center bottom; '
                f'transform: scaleY(0);" />'
            )
            x_labels.append(
                f'<text x="{cx_i:.1f}" y="{plot_y1 + 32}" text-anchor="middle" '
                f'font-size="20" font-weight="700" fill="{colors["ink"]}">'
                f"{html.escape(pt.label)}</text>"
            )
        series_markup = "".join(bars_html)
    else:
        for idx, pt in enumerate(pts):
            cx_i = plot_x0 + (idx / float(max(1, n - 1))) * plot_w
            cy_i = _to_y(pt.value)
            coords.append((round(cx_i, 1), cy_i))
            x_labels.append(
                f'<text x="{cx_i:.1f}" y="{plot_y1 + 32}" text-anchor="middle" '
                f'font-size="20" font-weight="700" fill="{colors["ink"]}">'
                f"{html.escape(pt.label)}</text>"
            )
        line_d = " ".join(
            f"{'M' if i == 0 else 'L'} {px} {py}" for i, (px, py) in enumerate(coords)
        )
        dots = "".join(
            f'<circle class="ev-dot" id="ev-dot-{i}" cx="{px}" cy="{py}" r="8" '
            f'fill="{colors["cobalt"]}" stroke="{colors["ink"]}" stroke-width="3" opacity="0" />'
            for i, (px, py) in enumerate(coords)
        )
        series_markup = (
            f'<path id="ev-line-path" d="{line_d}" fill="none" stroke="{colors["cobalt"]}" '
            f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round" />{dots}'
        )

    # Trend arrow strictly inside plot bounds floating cleanly above/beside series
    sx, sy = coords[0]
    ex, ey = coords[-1]
    t_sx = sx
    t_ex = ex
    t_sy = max(plot_y0 + 18.0, min(plot_y1 - 24.0, sy - 26.0))
    t_ey = max(plot_y0 + 18.0, min(plot_y1 - 24.0, ey - 26.0))
    trend_d = f"M {t_sx:.1f} {t_sy:.1f} L {t_ex:.1f} {t_ey:.1f}"
    ang = math.atan2(t_ey - t_sy, t_ex - t_sx)
    hx1 = t_ex - 16.0 * math.cos(ang - 0.55)
    hy1 = t_ey - 16.0 * math.sin(ang - 0.55)
    hx2 = t_ex - 16.0 * math.cos(ang + 0.55)
    hy2 = t_ey - 16.0 * math.sin(ang + 0.55)
    trend_head_d = f"M {hx1:.1f} {hy1:.1f} L {t_ex:.1f} {t_ey:.1f} L {hx2:.1f} {hy2:.1f}"

    start_txt = start_callout or f"{pts[0].value:g}{unit}"
    end_txt = end_callout or f"{pts[-1].value:g}{unit}"

    def _pill(pid: str, text: str, cx_raw: float, cy_raw: float, bg: str, fg: str) -> str:
        pill_w = min(168, max(82, len(text) * 14 + 28))
        pill_h = 38
        px = max(8.0, min(svg_w - pill_w - 8.0, cx_raw - pill_w * 0.5))
        py = max(6.0, min(svg_h - pill_h - 6.0, cy_raw - pill_h * 0.5))
        return (
            f'<g id="{pid}" opacity="0">'
            f'<rect x="{px:.1f}" y="{py:.1f}" width="{pill_w}" height="{pill_h}" rx="10" '
            f'fill="{bg}" stroke="{colors["ink"]}" stroke-width="3" />'
            f'<text x="{px + pill_w * 0.5:.1f}" y="{py + pill_h * 0.5 + 7:.1f}" '
            f'text-anchor="middle" font-size="20" font-weight="800" fill="{fg}">'
            f"{html.escape(text)}</text></g>"
        )

    start_pill = _pill(
        "ev-start-callout",
        start_txt,
        sx,
        min(plot_y1 - 24.0, sy + 32.0) if t_sy < plot_y0 + 36 else max(28.0, t_sy - 28.0),
        colors["thumb_white"],
        colors["ink"],
    )
    end_pill = _pill(
        "ev-end-callout",
        end_txt,
        ex,
        max(28.0, t_ey - 28.0),
        colors["thumb_yellow"],
        colors["ink"],
    )
    trend_fg_var = resolve_tone_foreground(colors["thumb_red"], colors)
    trend_fg = colors["ink"] if trend_fg_var == "var(--ink)" else colors["thumb_white"]
    trend_pill = (
        _pill(
            "ev-trend-label",
            trend_label,
            (t_sx + t_ex) * 0.5,
            max(28.0, (t_sy + t_ey) * 0.5 - 30.0),
            colors["thumb_red"],
            trend_fg,
        )
        if trend_label
        else ""
    )

    svg_markup = (
        f'<svg class="ev-chart-svg" width="{svg_w}" height="{svg_h}" '
        f'viewBox="0 0 {svg_w} {svg_h}" data-chart-type="{chart_type}">'
        f"{grid_lines}{axes}{series_markup}{''.join(x_labels)}"
        f'<path id="ev-trend-arrow" d="{trend_d}" fill="none" stroke="{colors["thumb_red"]}" '
        f'stroke-width="6" stroke-linecap="round" data-trend-arrow="red" />'
        f'<path id="ev-trend-head" d="{trend_head_d}" fill="none" stroke="{colors["thumb_red"]}" '
        f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round" opacity="0" />'
        f"{start_pill}{end_pill}{trend_pill}</svg>"
    )
    meta = {
        "chart_type": chart_type,
        "bar_count": len(pts) if chart_type == "bar" else 0,
        "dot_count": len(pts) if chart_type == "line" else 0,
    }
    return svg_markup, meta


def compute_evidence_card_beats(
    scene: Scene,
    *,
    duration_sec: float | None = None,
    layer_offsets_sec: list[float] | None = None,
) -> dict[str, Any]:
    """Compute single-source progressive reveal schedule (ms) for evidence_card."""
    _ = layer_offsets_sec
    dur = float(scene.duration_sec if duration_sec is None else duration_sec)
    dur_ms = max(1000.0, dur * 1000.0)
    end_cap_ms = min(dur_ms * 0.82, max(300.0, dur_ms - 600.0))
    payload = scene.layout_payload

    chart_pts = _resolve_evidence_chart_points(scene, payload)
    headline = (
        payload.headline.strip()
        if (payload is not None and payload.headline and payload.headline.strip())
        else (
            payload.title.strip()
            if (payload is not None and payload.title and payload.title.strip())
            else (" ".join(scene.kinetic_callouts[:2]) if scene.kinetic_callouts else "KEY FINDING")
        )
    )
    highlight_phrase = payload.highlight_phrase if payload is not None else None
    footnote = payload.footnote.strip() if (payload and payload.footnote) else ""

    if payload is not None and payload.mode in {"quote", "chart", "combined"}:
        mode = payload.mode
    elif chart_pts and (payload is not None and payload.headline):
        mode = "combined"
    elif chart_pts:
        mode = "chart"
    else:
        mode = "quote"

    if mode in {"chart", "combined"} and not chart_pts:
        mode = "quote"

    has_headline = mode in {"quote", "combined"} or (
        mode == "chart" and payload is not None and bool(payload.title or payload.headline)
    )
    has_highlight = bool(
        has_headline
        and highlight_phrase
        and highlight_phrase.strip()
        and highlight_phrase.strip().lower() in headline.lower()
    )
    has_chart = mode in {"chart", "combined"} and bool(chart_pts)
    has_trend = has_chart and len(chart_pts) >= 2
    has_footnote = bool(footnote)

    stages: list[str] = []
    if has_headline:
        stages.append("headline")
    if has_chart:
        for idx in range(len(chart_pts)):
            stages.append(f"chart_pt_{idx}")
    if has_highlight:
        stages.append("highlight")
    if has_trend:
        stages.append("trend")
    if has_footnote:
        stages.append("footnote")

    stage_map: dict[str, float] = {}
    if stages:
        total_k = len(stages)
        prev_t = 0.0
        for idx, key in enumerate(stages):
            t_i = round(min(end_cap_ms, (idx + 1) * dur_ms / float(total_k + 1)), 2)
            if t_i < prev_t:
                t_i = prev_t
            stage_map[key] = t_i
            prev_t = t_i

    source_ms = round(min(140.0, dur_ms * 0.04), 2)
    headline_ms = stage_map.get("headline")
    quote_ms = (
        round(max(120.0, headline_ms - 80.0), 2)
        if mode == "quote" and headline_ms is not None
        else None
    )
    chart_point_ms = (
        [stage_map[f"chart_pt_{i}"] for i in range(len(chart_pts))] if has_chart else []
    )
    chart_line_start_ms = chart_point_ms[0] if chart_point_ms else 0.0
    chart_line_dur_ms = (
        round(max(320.0, (chart_point_ms[-1] - chart_point_ms[0]) + 220.0), 2)
        if len(chart_point_ms) >= 2
        else 0.0
    )
    highlight_ms = stage_map.get("highlight", round(min(650.0, dur_ms * 0.18), 2))
    trend_ms = stage_map.get("trend", round(min(1200.0, dur_ms * 0.35), 2))
    footnote_ms = stage_map.get("footnote")

    all_beats_ms = sorted(
        {
            round(float(v), 2)
            for v in (
                0.0,
                source_ms,
                quote_ms,
                headline_ms,
                *chart_point_ms,
                highlight_ms if has_highlight else None,
                trend_ms if has_trend else None,
                footnote_ms,
            )
            if v is not None
        }
    )
    return {
        "mode": mode,
        "has_headline": has_headline,
        "has_highlight": has_highlight,
        "has_chart": has_chart,
        "has_trend": has_trend,
        "has_footnote": has_footnote,
        "source_ms": source_ms,
        "quote_ms": quote_ms,
        "headline_ms": headline_ms,
        "chart_point_ms": chart_point_ms,
        "chart_line_start_ms": chart_line_start_ms,
        "chart_line_dur_ms": chart_line_dur_ms,
        "highlight_ms": highlight_ms,
        "trend_ms": trend_ms,
        "footnote_ms": footnote_ms,
        "all_beats_ms": all_beats_ms,
    }


def _build_evidence_card_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    pw = _pw()
    safe = compute_sticky_safe_rect(cfg)
    payload = scene.layout_payload
    canvas_style, font_family, bg_css, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    is_v2 = bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS)

    source_text = (
        payload.source.strip()
        if (payload is not None and payload.source and payload.source.strip())
        else "RESEARCH BRIEF"
    )
    date_badge = (
        payload.date_badge.strip()
        if (payload is not None and payload.date_badge and payload.date_badge.strip())
        else ""
    )
    chart_pts = _resolve_evidence_chart_points(scene, payload)
    headline = (
        payload.headline.strip()
        if (payload is not None and payload.headline and payload.headline.strip())
        else (
            payload.title.strip()
            if (payload is not None and payload.title and payload.title.strip())
            else (" ".join(scene.kinetic_callouts[:2]) if scene.kinetic_callouts else "KEY FINDING")
        )
    )
    highlight_phrase = payload.highlight_phrase if payload is not None else None
    footnote = payload.footnote.strip() if (payload and payload.footnote) else ""

    beat_plan = compute_evidence_card_beats(
        scene, duration_sec=duration_sec, layer_offsets_sec=layer_offsets_sec
    )
    mode = beat_plan["mode"]

    chart_type = (
        payload.chart_type if (payload and payload.chart_type in {"line", "bar"}) else "line"
    )
    unit = payload.chart_unit if (payload and payload.chart_unit) else ""
    start_callout = payload.start_callout if payload else None
    end_callout = payload.end_callout if payload else None
    trend_label = payload.trend_label if payload else None

    inner_w = safe["w"] - 2 * _STAGE_PAD_X
    inner_h = safe["h"] - 2 * _STAGE_PAD_Y
    card_inner_w = inner_w - 84
    card_inner_h = inner_h - 156

    chart_svg = ""
    chart_meta: dict[str, Any] = {"chart_type": "none", "bar_count": 0, "dot_count": 0}
    if mode == "chart":
        chart_svg, chart_meta = _build_evidence_chart_svg(
            chart_pts,
            chart_type,
            unit,
            start_callout,
            end_callout,
            trend_label,
            colors,
            svg_w=card_inner_w,
            svg_h=max(260, card_inner_h - (84 if (payload and payload.title) else 16)),
        )
    elif mode == "combined":
        chart_svg, chart_meta = _build_evidence_chart_svg(
            chart_pts,
            chart_type,
            unit,
            start_callout,
            end_callout,
            trend_label,
            colors,
            svg_w=max(460, int(card_inner_w * 0.49)),
            svg_h=max(260, card_inner_h - 32),
        )

    date_html = f'<span class="ev-date">{html.escape(date_badge)}</span>' if date_badge else ""
    foot_html = (
        f'<div class="ev-footnote" id="ev-footnote">{html.escape(footnote)}</div>'
        if footnote
        else ""
    )
    headline_html = _format_headline_with_highlight(headline, highlight_phrase, colors)

    if mode == "quote":
        main_content = f"""
        <div class="ev-quote-body">
          <div class="ev-quote-mark" id="ev-quote-mark" aria-hidden="true">“</div>
          <h1 class="ev-headline" id="ev-headline">{headline_html}</h1>
          {foot_html}
        </div>
"""
    elif mode == "chart":
        sub_head = (
            f'<h1 class="ev-chart-title" id="ev-headline">{headline_html}</h1>'
            if (payload is not None and (payload.title or payload.headline))
            else ""
        )
        main_content = f"""
        <div class="ev-chart-body">
          {sub_head}
          <div class="ev-chart-wrap">{chart_svg}</div>
          {foot_html}
        </div>
"""
    else:
        main_content = f"""
        <div class="ev-combined-body">
          <div class="ev-combined-left">
            <h1 class="ev-headline ev-headline-sm" id="ev-headline">{headline_html}</h1>
            {foot_html}
          </div>
          <div class="ev-combined-right">{chart_svg}</div>
        </div>
"""

    source_ms = float(beat_plan["source_ms"])
    quote_ms = beat_plan["quote_ms"]
    headline_ms = beat_plan["headline_ms"]
    chart_point_ms = beat_plan["chart_point_ms"]
    chart_line_start_ms = float(beat_plan["chart_line_start_ms"])
    chart_line_dur_ms = float(beat_plan["chart_line_dur_ms"])
    highlight_ms = float(beat_plan["highlight_ms"])
    trend_ms = float(beat_plan["trend_ms"])
    footnote_ms = beat_plan["footnote_ms"]

    reveal_ms = 110.0 if is_v2 else 220.0
    card_reveal_ms = 110.0 if is_v2 else 260.0
    marker_dur_ms = 220.0 if is_v2 else 320.0
    trend_dur_ms = 280.0 if is_v2 else 420.0
    bar_dur_ms = 110.0 if is_v2 else 260.0
    dot_dur_ms = 110.0 if is_v2 else 180.0

    tp = cfg.visual_style.typography
    extra_css = f"""
  .ev-card {{
    flex: 1; min-height: 0; width: 100%;
    border-radius: 28px;
    background: var(--thumb-white);
    border: 5px solid var(--ink);
    box-shadow: 0 10px 0 var(--ink);
    padding: 28px 40px 26px 40px;
    display: flex; flex-direction: column; gap: 16px;
    overflow: hidden;
    opacity: 0; transform: scale(0.97);
  }}
  .ev-masthead {{
    flex-shrink: 0; display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 14px; border-bottom: 4px solid var(--ink);
    gap: 16px;
    opacity: 0; transform: translateY(8px);
  }}
  .ev-source-wrap {{ display: flex; align-items: center; gap: 12px; min-width: 0; }}
  .ev-source-dot {{
    width: 16px; height: 16px; border-radius: 50%; background: var(--thumb-red); flex-shrink: 0;
  }}
  .ev-source {{
    font-size: 28px; font-weight: {tp.callout_weight}; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--ink); white-space: nowrap; overflow: hidden;
  }}
  .ev-date {{
    padding: 6px 16px; border-radius: 999px; background: var(--highlight-soft);
    border: 3px solid var(--ink); font-size: 22px; font-weight: 800; color: var(--ink);
    white-space: nowrap; flex-shrink: 0;
  }}
  .ev-quote-body {{
    flex: 1; min-height: 0; display: flex; flex-direction: column;
    justify-content: center; gap: 18px; position: relative; padding: 8px 18px;
  }}
  .ev-quote-mark {{
    font-size: 96px; font-weight: 900; line-height: 0.65; color: var(--thumb-yellow);
    height: 44px;
    opacity: 0; transform: translateY(8px);
  }}
  .ev-headline {{
    margin: 0; font-size: 58px; font-weight: {tp.callout_weight}; line-height: 1.24;
    color: var(--ink); max-height: 360px; overflow: hidden;
    opacity: 0; transform: translateY(8px);
  }}
  .ev-headline-sm {{ font-size: 42px; max-height: 390px; }}
  .ev-marker {{
    color: var(--ink);
    background-color: transparent;
    background-image: linear-gradient(var(--thumb-yellow), var(--thumb-yellow));
    background-repeat: no-repeat;
    background-position: 0 78%;
    background-size: 0% 82%;
    padding: 0 6px; border-radius: 8px;
    -webkit-box-decoration-break: clone;
    box-decoration-break: clone;
  }}
  .ev-footnote {{
    font-size: 22px; font-weight: 700; color: var(--ink-muted);
    white-space: nowrap; overflow: hidden;
    opacity: 0; transform: translateY(8px);
  }}
  .ev-chart-body {{
    flex: 1; min-height: 0; display: flex; flex-direction: column; gap: 10px;
    align-items: stretch; justify-content: center;
  }}
  .ev-chart-title {{
    margin: 0; font-size: 38px; font-weight: {tp.callout_weight}; line-height: 1.15;
    color: var(--ink); white-space: nowrap; overflow: hidden;
    opacity: 0; transform: translateY(8px);
  }}
  .ev-chart-wrap {{
    flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center;
  }}
  .ev-combined-body {{
    flex: 1; min-height: 0; display: grid;
    grid-template-columns: 1fr 1.05fr; gap: 28px; align-items: center;
  }}
  .ev-combined-left {{
    display: flex; flex-direction: column; gap: 18px; min-width: 0;
  }}
  .ev-combined-right {{
    display: flex; align-items: center; justify-content: center; min-width: 0;
  }}
  .ev-chart-svg {{ display: block; max-width: 100%; max-height: 100%; }}
"""
    body_html = f"""
    <article class="ev-card" id="ev-card" data-evidence-mode="{mode}">
      <header class="ev-masthead" id="ev-masthead">
        <div class="ev-source-wrap">
          <span class="ev-source-dot"></span>
          <span class="ev-source">{html.escape(source_text)}</span>
        </div>
        {date_html}
      </header>
      {main_content}
    </article>
"""
    refit_js = build_post_font_refit_js(
        "refitStickyText",
        "    const headlineEl = document.getElementById('ev-headline');\n"
        "    if (headlineEl) {\n"
        "      const startSize = EV_MODE === 'chart' ? 38 : (EV_MODE === 'combined' ? 42 : 58);\n"
        "      window.StoryRough.shrinkToFit(headlineEl, startSize, 24);\n"
        "    }",
    )
    script_js = f"""
    const EV_MODE = {json.dumps(mode)};
    const CHART_META = {json.dumps(chart_meta)};
    const SOURCE_MS = {source_ms:.2f};
    const QUOTE_MS = {json.dumps(quote_ms)};
    const HEADLINE_MS = {json.dumps(headline_ms)};
    const CHART_POINT_MS = {json.dumps(chart_point_ms)};
    const CHART_LINE_START_MS = {chart_line_start_ms:.2f};
    const CHART_LINE_DUR_MS = {chart_line_dur_ms:.2f};
    const HIGHLIGHT_MS = {highlight_ms:.2f};
    const TREND_MS = {trend_ms:.2f};
    const FOOTNOTE_MS = {json.dumps(footnote_ms)};
    const REVEAL_MS = {reveal_ms:.1f};
    const CARD_REVEAL_MS = {card_reveal_ms:.1f};
    const MARKER_DUR_MS = {marker_dur_ms:.1f};
    const TREND_DUR_MS = {trend_dur_ms:.1f};
    const BAR_DUR_MS = {bar_dur_ms:.1f};
    const DOT_DUR_MS = {dot_dur_ms:.1f};
    const cardEl = document.getElementById('ev-card');
    const mastheadEl = document.getElementById('ev-masthead');
    const quoteMarkEl = document.getElementById('ev-quote-mark');
    const headlineRevealEl = document.getElementById('ev-headline');
    const footnoteEl = document.getElementById('ev-footnote');
    {refit_js}
    const markerEl = document.getElementById('ev-marker');
    const lineEl = document.getElementById('ev-line-path');
    const lineLen = sfInitDashLen(lineEl);
    const trendEl = document.getElementById('ev-trend-arrow');
    const trendLen = sfInitDashLen(trendEl);
    const trendHeadEl = document.getElementById('ev-trend-head');
    const startCalloutEl = document.getElementById('ev-start-callout');
    const endCalloutEl = document.getElementById('ev-end-callout');
    const trendLblEl = document.getElementById('ev-trend-label');
    const barEls = Array.from({{ length: CHART_META.bar_count }}, (_, i) =>
      document.getElementById(`ev-bar-${{i}}`)
    );
    const dotEls = Array.from({{ length: CHART_META.dot_count }}, (_, i) =>
      document.getElementById(`ev-dot-${{i}}`)
    );

    window.__SF_ON_TICK = (ms) => {{
      sfRevealEl(cardEl, ms, 0.0, CARD_REVEAL_MS, 0, 0.97);
      sfRevealEl(mastheadEl, ms, SOURCE_MS, REVEAL_MS, 8, 0.99);
      if (quoteMarkEl && QUOTE_MS != null) {{
        sfRevealEl(quoteMarkEl, ms, QUOTE_MS, REVEAL_MS, 8, 0.95);
      }}
      if (headlineRevealEl && HEADLINE_MS != null) {{
        sfRevealEl(headlineRevealEl, ms, HEADLINE_MS, REVEAL_MS, 8, 0.98);
      }}
      if (footnoteEl && FOOTNOTE_MS != null) {{
        sfRevealEl(footnoteEl, ms, FOOTNOTE_MS, REVEAL_MS, 8, 0.99);
      }}
      if (markerEl) {{
        const mp = sfEaseOut((ms - HIGHLIGHT_MS) / MARKER_DUR_MS);
        markerEl.style.backgroundSize = `${{(mp * 100).toFixed(1)}}% 82%`;
      }}
      if (CHART_META.chart_type === 'line' && lineEl) {{
        sfDrawPath(lineEl, lineLen, ms, CHART_LINE_START_MS, CHART_LINE_DUR_MS || 520.0);
        for (let i = 0; i < dotEls.length; i++) {{
          const ptMs = CHART_POINT_MS[i] != null ? CHART_POINT_MS[i] : (180.0 + i * 90.0);
          const dp = sfEaseOut((ms - ptMs) / DOT_DUR_MS);
          if (dotEls[i]) dotEls[i].style.opacity = dp.toFixed(3);
        }}
      }} else if (CHART_META.chart_type === 'bar') {{
        for (let i = 0; i < barEls.length; i++) {{
          const ptMs = CHART_POINT_MS[i] != null ? CHART_POINT_MS[i] : (180.0 + i * 90.0);
          const bp = sfEaseOut((ms - ptMs) / BAR_DUR_MS);
          if (barEls[i]) barEls[i].style.transform = `scaleY(${{bp.toFixed(4)}})`;
        }}
      }}
      if (startCalloutEl) {{
        const scMs = (CHART_POINT_MS.length ? CHART_POINT_MS[0] : 260.0) + 80.0;
        startCalloutEl.style.opacity = sfEaseOut((ms - scMs) / REVEAL_MS).toFixed(3);
      }}
      if (trendEl) {{
        const tp = sfDrawPath(trendEl, trendLen, ms, TREND_MS, TREND_DUR_MS);
        if (trendHeadEl) {{
          trendHeadEl.style.opacity = (tp > 0.72 ? Math.min(1, (tp - 0.72) / 0.28) : 0).toFixed(3);
        }}
        if (endCalloutEl) {{
          endCalloutEl.style.opacity = sfEaseOut((ms - (TREND_MS + 140.0)) / REVEAL_MS).toFixed(3);
        }}
        if (trendLblEl) {{
          trendLblEl.style.opacity = sfEaseOut((ms - (TREND_MS + 180.0)) / REVEAL_MS).toFixed(3);
        }}
      }}
    }};
"""
    return _wrap_sticky_document(
        layout_name="evidence_card",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg_css,
        grain_html=grain_html,
        root_vars=_build_sticky_root_vars(colors, colors["cobalt"]),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=False,
        static_camera_lock=is_static_camera_locked(episode, scene),
    )


def compute_sticky_layout_active_windows(
    scene: Scene,
    cfg: ChannelConfig,
    *,
    duration_sec: float | None = None,
    layer_offsets_sec: list[float] | None = None,
    episode: EpisodeScript | None = None,
) -> list[tuple[float, float]]:
    """Return active animation time windows (ms) so static settled beats can hard-link frames."""
    step_ms = 1000.0 / float(cfg.fps)
    dur = scene.duration_sec if duration_sec is None else duration_sec
    windows: list[tuple[float, float]] = [(0.0, 950.0 + step_ms)]
    for t_ms in _effective_offsets_ms(scene, layer_offsets_sec):
        windows.append((t_ms, t_ms + 720.0 + step_ms))
    for field_path, off_sec in iter_layout_payload_offsets(scene):
        t_ms = max(0.0, off_sec * 1000.0)
        win_ms = 1600.0 if field_path in {"layout_payload.left", "layout_payload.right"} else 580.0
        windows.append((t_ms, t_ms + win_ms + step_ms))
    if scene.layout_template in {
        "split_divider_stage",
        "flow_diagram_stage",
        "hub_spoke_stage",
        "equation_stage",
        "evidence_card",
    }:
        windows.append((0.0, min(dur * 1000.0, 2600.0) + step_ms))
    if scene.layout_template == "split_divider_stage":
        beats = compute_split_divider_beats(
            scene, duration_sec=dur, layer_offsets_sec=layer_offsets_sec
        )
        for t_ms in beats["all_beats_ms"]:
            windows.append((t_ms, t_ms + 340.0 + step_ms))
    elif scene.layout_template == "evidence_card":
        beats = compute_evidence_card_beats(
            scene, duration_sec=dur, layer_offsets_sec=layer_offsets_sec
        )
        for t_ms in beats["all_beats_ms"]:
            windows.append((t_ms, t_ms + 560.0 + step_ms))
        if beats["chart_line_dur_ms"] > 0:
            ls_ms = float(beats["chart_line_start_ms"])
            ld_ms = float(beats["chart_line_dur_ms"])
            windows.append((ls_ms, ls_ms + ld_ms + step_ms))
    sub_beats = resolve_scene_sub_beats(episode, scene, duration_sec=dur)
    if sub_beats:
        windows.extend(compute_sub_beat_active_windows(sub_beats, cfg.fps))
    return windows


def build_sticky_layout_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float | None = None,
    layer_offsets_sec: list[float] | None = None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool | None = None,
) -> str:
    """Dispatch a Sticky Academy structured layout_template to its HTML/SVG builder."""
    dur = scene.duration_sec if duration_sec is None else duration_sec
    eff_speech_dur = (
        speech_duration_sec
        if speech_duration_sec is not None
        else (dur if scene.narration.strip() else 0.0)
    )
    eff_microlife = (
        resolve_scene_theme(episode, scene, cfg).enable_microlife
        if enable_microlife is None
        else bool(enable_microlife)
    )
    builders = {
        "chalkboard_stage": _build_chalkboard_stage_html,
        "numbered_list_stage": _build_numbered_list_stage_html,
        "split_divider_stage": _build_split_divider_stage_html,
        "flow_diagram_stage": _build_flow_diagram_stage_html,
        "hub_spoke_stage": _build_hub_spoke_stage_html,
        "equation_stage": _build_equation_stage_html,
        "evidence_card": _build_evidence_card_html,
    }
    if scene.layout_template == "media_spotlight":
        from scripts.render.media_cards import build_media_spotlight_html

        builders["media_spotlight"] = build_media_spotlight_html
    if (
        scene.layout_template == "full_bleed_scene"
        and getattr(episode, "visual_preset", None) in STICKER_BOARD_PRESETS
    ):
        builders["full_bleed_scene"] = _build_full_bleed_scene_html
    builder = builders[scene.layout_template or ""]
    html_doc = builder(
        episode,
        scene,
        cfg,
        colors,
        duration_sec=dur,
        layer_offsets_sec=layer_offsets_sec,
        speech_duration_sec=eff_speech_dur,
        enable_microlife=eff_microlife,
    )
    sub_beats = resolve_scene_sub_beats(episode, scene, duration_sec=dur)
    return apply_sub_beat_progression(html_doc, sub_beats)


_BACKDROP_MIME_BY_SUFFIX = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


def build_full_bleed_backdrop_layer_html(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    backdrop_id: str | None = None,
    category: str | None = None,
    mood: str | None = None,
    beat_index: int | None = None,
) -> str:
    """Render a sticky_academy_v2 full_bleed_scene backdrop layer with clean fallback.

    Falls back to the open-canvas background color with zero ``<img>`` tags and zero
    exceptions whenever ``assets/backdrops/`` is empty or no backdrop matches.
    """
    if getattr(episode, "visual_preset", None) not in STICKER_BOARD_PRESETS:
        return ""
    bg = colors["clean_white"]
    beat_attr = ""
    if beat_index is not None:
        clamped = max(0, min(3, int(beat_index)))
        beat_attr = f' data-beat="{clamped}"'
    entry = resolve_backdrop_asset(
        backdrop_id,
        category=category,
        mood=mood,
        repo_root=Path(cfg.repo_root),
    )
    if entry is not None:
        resolved = entry.get("resolved_path")
        if isinstance(resolved, Path) and resolved.is_file():
            mime = _BACKDROP_MIME_BY_SUFFIX.get(resolved.suffix.lower())
            if mime is not None:
                try:
                    encoded = base64.b64encode(resolved.read_bytes()).decode("ascii")
                except OSError:
                    encoded = ""
                if encoded:
                    bid = html.escape(str(entry.get("id", "")).strip())
                    return (
                        f'<div class="sf-backdrop-layer" data-backdrop-id="{bid}"'
                        f"{beat_attr}>"
                        f'<img class="sf-backdrop-img" src="data:{mime};base64,{encoded}" '
                        f'alt="" /></div>'
                    )
    return (
        f'<div class="sf-backdrop-layer sf-backdrop-fallback" '
        f'data-backdrop-fallback="true"{beat_attr} style="background: {bg};"></div>'
    )


def _build_full_bleed_scene_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    duration_sec: float,
    layer_offsets_sec: list[float] | None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool = True,
) -> str:
    """Render a sticky_academy_v2 full_bleed_scene layout with safe open-canvas fallback."""
    del duration_sec, layer_offsets_sec
    safe = compute_sticky_safe_rect(cfg)
    canvas_style, font_family, _, grain_html = _resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    bg = colors["clean_white"]
    payload = scene.layout_payload
    backdrop_html = build_full_bleed_backdrop_layer_html(
        episode,
        cfg,
        colors,
        beat_index=0,
    )
    title_text = payload.title.strip() if payload is not None and payload.title else ""
    title_html = (
        f'<h1 class="fb-title" data-beat="1">{html.escape(title_text)}</h1>'
        if title_text
        else ""
    )
    char_svg, trait_color = _render_char_svg_from_ref(
        episode,
        scene,
        cfg,
        colors,
        payload.character if payload is not None else None,
        default_style="pill_bobble",
        default_pose="pointing_explain",
    )
    extra_css = (
        ".sf-backdrop-layer { position: fixed; inset: 0; width: 100%; height: 100%; z-index: 0; }"
        ".sf-backdrop-img { width: 100%; height: 100%; object-fit: cover; display: block; }"
        ".fb-stage { position: relative; z-index: 1; flex: 1; display: flex; "
        "flex-direction: column; justify-content: flex-end; gap: 18px; width: 100%; }"
        ".fb-title { margin: 0; font-size: 52px; font-weight: 900; color: var(--ink); }"
        ".fb-char { height: 54%; display: flex; align-items: flex-end; justify-content: center; }"
        ".fb-char svg { display: block; width: auto; height: 100%; }"
    )
    body_html = (
        f"{backdrop_html}"
        f'<div class="fb-stage">{title_html}'
        f'<div class="char-box fb-char" data-beat="2">{char_svg}</div></div>'
    )
    pw = _pw()
    return _wrap_sticky_document(
        layout_name="full_bleed_scene",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=bg,
        grain_html="" if canvas_style == "clean_white" else grain_html,
        root_vars=_build_sticky_root_vars(colors, trait_color),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=extra_css,
        body_html=body_html,
        script_js="window.__SF_ON_TICK = () => {};",
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        open_canvas=True,
        static_camera_lock=is_static_camera_locked(episode, scene),
    )

