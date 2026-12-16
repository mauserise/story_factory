"""Headless Chromium Playwright renderer with virtual JS clock and seeded Rough-SVG."""

from __future__ import annotations

import html
import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from playwright.sync_api import Browser, Page, sync_playwright

from scripts.core.contracts import ChannelConfig, EpisodeScript, Scene, ThumbnailVariant
from scripts.render.opencv_compositor import polish_thumbnail

VIRTUAL_CLOCK_INIT_JS = """
(() => {
  let __virtualNow = 0;
  let __rafSeq = 0;
  const __rafCallbacks = new Map();

  window.performance.now = () => __virtualNow;
  Date.now = () => 1700000000000 + __virtualNow;

  window.requestAnimationFrame = (cb) => {
    const id = ++__rafSeq;
    __rafCallbacks.set(id, cb);
    return id;
  };
  window.cancelAnimationFrame = (id) => {
    __rafCallbacks.delete(id);
  };

  window.__SF_STEP_TO = (ms) => {
    __virtualNow = ms;
    if (document.getAnimations) {
      for (const anim of document.getAnimations()) {
        try {
          if (anim.playState !== 'paused') {
            anim.pause();
          }
          anim.currentTime = ms;
        } catch (_err) {
          // Ignore non-seekable animations
        }
      }
    }
    const pending = Array.from(__rafCallbacks.entries());
    __rafCallbacks.clear();
    for (const [, cb] of pending) {
      try {
        cb(ms);
      } catch (_err) {
        // Ignore single callback errors during virtual step
      }
    }
    if (typeof window.__SF_ON_TICK === 'function') {
      window.__SF_ON_TICK(ms);
    }
  };
})();
"""

OFFLINE_ROUGH_HELPER_JS = """
function createSeededRng(seed) {
  let a = (seed >>> 0) || 1;
  return function() {
    a |= 0;
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function roughPathD(points, seed) {
  const rng = createSeededRng(seed);
  if (!points || points.length < 2) return '';
  let d = `M ${points[0][0].toFixed(1)} ${points[0][1].toFixed(1)}`;
  for (let i = 1; i < points.length; i++) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    const mx = (x0 + x1) / 2 + (rng() - 0.5) * 3.5;
    const my = (y0 + y1) / 2 + (rng() - 0.5) * 3.5;
    d += ` Q ${mx.toFixed(1)} ${my.toFixed(1)} ${x1.toFixed(1)} ${y1.toFixed(1)}`;
  }
  return d;
}
"""


def resolve_palette_colors(episode: EpisodeScript, cfg: ChannelConfig) -> dict[str, str]:
    """Map episode visual_lock colors + config palette tokens into concrete CSS colors."""
    tokens = cfg.visual_style.palette_tokens
    default_bg = tokens["background_paper"]
    default_ink = tokens["ink_primary"]
    default_primary = tokens["accent_primary"]
    default_highlight = tokens["accent_highlight"]
    default_warning = tokens["accent_warning"]
    default_positive = tokens["accent_positive"]
    default_night = tokens["background_muted_night"]

    resolved: list[str] = []
    for label in episode.visual_lock.thumb_color_palette:
        low = label.lower()
        chosen = None
        if "yellow" in low or "gold" in low:
            chosen = tokens.get("thumb_pair1_bright_yellow", default_highlight)
        elif "navy" in low or "slate" in low or "dark" in low or "night" in low:
            chosen = tokens.get("thumb_pair1_deep_navy_black", default_night)
        elif "green" in low or "forest" in low:
            chosen = tokens.get("thumb_pair2_forest_green", default_positive)
        elif "red" in low or "crimson" in low:
            chosen = tokens.get("thumb_pair3_red_urgency", default_warning)
        elif "white" in low or "paper" in low or "cream" in low or "bone" in low:
            chosen = tokens.get("background_paper", default_bg)
        elif "black" in low or "charcoal" in low or "ink" in low:
            chosen = tokens.get("ink_primary", default_ink)
        elif "blue" in low:
            chosen = default_primary
        if chosen:
            resolved.append(chosen)

    return {
        "bg": default_bg,
        "night": default_night,
        "ink": default_ink,
        "primary": resolved[0] if len(resolved) > 0 else default_primary,
        "accent": resolved[1] if len(resolved) > 1 else default_highlight,
        "contrast": resolved[2] if len(resolved) > 2 else default_ink,
        "warning": default_warning,
        "positive": default_positive,
        "highlight": default_highlight,
        "thumb_yellow": tokens.get("thumb_pair1_bright_yellow", default_highlight),
        "thumb_navy": tokens.get("thumb_pair1_deep_navy_black", default_night),
        "thumb_white": tokens.get("thumb_pair2_white", default_bg),
        "thumb_green": tokens.get("thumb_pair2_forest_green", default_positive),
        "thumb_red": tokens.get("thumb_pair3_red_urgency", default_warning),
        "thumb_black": tokens.get("thumb_pair3_crisp_black", default_ink),
    }


def _build_base_plate_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    w, h = cfg.width, cfg.height
    font_family = html.escape(cfg.visual_style.typography.primary_font)
    stroke_w = cfg.visual_style.typography.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed
    is_scene_one = scene.scene_number == 1
    bg_color = colors["night"] if scene.motion_tier == "type_B" else colors["bg"]
    fg_color = colors["thumb_white"] if scene.motion_tier == "type_B" else colors["ink"]
    accent = colors["accent"]
    primary = colors["primary"]
    subject = html.escape(episode.visual_lock.thumb_primary_subject)
    key_prop = html.escape(episode.visual_lock.thumb_key_prop)
    stage_summary = html.escape(scene.stage_spec[:140])

    scene_badge = f"SCENE {scene.scene_number:02d}" if not is_scene_one else key_prop.upper()
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    background: {bg_color}; font-family: {font_family}; color: {fg_color};
  }}
  .grid-bg {{
    position: absolute; inset: 0;
    background-image: radial-gradient({primary}22 2px, transparent 2px);
    background-size: 40px 40px;
  }}
  .stage-card {{
    position: absolute; left: 72px; top: 64px; right: 72px; bottom: 64px;
    border-radius: 28px; border: {stroke_w + 1}px solid {primary};
    background: {colors["bg"] if scene.motion_tier != "type_B" else colors["night"]};
    display: flex; align-items: center; justify-content: space-between;
    padding: 56px 72px;
  }}
  .left-zone {{ width: 46%; display: flex; flex-direction: column; gap: 20px; }}
  .right-zone {{
    width: 48%; height: 100%; display: flex; align-items: center; justify-content: center;
  }}
  .pill {{
    display: inline-block; padding: 10px 22px; border-radius: 999px;
    background: {accent}; color: {colors["ink"]}; font-weight: 800; font-size: 24px;
    letter-spacing: 0.04em; width: fit-content;
  }}
  .headline {{ font-size: 46px; font-weight: 800; line-height: 1.15; margin: 0; }}
  .subnote {{ font-size: 26px; opacity: 0.85; line-height: 1.35; margin: 0; }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="stage-card">
    <div class="left-zone">
      <div class="pill">{scene_badge}</div>
      <h1 class="headline">{subject if is_scene_one else stage_summary}</h1>
      <p class="subnote">{html.escape(scene.block_role.replace("_", " ").upper())}</p>
    </div>
    <div class="right-zone">
      <svg width="640" height="640" viewBox="0 0 640 640">
        <circle cx="320" cy="320" r="230" fill="{primary}18"
                stroke="{primary}" stroke-width="{stroke_w + 2}" />
        <path id="rough-prop" fill="none" stroke="{accent}"
              stroke-width="{stroke_w + 5}" stroke-linecap="round" />
        <circle cx="220" cy="240" r="46" fill="{colors["thumb_white"]}"
                stroke="{fg_color}" stroke-width="{stroke_w + 2}" />
        <line x1="220" y1="286" x2="220" y2="430" stroke="{fg_color}"
              stroke-width="{stroke_w + 3}" stroke-linecap="round" />
        <line x1="220" y1="330" x2="350" y2="310" stroke="{fg_color}"
              stroke-width="{stroke_w + 3}" stroke-linecap="round" />
        <rect x="355" y="255" width="175" height="125" rx="16" fill="{accent}"
              stroke="{fg_color}" stroke-width="{stroke_w + 2}" />
        <text x="442" y="328" text-anchor="middle" font-size="30"
              font-weight="800" fill="{colors["ink"]}">{key_prop[:14].upper()}</text>
      </svg>
    </div>
  </div>
  <script>
    {OFFLINE_ROUGH_HELPER_JS}
    const pts = [[120, 490], [260, 470], [420, 495], [530, 475]];
    document.getElementById('rough-prop').setAttribute('d', roughPathD(pts, {seed}));
  </script>
</body>
</html>
"""


def _build_overlay_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    w, h = cfg.width, cfg.height
    font_family = html.escape(cfg.visual_style.typography.primary_font)
    callout_weight = cfg.visual_style.typography.callout_weight
    stroke_w = cfg.visual_style.typography.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed

    layers_payload = [
        {
            "offset_ms": ev.offset_sec * 1000.0,
            "layer_type": ev.layer_type,
            "description": ev.description,
        }
        for ev in scene.incremental_layers
    ]
    callouts_payload = list(scene.kinetic_callouts)
    initial_callout = html.escape(
        callouts_payload[0] if callouts_payload else episode.visual_lock.thumb_key_prop.upper()
    )
    arrow_pts = [
        [int(w * 0.56), int(h * 0.24)],
        [int(w * 0.64), int(h * 0.33)],
        [int(w * 0.69), int(h * 0.42)],
    ]

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    background: transparent !important;
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    font-family: {font_family};
  }}
  .layer-stack {{
    position: absolute; left: 96px; bottom: 92px; width: 920px;
    display: flex; flex-direction: column; gap: 16px;
  }}
  .layer-badge {{
    opacity: 0; transform: translateY(14px);
    padding: 16px 26px; border-radius: 16px;
    background: {colors["night"]}EE; color: {colors["thumb_white"]};
    border-left: 10px solid {colors["accent"]};
    font-size: 32px; font-weight: {callout_weight};
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.25);
  }}
  .callout-pill {{
    position: absolute; right: 110px; top: 96px;
    padding: 18px 34px; border-radius: 18px;
    background: {colors["highlight"]}; color: {colors["ink"]};
    border: {stroke_w + 1}px solid {colors["ink"]};
    font-size: 46px; font-weight: {callout_weight};
    letter-spacing: 0.03em; text-transform: uppercase;
    opacity: 0; transform: scale(0.92);
  }}
  svg.rough-overlay {{ position: absolute; inset: 0; pointer-events: none; }}
</style>
</head>
<body>
  <svg class="rough-overlay" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
    <path id="rough-arrow" fill="none" stroke="{colors["warning"]}" stroke-width="{stroke_w + 3}"
          stroke-linecap="round" stroke-dasharray="900" stroke-dashoffset="900" />
  </svg>
  <div id="callout" class="callout-pill">{initial_callout}</div>
  <div class="layer-stack" id="stack"></div>
  <script>
    {OFFLINE_ROUGH_HELPER_JS}
    const LAYERS = {json.dumps(layers_payload)};
    const CALLOUTS = {json.dumps(callouts_payload)};
    const stack = document.getElementById('stack');
    const arrow = document.getElementById('rough-arrow');
    const calloutEl = document.getElementById('callout');
    arrow.setAttribute('d', roughPathD({json.dumps(arrow_pts)}, {seed}));

    const nodes = LAYERS.map((ev) => {{
      const div = document.createElement('div');
      div.className = 'layer-badge';
      div.textContent = ev.description.slice(0, 72);
      stack.appendChild(div);
      return {{ el: div, offset_ms: ev.offset_ms }};
    }});

    window.__SF_ON_TICK = (ms) => {{
      const introProgress = Math.max(0, Math.min(1, ms / 380.0));
      arrow.style.strokeDashoffset = String(900 * (1 - introProgress));
      calloutEl.style.opacity = String(introProgress);
      calloutEl.style.transform = `scale(${{0.92 + 0.08 * introProgress}})`;

      nodes.forEach((item, idx) => {{
        const dt = ms - item.offset_ms;
        const p = Math.max(0, Math.min(1, dt / 360.0));
        item.el.style.opacity = String(p);
        item.el.style.transform = `translateY(${{(1 - p) * 14}}px)`;
        if (CALLOUTS.length > 1 && dt >= 0 && idx < CALLOUTS.length) {{
          calloutEl.textContent = CALLOUTS[idx];
        }}
      }});
    }};
  </script>
</body>
</html>
"""


def _build_type_c_html(
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    w, h = cfg.width, cfg.height
    font_family = html.escape(cfg.visual_style.typography.primary_font)
    callout_weight = cfg.visual_style.typography.callout_weight
    stroke_w = cfg.visual_style.typography.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed
    hold_ms = cfg.visual_style.motion_tiers.type_C_min_hold_sec * 1000.0
    total_ms = scene.duration_sec * 1000.0
    draw_ms = max(400.0, total_ms - hold_ms)
    title_label = html.escape(
        scene.kinetic_callouts[0]
        if scene.kinetic_callouts
        else scene.block_role.replace("_", " ").upper()
    )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    background: {colors["bg"]}; font-family: {font_family}; color: {colors["ink"]};
  }}
  .diagram-wrap {{
    position: absolute; inset: 72px; border-radius: 28px;
    border: {stroke_w + 1}px solid {colors["primary"]};
    background: {colors["thumb_white"]}; padding: 48px 64px;
  }}
  .diagram-title {{
    font-size: 52px; font-weight: {callout_weight}; margin: 0 0 24px 0; color: {colors["primary"]};
  }}
</style>
</head>
<body>
  <div class="diagram-wrap">
    <h1 class="diagram-title">{title_label}</h1>
    <svg width="{w - 272}" height="{h - 340}" viewBox="0 0 1600 700">
      <line x1="120" y1="600" x2="1480" y2="600"
            stroke="{colors["ink"]}" stroke-width="{stroke_w + 2}" />
      <line x1="120" y1="80" x2="120" y2="600"
            stroke="{colors["ink"]}" stroke-width="{stroke_w + 2}" />
      <path id="curve-actual" fill="none" stroke="{colors["warning"]}"
            stroke-width="{stroke_w + 6}"
            stroke-linecap="round" stroke-dasharray="1800" stroke-dashoffset="1800" />
      <path id="curve-expect" fill="none" stroke="{colors["positive"]}"
            stroke-width="{stroke_w + 4}"
            stroke-linecap="round" stroke-dasharray="1600" stroke-dashoffset="1600" />
    </svg>
  </div>
  <script>
    {OFFLINE_ROUGH_HELPER_JS}
    const p1 = [[140, 550], [450, 490], [820, 380], [1160, 230], [1440, 120]];
    const p2 = [[140, 550], [500, 530], [880, 505], [1220, 470], [1440, 420]];
    document.getElementById('curve-actual').setAttribute('d', roughPathD(p1, {seed}));
    document.getElementById('curve-expect').setAttribute('d', roughPathD(p2, {seed + 7}));
    const DRAW_MS = {draw_ms:.2f};
    window.__SF_ON_TICK = (ms) => {{
      const p = Math.max(0, Math.min(1, ms / DRAW_MS));
      document.getElementById('curve-actual').style.strokeDashoffset = String(1800 * (1 - p));
      document.getElementById('curve-expect').style.strokeDashoffset = String(1600 * (1 - p));
    }};
  </script>
</body>
</html>
"""


def _build_type_d_html(
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    w, h = cfg.width, cfg.height
    font_family = html.escape(cfg.visual_style.typography.primary_font)
    callout_weight = cfg.visual_style.typography.callout_weight
    stroke_w = cfg.visual_style.typography.stroke_width_px
    left_label = html.escape(
        scene.kinetic_callouts[0] if len(scene.kinetic_callouts) > 0 else "INTUITION"
    )
    right_label = html.escape(
        scene.kinetic_callouts[1] if len(scene.kinetic_callouts) > 1 else "MECHANISM"
    )
    body_text = html.escape(scene.stage_spec[:160])

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    background: {colors["bg"]}; font-family: {font_family}; color: {colors["ink"]};
  }}
  .cols {{
    position: absolute; inset: 72px; display: grid; grid-template-columns: 1fr 1fr; gap: 40px;
  }}
  .col {{
    border-radius: 28px; padding: 56px; border: {stroke_w + 2}px solid {colors["ink"]};
    display: flex; flex-direction: column; justify-content: center; gap: 24px;
    opacity: 0; transform: translateY(16px);
  }}
  .col-left {{ background: {colors["thumb_white"]}; }}
  .col-right {{
    background: {colors["night"]}; color: {colors["thumb_white"]};
    border-color: {colors["accent"]};
  }}
  .col h2 {{ font-size: 56px; font-weight: {callout_weight}; margin: 0; }}
  .col p {{ font-size: 32px; line-height: 1.4; margin: 0; }}
</style>
</head>
<body>
  <div class="cols">
    <div id="col-l" class="col col-left">
      <h2>{left_label}</h2>
      <p>{body_text}</p>
    </div>
    <div id="col-r" class="col col-right">
      <h2>{right_label}</h2>
      <p>{html.escape(scene.narration[:160])}</p>
    </div>
  </div>
  <script>
    window.__SF_ON_TICK = (ms) => {{
      const p1 = Math.max(0, Math.min(1, ms / 320.0));
      const p2 = Math.max(0, Math.min(1, (ms - 220.0) / 320.0));
      document.getElementById('col-l').style.opacity = String(p1);
      document.getElementById('col-l').style.transform = `translateY(${{(1 - p1) * 16}}px)`;
      document.getElementById('col-r').style.opacity = String(p2);
      document.getElementById('col-r').style.transform = `translateY(${{(1 - p2) * 16}}px)`;
    }};
  </script>
</body>
</html>
"""


def _build_thumbnail_html(
    episode: EpisodeScript,
    variant: ThumbnailVariant,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> str:
    th = cfg.visual_style.thumbnails
    tw, th_h = th.width, th.height
    ts = th.text_style
    font_family = html.escape(cfg.visual_style.typography.primary_font)

    if variant.variant_type == "A_visual_conflict_split_contrast":
        bg_left = colors["thumb_navy"]
        bg_right = colors["thumb_yellow"]
        accent = colors["thumb_red"]
    elif variant.variant_type == "B_extreme_emotion_mystery_object":
        bg_left = colors["thumb_green"]
        bg_right = colors["thumb_green"]
        accent = colors["thumb_yellow"]
    else:
        bg_left = colors["thumb_white"]
        bg_right = colors["thumb_black"]
        accent = colors["thumb_red"]

    text_upper = html.escape(
        variant.thumbnail_text.upper() or episode.visual_lock.thumb_key_prop.upper()
    )
    prop_label = html.escape(episode.visual_lock.thumb_key_prop.upper())

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: {tw}px; height: {th_h}px; overflow: hidden;
    font-family: {font_family};
    background: linear-gradient(
      90deg, {bg_left} 0%, {bg_left} 50%, {bg_right} 50%, {bg_right} 100%
    );
  }}
  .text-zone {{
    position: absolute; left: 56px; top: 44px; max-width: 680px;
    font-size: 98px; font-weight: 900; line-height: 0.98;
    color: {ts.fill};
    -webkit-text-stroke: 5px {ts.outline};
    text-shadow: 0 8px 0 {ts.outline}, 0 14px 26px rgba(0, 0, 0, 0.55);
    letter-spacing: -0.02em;
  }}
  .foreground-left {{
    position: absolute; left: 68px; bottom: 52px; width: 420px; height: 420px;
  }}
  .conflict-right {{
    position: absolute; right: 110px; top: 110px; width: 420px; height: 360px;
    display: flex; align-items: center; justify-content: center;
  }}
  .prop-card {{
    padding: 28px 36px; border-radius: 26px; background: {accent};
    border: 8px solid {ts.outline}; color: {ts.fill};
    font-size: 46px; font-weight: 900; text-align: center;
    box-shadow: 0 14px 0 {ts.outline};
  }}
</style>
</head>
<body>
  <div class="text-zone">{text_upper}</div>
  <svg class="foreground-left" viewBox="0 0 360 360">
    <circle cx="170" cy="120" r="64" fill="{ts.fill}"
            stroke="{ts.outline}" stroke-width="10" />
    <line x1="170" y1="184" x2="170" y2="330" stroke="{ts.fill}"
          stroke-width="14" stroke-linecap="round" />
    <line x1="170" y1="226" x2="295" y2="185" stroke="{ts.fill}"
          stroke-width="14" stroke-linecap="round" />
    <circle cx="152" cy="112" r="7" fill="{ts.outline}" />
    <circle cx="188" cy="112" r="7" fill="{ts.outline}" />
    <path d="M 148 142 Q 170 128 192 142" fill="none"
          stroke="{ts.outline}" stroke-width="7" stroke-linecap="round" />
  </svg>
  <div class="conflict-right">
    <div class="prop-card">{prop_label}</div>
  </div>
</body>
</html>
"""


@contextmanager
def launch_stage_browser(cfg: ChannelConfig) -> Iterator[Browser]:
    """Container-safe headless Chromium launcher matching channel='chromium' invariant."""
    pw_cfg = cfg.visual_style.playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel=pw_cfg.channel,
            headless=True,
            args=list(pw_cfg.launch_args),
        )
        try:
            yield browser
        finally:
            browser.close()


class PlaywrightStageRenderer:
    """Deterministic virtual-clock Playwright 2D renderer for scenes and thumbnails."""

    def __init__(self, cfg: ChannelConfig, *, recycle_every: int = 5) -> None:
        self.cfg = cfg
        self.recycle_every = max(1, recycle_every)

    def _new_page(self, browser: Browser, width: int, height: int) -> tuple[Any, Page]:
        ctx = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
        )
        ctx.set_default_timeout(30_000)
        page = ctx.new_page()
        page.add_init_script(VIRTUAL_CLOCK_INIT_JS)
        return ctx, page

    def _load_html(self, page: Page, html_path: Path, html_doc: str) -> None:
        html_path.write_text(html_doc, encoding="utf-8")
        page.goto(html_path.resolve().as_uri(), wait_until="load")

    def render_scene_base_plate(
        self,
        browser: Browser,
        episode: EpisodeScript,
        scene: Scene,
        output_png: Path,
    ) -> Path:
        """Render opaque 16:9 base plate for Type A overlay or Type B Ken Burns."""
        output_png.parent.mkdir(parents=True, exist_ok=True)
        colors = resolve_palette_colors(episode, self.cfg)
        html_doc = _build_base_plate_html(episode, scene, self.cfg, colors)
        html_file = output_png.with_suffix(".html")
        ctx, page = self._new_page(browser, self.cfg.width, self.cfg.height)
        try:
            self._load_html(page, html_file, html_doc)
            page.evaluate("window.__SF_STEP_TO(0)")
            page.screenshot(path=str(output_png), type="png", omit_background=False)
        finally:
            ctx.close()
            if html_file.exists():
                html_file.unlink()
        return output_png

    def render_scene_frames(
        self,
        browser: Browser,
        episode: EpisodeScript,
        scene: Scene,
        frames_dir: Path,
        *,
        duration_sec: float | None = None,
    ) -> tuple[Path, int]:
        """Render deterministic PNG frame sequence via virtual JS clock."""
        frames_dir.mkdir(parents=True, exist_ok=True)
        colors = resolve_palette_colors(episode, self.cfg)
        pw_cfg = self.cfg.visual_style.playwright
        dur = scene.duration_sec if duration_sec is None else duration_sec
        num_frames = max(1, int(round(dur * self.cfg.fps)))
        step_ms = 1000.0 / float(self.cfg.fps)

        if scene.motion_tier in {"type_A", "static_layered"}:
            transparent = pw_cfg.omit_background
            html_doc = _build_overlay_html(episode, scene, self.cfg, colors)
            active_windows: list[tuple[float, float]] = [(0.0, 420.0)]
            for ev in scene.incremental_layers:
                t_ms = ev.offset_sec * 1000.0
                active_windows.append((t_ms, t_ms + 420.0))
        elif scene.motion_tier == "type_C":
            transparent = False
            html_doc = _build_type_c_html(scene, self.cfg, colors)
            hold_ms = self.cfg.visual_style.motion_tiers.type_C_min_hold_sec * 1000.0
            draw_ms = max(400.0, dur * 1000.0 - hold_ms)
            active_windows = [(0.0, draw_ms + step_ms)]
        else:
            transparent = False
            html_doc = _build_type_d_html(scene, self.cfg, colors)
            active_windows = [(0.0, 620.0)]

        html_file = frames_dir / "_stage.html"
        ctx, page = self._new_page(browser, self.cfg.width, self.cfg.height)
        try:
            self._load_html(page, html_file, html_doc)
            last_captured: Path | None = None
            for idx in range(num_frames):
                t_ms = idx * step_ms
                page.evaluate(f"window.__SF_STEP_TO({t_ms:.4f})")
                frame_path = frames_dir / f"frame_{idx:06d}.png"
                is_active = (
                    idx == 0
                    or idx == (num_frames - 1)
                    or any(a <= t_ms <= b for a, b in active_windows)
                )
                if is_active or last_captured is None:
                    page.screenshot(
                        path=str(frame_path),
                        type="png",
                        omit_background=transparent,
                    )
                    last_captured = frame_path
                else:
                    try:
                        os.link(last_captured, frame_path)
                    except OSError:
                        shutil.copy2(last_captured, frame_path)
        finally:
            ctx.close()
            if html_file.exists():
                html_file.unlink()
        return frames_dir, num_frames

    def render_thumbnails(
        self,
        episode: EpisodeScript,
        output_dir: Path,
    ) -> list[dict[str, Any]]:
        """Render and Pillow/OpenCV polish all 3 thumbnail variants (A/B/C)."""
        output_dir.mkdir(parents=True, exist_ok=True)
        th = self.cfg.visual_style.thumbnails
        colors = resolve_palette_colors(episode, self.cfg)
        results: list[dict[str, Any]] = []

        with launch_stage_browser(self.cfg) as browser:
            for idx, variant in enumerate(episode.packaging.variants):
                tag = ["A", "B", "C"][idx] if idx < 3 else str(idx)
                out_png = output_dir / f"{episode.episode_id}_thumb_{tag}.png"
                html_file = output_dir / f"_{episode.episode_id}_thumb_{tag}.html"
                html_doc = _build_thumbnail_html(episode, variant, self.cfg, colors)
                ctx, page = self._new_page(browser, th.width, th.height)
                try:
                    self._load_html(page, html_file, html_doc)
                    page.evaluate("window.__SF_STEP_TO(0)")
                    page.screenshot(path=str(out_png), type="png", omit_background=False)
                finally:
                    ctx.close()
                    if html_file.exists():
                        html_file.unlink()
                polish_stats = polish_thumbnail(out_png, self.cfg)
                polish_stats["variant_type"] = variant.variant_type
                results.append(polish_stats)
        return results
