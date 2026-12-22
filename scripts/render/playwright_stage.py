"""Headless Chromium Playwright renderer for Sticky Academy 2D scenes and thumbnails."""

from __future__ import annotations

import base64
import html
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Sequence

from scripts.core.contracts import (
    ChannelConfig,
    CharacterCastMember,
    ChartSeriesSpec,
    ChartSpec,
    ColumnCardSide,
    ColumnCardsSpec,
    EpisodeScript,
    IncrementalLayerEvent,
    Scene,
    ThumbnailVariant,
    WordByWordTitleSpec,
    WordTimestamp,
)
from scripts.render.media_cards import is_media_clean_white_opening
from scripts.render.sticker_library import (
    LEGACY_TO_PILL_BOBBLE_POSE,
    _inject_root_svg_styles,
    _normalize_css_color,
    get_sticker_path,
    load_sticker_catalog,
    resolve_pill_bobble_pose_svg,
    resolve_sticker_svg,
)
from scripts.render.sticky_layouts import (
    build_sticky_layout_html,
    compute_sticky_layout_active_windows,
)
from scripts.render.theme_and_assets import (
    ALL_VALID_POSES,
    BUNDLED_FONT_FILES,
    STICKER_BOARD_PRESETS,
    STICKY_STRUCTURED_LAYOUTS,
    TYPOGRAPHY_CARD_LAYOUTS,
    VALID_CHARACTER_STYLES,
    VALID_EXPRESSIONS,
    VALID_POSES,
    apply_sub_beat_progression,
    build_post_font_refit_js,
    compute_sub_beat_active_windows,
    format_css_font_family,
    resolve_scene_sub_beats,
    resolve_scene_theme,
    resolve_tone_foreground,
)

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Page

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

VALID_MICRO_EMOTIONS = frozenset(
    {"brows_furrowed", "brows_raised", "sweat_drop", "tear", "shock_lines"}
)
VALID_FACE_OVERLAYS = frozenset({"smirk", "crying", "shocked", "happy", "determined"})
VALID_STAMPS = frozenset(
    {"check", "cross", "prohibition", "double_question", "sweat_drop", "tear"}
)
VALID_NOTE_SLOTS = frozenset(
    {"character", "prop_primary", "prop_secondary", "top_left", "top_right", "center"}
)
VALID_NOTE_TONES = frozenset({"ink", "warning", "positive", "primary"})
VALID_PROPS = frozenset(
    {
        "iron_anchor",
        "credit_statement",
        "credit_card",
        "coin_stack",
        "price_tag",
        "scale_balance",
        "clock_timer",
        "magnifying_glass",
        "warning_stamp",
        "brain_bulb",
        "wallet",
        "subscription_box",
        "product_can",
        "store_shelf",
        "shopping_cart",
        "sign_board",
        "banknote",
        "gold_coin",
        "brain_icon",
        "smartphone",
        "receipt",
        "storefront",
        "megaphone",
        "hourglass",
    }
)
STAGE_LAYOUT_VARIANTS = (
    "thumbnail_mirror",
    "standard",
    "spotlight_card",
    "mirrored",
    "end_screen_safe",
    "multi_character",
)
FULL_CANVAS_ANIMATED_LAYOUTS = TYPOGRAPHY_CARD_LAYOUTS | STICKY_STRUCTURED_LAYOUTS
_CHARACTER_RHYTHM_VARIANTS = ("standard", "spotlight_card", "mirrored")
_LABELED_PROPS = frozenset({"sign_board", "price_tag"})
HEAD_TRAITS = frozenset({"glasses", "hat"})
CHEST_TRAITS = frozenset({"tie", "scarf"})
BOBBLE_SHIRT_TOKEN_CYCLE = (
    "bobble_shirt_default",
    "bobble_shirt_coral",
    "bobble_shirt_emerald",
    "bobble_shirt_amber",
)
STICKY_V2_SHIRT_ROLE_TOKENS: dict[str, str] = {
    "narrator": "stamp_sweat_blue",
    "cyan": "stamp_sweat_blue",
    "teal": "bobble_shirt_emerald",
    "green": "bobble_shirt_emerald",
    "blue": "bobble_shirt_default",
    "pink": "bobble_shirt_coral",
    "purple": "bobble_shirt_amber",
}
WAIST_UP_LAYOUT_TEMPLATES = frozenset({"waist_up", "waist_up_narrator_caption"})
_COMIC_META_RE = re.compile(r"\[[^\]]*\]|<[^>]*>|\b[a-zA-Z_][a-zA-Z0-9_]*=[^\s]+")
PROP_FACE_ANCHORS: dict[str, tuple[float, float, float]] = {
    "product_can": (120.0, 126.0, 0.72),
    "wallet": (120.0, 126.0, 0.78),
    "subscription_box": (120.0, 134.0, 0.76),
    "credit_card": (120.0, 120.0, 0.72),
    "credit_statement": (120.0, 118.0, 0.76),
    "brain_bulb": (120.0, 108.0, 0.70),
    "clock_timer": (120.0, 126.0, 0.70),
    "iron_anchor": (120.0, 124.0, 0.62),
    "coin_stack": (120.0, 130.0, 0.66),
    "price_tag": (126.0, 126.0, 0.60),
    "sign_board": (120.0, 94.0, 0.74),
    "shopping_cart": (120.0, 114.0, 0.68),
    "banknote": (120.0, 120.0, 0.70),
    "gold_coin": (120.0, 120.0, 0.72),
    "brain_icon": (120.0, 118.0, 0.68),
    "smartphone": (120.0, 118.0, 0.66),
    "receipt": (120.0, 116.0, 0.66),
    "storefront": (120.0, 132.0, 0.64),
    "megaphone": (118.0, 112.0, 0.60),
    "hourglass": (120.0, 120.0, 0.56),
    "default": (120.0, 120.0, 0.68),
}

_INNER_G_RE = re.compile(r"<svg\b[^>]*>(.*)</svg>", re.DOTALL | re.IGNORECASE)
_PROP_LABEL_SLOT_RE = re.compile(
    r'(<g\s+data-slot="prop-label"[^>]*>)(.*?)(</g>)',
    re.DOTALL,
)
_STAT_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?%\b|\b\d+(?:\.\d+)?x\b", re.IGNORECASE)
_NUMERIC_SIGN_RE = re.compile(r"[\d$%]")

# SVG asset geometry (viewBox-local units of shipped rig/prop artwork, not canvas pixels).
CHARACTER_VIEWBOX = (320.0, 460.0)
PROP_VIEWBOX = 240.0
BRACING_BACK_HAND = (222.0, 234.0)
BRACING_FRONT_HAND = (246.0, 238.0)
ROPE_PROP_ATTACH: dict[str, tuple[float, float]] = {
    "iron_anchor": (78.0, 24.0),  # outer chain link center
    "brain_bulb": (76.0, 116.0),  # left glass edge
    "clock_timer": (36.0, 130.0),  # left bezel edge
    "credit_card": (24.0, 115.0),  # left card edge
    "default": (48.0, 120.0),
}
CALLOUT_BAND_LEFT_VARIANTS = frozenset({"mirrored", "end_screen_safe"})
_SINGLE_PROP_HALO_VARIANTS = frozenset(
    {"spotlight_card", "standard", "mirrored", "thumbnail_mirror", "end_screen_safe"}
)
PRICE_TAG_TEXT_CENTER = (132.0, 126.0)
PRICE_TAG_SAFE_TEXT_W = 86.0
SIGN_BOARD_TEXT_CENTER = (120.0, 92.0)
SIGN_BOARD_SAFE_TEXT_W = 146.0
PROP_LABEL_MAX_CHARS = 12

# Deterministic bobble character micro-life (eye-blink + speech-bounded 2-frame mouth).
BOBBLE_BLINK_PERIOD_MS = 3200.0
BOBBLE_BLINK_DURATION_MS = 180.0
BOBBLE_BLINK_OFFSETS_MS = (1400.0, 2150.0, 2900.0, 1650.0)
BOBBLE_MOUTH_CADENCE_MS = 180.0

_NUMBER_WORD_MAP: dict[str, str] = {
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    "10": "ten",
    "11": "eleven",
    "12": "twelve",
    "13": "thirteen",
    "14": "fourteen",
    "15": "fifteen",
    "20": "twenty",
}
_WORD_TO_NUMBER_MAP: dict[str, str] = {v: k for k, v in _NUMBER_WORD_MAP.items()}
_STOP_SYNC_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "at",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "the",
        "to",
        "what",
        "with",
        "you",
        "your",
    }
)


def compute_bobble_microlife_state(
    t_ms: float,
    speech_end_ms: float,
    char_count: int = 1,
) -> tuple[tuple[bool, bool], ...]:
    """Return deterministic (is_blinking, mouth_open) tuples per bobble character."""
    states: list[tuple[bool, bool]] = []
    num_offsets = len(BOBBLE_BLINK_OFFSETS_MS)
    for char_idx in range(max(0, char_count)):
        if t_ms <= 0.0:
            is_blinking = False
        else:
            start = BOBBLE_BLINK_OFFSETS_MS[char_idx % num_offsets]
            if t_ms < start:
                is_blinking = False
            else:
                is_blinking = ((t_ms - start) % BOBBLE_BLINK_PERIOD_MS) < BOBBLE_BLINK_DURATION_MS
        if char_idx > 0 or speech_end_ms <= 0.0 or t_ms <= 0.0 or t_ms > speech_end_ms:
            mouth_open = False
        else:
            mouth_open = (int(t_ms // BOBBLE_MOUTH_CADENCE_MS) % 2) == 1
        states.append((is_blinking, mouth_open))
    return tuple(states)


def _build_bobble_microlife_js(speech_end_ms: float, *, enabled: bool = True) -> str:
    """Return deterministic JS function window.__SF_APPLY_BOBBLE_MICROLIFE(ms)."""
    if not enabled:
        return "\n    const __SF_ML_ENABLED = false;\n"
    offsets_js = json.dumps(list(BOBBLE_BLINK_OFFSETS_MS))
    enabled_js = "true"
    end_ms = max(0.0, float(speech_end_ms))
    return f"""
    const __SF_ML_ENABLED = {enabled_js};
    const __SF_ML_SPEECH_END_MS = {end_ms:.2f};
    const __SF_ML_BLINK_PERIOD_MS = {BOBBLE_BLINK_PERIOD_MS:.1f};
    const __SF_ML_BLINK_DUR_MS = {BOBBLE_BLINK_DURATION_MS:.1f};
    const __SF_ML_BLINK_OFFSETS_MS = {offsets_js};
    const __SF_ML_MOUTH_CADENCE_MS = {BOBBLE_MOUTH_CADENCE_MS:.1f};

    window.__SF_APPLY_BOBBLE_MICROLIFE = (ms) => {{
      const nodes = document.querySelectorAll('[data-bobble-microlife="true"]');
      for (const el of nodes) {{
        let blinking = false;
        let mouthOpen = false;
        if (__SF_ML_ENABLED) {{
          const rawIdx = el.getAttribute('data-character-index') || '0';
          const cIdx = Math.max(0, parseInt(rawIdx, 10) || 0);
          if (ms > 0) {{
            const start = __SF_ML_BLINK_OFFSETS_MS[cIdx % __SF_ML_BLINK_OFFSETS_MS.length];
            if (ms >= start) {{
              blinking = ((ms - start) % __SF_ML_BLINK_PERIOD_MS) < __SF_ML_BLINK_DUR_MS;
            }}
          }}
          if (cIdx === 0 && __SF_ML_SPEECH_END_MS > 0 && ms > 0 && ms <= __SF_ML_SPEECH_END_MS) {{
            mouthOpen = (Math.floor(ms / __SF_ML_MOUTH_CADENCE_MS) % 2) === 1;
          }}
        }}
        el.setAttribute('data-blink-state', blinking ? 'closed' : 'open');
        el.setAttribute('data-mouth-state', mouthOpen ? 'open' : 'closed');
        for (const n of el.querySelectorAll('.bobble-eyes-open')) {{
          n.style.display = blinking ? 'none' : '';
        }}
        for (const n of el.querySelectorAll('.bobble-eyes-closed')) {{
          n.style.display = blinking ? '' : 'none';
        }}
        for (const n of el.querySelectorAll('.bobble-mouth-closed')) {{
          n.style.display = mouthOpen ? 'none' : '';
        }}
        for (const n of el.querySelectorAll('.bobble-mouth-open')) {{
          n.style.display = mouthOpen ? '' : 'none';
        }}
        for (const n of el.querySelectorAll('.bobble-eyes-closed-patch')) {{
          n.style.display = blinking ? '' : 'none';
        }}
        for (const n of el.querySelectorAll('.bobble-mouth-open-patch')) {{
          n.style.display = mouthOpen ? '' : 'none';
        }}
      }}
    }};
"""


def _tokenize_sync_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _sync_tokens_match(a: str, b: str) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    if _NUMBER_WORD_MAP.get(a) == b or _WORD_TO_NUMBER_MAP.get(a) == b:
        return True
    if len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)):
        return True
    return False


def quad_bezier_point(route: dict[str, int], t: float) -> tuple[float, float]:
    """Return the (x, y) point at parameter t on a quadratic Bezier route dict."""
    mt = 1.0 - t
    x = mt * mt * route["x1"] + 2.0 * mt * t * route["cx"] + t * t * route["x2"]
    y = mt * mt * route["y1"] + 2.0 * mt * t * route["cy"] + t * t * route["y2"]
    return x, y


def quad_bezier_rect_hits(
    route: dict[str, int], rect: dict[str, int], margin: int = 0, samples: int = 240
) -> bool:
    """True if a quadratic Bezier route passes within ``margin`` px of a slot rect."""
    x0, y0 = rect["x"] - margin, rect["y"] - margin
    x1, y1 = rect["x"] + rect["w"] + margin, rect["y"] + rect["h"] + margin
    for i in range(samples + 1):
        px, py = quad_bezier_point(route, i / float(samples))
        if x0 <= px <= x1 and y0 <= py <= y1:
            return True
    return False


def compute_multi_character_slots(
    w: int,
    h: int,
    count: int,
    layout_variant: str = "multi_character",
) -> list[dict[str, int]]:
    """Return non-overlapping ground-aligned pixel rects for 2-5 characters."""
    n = max(2, min(5, int(count)))
    variant = layout_variant if layout_variant in STAGE_LAYOUT_VARIANTS else "multi_character"
    ground_y = int(round(h * 0.82))

    if variant == "multi_character":
        band_x0 = int(round(w * 0.06))
        band_x1 = int(round(w * 0.94))
        char_h = int(round(h * 0.47))
        gap = max(12, int(round(w * 0.015)))
        max_char_w = int(round(w * 0.22))
    elif variant == "mirrored":
        band_x0 = int(round(w * 0.53))
        band_x1 = int(round(w * 0.96))
        char_h = int(round(h * 0.52))
        gap = max(12, int(round(w * 0.012)))
        max_char_w = int(round(w * 0.20))
    elif variant == "end_screen_safe":
        band_x0 = int(round(w * 0.04))
        band_x1 = int(round(w * 0.28))
        char_h = int(round(h * 0.48))
        gap = max(12, int(round(w * 0.008)))
        max_char_w = int(round(w * 0.14))
    else:
        band_x0 = int(round(w * 0.04))
        band_x1 = int(round(w * 0.46))
        char_h = int(round(h * 0.52))
        gap = max(12, int(round(w * 0.012)))
        max_char_w = int(round(w * 0.20))

    band_w = band_x1 - band_x0
    slot_w = min(max_char_w, max(1, (band_w - (n - 1) * gap) // n))
    total_w = n * slot_w + (n - 1) * gap
    start_x = band_x0 + (band_w - total_w) // 2
    char_y = ground_y - char_h + int(round(h * 0.02))

    return [
        {"x": start_x + i * (slot_w + gap), "y": char_y, "w": slot_w, "h": char_h}
        for i in range(n)
    ]


def compute_waist_up_slot(
    w: int,
    h: int,
    *,
    safe_x: int | None = None,
    safe_y: int | None = None,
    floating_narration_band_h: int | None = None,
) -> dict[str, int]:
    """Return a waist-up close-up rect anchored to the bottom edge with narration headroom."""
    eff_safe_x = int(round(w * 0.05)) if safe_x is None else max(0, int(safe_x))
    eff_safe_y = int(round(h * 0.05)) if safe_y is None else max(0, int(safe_y))
    band_h = (
        int(h * 0.14)
        if floating_narration_band_h is None
        else max(0, int(floating_narration_band_h))
    )
    headroom_pad = max(16, int(round(h * 0.03)))
    min_top_y = eff_safe_y + band_h + headroom_pad
    char_y = max(min_top_y, int(round(h * 0.24)))
    char_w = min(w - 2 * eff_safe_x, int(round(w * 0.44)))
    char_h = max(h - char_y + int(round(h * 0.08)), int(round(h * 0.72)))
    char_x = (w - char_w) // 2
    return {"x": char_x, "y": char_y, "w": char_w, "h": char_h}


def compute_stage_slots(
    w: int,
    h: int,
    layout_variant: str = "standard",
    rope_prop_id: str | None = None,
    character_count: int = 1,
    *,
    framing: str | None = None,
) -> dict[str, Any]:
    """Return single-source pixel rects and anchor coordinates for a stage layout variant."""
    variant = layout_variant if layout_variant in STAGE_LAYOUT_VARIANTS else "standard"
    ground_y = int(round(h * 0.82))
    char_flip_x = False
    end_screen_zone: dict[str, int] | None = None

    if variant == "multi_character":
        eff_count = max(2, min(5, int(character_count)))
        char_slots = compute_multi_character_slots(w, h, eff_count, variant)
        character = dict(char_slots[0])
        prim_side = min(int(round(w * 0.13)), int(round(h * 0.24)))
        sec_side = min(int(round(w * 0.12)), int(round(h * 0.22)))
        prop_primary = {
            "x": int(round(w * 0.28)),
            "y": int(round(h * 0.08)),
            "w": prim_side,
            "h": prim_side,
        }
        prop_secondary = {
            "x": int(round(w * 0.58)),
            "y": int(round(h * 0.08)),
            "w": sec_side,
            "h": sec_side,
        }
        prop_stage_card = {
            "x": int(round(w * 0.24)),
            "y": int(round(h * 0.05)),
            "w": int(round(w * 0.52)),
            "h": int(round(h * 0.30)),
        }
    elif variant == "mirrored":
        char_w = int(round(w * 0.25))
        char_h = int(round(h * 0.56))
        char_x = int(round(w * 0.65))
        char_y = ground_y - char_h + int(round(h * 0.02))
        prim_side = min(int(round(w * 0.21)), int(round(h * 0.42)))
        sec_side = min(int(round(w * 0.18)), int(round(h * 0.36)))
        prop_primary = {
            "x": int(round(w * 0.08)),
            "y": int(round(h * 0.30)),
            "w": prim_side,
            "h": prim_side,
        }
        prop_secondary = {
            "x": int(round(w * 0.32)),
            "y": int(round(h * 0.35)),
            "w": sec_side,
            "h": sec_side,
        }
        prop_stage_card = {
            "x": int(round(w * 0.06)),
            "y": int(round(h * 0.24)),
            "w": int(round(w * 0.48)),
            "h": int(round(h * 0.56)),
        }
        char_flip_x = True
        character = {"x": char_x, "y": char_y, "w": char_w, "h": char_h}
        char_slots = (
            compute_multi_character_slots(w, h, character_count, variant)
            if character_count >= 2
            else [character]
        )
        character = dict(char_slots[0])
    elif variant == "end_screen_safe":
        char_w = int(round(w * 0.21))
        char_h = int(round(h * 0.52))
        char_x = int(round(w * 0.07))
        char_y = ground_y - char_h + int(round(h * 0.02))
        prim_side = min(int(round(w * 0.13)), int(round(h * 0.26)))
        sec_side = min(int(round(w * 0.12)), int(round(h * 0.24)))
        prop_primary = {
            "x": int(round(w * 0.30)),
            "y": int(round(h * 0.32)),
            "w": prim_side,
            "h": prim_side,
        }
        prop_secondary = {
            "x": int(round(w * 0.44)),
            "y": int(round(h * 0.36)),
            "w": sec_side,
            "h": sec_side,
        }
        prop_stage_card = {
            "x": int(round(w * 0.29)),
            "y": int(round(h * 0.26)),
            "w": int(round(w * 0.28)),
            "h": int(round(h * 0.46)),
        }
        end_screen_x = int(round(w * 0.58))
        end_screen_zone = {
            "x": end_screen_x,
            "y": int(round(h * 0.20)),
            "w": w - end_screen_x,
            "h": int(round(h * 0.65)),
        }
        character = {"x": char_x, "y": char_y, "w": char_w, "h": char_h}
        char_slots = (
            compute_multi_character_slots(w, h, character_count, variant)
            if character_count >= 2
            else [character]
        )
        character = dict(char_slots[0])
    else:
        # thumbnail_mirror, standard, spotlight_card (left-char / right-props)
        char_w = int(round(w * 0.25))
        char_h = int(round(h * 0.56))
        char_x = int(round(w * 0.10))
        char_y = ground_y - char_h + int(round(h * 0.02))
        prim_side = min(int(round(w * 0.21)), int(round(h * 0.42)))
        sec_side = min(int(round(w * 0.18)), int(round(h * 0.36)))
        prop_primary = {
            "x": int(round(w * 0.48)),
            "y": int(round(h * 0.30)),
            "w": prim_side,
            "h": prim_side,
        }
        prop_secondary = {
            "x": int(round(w * 0.72)),
            "y": int(round(h * 0.35)),
            "w": sec_side,
            "h": sec_side,
        }
        prop_stage_card = {
            "x": int(round(w * 0.46)),
            "y": int(round(h * 0.24)),
            "w": int(round(w * 0.48)),
            "h": int(round(h * 0.56)),
        }
        character = {"x": char_x, "y": char_y, "w": char_w, "h": char_h}
        char_slots = (
            compute_multi_character_slots(w, h, character_count, variant)
            if character_count >= 2
            else [character]
        )
        character = dict(char_slots[0])

    char_x = character["x"]
    char_y = character["y"]
    char_w = character["w"]
    char_h = character["h"]

    # Map bracing_pull SVG hand coordinates (viewBox 320x460) with xMidYMid meet.
    vb_w, vb_h = CHARACTER_VIEWBOX
    svg_scale = min(char_w / vb_w, char_h / vb_h)
    draw_w = vb_w * svg_scale
    draw_h = vb_h * svg_scale
    off_x = char_x + (char_w - draw_w) * 0.5
    off_y = char_y + (char_h - draw_h) * 0.5

    def _char_pt(local_x: float, local_y: float) -> tuple[int, int]:
        lx = (vb_w - local_x) if char_flip_x else local_x
        return int(round(off_x + lx * svg_scale)), int(round(off_y + local_y * svg_scale))

    def _prop_pt(rect: dict[str, int], local_x: float, local_y: float) -> tuple[int, int]:
        pvb = PROP_VIEWBOX
        p_scale = min(rect["w"] / pvb, rect["h"] / pvb)
        p_off_x = rect["x"] + (rect["w"] - pvb * p_scale) * 0.5
        p_off_y = rect["y"] + (rect["h"] - pvb * p_scale) * 0.5
        return (
            int(round(p_off_x + local_x * p_scale)),
            int(round(p_off_y + local_y * p_scale)),
        )

    rope_x0, rope_y0 = _char_pt(*BRACING_BACK_HAND)
    rope_x1, rope_y1 = _char_pt(*BRACING_FRONT_HAND)
    attach_local = ROPE_PROP_ATTACH.get(rope_prop_id or "", ROPE_PROP_ATTACH["default"])
    if char_flip_x:
        attach_local = (PROP_VIEWBOX - attach_local[0], attach_local[1])
    rope_x2, rope_y2 = _prop_pt(prop_primary, *attach_local)

    grip_dx = float(rope_x1 - rope_x0)
    grip_dy = float(rope_y1 - rope_y0)
    grip_len = max(1.0, (grip_dx * grip_dx + grip_dy * grip_dy) ** 0.5)
    reach = 0.45 * ((rope_x2 - rope_x1) ** 2 + (rope_y2 - rope_y1) ** 2) ** 0.5
    rope_cx = int(round(rope_x1 + (grip_dx / grip_len) * reach))
    rope_cy = int(round(rope_y1 + (grip_dy / grip_len) * reach))
    rope_anchor = {
        "x0": rope_x0,
        "y0": rope_y0,
        "x1": rope_x1,
        "y1": rope_y1,
        "cx": rope_cx,
        "cy": rope_cy,
        "x2": rope_x2,
        "y2": rope_y2,
        "hand_r": round(9.5 * svg_scale, 2),
        "hand_stroke": round(4.5 * svg_scale, 2),
        "prop_id": rope_prop_id if rope_prop_id in ROPE_PROP_ATTACH else "default",
    }

    p1_cx = prop_primary["x"] + prop_primary["w"] // 2
    p1_cy = prop_primary["y"] + prop_primary["h"] // 2
    p2_cx = prop_secondary["x"] + prop_secondary["w"] // 2
    p2_cy = prop_secondary["y"] + prop_secondary["h"] // 2
    badge_y = int(round(h * 0.21))
    band_left = variant in CALLOUT_BAND_LEFT_VARIANTS
    band_dir = -1.0 if band_left else 1.0

    if variant == "mirrored":
        char_route = {
            "x1": rope_x1,
            "y1": char_y + int(round(h * 0.06)),
            "cx": (rope_x1 + p1_cx + int(round(prop_primary["w"] * 0.20))) // 2,
            "cy": int(round(h * 0.175)),
            "x2": p1_cx + int(round(prop_primary["w"] * 0.20)),
            "y2": prop_primary["y"] - int(round(h * 0.01)),
        }
    else:
        char_route = {
            "x1": rope_x1,
            "y1": rope_y1 - int(round(h * 0.08)),
            "cx": (rope_x1 + p1_cx) // 2,
            "cy": min(rope_y1, prop_primary["y"]) - int(round(h * 0.05)),
            "x2": prop_primary["x"] + int(round(prop_primary["w"] * 0.16)),
            "y2": max(badge_y + 24, prop_primary["y"] + int(round(prop_primary["h"] * 0.25))),
        }

    clearance = int(round(h * 0.03))
    while quad_bezier_rect_hits(char_route, prop_secondary, clearance) and char_route["cy"] > -h:
        char_route["cy"] -= max(1, int(round(h * 0.01)))

    arrow_anchors = {
        "top_badge_to_prop_primary": {
            "x1": int(round(p1_cx + band_dir * w * 0.05)),
            "y1": badge_y,
            "cx": int(round(p1_cx + band_dir * w * 0.02)),
            "cy": int(round((badge_y + prop_primary["y"]) * 0.5)),
            "x2": p1_cx,
            "y2": max(badge_y + 24, prop_primary["y"] - int(round(h * 0.015))),
        },
        "prop_primary_to_prop_secondary": {
            "x1": prop_primary["x"] + prop_primary["w"] - int(round(w * 0.01)),
            "y1": p1_cy - int(round(h * 0.03)),
            "cx": (prop_primary["x"] + prop_primary["w"] + prop_secondary["x"]) // 2,
            "cy": min(p1_cy, p2_cy) - int(round(h * 0.08)),
            "x2": prop_secondary["x"] + int(round(w * 0.005)),
            "y2": p2_cy - int(round(h * 0.02)),
        },
        "callout_to_prop_secondary": {
            "x1": int(round(p2_cx + band_dir * w * 0.05)),
            "y1": badge_y,
            "cx": int(round(p2_cx + band_dir * w * 0.03)),
            "cy": int(round((badge_y + prop_secondary["y"]) * 0.5)),
            "x2": p2_cx,
            "y2": max(badge_y + 24, prop_secondary["y"] - int(round(h * 0.015))),
        },
        "char_to_prop_primary": char_route,
    }

    eff_framing = framing if framing == "waist_up" else None
    if eff_framing == "waist_up":
        waist_rect = compute_waist_up_slot(w, h)
        character = dict(waist_rect)
        char_slots = [waist_rect]

    return {
        "layout_variant": variant,
        "framing": eff_framing,
        "ground_y": ground_y,
        "character": character,
        "character_slots": char_slots,
        "prop_primary": prop_primary,
        "prop_secondary": prop_secondary,
        "prop_stage_card": prop_stage_card,
        "char_flip_x": char_flip_x,
        "callout_band_side": "left" if band_left else "right",
        "rope_anchor": rope_anchor,
        "arrow_anchors": arrow_anchors,
        "end_screen_zone": end_screen_zone,
    }


def compute_speech_note_rect(
    w: int,
    h: int,
    slots: dict[str, Any],
    target_slot: str,
    safe_x: int,
    safe_y: int,
) -> dict[str, int]:
    """Return viewport-clamped pixel rect for a borderless speech_note near a target slot."""
    slot_key = target_slot if target_slot in VALID_NOTE_SLOTS else "character"
    note_w = int(round(w * 0.24))
    note_h = int(round(h * 0.105))
    max_right = (
        int(slots["end_screen_zone"]["x"]) - 16 if slots.get("end_screen_zone") else (w - safe_x)
    )
    max_x = max(safe_x, max_right - note_w)
    max_y = max(safe_y, h - safe_y - note_h)

    if slot_key == "character":
        target = slots[slot_key]
        raw_x = target["x"] + (target["w"] - note_w) // 2
        head_top_y = target["y"] + int(round(target["h"] * 0.08))
        raw_y = head_top_y - note_h - 8
    elif slot_key in {"prop_primary", "prop_secondary"}:
        target = slots[slot_key]
        raw_x = target["x"] + (target["w"] - note_w) // 2
        raw_y = target["y"] - note_h - 10
    elif slot_key == "top_left":
        raw_x = safe_x
        raw_y = safe_y + int(round(h * 0.15))
    elif slot_key == "top_right":
        raw_x = max_right - note_w
        raw_y = safe_y + int(round(h * 0.15))
    else:
        raw_x = (w - note_w) // 2
        raw_y = int(round(h * 0.18))

    return {
        "x": max(safe_x, min(max_x, raw_x)),
        "y": max(safe_y, min(max_y, raw_y)),
        "w": note_w,
        "h": note_h,
    }


def compute_stamp_rect(
    w: int,
    h: int,
    slots: dict[str, Any],
    target_slot: str,
    safe_x: int,
    safe_y: int,
) -> dict[str, int]:
    """Return viewport-clamped square pixel rect for a crisp SVG visual stamp overlay."""
    slot_key = target_slot if target_slot in VALID_NOTE_SLOTS else "prop_primary"
    size = min(int(round(w * 0.085)), int(round(h * 0.15)))
    max_right = (
        int(slots["end_screen_zone"]["x"]) - 16 if slots.get("end_screen_zone") else (w - safe_x)
    )
    max_x = max(safe_x, max_right - size)
    max_y = max(safe_y, h - safe_y - size)

    if slot_key in {"character", "prop_primary", "prop_secondary"}:
        target = slots[slot_key]
        raw_x = target["x"] + target["w"] - int(round(size * 0.65))
        raw_y = target["y"] - int(round(size * 0.30))
    elif slot_key == "top_left":
        raw_x = safe_x
        raw_y = safe_y + int(round(h * 0.14))
    elif slot_key == "top_right":
        raw_x = max_right - size
        raw_y = safe_y + int(round(h * 0.14))
    else:
        raw_x = (w - size) // 2
        raw_y = (h - size) // 2

    return {
        "x": max(safe_x, min(max_x, raw_x)),
        "y": max(safe_y, min(max_y, raw_y)),
        "w": size,
        "h": size,
    }


def compute_word_by_word_title_rect(
    w: int,
    h: int,
    slots: dict[str, Any],
    safe_x: int,
    safe_y: int,
    *,
    has_callout_band: bool = False,
) -> dict[str, int]:
    """Return subtitle-safe top rect for progressive word_by_word_title without overlap."""
    title_y = max(safe_y + int(round(h * 0.015)), int(round(h * 0.078)))
    title_h = int(round(h * 0.115))
    max_right = (
        int(slots["end_screen_zone"]["x"]) - 16 if slots.get("end_screen_zone") else (w - safe_x)
    )
    avail_w = max(120, max_right - safe_x)

    # When props sit inside the top band (multi_character), place the title cleanly in the
    # open left-margin lane before prop_primary so overlap with both props is 0 px^2.
    p1 = slots.get("prop_primary")
    p2 = slots.get("prop_secondary")
    top_props = [
        p for p in (p1, p2) if isinstance(p, dict) and p["y"] < title_y + title_h
    ]
    if top_props:
        leftmost_prop_x = min(int(p["x"]) for p in top_props)
        left_lane_w = leftmost_prop_x - safe_x - 16
        if left_lane_w >= 120:
            return {"x": safe_x, "y": title_y, "w": left_lane_w, "h": title_h}
        rightmost_prop_end = max(int(p["x"]) + int(p["w"]) for p in top_props)
        right_lane_x = rightmost_prop_end + 16
        right_lane_w = max(120, max_right - right_lane_x)
        return {"x": right_lane_x, "y": title_y, "w": right_lane_w, "h": title_h}

    if has_callout_band:
        w_box = max(120, int(round(avail_w * 0.48)))
        if slots.get("callout_band_side") == "left":
            x = max(safe_x, max_right - w_box)
        else:
            x = safe_x
        return {"x": x, "y": title_y, "w": w_box, "h": title_h}
    return {"x": safe_x, "y": title_y, "w": avail_w, "h": title_h}


def _assets_root(cfg: ChannelConfig) -> Path:
    candidate = cfg.repo_root / "assets"
    if candidate.is_dir():
        return candidate
    return Path(__file__).resolve().parents[2] / "assets"


@lru_cache(maxsize=64)
def _read_text_cached(path_str: str) -> str:
    return Path(path_str).read_text(encoding="utf-8")


def _extract_svg_inner(svg_text: str) -> str:
    match = _INNER_G_RE.search(svg_text)
    return match.group(1).strip() if match else svg_text.strip()


def _load_rough_stage_js(cfg: ChannelConfig) -> str:
    js_path = _assets_root(cfg) / "js" / "rough_stage.js"
    if js_path.is_file():
        return _read_text_cached(str(js_path.resolve()))
    return ""


_GLYPH_EM_WIDTHS: dict[str, float] = {
    " ": 0.30,
    "I": 0.38,
    "1": 0.52,
    ".": 0.38,
    ",": 0.38,
    ":": 0.38,
    ";": 0.38,
    "!": 0.42,
    "'": 0.30,
    "-": 0.48,
    "?": 0.66,
    "$": 0.72,
    "%": 1.00,
    "M": 1.00,
    "W": 1.00,
    "O": 0.84,
    "Q": 0.84,
    "G": 0.84,
    "D": 0.84,
    "B": 0.84,
    "H": 0.84,
    "N": 0.84,
    "U": 0.84,
}
_GLYPH_EM_DEFAULT = 0.78
_GLYPH_EM_SAFETY = 1.10


def _estimate_svg_label_width(text: str, font_px: float, letter_spacing_em: float = 0.0) -> float:
    """Conservative heavy-uppercase SVG label width estimate in viewBox units."""
    ems = sum(_GLYPH_EM_WIDTHS.get(ch, _GLYPH_EM_DEFAULT) for ch in text)
    ems += letter_spacing_em * max(0, len(text) - 1)
    return ems * font_px * _GLYPH_EM_SAFETY


def _fit_label_font(
    text: str,
    safe_w: float,
    max_px: int,
    min_px: int,
    letter_spacing_em: float = 0.0,
) -> tuple[int, bool]:
    """Largest font in [min_px, max_px] estimated to fit safe_w; flag when clamp is needed."""
    for px in range(max_px, min_px - 1, -1):
        if _estimate_svg_label_width(text, px, letter_spacing_em) <= safe_w:
            return px, False
    return min_px, True


def _build_prop_label_svg(prop_id: str, label_text: str) -> str:
    clean = label_text.strip().upper()
    escaped = html.escape(clean)
    if prop_id == "sign_board":
        cx, cy = SIGN_BOARD_TEXT_CENTER
        safe_w = SIGN_BOARD_SAFE_TEXT_W
        font_px, clamp = _fit_label_font(clean, safe_w, 34, 18, 0.02)
        clamp_attr = f'textLength="{safe_w:g}" lengthAdjust="spacingAndGlyphs" ' if clamp else ""
        return (
            f'<text x="{cx:g}" y="{cy:g}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="{font_px}" font-weight="900" fill="var(--ink)" '
            f'letter-spacing="0.02em" {clamp_attr}data-safe-w="{safe_w:g}">{escaped}</text>'
        )
    # price_tag body runs along the 45 deg diagonal; shift down-right to clear eyelet (80, 76).
    cx, cy = PRICE_TAG_TEXT_CENTER
    safe_w = PRICE_TAG_SAFE_TEXT_W
    font_px, clamp = _fit_label_font(clean, safe_w, 24, 13)
    clamp_attr = f'textLength="{safe_w:g}" lengthAdjust="spacingAndGlyphs" ' if clamp else ""
    return (
        f'<text x="{cx:g}" y="{cy:g}" text-anchor="middle" dominant-baseline="central" '
        f'transform="rotate(45 {cx:g} {cy:g})" font-size="{font_px}" font-weight="900" '
        f'fill="var(--ink)" {clamp_attr}data-safe-w="{safe_w:g}">{escaped}</text>'
    )


def _load_stamp_svg(cfg: ChannelConfig, stamp_id: str) -> str:
    safe_id = stamp_id if stamp_id in VALID_STAMPS else "check"
    svg_path = _assets_root(cfg) / "svg" / "stamps" / f"{safe_id}.svg"
    raw = _read_text_cached(str(svg_path.resolve()))
    return raw.replace("<svg ", '<svg width="100%" height="100%" ', 1)


def _load_face_overlay_svg(cfg: ChannelConfig, mood: str) -> str:
    safe_mood = mood if mood in VALID_FACE_OVERLAYS else "smirk"
    overlays_dir = _assets_root(cfg) / "svg" / "overlays"
    wrapper_svg = _read_text_cached(str((overlays_dir / "face_overlay.svg").resolve()))
    mood_svg = _read_text_cached(str((overlays_dir / f"face_{safe_mood}.svg").resolve()))
    mood_inner = _extract_svg_inner(mood_svg)
    composed = re.sub(
        r'(<g\s+data-slot="face-mood"[^>]*>)(.*?)(</g>)',
        lambda m: (f'{m.group(1)}<g data-face-overlay="{safe_mood}">{mood_inner}</g>{m.group(3)}'),
        wrapper_svg,
        flags=re.DOTALL,
    )
    return composed.replace("<svg ", '<svg width="100%" height="100%" ', 1)


def _attach_face_overlay_to_prop_svg(
    prop_svg: str,
    cfg: ChannelConfig,
    prop_id: str,
    mood: str,
) -> str:
    safe_mood = mood if mood in VALID_FACE_OVERLAYS else "smirk"
    overlay_inner = _extract_svg_inner(_load_face_overlay_svg(cfg, safe_mood))
    cx, cy, scale = PROP_FACE_ANCHORS.get(prop_id, PROP_FACE_ANCHORS["default"])
    overlay_group = (
        f'  <g class="sf-prop-face-overlay" data-face-overlay="{safe_mood}" '
        f'transform="translate({cx:g}, {cy:g}) scale({scale:g})">{overlay_inner}</g>\n'
    )
    idx = prop_svg.rfind("</svg>")
    if idx == -1:
        return prop_svg
    return f"{prop_svg[:idx]}{overlay_group}{prop_svg[idx:]}"


def _is_valid_prop_or_sticker(
    prop_id: str | None,
    repo_root: Path | None = None,
) -> bool:
    if not prop_id:
        return False
    if prop_id in VALID_PROPS:
        return True
    return get_sticker_path(prop_id, repo_root=repo_root) is not None


def _load_prop_svg(
    cfg: ChannelConfig,
    prop_id: str,
    label_text: str | None = None,
    face_overlay: str | None = None,
) -> str:
    if (
        prop_id not in VALID_PROPS
        and get_sticker_path(prop_id, repo_root=cfg.repo_root) is not None
    ):
        raw = resolve_sticker_svg(prop_id, label=label_text, repo_root=cfg.repo_root)
        if face_overlay and face_overlay in VALID_FACE_OVERLAYS:
            raw = _attach_face_overlay_to_prop_svg(raw, cfg, prop_id, face_overlay)
        return raw.replace("<svg ", '<svg width="100%" height="100%" ', 1)
    safe_id = prop_id if prop_id in VALID_PROPS else "credit_statement"
    svg_path = _assets_root(cfg) / "svg" / "props" / f"{safe_id}.svg"
    if not svg_path.is_file():
        svg_path = _assets_root(cfg) / "svg" / "props" / "credit_statement.svg"
    raw = _read_text_cached(str(svg_path.resolve()))
    if (
        safe_id in _LABELED_PROPS
        and label_text
        and 0 < len(label_text.strip()) <= PROP_LABEL_MAX_CHARS
        and _PROP_LABEL_SLOT_RE.search(raw)
    ):
        text_markup = _build_prop_label_svg(safe_id, label_text)
        raw = _PROP_LABEL_SLOT_RE.sub(
            lambda m: f"{m.group(1)}{text_markup}{m.group(3)}",
            raw,
            count=1,
        )
    if face_overlay and face_overlay in VALID_FACE_OVERLAYS:
        raw = _attach_face_overlay_to_prop_svg(raw, cfg, safe_id, face_overlay)
    return raw.replace("<svg ", '<svg width="100%" height="100%" ', 1)


_BOBBLE_EYES_CLOSED_SVG: dict[str, str] = {
    "calm": (
        '<path d="M -22 -6 Q -16 -2 -10 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 10 -6 Q 16 -2 22 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
    "confident": (
        '<path d="M -22 -5 Q -16 -1 -10 -5" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 10 -5 Q 16 -1 22 -5" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
    "curious": (
        '<path d="M -22 -6 Q -16 -4 -10 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 10 -6 Q 16 -4 22 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
    "realization": (
        '<path d="M -22 -7 Q -16 -5 -10 -7" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 10 -7 Q 16 -5 22 -7" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
    "shocked": (
        '<path d="M -24 -7 Q -16 -4 -8 -7" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 8 -7 Q 16 -4 24 -7" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
    "worried": (
        '<path d="M -22 -6 Q -16 -4 -10 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
        '<path d="M 10 -6 Q 16 -4 22 -6" fill="none" stroke="var(--ink)" '
        'stroke-width="4.5" stroke-linecap="round"/>'
    ),
}

_BOBBLE_MOUTH_OPEN_SVG: dict[str, str] = {
    "calm": (
        '<path d="M -13 15 Q 0 13 13 15 Q 10 29 0 29 Q -10 29 -13 15 Z" '
        'fill="var(--ink)" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>'
    ),
    "confident": (
        '<path d="M -15 13 Q 0 11 16 12 Q 11 30 0 30 Q -12 29 -15 13 Z" '
        'fill="var(--ink)" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>'
    ),
    "curious": '<ellipse cx="2" cy="19" rx="8.5" ry="6.5" fill="var(--ink)"/>',
    "worried": (
        '<path d="M -14 23 Q 0 10 14 23 Q 0 27 -14 23 Z" '
        'fill="var(--ink)" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round"/>'
    ),
    "realization": (
        '<path d="M -15 13 Q 0 34 15 13 Z" '
        'fill="var(--accent)" stroke="var(--ink)" stroke-width="4" stroke-linejoin="round"/>'
    ),
    "shocked": '<ellipse cx="0" cy="21" rx="7.5" ry="7.5" fill="var(--ink)"/>',
}

_PATH_START_Y_RE = re.compile(r"M\s*-?\d+(?:\.\d+)?[\s,]+(-?\d+(?:\.\d+)?)")
_HEAD_SLOT_TRANSFORM_RE = re.compile(r'<g\s+data-slot="head"\s+transform="([^"]+)"')


def _serialize_svg_element(elem: ET.Element) -> str:
    tag = elem.tag.rsplit("}", 1)[-1]
    attrs = " ".join(
        f'{k.rsplit("}", 1)[-1]}="{html.escape(v, quote=True)}"' for k, v in elem.attrib.items()
    )
    if attrs:
        return f"<{tag} {attrs}/>"
    return f"<{tag}/>"


def _build_bobble_expression_markup(
    cfg: ChannelConfig, safe_expr: str
) -> tuple[str, str, str, str, str]:
    """Partition an expression SVG into brows, eyes (open/closed), and mouth (closed/open)."""
    expr_path = (
        _assets_root(cfg) / "svg" / "characters" / "expressions" / f"{safe_expr}.svg"
    )
    expr_svg = _read_text_cached(str(expr_path.resolve()))
    brows: list[str] = []
    eyes_open: list[str] = []
    mouth_closed: list[str] = []

    root = ET.fromstring(expr_svg)
    children: list[ET.Element] = []
    for child in root:
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "g":
            children.extend(list(child))
        else:
            children.append(child)

    for elem in children:
        tag = elem.tag.rsplit("}", 1)[-1]
        markup = _serialize_svg_element(elem)
        if tag == "circle":
            eyes_open.append(markup)
        elif tag == "ellipse":
            mouth_closed.append(markup)
        elif tag == "path":
            d_attr = elem.attrib.get("d", "")
            match = _PATH_START_Y_RE.search(d_attr)
            if match and float(match.group(1)) < 0.0:
                brows.append(markup)
            else:
                mouth_closed.append(markup)

    eyes_closed_svg = _BOBBLE_EYES_CLOSED_SVG.get(safe_expr, _BOBBLE_EYES_CLOSED_SVG["calm"])
    mouth_open_svg = _BOBBLE_MOUTH_OPEN_SVG.get(safe_expr, _BOBBLE_MOUTH_OPEN_SVG["calm"])
    return (
        "".join(brows),
        "".join(eyes_open),
        eyes_closed_svg,
        "".join(mouth_closed),
        mouth_open_svg,
    )


def _build_bobble_microlife_overlay_svg(
    cfg: ChannelConfig,
    pose: str,
    expression: str,
    trait_kind: str | None,
    trait_color: str,
    micro_emotions: tuple[str, ...] = (),
    *,
    char_index: int = 0,
    clip_suffix: str = "ov",
) -> str:
    """Build transparent face-patch overlay SVG matching exact bobble head slot transform."""
    safe_pose = pose if pose in VALID_POSES else "standing_explain"
    safe_expr = expression if expression in VALID_EXPRESSIONS else "curious"
    bobble_dir = _assets_root(cfg) / "svg" / "characters" / "bobble"
    body_svg = _read_text_cached(str((bobble_dir / "bodies" / f"{safe_pose}.svg").resolve()))
    t_match = _HEAD_SLOT_TRANSFORM_RE.search(body_svg)
    head_transform = t_match.group(1) if t_match else "translate(160, 118)"

    _, _, eyes_closed_svg, _, mouth_open_svg = _build_bobble_expression_markup(cfg, safe_expr)

    if safe_expr == "shocked":
        mask_x, mask_y, mask_w, mask_h, mask_rx = -26, -17, 52, 20.5, 8
    else:
        mask_x, mask_y, mask_w, mask_h, mask_rx = -24, -13.2, 48, 15.2, 7
    mouth_x, mouth_y, mouth_w, mouth_h, mouth_rx = -22, 8, 44, 29, 10

    eye_clip_id = f"sf-ml-eye-clip-{clip_suffix}-{char_index}"
    mouth_clip_id = f"sf-ml-mouth-clip-{clip_suffix}-{char_index}"
    defs_parts: list[str] = []
    glasses_overlay = ""
    if trait_kind == "glasses":
        glasses_path = _assets_root(cfg) / "svg" / "traits" / "glasses.svg"
        if glasses_path.is_file():
            glasses_inner = _extract_svg_inner(_read_text_cached(str(glasses_path.resolve())))
            defs_parts.append(
                f'<clipPath id="{eye_clip_id}">'
                f'<rect x="{mask_x}" y="{mask_y}" width="{mask_w}" height="{mask_h}" '
                f'rx="{mask_rx}"/></clipPath>'
            )
            glasses_overlay = (
                f'<g clip-path="url(#{eye_clip_id})" '
                f'style="--trait-color: {html.escape(trait_color)};">{glasses_inner}</g>'
            )

    tear_overlay = ""
    if "tear" in micro_emotions:
        tear_path = bobble_dir / "micro_emotions" / "tear.svg"
        if tear_path.is_file():
            tear_inner = _extract_svg_inner(_read_text_cached(str(tear_path.resolve())))
            defs_parts.append(
                f'<clipPath id="{mouth_clip_id}">'
                f'<rect x="{mouth_x}" y="{mouth_y}" width="{mouth_w}" height="{mouth_h}" '
                f'rx="{mouth_rx}"/></clipPath>'
            )
            tear_overlay = f'<g clip-path="url(#{mouth_clip_id})">{tear_inner}</g>'

    defs_markup = f"<defs>{''.join(defs_parts)}</defs>" if defs_parts else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 460" '
        f'width="100%" height="100%" class="sf-bobble-microlife-svg" '
        f'data-bobble-microlife="true" data-character-index="{char_index}" '
        f'data-blink-state="open" data-mouth-state="closed">'
        f"{defs_markup}"
        f'<g transform="{html.escape(head_transform, quote=True)}">'
        f'<g class="bobble-eyes-closed-patch" style="display:none">'
        f'<rect x="{mask_x}" y="{mask_y}" width="{mask_w}" height="{mask_h}" '
        f'rx="{mask_rx}" fill="var(--white)"/>'
        f"{eyes_closed_svg}{glasses_overlay}</g>"
        f'<g class="bobble-mouth-open-patch" style="display:none">'
        f'<rect x="{mouth_x}" y="{mouth_y}" width="{mouth_w}" height="{mouth_h}" '
        f'rx="{mouth_rx}" fill="var(--white)"/>'
        f"{mouth_open_svg}{tear_overlay}</g>"
        f"</g></svg>"
    )


def _build_bobble_character_svg(
    cfg: ChannelConfig,
    pose: str,
    expression: str,
    trait_kind: str | None,
    trait_color: str,
    shirt_color: str | None = None,
    micro_emotions: tuple[str, ...] = (),
    *,
    char_index: int = 0,
) -> str:
    safe_pose = pose if pose in VALID_POSES else "standing_explain"
    safe_expr = expression if expression in VALID_EXPRESSIONS else "curious"
    bobble_dir = _assets_root(cfg) / "svg" / "characters" / "bobble"
    body_svg = _read_text_cached(str((bobble_dir / "bodies" / f"{safe_pose}.svg").resolve()))
    head_svg = _read_text_cached(str((bobble_dir / "heads" / "round_base.svg").resolve()))
    head_inner = _extract_svg_inner(head_svg)

    brows_svg, eyes_open_svg, eyes_closed_svg, mouth_closed_svg, mouth_open_svg = (
        _build_bobble_expression_markup(cfg, safe_expr)
    )
    if any(me in {"brows_raised", "brows_furrowed"} for me in micro_emotions):
        brows_svg = ""
    expr_grouped = (
        f'<g data-expression="{safe_expr}" class="bobble-expr" '
        f'data-bobble-microlife="true" data-character-index="{char_index}" '
        f'data-blink-state="open" data-mouth-state="closed">'
        f'<g class="bobble-brows">{brows_svg}</g>'
        f'<g class="bobble-eyes-open">{eyes_open_svg}</g>'
        f'<g class="bobble-eyes-closed" style="display:none">{eyes_closed_svg}</g>'
        f'<g class="bobble-mouth-closed">{mouth_closed_svg}</g>'
        f'<g class="bobble-mouth-open" style="display:none">{mouth_open_svg}</g>'
        f"</g>"
    )
    head_inner = re.sub(
        r'(<g\s+data-slot="expression"[^>]*>)(.*?)(</g>)',
        lambda m: f"{m.group(1)}{expr_grouped}{m.group(3)}",
        head_inner,
        flags=re.DOTALL,
    )

    micro_parts: list[str] = []
    for me in micro_emotions:
        if me in VALID_MICRO_EMOTIONS:
            me_path = bobble_dir / "micro_emotions" / f"{me}.svg"
            if me_path.is_file():
                me_inner = _extract_svg_inner(_read_text_cached(str(me_path.resolve())))
                micro_parts.append(f'<g data-micro-emotion="{me}">{me_inner}</g>')
    if micro_parts:
        micro_markup = "".join(micro_parts)
        head_inner = re.sub(
            r'(<g\s+data-slot="micro-emotion"[^>]*>)(.*?)(</g>)',
            lambda m: f"{m.group(1)}{micro_markup}{m.group(3)}",
            head_inner,
            flags=re.DOTALL,
        )

    rig_svg = re.sub(
        r'(<g\s+data-slot="head"[^>]*>)(.*?)(</g>)',
        lambda m: f'{m.group(1)}<g data-bobble-head="round_base">{head_inner}</g>{m.group(3)}',
        body_svg,
        flags=re.DOTALL,
    )

    if trait_kind in HEAD_TRAITS or trait_kind in CHEST_TRAITS:
        trait_path = _assets_root(cfg) / "svg" / "traits" / f"{trait_kind}.svg"
        if trait_path.is_file():
            trait_inner = _extract_svg_inner(_read_text_cached(str(trait_path.resolve())))
            slot = "trait-head" if trait_kind in HEAD_TRAITS else "trait-chest"
            rig_svg = re.sub(
                rf'(<g\s+data-slot="{slot}"[^>]*>)(.*?)(</g>)',
                lambda m: (
                    f'{m.group(1)}<g data-trait="{trait_kind}">{trait_inner}</g>{m.group(3)}'
                ),
                rig_svg,
                flags=re.DOTALL,
            )

    eff_shirt = shirt_color or cfg.visual_style.palette_tokens.get(
        "bobble_shirt_default", cfg.visual_style.palette_tokens["accent_primary"]
    )
    style_attr = (
        f'style="--trait-color: {html.escape(trait_color)}; '
        f'--shirt-color: {html.escape(eff_shirt)};" '
    )
    return rig_svg.replace("<svg ", f'<svg width="100%" height="100%" {style_attr}', 1)


def resolve_rig_v2_shirt_color(
    raw_color: str | None,
    idx: int,
    colors: dict[str, str],
) -> str:
    """Resolve sticky_academy_v2 shirt role/hex color with safe ChannelConfig fallback."""
    if raw_color:
        cleaned = raw_color.strip().lower()
        token_key = STICKY_V2_SHIRT_ROLE_TOKENS.get(cleaned)
        if token_key and token_key in colors:
            return colors[token_key]
        if cleaned in colors:
            return colors[cleaned]
        try:
            return _normalize_css_color(raw_color.strip())
        except ValueError:
            pass
    cycle_key = BOBBLE_SHIRT_TOKEN_CYCLE[idx % len(BOBBLE_SHIRT_TOKEN_CYCLE)]
    return colors.get(cycle_key, colors["cobalt"])


def apply_rig_v2_params(
    raw_svg: str,
    *,
    shirt_color: str | None = None,
    trait_color: str | None = None,
    default_shirt_color: str = "var(--accent-primary)",
    contour_scale: float = 1.0,
) -> str:
    """Inject Rig v2 CSS variables and version marker on root <svg> without mutating disk."""
    styles: dict[str, str] = {}
    eff_shirt = default_shirt_color
    if shirt_color and shirt_color.strip():
        try:
            eff_shirt = _normalize_css_color(shirt_color.strip())
        except ValueError:
            eff_shirt = default_shirt_color
    styles["--shirt-color"] = eff_shirt
    if trait_color and trait_color.strip():
        try:
            styles["--trait-color"] = _normalize_css_color(trait_color.strip())
        except ValueError:
            pass
    safe_scale = max(0.75, min(1.5, float(contour_scale)))
    styles["--rig-contour-scale"] = f"{safe_scale:g}"
    styled = _inject_root_svg_styles(raw_svg, styles)
    if "data-rig-version=" in styled.split(">", 1)[0]:
        return styled
    return styled.replace("<svg ", '<svg data-rig-version="v2" ', 1)


def _sanitize_comic_reaction_text(raw_text: str | None) -> str:
    if not raw_text:
        return ""
    cleaned = _COMIC_META_RE.sub(" ", raw_text)
    cleaned = " ".join(cleaned.split()).strip()
    return cleaned


def compute_comic_reaction_rect(
    w: int,
    h: int,
    char_rect: dict[str, int],
    *,
    safe_x: int,
    safe_y: int,
    side: str = "right",
    floating_narration_band_h: int | None = None,
) -> dict[str, int]:
    """Return bounds-clamped rect near target head, strictly below narration headroom."""
    badge_w = max(84, min(int(round(w * 0.18)), int(round(char_rect["w"] * 0.95))))
    badge_h = max(48, int(round(h * 0.085)))
    band_h = (
        int(h * 0.14)
        if floating_narration_band_h is None
        else max(0, int(floating_narration_band_h))
    )
    min_y = safe_y + band_h + 8
    max_y = max(min_y, h - safe_y - badge_h)
    raw_y = char_rect["y"] + int(round(char_rect["h"] * 0.04)) - badge_h // 2
    if side == "left":
        raw_x = char_rect["x"] - badge_w // 2
    elif side == "above":
        raw_x = char_rect["x"] + (char_rect["w"] - badge_w) // 2
        raw_y = char_rect["y"] - badge_h - 8
    else:
        raw_x = char_rect["x"] + char_rect["w"] - badge_w // 2
    max_x = max(safe_x, w - safe_x - badge_w)
    return {
        "x": max(safe_x, min(max_x, raw_x)),
        "y": max(min_y, min(max_y, raw_y)),
        "w": badge_w,
        "h": badge_h,
    }


def build_comic_reaction_html(
    cfg: ChannelConfig,
    *,
    char_rect: dict[str, int],
    safe_x: int,
    safe_y: int,
    text: str | None = None,
    micro_emotion: str | None = None,
    side: str = "right",
    open_canvas: bool = True,
    dom_id: str = "comic-reaction-0",
    floating_narration_band_h: int | None = None,
) -> str:
    """Build comic reaction / micro-emotion overlay anchored cleanly near a character head."""
    clean_text = _sanitize_comic_reaction_text(text)
    safe_me = micro_emotion if (micro_emotion in VALID_MICRO_EMOTIONS) else None
    if not clean_text and not safe_me:
        return ""
    rect = compute_comic_reaction_rect(
        cfg.width,
        cfg.height,
        char_rect,
        safe_x=safe_x,
        safe_y=safe_y,
        side=side,
        floating_narration_band_h=floating_narration_band_h,
    )
    parts: list[str] = []
    if safe_me:
        me_path = _assets_root(cfg) / "svg" / "characters" / "bobble" / "micro_emotions"
        me_file = me_path / f"{safe_me}.svg"
        if me_file.is_file():
            me_inner = _extract_svg_inner(_read_text_cached(str(me_file.resolve())))
            parts.append(
                f'<svg class="comic-reaction-icon" viewBox="0 0 120 120" '
                f'data-micro-emotion="{safe_me}" aria-hidden="true">{me_inner}</svg>'
            )
    if clean_text:
        parts.append(
            f'<span class="comic-reaction-text">{html.escape(clean_text)}</span>'
        )
    if not parts:
        return ""
    kind = "hybrid" if (clean_text and safe_me) else ("micro_emotion" if safe_me else "text")
    oc_attr = ' data-open-canvas="true"' if open_canvas else ""
    oc_style = (
        " background: transparent; border: none; border-radius: 0; box-shadow: none;"
        if open_canvas
        else ""
    )
    return (
        f'<div id="{html.escape(dom_id, quote=True)}" class="comic-reaction" '
        f'data-reaction-kind="{kind}" data-reaction-side="{html.escape(side, quote=True)}"'
        f'{oc_attr} style="left: {rect["x"]}px; top: {rect["y"]}px; '
        f'width: {rect["w"]}px; height: {rect["h"]}px;{oc_style}">'
        f'{"".join(parts)}</div>'
    )


def _build_character_svg(
    cfg: ChannelConfig,
    pose: str,
    expression: str,
    trait_kind: str | None,
    trait_color: str,
    *,
    style: str = "stick",
    shirt_color: str | None = None,
    micro_emotions: tuple[str, ...] = (),
    char_index: int = 0,
    hair_style: str | None = None,
    accessory: str | None = None,
    rig_v2: bool = False,
) -> str:
    default_shirt = cfg.visual_style.palette_tokens.get(
        "bobble_shirt_default", cfg.visual_style.palette_tokens["accent_primary"]
    )
    if style == "pill_bobble":
        eff_shirt = shirt_color or default_shirt
        pb_svg = resolve_pill_bobble_pose_svg(
            pose,
            shirt_color=eff_shirt,
            repo_root=cfg.repo_root,
            fallback_pose=LEGACY_TO_PILL_BOBBLE_POSE.get(pose, "pointing_explain"),
            hair_style=hair_style,
            accessory=accessory,
        )
        out_svg = pb_svg.replace("<svg ", '<svg width="100%" height="100%" ', 1)
        if rig_v2:
            return apply_rig_v2_params(
                out_svg,
                shirt_color=eff_shirt,
                trait_color=trait_color,
                default_shirt_color=default_shirt,
            )
        return out_svg
    if style == "bobble":
        eff_bobble_shirt = shirt_color or default_shirt
        if rig_v2:
            try:
                eff_bobble_shirt = _normalize_css_color(eff_bobble_shirt.strip())
            except ValueError:
                eff_bobble_shirt = default_shirt
        out_svg = _build_bobble_character_svg(
            cfg,
            pose,
            expression,
            trait_kind,
            trait_color,
            shirt_color=eff_bobble_shirt,
            micro_emotions=micro_emotions,
            char_index=char_index,
        )
        if rig_v2:
            return apply_rig_v2_params(
                out_svg,
                shirt_color=eff_bobble_shirt,
                trait_color=trait_color,
                default_shirt_color=default_shirt,
            )
        return out_svg
    safe_pose = pose if pose in VALID_POSES else "standing_explain"
    safe_expr = expression if expression in VALID_EXPRESSIONS else "curious"
    char_dir = _assets_root(cfg) / "svg" / "characters"
    rig_svg = _read_text_cached(str((char_dir / f"{safe_pose}.svg").resolve()))
    expr_svg = _read_text_cached(
        str((char_dir / "expressions" / f"{safe_expr}.svg").resolve())
    )
    expr_inner = _extract_svg_inner(expr_svg)

    rig_svg = re.sub(
        r'(<g\s+data-slot="expression"[^>]*>)(.*?)(</g>)',
        lambda m: f'{m.group(1)}<g data-expression="{safe_expr}">{expr_inner}</g>{m.group(3)}',
        rig_svg,
        flags=re.DOTALL,
    )

    if trait_kind in HEAD_TRAITS or trait_kind in CHEST_TRAITS:
        trait_path = _assets_root(cfg) / "svg" / "traits" / f"{trait_kind}.svg"
        if trait_path.is_file():
            trait_inner = _extract_svg_inner(_read_text_cached(str(trait_path.resolve())))
            slot = "trait-head" if trait_kind in HEAD_TRAITS else "trait-chest"
            rig_svg = re.sub(
                rf'(<g\s+data-slot="{slot}"[^>]*>)(.*?)(</g>)',
                lambda m: (
                    f'{m.group(1)}<g data-trait="{trait_kind}">{trait_inner}</g>{m.group(3)}'
                ),
                rig_svg,
                flags=re.DOTALL,
            )

    style_attr = f'style="--trait-color: {html.escape(trait_color)};" '
    return rig_svg.replace("<svg ", f'<svg width="100%" height="100%" {style_attr}', 1)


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
        "clean_white": tokens.get(
            "background_clean_white", tokens.get("thumb_pair2_white", default_bg)
        ),
        "night": default_night,
        "ink": default_ink,
        "cobalt": default_primary,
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
        "bobble_shirt_default": tokens.get("bobble_shirt_default", default_primary),
        "bobble_shirt_coral": tokens.get("bobble_shirt_coral", default_warning),
        "bobble_shirt_emerald": tokens.get("bobble_shirt_emerald", default_positive),
        "bobble_shirt_amber": tokens.get("bobble_shirt_amber", default_highlight),
        "stamp_sweat_blue": tokens.get("stamp_sweat_blue", default_primary),
        "chalkboard_surface": tokens.get("chalkboard_surface", default_night),
        "chalkboard_wood_frame": tokens.get("chalkboard_wood_frame", default_highlight),
        "chalkboard_wood_trim": tokens.get("chalkboard_wood_trim", default_ink),
        "chalkboard_chalk_text": tokens.get(
            "chalkboard_chalk_text", tokens.get("thumb_pair2_white", default_bg)
        ),
        "surface_card_subtle": tokens.get(
            "surface_card_subtle", tokens.get("thumb_pair2_white", default_bg)
        ),
        "surface_card_border": tokens.get("surface_card_border", default_ink),
        "ink_muted": tokens.get("ink_muted", default_ink),
        "highlight_soft_yellow": tokens.get("highlight_soft_yellow", default_highlight),
        "speech_note_ink": tokens.get("speech_note_ink", default_ink),
        "speech_note_warning": tokens.get("speech_note_warning", default_warning),
        "speech_note_positive": tokens.get("speech_note_positive", default_positive),
    }


def _css_root_vars(colors: dict[str, str], trait_color: str) -> str:
    return (
        f"--paper: {colors['bg']};"
        f"--clean-white: {colors['clean_white']};"
        f"--night: {colors['night']};"
        f"--ink: {colors['ink']};"
        f"--cobalt: {colors['cobalt']};"
        f"--primary: {colors['primary']};"
        f"--accent: {colors['accent']};"
        f"--warning: {colors['warning']};"
        f"--positive: {colors['positive']};"
        f"--highlight: {colors['highlight']};"
        f"--white: {colors['thumb_white']};"
        f"--thumb-yellow: {colors['thumb_yellow']};"
        f"--thumb-navy: {colors['thumb_navy']};"
        f"--thumb-red: {colors['thumb_red']};"
        f"--bobble-shirt-default: {colors['bobble_shirt_default']};"
        f"--bobble-shirt-coral: {colors['bobble_shirt_coral']};"
        f"--bobble-shirt-emerald: {colors['bobble_shirt_emerald']};"
        f"--bobble-shirt-amber: {colors['bobble_shirt_amber']};"
        f"--stamp-sweat-blue: {colors['stamp_sweat_blue']};"
        f"--chalkboard-surface: {colors['chalkboard_surface']};"
        f"--chalkboard-wood-frame: {colors['chalkboard_wood_frame']};"
        f"--chalkboard-wood-trim: {colors['chalkboard_wood_trim']};"
        f"--chalkboard-chalk-text: {colors['chalkboard_chalk_text']};"
        f"--surface-card-subtle: {colors['surface_card_subtle']};"
        f"--surface-card-border: {colors['surface_card_border']};"
        f"--ink-muted: {colors['ink_muted']};"
        f"--highlight-soft: {colors['highlight_soft_yellow']};"
        f"--trait-color: {trait_color};"
    )


_format_css_font_family = format_css_font_family


@lru_cache(maxsize=8)
def _load_font_b64_cached(path_str: str) -> str:
    raw = Path(path_str).read_bytes()
    return base64.b64encode(raw).decode("ascii")


def _build_font_face_css(cfg: ChannelConfig) -> str:
    """Return offline base64 @font-face rules for bundled rounded display fonts."""
    fonts_dir = _assets_root(cfg) / "fonts"
    if not fonts_dir.is_dir():
        return ""
    rules: list[str] = []
    semi_path = fonts_dir / BUNDLED_FONT_FILES[0]
    bold_path = fonts_dir / BUNDLED_FONT_FILES[1]
    if semi_path.is_file():
        b64 = _load_font_b64_cached(str(semi_path.resolve()))
        rules.append(
            "@font-face {"
            ' font-family: "Fredoka";'
            " font-style: normal;"
            " font-weight: 400 600;"
            " font-display: block;"
            f' src: url("data:font/woff2;base64,{b64}") format("woff2");'
            " }"
        )
    if bold_path.is_file():
        b64 = _load_font_b64_cached(str(bold_path.resolve()))
        rules.append(
            "@font-face {"
            ' font-family: "Fredoka";'
            " font-style: normal;"
            " font-weight: 700 900;"
            " font-display: block;"
            f' src: url("data:font/woff2;base64,{b64}") format("woff2");'
            " }"
        )
    if not rules:
        var_ttf = fonts_dir / BUNDLED_FONT_FILES[2]
        if var_ttf.is_file():
            b64 = _load_font_b64_cached(str(var_ttf.resolve()))
            rules.append(
                "@font-face {"
                ' font-family: "Fredoka";'
                " font-style: normal;"
                " font-weight: 300 900;"
                " font-display: block;"
                f' src: url("data:font/ttf;base64,{b64}") format("truetype");'
                " }"
            )
    return "\n  ".join(rules)


def _resolve_shirt_color(
    raw_color: str | None,
    idx: int,
    colors: dict[str, str],
) -> str:
    if raw_color:
        if raw_color.startswith("#"):
            return raw_color
        if raw_color in colors:
            return colors[raw_color]
        token_key = f"bobble_shirt_{raw_color}"
        if token_key in colors:
            return colors[token_key]
    cycle_key = BOBBLE_SHIRT_TOKEN_CYCLE[idx % len(BOBBLE_SHIRT_TOKEN_CYCLE)]
    return colors.get(cycle_key, colors["cobalt"])


def _resolve_trait_from_desc(trait_desc: str, colors: dict[str, str]) -> tuple[str | None, str]:
    low = trait_desc.lower()
    kind: str | None = None
    for candidate in ("tie", "glasses", "hat", "scarf"):
        if candidate in low:
            kind = candidate
            break

    color = colors["cobalt"]
    if "cobalt" in low or "blue" in low:
        color = colors["cobalt"]
    elif "yellow" in low or "gold" in low:
        color = colors["thumb_yellow"]
    elif "red" in low or "crimson" in low:
        color = colors["warning"]
    elif "green" in low or "emerald" in low:
        color = colors["positive"]
    elif "navy" in low or "black" in low:
        color = colors["night"]
    return kind, color


def _resolve_character_trait(
    episode: EpisodeScript, scene: Scene | None, colors: dict[str, str]
) -> tuple[str | None, str]:
    chars_by_id = {
        c.character_id: c.distinct_visual_trait
        for c in (*episode.characters.core_recurring, *episode.characters.supporting)
    }
    trait_desc = ""
    if scene and scene.characters_in_scene:
        for cid in scene.characters_in_scene:
            if cid in chars_by_id:
                trait_desc = chars_by_id[cid]
                break
    if not trait_desc and episode.characters.core_recurring:
        trait_desc = episode.characters.core_recurring[0].distinct_visual_trait
    return _resolve_trait_from_desc(trait_desc, colors)


def _resolve_character_trait_for_id(
    episode: EpisodeScript, character_id: str | None, colors: dict[str, str]
) -> tuple[str | None, str]:
    chars_by_id = {
        c.character_id: c.distinct_visual_trait
        for c in (*episode.characters.core_recurring, *episode.characters.supporting)
    }
    trait_desc = chars_by_id.get(character_id or "", "")
    if not trait_desc and episode.characters.core_recurring:
        trait_desc = episode.characters.core_recurring[0].distinct_visual_trait
    return _resolve_trait_from_desc(trait_desc, colors)


def _is_multi_character_scene(
    scene: Scene,
    cfg: ChannelConfig,
    episode: EpisodeScript | None = None,
) -> bool:
    if len(scene.character_cast) >= 2:
        return True
    if scene.layout_template == "multi_character":
        return True
    return (
        resolve_scene_theme(episode, scene, cfg).character_style == "bobble"
        and len(scene.characters_in_scene) >= 2
    )


def _resolve_scene_cast(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
) -> list[dict[str, Any]]:
    """Resolve 1-5 character render specs (1-4 legacy), preserving classic single-lead stick."""
    theme = resolve_scene_theme(episode, scene, cfg)
    default_style = theme.character_style
    max_cast = 5 if theme.open_canvas else 4
    default_pose = _resolve_pose(scene)
    default_expr = _resolve_expression(scene)
    multi = _is_multi_character_scene(scene, cfg, episode=episode)

    entries: list[CharacterCastMember]
    if scene.character_cast:
        entries = list(scene.character_cast[:max_cast])
    elif multi:
        ids = list(scene.characters_in_scene[:max_cast]) or [
            c.character_id for c in episode.characters.core_recurring[:2]
        ]
        entries = [CharacterCastMember(character_id=cid) for cid in ids]
    else:
        lead_id = scene.characters_in_scene[0] if scene.characters_in_scene else None
        entries = [CharacterCastMember(character_id=lead_id)]

    cast_specs: list[dict[str, Any]] = []
    for idx, member in enumerate(entries):
        member_id = member.character_id
        if member_id is None and idx < len(scene.characters_in_scene):
            member_id = scene.characters_in_scene[idx]
        if scene.character_cast or multi:
            trait_kind, trait_color = _resolve_character_trait_for_id(episode, member_id, colors)
        else:
            trait_kind, trait_color = _resolve_character_trait(episode, scene, colors)
        style = member.style if member.style in VALID_CHARACTER_STYLES else default_style
        pose = member.pose if member.pose in ALL_VALID_POSES else default_pose
        expr = member.expression if member.expression in VALID_EXPRESSIONS else default_expr
        micro = (
            tuple(m for m in member.micro_emotions if m in VALID_MICRO_EMOTIONS)
            if member.micro_emotions
            else (
                tuple(m for m in scene.character_micro_emotions if m in VALID_MICRO_EMOTIONS)
                if idx == 0
                else ()
            )
        )
        shirt_color = (
            resolve_rig_v2_shirt_color(member.shirt_color, idx, colors)
            if theme.open_canvas
            else _resolve_shirt_color(member.shirt_color, idx, colors)
        )
        cast_specs.append(
            {
                "character_id": member_id or f"char_{idx}",
                "style": style,
                "pose": pose,
                "expression": expr,
                "trait_kind": trait_kind,
                "trait_color": trait_color,
                "shirt_color": shirt_color,
                "micro_emotions": micro,
                "flip_x": member.flip_x,
                "hair_style": member.hair_style,
                "accessory": member.accessory,
            }
        )
    return cast_specs


def _resolve_prop_face_overlay(
    scene: Scene,
    prop_id: str | None,
    slot_name: str,
    ev: IncrementalLayerEvent | None = None,
) -> str | None:
    if ev is not None and ev.face_overlay in VALID_FACE_OVERLAYS:
        return ev.face_overlay
    if prop_id and scene.prop_face_overlays.get(prop_id) in VALID_FACE_OVERLAYS:
        return scene.prop_face_overlays[prop_id]
    if scene.prop_face_overlays.get(slot_name) in VALID_FACE_OVERLAYS:
        return scene.prop_face_overlays[slot_name]
    return None


def _resolve_pose(scene: Scene) -> str:
    if scene.character_pose in ALL_VALID_POSES:
        return scene.character_pose
    text = f"{scene.stage_spec} {scene.block_role}".lower()
    if "pull" in text or "brace" in text or "anchor" in text:
        return "bracing_pull"
    if "point" in text:
        return "pointing_callout"
    if "compar" in text or "inspect" in text or "look" in text:
        return "leaning_inspect"
    if "strain" in text or "lift" in text or "heavy" in text:
        return "straining_lift"
    if "skeptic" in text or "doubt" in text:
        return "arms_crossed_skeptic"
    if "confus" in text or "scratch" in text or "why" in text:
        return "head_scratch"
    return "standing_explain"


def _resolve_expression(scene: Scene) -> str:
    if scene.character_expression in VALID_EXPRESSIONS:
        return scene.character_expression
    text = f"{scene.stage_spec} {scene.block_role}".lower()
    if "shock" in text or "surpris" in text:
        return "shocked"
    if "anchor" in text or "trap" in text or "worr" in text or "stress" in text:
        return "worried"
    if "realiz" in text or "aha" in text or "twist" in text:
        return "realization"
    if "calm" in text or "shift" in text:
        return "calm"
    if "confid" in text or "bridge" in text:
        return "confident"
    return "curious"


def _match_props_in_text(text: str) -> list[str]:
    low = text.lower()
    rules = (
        ("iron_anchor", ("anchor", "heavy")),
        ("credit_statement", ("statement", "bill", "minimum", "balance")),
        ("credit_card", ("card",)),
        ("coin_stack", ("coin", "interest", "savings", "money")),
        ("price_tag", ("price", "tag", "discount", "fee")),
        ("scale_balance", ("scale", "compar", "balance", "weight")),
        ("clock_timer", ("clock", "month", "year", "time", "decay")),
        ("magnifying_glass", ("inspect", "study", "find", "fca", "data")),
        ("warning_stamp", ("warn", "misled", "trap", "alert", "misconception")),
        ("brain_bulb", ("brain", "bias", "rule", "filter", "idea")),
        ("wallet", ("wallet", "cash", "spend")),
        ("subscription_box", ("subscript", "renew", "auto")),
        ("product_can", ("can", "soup", "tin", "item")),
        ("store_shelf", ("shelf", "aisle", "display", "rack", "store")),
        ("shopping_cart", ("cart", "basket", "trolley", "grocery", "checkout")),
        ("sign_board", ("sign", "limit", "banner", "placard", "board")),
        ("banknote", ("banknote", "dollar bill", "paper bill", "currency note")),
        ("gold_coin", ("gold coin", "single coin")),
        ("brain_icon", ("brain icon", "neural", "cortex")),
        ("smartphone", ("smartphone", "phone", "mobile app")),
        ("receipt", ("receipt", "checkout slip")),
        ("storefront", ("storefront", "shopfront", "retail shop")),
        ("megaphone", ("megaphone", "bullhorn", "broadcast", "hype")),
        ("hourglass", ("hourglass", "sandglass")),
    )
    matched: list[str] = []
    for prop_id, keywords in rules:
        if any(kw in low for kw in keywords):
            matched.append(prop_id)
    return matched


def resolve_layout_variant(scene: Scene, pose: str | None = None) -> str:
    """Resolve deterministic layout variant respecting thumbnail_mirror, end_screen, and bracing."""
    if scene.scene_number == 1 or scene.layout_template == "thumbnail_mirror":
        return "thumbnail_mirror"
    if scene.layout_template in TYPOGRAPHY_CARD_LAYOUTS:
        return scene.layout_template
    if scene.layout_template in STICKY_STRUCTURED_LAYOUTS:
        return scene.layout_template
    if scene.layout_template == "end_screen_safe" or scene.block_role == "end_screen_bridge":
        return "end_screen_safe"
    if scene.layout_template == "multi_character":
        return "multi_character"
    variant = _CHARACTER_RHYTHM_VARIANTS[(scene.scene_number - 1) % len(_CHARACTER_RHYTHM_VARIANTS)]
    eff_pose = pose if pose is not None else _resolve_pose(scene)
    if eff_pose == "bracing_pull" and variant == "mirrored":
        return "standard"
    return variant


def _resolve_prop_label(
    scene: Scene,
    prop_id: str,
    ev: IncrementalLayerEvent | None = None,
) -> str | None:
    """Pick a concise <=12-char numeric/explicit label for labeled props/stickers, else None."""
    is_labeled = prop_id in _LABELED_PROPS
    if not is_labeled:
        entry = load_sticker_catalog().get(prop_id)
        is_labeled = bool(entry is not None and entry.has_label_slot)
    if not is_labeled:
        return None
    if ev is not None and ev.label and 0 < len(ev.label.strip()) <= PROP_LABEL_MAX_CHARS:
        return ev.label.strip().upper()
    for callout in scene.kinetic_callouts:
        clean = callout.strip()
        if 0 < len(clean) <= PROP_LABEL_MAX_CHARS and _NUMERIC_SIGN_RE.search(clean):
            return clean.upper()
    return None


def _resolve_scene_props(episode: EpisodeScript, scene: Scene) -> list[str]:
    if scene.prop_ids:
        return [p for p in scene.prop_ids if _is_valid_prop_or_sticker(p)]
    matched = _match_props_in_text(scene.stage_spec)
    if scene.scene_number == 1:
        for kp in _match_props_in_text(episode.visual_lock.thumb_key_prop):
            if kp not in matched:
                matched.append(kp)
    return matched[:2] if matched else ["credit_statement", "coin_stack"]


def _clamp_callout_words(text: str, max_words: int) -> str:
    words = [w for w in text.strip().split() if w]
    return " ".join(words[:max_words]).upper()


def _resolve_layer_label(
    ev: IncrementalLayerEvent,
    idx: int,
    scene: Scene,
    max_words: int,
) -> str:
    if ev.label and ev.label.strip():
        return _clamp_callout_words(ev.label, max_words)
    if idx < len(scene.kinetic_callouts):
        return _clamp_callout_words(scene.kinetic_callouts[idx], max_words)
    stat_match = _STAT_TOKEN_RE.search(ev.description)
    if stat_match and ev.layer_type in {"kinetic_callout", "icon"}:
        return stat_match.group(0).upper()
    if scene.kinetic_callouts and ev.layer_type in {"kinetic_callout", "icon"}:
        return _clamp_callout_words(scene.kinetic_callouts[0], max_words)
    return ""


def _resolve_layer_prop(ev: IncrementalLayerEvent, scene_props: list[str]) -> str:
    if ev.prop_id and _is_valid_prop_or_sticker(ev.prop_id):
        return ev.prop_id
    matched = _match_props_in_text(ev.description)
    if matched:
        return matched[0]
    if ev.layer_type == "icon":
        return "warning_stamp"
    return scene_props[-1] if scene_props else "iron_anchor"


def resolve_stage_props(episode: EpisodeScript, scene: Scene) -> dict[str, Any]:
    """Single-source base/overlay prop allocation shared by base plate and overlay."""
    scene_props = _resolve_scene_props(episode, scene)
    prop_add_events = [ev for ev in scene.incremental_layers if ev.layer_type == "prop_add"]
    prop_add_ids = [_resolve_layer_prop(ev, scene_props) for ev in prop_add_events]
    prop_add_set = set(prop_add_ids)
    # Zero-collision prop_add: never bake a prop_id onto base_plate if it also animates in.
    base_props = [p for p in scene_props if p not in prop_add_set]
    primary = base_props[0] if base_props else None
    secondary = base_props[1] if (not prop_add_events and len(base_props) > 1) else None
    return {
        "scene_props": scene_props,
        "prop_add_ids": prop_add_ids,
        "base_props": base_props,
        "primary": primary,
        "secondary": secondary,
        "has_secondary": bool(secondary or prop_add_ids),
    }


def _resolve_pose_change_target(
    scene: Scene, ev: IncrementalLayerEvent
) -> tuple[str, str] | None:
    """Resolve (target_pose, target_expression) for a pose_expression_change event."""
    target_pose = ev.target_pose if ev.target_pose in ALL_VALID_POSES else None
    target_expr = ev.target_expression if ev.target_expression in VALID_EXPRESSIONS else None
    if not target_pose and not target_expr:
        return None
    return (target_pose or _resolve_pose(scene), target_expr or _resolve_expression(scene))


def pose_swap_feasible(scene: Scene, ev: IncrementalLayerEvent) -> bool:
    """True when an opaque overlay character swap can replace the base-plate character."""
    if ev.layer_type != "pose_expression_change" or scene.motion_tier == "type_B":
        return False
    target = _resolve_pose_change_target(scene, ev)
    if target is None:
        return False
    base_pose = _resolve_pose(scene)
    if "bracing_pull" in (base_pose, target[0]):
        return False
    return target != (base_pose, _resolve_expression(scene))


def _resolve_unused_scene_callout(
    scene: Scene,
    max_words: int,
    already_assigned: set[str],
) -> str:
    """Return the first kinetic callout not already claimed by initial banner or events."""
    claimed: set[str] = set(already_assigned)
    if scene.kinetic_callouts:
        claimed.add(_clamp_callout_words(scene.kinetic_callouts[0], max_words))
    for other in scene.incremental_layers:
        if other.label and other.label.strip():
            claimed.add(_clamp_callout_words(other.label, max_words))
    for callout in scene.kinetic_callouts:
        clean = _clamp_callout_words(callout, max_words)
        if clean and clean not in claimed:
            return clean
    return ""


def _pick_impact_highlight_index(words: list[str]) -> int:
    """Pick the focal word to highlight: numeric/money token first, else last >=4-char word."""
    if not words:
        return 0
    for idx, word in enumerate(words):
        if _NUMERIC_SIGN_RE.search(word):
            return idx
    for idx in range(len(words) - 1, -1, -1):
        cleaned = re.sub(r"[^A-Za-z0-9]", "", words[idx])
        if len(cleaned) >= 4:
            return idx
    return len(words) - 1


def _resolve_section_card_beats(
    scene: Scene,
    layer_offsets_sec: list[float] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Derive section_card title and sorted beat-driven sub-line reveals."""
    if scene.kinetic_callouts and scene.kinetic_callouts[0].strip():
        title = scene.kinetic_callouts[0].strip().upper()
    else:
        first_label = next(
            (
                ev.label.strip().upper()
                for ev in scene.incremental_layers
                if ev.label and ev.label.strip()
            ),
            "",
        )
        title = first_label or "KEY MECHANISM"

    beats: list[dict[str, Any]] = []
    for idx, ev in enumerate(scene.incremental_layers):
        eff_sec = (
            layer_offsets_sec[idx]
            if (layer_offsets_sec is not None and idx < len(layer_offsets_sec))
            else ev.offset_sec
        )
        if ev.label and ev.label.strip():
            text = ev.label.strip().upper()
        elif scene.kinetic_callouts:
            text = scene.kinetic_callouts[(idx + 1) % len(scene.kinetic_callouts)].strip().upper()
        else:
            text = title
        beats.append({"offset_ms": round(max(0.0, eff_sec * 1000.0), 2), "text": text})
    beats.sort(key=lambda b: b["offset_ms"])
    return title, beats


def _build_section_card_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    layer_offsets_sec: list[float] | None = None,
) -> str:
    """Build full-canvas section divider card honoring clean_white vs dark navy surfaces."""
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    stroke_w = tp.stroke_width_px
    theme = resolve_scene_theme(episode, scene, cfg)
    canvas_style = theme.canvas_style
    is_clean_white = canvas_style == "clean_white"
    font_family = theme.font_family
    font_face_css = _build_font_face_css(cfg)
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_top = int(round(h * 0.08))
    safe_bottom = int(round(h * 0.77))
    stage_w = w - 2 * safe_x
    stage_h = safe_bottom - safe_top
    underline_w = min(560, int(w * 0.30))

    section_num = max(
        1,
        sum(
            1
            for s in episode.scenes
            if s.layout_template == "section_card" and s.scene_number <= scene.scene_number
        ),
    )
    badge_text = f"PART {section_num:02d}"
    title_text, beats = _resolve_section_card_beats(scene, layer_offsets_sec)
    root_vars = _css_root_vars(colors, colors["primary"])
    dots_markup = "".join(
        f'<span class="section-dot" data-dot-index="{bi}"></span>' for bi in range(len(beats))
    )

    if is_clean_white:
        body_bg = "var(--clean-white)"
        body_color = "var(--ink)"
        pill_color = "var(--ink)"
        pill_border = f"border: {stroke_w + 1}px solid var(--ink); box-shadow: 0 5px 0 var(--ink);"
        title_color = "var(--ink)"
        track_bg = "var(--surface-card-border)"
        subline_color = "var(--ink)"
        dot_bg = "var(--surface-card-border)"
        dot_active_bg = "var(--ink)"
        grid_html = ""
    else:
        body_bg = "var(--thumb-navy)"
        body_color = "var(--white)"
        pill_color = "var(--thumb-navy)"
        pill_border = ""
        title_color = "var(--white)"
        track_bg = "rgba(255, 255, 255, 0.18)"
        subline_color = "var(--white)"
        dot_bg = "rgba(255, 255, 255, 0.25)"
        dot_active_bg = "var(--thumb-yellow)"
        grid_html = '<div class="card-grid"></div>'

    section_refit_js = build_post_font_refit_js(
        "refitSectionText",
        "    if (titleEl && titleEl.textContent.trim()) {\n"
        "      window.StoryRough.shrinkToFit(titleEl, 94, 84);\n"
        "    }\n"
        "    if (sublineEl && sublineEl.textContent.trim()) {\n"
        "      window.StoryRough.shrinkToFit(sublineEl, 46, 28);\n"
        "    }",
    )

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
    background: {body_bg}; font-family: {font_family}; color: {body_color};
  }}
  .card-grid {{
    position: absolute; inset: 0; pointer-events: none;
    background-image: radial-gradient(rgba(255, 255, 255, 0.045) 1px, transparent 1px);
    background-size: 36px 36px;
  }}
  .section-stage {{
    position: absolute;
    left: {safe_x}px; top: {safe_top}px;
    width: {stage_w}px; height: {stage_h}px;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    gap: 30px; overflow: hidden;
  }}
  .section-pill {{
    padding: 12px 30px; border-radius: 999px;
    background: var(--thumb-yellow); color: {pill_color};
    {pill_border}
    font-size: 30px; font-weight: {tp.callout_weight};
    letter-spacing: 0.14em; text-transform: uppercase;
    opacity: 0; transform: translateY(-10px);
    white-space: nowrap;
  }}
  .section-title {{
    margin: 0; padding: 8px 16px;
    max-width: {stage_w - 32}px; max-height: 256px;
    font-size: 94px; font-weight: {tp.callout_weight};
    line-height: 1.22; letter-spacing: -0.02em;
    text-align: center; text-transform: uppercase;
    color: {title_color}; overflow: hidden;
    white-space: normal; overflow-wrap: break-word;
    opacity: 0; transform: translateY(16px);
  }}
  .section-underline-track {{
    width: {underline_w}px; height: 10px; border-radius: 999px;
    background: {track_bg}; overflow: hidden;
  }}
  .section-underline-fill {{
    width: 100%; height: 100%;
    background: var(--thumb-yellow);
    transform-origin: left center;
    transform: scaleX(0);
  }}
  .section-subline {{
    margin: 0; padding: 10px 24px;
    max-width: {stage_w - 64}px; max-height: 140px;
    font-size: 46px; font-weight: {tp.callout_weight};
    line-height: 1.26; letter-spacing: 0.04em;
    text-align: center; text-transform: uppercase;
    color: {subline_color}; overflow: hidden;
    opacity: 0; transform: translateY(14px);
    white-space: normal; overflow-wrap: break-word;
  }}
  .section-dots {{
    display: flex; align-items: center; justify-content: center;
    gap: 14px; min-height: 16px;
  }}
  .section-dot {{
    width: 12px; height: 12px; border-radius: 50%;
    background: {dot_bg};
    transition: none;
  }}
  .section-dot.active {{
    background: {dot_active_bg};
    transform: scale(1.25);
  }}
</style>
</head>
<body data-layout-variant="section_card" data-canvas-style="{canvas_style}">
  {grid_html}
  <main class="section-stage">
    <div id="section-pill" class="section-pill">{html.escape(badge_text)}</div>
    <h1 id="section-title" class="section-title">{html.escape(title_text)}</h1>
    <div id="section-underline-track" class="section-underline-track">
      <div id="section-underline-fill" class="section-underline-fill"
           data-underline-progress="0.000"></div>
    </div>
    <p id="section-subline" class="section-subline" data-beat-index="-1"></p>
    <div class="section-dots">{dots_markup}</div>
  </main>
  <script>
    {_load_rough_stage_js(cfg)}
    const BEATS = {json.dumps(beats)};
    const pillEl = document.getElementById('section-pill');
    const titleEl = document.getElementById('section-title');
    const underlineEl = document.getElementById('section-underline-fill');
    const sublineEl = document.getElementById('section-subline');
    const dotEls = Array.from(document.querySelectorAll('.section-dot'));
    let renderedBeatIdx = -1;

    {section_refit_js}

    window.__SF_ON_TICK = (ms) => {{
      const pillP = Math.max(0, Math.min(1, ms / 280.0));
      const pillEase = 1 - Math.pow(1 - pillP, 3);
      pillEl.style.opacity = pillEase.toFixed(3);
      pillEl.style.transform = pillEase >= 1
        ? 'none'
        : `translateY(${{(-10 * (1 - pillEase)).toFixed(2)}}px)`;

      const titleP = Math.max(0, Math.min(1, (ms - 80.0) / 300.0));
      const titleEase = 1 - Math.pow(1 - titleP, 3);
      titleEl.style.opacity = titleEase.toFixed(3);
      titleEl.style.transform = titleEase >= 1
        ? 'none'
        : `translateY(${{(16 * (1 - titleEase)).toFixed(2)}}px)`;

      const lineP = Math.max(0, Math.min(1, (ms - 120.0) / 560.0));
      const lineEase = 1 - Math.pow(1 - lineP, 3);
      underlineEl.style.transform = `scaleX(${{lineEase.toFixed(4)}})`;
      underlineEl.setAttribute('data-underline-progress', lineEase.toFixed(3));

      let activeIdx = -1;
      for (let i = 0; i < BEATS.length; i++) {{
        if (ms >= BEATS[i].offset_ms) {{
          activeIdx = i;
        }}
      }}

      if (activeIdx >= 0) {{
        const beat = BEATS[activeIdx];
        if (activeIdx !== renderedBeatIdx) {{
          sublineEl.textContent = beat.text;
          sublineEl.setAttribute('data-beat-index', String(activeIdx));
          window.StoryRough.shrinkToFit(sublineEl, 46, 28);
          renderedBeatIdx = activeIdx;
        }}
        const startMs = beat.offset_ms <= 50.0 ? 360.0 : beat.offset_ms;
        const subP = Math.max(0, Math.min(1, (ms - startMs) / 360.0));
        const subEase = 1 - Math.pow(1 - subP, 3);
        sublineEl.style.opacity = subEase.toFixed(3);
        sublineEl.style.transform = subEase >= 1
          ? 'none'
          : `translateY(${{(14 * (1 - subEase)).toFixed(2)}}px)`;
      }} else {{
        sublineEl.style.opacity = '0';
      }}

      for (let i = 0; i < dotEls.length; i++) {{
        dotEls[i].classList.toggle('active', i === activeIdx);
      }}
    }};
  </script>
</body>
</html>
"""


def _resolve_impact_text_beats(
    scene: Scene,
    layer_offsets_sec: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Build multi-phase 2-4 word kinetic impact_text beats sorted by offset_ms."""
    raw_beats: list[tuple[float, str]] = []
    for idx, ev in enumerate(scene.incremental_layers):
        eff_sec = (
            layer_offsets_sec[idx]
            if (layer_offsets_sec is not None and idx < len(layer_offsets_sec))
            else ev.offset_sec
        )
        if ev.label and ev.label.strip():
            text = _clamp_callout_words(ev.label, 4)
        elif scene.kinetic_callouts:
            text = _clamp_callout_words(
                scene.kinetic_callouts[idx % len(scene.kinetic_callouts)], 4
            )
        else:
            text = "KEY INSIGHT"
        raw_beats.append((round(max(0.0, eff_sec * 1000.0), 2), text))

    raw_beats.sort(key=lambda item: item[0])
    if not raw_beats or raw_beats[0][0] > 50.0:
        opening_text = (
            _clamp_callout_words(scene.kinetic_callouts[0], 4)
            if scene.kinetic_callouts
            else "KEY INSIGHT"
        )
        raw_beats.insert(0, (0.0, opening_text))

    beats: list[dict[str, Any]] = []
    for offset_ms, text in raw_beats:
        words = [w for w in text.split() if w][:4]
        if not words:
            words = ["KEY", "INSIGHT"]
        beats.append(
            {
                "offset_ms": offset_ms,
                "text": " ".join(words),
                "words": words,
                "highlight_idx": _pick_impact_highlight_index(words),
            }
        )
    return beats


def _build_impact_text_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    layer_offsets_sec: list[float] | None = None,
) -> str:
    """Build full-canvas paper impact_text card with staggered word pop-in and marker highlight."""
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    theme = resolve_scene_theme(episode, scene, cfg)
    canvas_style = theme.canvas_style
    is_clean_white = canvas_style == "clean_white"
    font_family = theme.font_family
    font_face_css = _build_font_face_css(cfg)
    stroke_w = tp.stroke_width_px
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_top = int(round(h * 0.08))
    safe_bottom = int(round(h * 0.77))
    stage_w = w - 2 * safe_x
    stage_h = safe_bottom - safe_top

    beats = _resolve_impact_text_beats(scene, layer_offsets_sec)
    bg_css = "var(--clean-white)" if is_clean_white else "var(--paper)"
    grain_html = "" if is_clean_white else '<div class="paper-grain"></div>'
    root_vars = _css_root_vars(colors, colors["primary"])
    dots_markup = "".join(
        f'<span class="impact-dot" data-dot-index="{bi}"></span>' for bi in range(len(beats))
    )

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
  .impact-stage {{
    position: absolute;
    left: {safe_x}px; top: {safe_top}px;
    width: {stage_w}px; height: {stage_h}px;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    gap: 34px; overflow: hidden;
  }}
  .impact-phrase {{
    display: flex; flex-wrap: wrap;
    align-items: center; justify-content: center;
    gap: 20px 26px;
    max-width: {stage_w - 32}px; max-height: {stage_h - 96}px;
    padding: 18px 26px;
    font-size: 110px; font-weight: {tp.callout_weight};
    line-height: 1.15; letter-spacing: -0.025em;
    text-align: center; text-transform: uppercase;
    color: var(--ink); overflow: hidden;
  }}
  .impact-word {{
    display: inline-block;
    opacity: 0;
    transform: translateY(24px) scale(0.88);
    white-space: nowrap;
  }}
  .impact-word.impact-highlight {{
    background: var(--thumb-yellow);
    color: var(--ink);
    padding: 6px 24px;
    border-radius: 16px;
    border: {stroke_w + 1}px solid var(--ink);
    box-shadow: 0 8px 0 var(--ink);
  }}
  .impact-dots {{
    display: flex; align-items: center; justify-content: center;
    gap: 14px; min-height: 18px;
  }}
  .impact-dot {{
    width: 12px; height: 12px; border-radius: 50%;
    background: rgba(26, 29, 36, 0.22);
  }}
  .impact-dot.active {{
    background: var(--ink);
    transform: scale(1.25);
  }}
</style>
</head>
<body data-layout-variant="impact_text" data-canvas-style="{canvas_style}">
  {grain_html}
  <main class="impact-stage">
    <div id="impact-phrase" class="impact-phrase" data-beat-index="-1" data-beat-text=""></div>
    <div class="impact-dots">{dots_markup}</div>
  </main>
  <script>
    const BEATS = {json.dumps(beats)};
    const phraseEl = document.getElementById('impact-phrase');
    const dotEls = Array.from(document.querySelectorAll('.impact-dot'));
    let renderedIdx = -1;
    let wordEls = [];

    function fitPhraseFont() {{
      let size = 110;
      phraseEl.style.fontSize = `${{size}}px`;
      let guard = 0;
      while (
        guard < 24 &&
        size > 72 &&
        (phraseEl.scrollWidth > phraseEl.clientWidth + 1 ||
         phraseEl.scrollHeight > phraseEl.clientHeight + 1)
      ) {{
        size -= 2;
        phraseEl.style.fontSize = `${{size}}px`;
        guard++;
      }}
    }}
    if (document.fonts && document.fonts.ready) {{
      document.fonts.ready.then(() => {{
        if (renderedIdx >= 0) fitPhraseFont();
      }});
    }}

    function renderBeat(idx) {{
      const beat = BEATS[idx];
      phraseEl.innerHTML = '';
      wordEls = beat.words.map((word, wi) => {{
        const span = document.createElement('span');
        span.className = wi === beat.highlight_idx
          ? 'impact-word impact-highlight'
          : 'impact-word';
        span.setAttribute('data-word-index', String(wi));
        span.textContent = word;
        phraseEl.appendChild(span);
        return span;
      }});
      phraseEl.setAttribute('data-beat-index', String(idx));
      phraseEl.setAttribute('data-beat-text', beat.text);
      fitPhraseFont();
      renderedIdx = idx;
    }}

    window.__SF_ON_TICK = (ms) => {{
      let activeIdx = 0;
      for (let i = 0; i < BEATS.length; i++) {{
        if (ms >= BEATS[i].offset_ms) {{
          activeIdx = i;
        }}
      }}
      if (activeIdx !== renderedIdx) {{
        renderBeat(activeIdx);
      }}
      const beatDt = Math.max(0, ms - BEATS[activeIdx].offset_ms);
      for (let wi = 0; wi < wordEls.length; wi++) {{
        const p = Math.max(0, Math.min(1, (beatDt - wi * 180.0) / 220.0));
        const ease = 1 - Math.pow(1 - p, 3);
        wordEls[wi].style.opacity = ease.toFixed(3);
        const ty = (24 * (1 - ease)).toFixed(2);
        const sc = (0.88 + 0.12 * ease).toFixed(3);
        wordEls[wi].style.transform = ease >= 1 ? 'none' : `translateY(${{ty}}px) scale(${{sc}})`;
      }}
      for (let i = 0; i < dotEls.length; i++) {{
        dotEls[i].classList.toggle('active', i === activeIdx);
      }}
    }};
  </script>
</body>
</html>
"""


def _match_phrase_in_word_timestamps(
    phrase_tokens: list[str],
    word_timestamps: Sequence[WordTimestamp],
    start_cursor: int,
) -> tuple[int, int] | None:
    """Return (match_start_idx, next_cursor) inside word_timestamps[start_cursor:], or None."""
    if not phrase_tokens or start_cursor >= len(word_timestamps):
        return None
    norm_words = [_tokenize_sync_words(wt.word) for wt in word_timestamps]
    flat_words = [toks[0] if toks else "" for toks in norm_words]

    # 1. Exact/stem consecutive phrase match
    span = len(phrase_tokens)
    for i in range(start_cursor, len(flat_words) - span + 1):
        if all(_sync_tokens_match(phrase_tokens[k], flat_words[i + k]) for k in range(span)):
            return i, i + span

    # 2. First matching content token (avoids matching filler words like 'of', 'the', 'per')
    content_tokens = [t for t in phrase_tokens if t not in _STOP_SYNC_WORDS] or phrase_tokens
    for i in range(start_cursor, len(flat_words)):
        if any(_sync_tokens_match(ct, flat_words[i]) for ct in content_tokens):
            return i, i + 1
    return None


_STATIC_CAMERA_LOCK_CSS = (
    '  body[data-camera-lock="static"], body[data-camera-lock="static"] main {\n'
    "    animation: none !important; transition: none !important; transform: none !important;\n"
    "  }"
)


def _sanitize_flash_word(raw: str, *, single_word: bool) -> str:
    """Normalize a flash word beat; collapse to first token when single_word is enabled."""
    cleaned = " ".join(raw.strip().split())
    if not cleaned:
        return ""
    if single_word:
        return cleaned.split(" ", 1)[0].upper()
    return cleaned.upper()


def _resolve_rapid_word_flash_beats(
    scene: Scene,
    layer_offsets_sec: list[float] | None = None,
    *,
    duration_sec: float | None = None,
    word_timestamps: Sequence[WordTimestamp] | None = None,
    scene_start_sec: float = 0.0,
    single_word: bool = False,
) -> list[dict[str, Any]]:
    """Build rapid centered 1-2 word flash beats synced to TTS words or anchor offsets."""
    base_dur = max(0.05, float(scene.duration_sec))
    eff_dur = max(0.35, float(scene.duration_sec if duration_sec is None else duration_sec))
    dur_scale = (eff_dur / base_dur) if duration_sec is not None else 1.0
    max_off = max(0.0, eff_dur - 0.35)

    def _clamp_off(sec: float) -> float:
        val = max(0.0, float(sec))
        if duration_sec is not None:
            val = min(max_off, val)
        return round(val * 1000.0, 2)

    raw_beats: list[tuple[float, str]] = []
    if scene.flash_words:
        words = [
            tok
            for w in scene.flash_words
            if (tok := _sanitize_flash_word(w, single_word=single_word))
        ]
        if words:
            use_sync = bool(word_timestamps) or (layer_offsets_sec is not None)
            if use_sync:
                resolved_secs: list[float | None] = [0.0] + [None] * (len(words) - 1)
                cursor = 0
                if word_timestamps:
                    # Advance cursor past beat 0 if it appears near the opening
                    p0 = _tokenize_sync_words(words[0])
                    m0 = _match_phrase_in_word_timestamps(p0, word_timestamps, 0)
                    if m0 is not None and m0[0] <= max(4, len(word_timestamps) // 3):
                        cursor = m0[1]

                last_known_sec = 0.0
                for idx in range(1, len(words)):
                    phrase = words[idx]
                    p_tokens = _tokenize_sync_words(phrase)
                    p_norm = " ".join(p_tokens)
                    matched_sec: float | None = None

                    if word_timestamps:
                        m = _match_phrase_in_word_timestamps(p_tokens, word_timestamps, cursor)
                        if m is not None:
                            wt = word_timestamps[m[0]]
                            cand = max(0.0, min(max_off, (wt.start_sec - scene_start_sec) - 0.10))
                            if cand >= last_known_sec - 1e-4:
                                matched_sec = cand
                                cursor = m[1]

                    if matched_sec is None and layer_offsets_sec is not None:
                        content_tokens = {t for t in p_tokens if t not in _STOP_SYNC_WORDS}
                        layer_match: float | None = None
                        for li, ev in enumerate(scene.incremental_layers):
                            if li >= len(layer_offsets_sec):
                                continue
                            cand = max(0.0, min(max_off, float(layer_offsets_sec[li])))
                            if cand <= last_known_sec + 1e-4:
                                continue
                            lbl_tokens = _tokenize_sync_words(ev.label or "")
                            lbl_norm = " ".join(lbl_tokens)
                            anchor_toks = _tokenize_sync_words(ev.anchor_word or "")
                            if lbl_norm and lbl_norm == p_norm:
                                layer_match = cand
                                break
                            if anchor_toks and any(
                                _sync_tokens_match(at, pt)
                                for at in anchor_toks
                                for pt in p_tokens
                            ):
                                layer_match = cand
                                break
                            lbl_content = {t for t in lbl_tokens if t not in _STOP_SYNC_WORDS}
                            if content_tokens and any(
                                _sync_tokens_match(pt, lt)
                                for pt in content_tokens
                                for lt in lbl_content
                            ):
                                layer_match = cand
                        if layer_match is not None:
                            matched_sec = layer_match

                    if matched_sec is not None:
                        resolved_secs[idx] = matched_sec
                        last_known_sec = matched_sec

                # Linearly interpolate any unmatched interior or trailing beats
                n = len(resolved_secs)
                known_idxs = [i for i, val in enumerate(resolved_secs) if val is not None]
                for k in range(len(known_idxs)):
                    left_i = known_idxs[k]
                    left_v = float(resolved_secs[left_i] or 0.0)
                    if k + 1 < len(known_idxs):
                        right_i = known_idxs[k + 1]
                        right_v = float(resolved_secs[right_i] or max_off)
                        gap = right_i - left_i
                        if gap > 1:
                            for j in range(left_i + 1, right_i):
                                frac = (j - left_i) / float(gap)
                                resolved_secs[j] = left_v + (right_v - left_v) * frac
                    elif left_i < n - 1:
                        gap = n - left_i
                        for j in range(left_i + 1, n):
                            frac = (j - left_i) / float(gap)
                            resolved_secs[j] = left_v + (max_off - left_v) * frac

                # Enforce strict monotonicity with >= 0.18s separation while clamped to max_off
                min_sep = 0.18
                final_secs = [max(0.0, min(max_off, float(v or 0.0))) for v in resolved_secs]
                for i in range(1, n):
                    if final_secs[i] < final_secs[i - 1] + min_sep:
                        final_secs[i] = min(max_off, final_secs[i - 1] + min_sep)
                if n > 1 and final_secs[-1] > max_off:
                    final_secs[-1] = max_off
                for i in range(n - 2, -1, -1):
                    if final_secs[i] > final_secs[i + 1] - min_sep:
                        final_secs[i] = max(0.0, final_secs[i + 1] - min_sep)

                # Rebalance extreme lopsided skew so focal/late phrases stay readable (>= 1.0s
                # when scene duration allows) and no single phrase monopolizes the scene.
                if n >= 2 and eff_dur > min_sep * n:
                    focal_flags = [bool(_NUMERIC_SIGN_RE.search(w)) for w in words]
                    if not any(focal_flags):
                        focal_flags[n // 2] = True
                    avg_hold = eff_dur / float(n)
                    base_min = min(0.75, max(min_sep, avg_hold * 0.55))
                    min_holds: list[float] = []
                    for i in range(n):
                        if (focal_flags[i] or i == n - 1) and eff_dur >= 2.0:
                            floor_i = min(1.05, max(base_min, avg_hold * 0.85))
                            if eff_dur >= 1.05 + (n - 1) * base_min:
                                floor_i = max(floor_i, 1.02)
                            min_holds.append(floor_i)
                        else:
                            min_holds.append(base_min)
                    sum_min = sum(min_holds)
                    if sum_min > eff_dur * 0.96:
                        shrink = (eff_dur * 0.96) / sum_min
                        min_holds = [max(min_sep, m * shrink) for m in min_holds]

                    max_share = (
                        eff_dur * 0.65
                        if n == 2
                        else min(eff_dur * 0.56, max(2.2, avg_hold * 1.75))
                    )
                    max_holds = [max(m, max_share) for m in min_holds]
                    if sum(max_holds) < eff_dur:
                        max_holds = [eff_dur] * n

                    holds = [
                        (final_secs[i + 1] if i + 1 < n else eff_dur) - final_secs[i]
                        for i in range(n)
                    ]
                    extreme_dominant = any(holds[i] > max_holds[i] + 1e-4 for i in range(n))
                    unreadable_flash = eff_dur >= 2.0 and any(h < 0.55 - 1e-4 for h in holds)
                    truncated_tail = eff_dur >= 2.5 and holds[-1] < 0.85 - 1e-4
                    if extreme_dominant or unreadable_flash or truncated_tail:
                        adj = [max(min_holds[i], min(max_holds[i], holds[i])) for i in range(n)]
                        for _ in range(6):
                            diff = eff_dur - sum(adj)
                            if abs(diff) <= 1e-4:
                                break
                            if diff > 0:
                                room = [max(0.0, max_holds[i] - adj[i]) for i in range(n)]
                            else:
                                room = [max(0.0, adj[i] - min_holds[i]) for i in range(n)]
                            total_room = sum(room)
                            if total_room <= 1e-6:
                                break
                            step_sign = 1.0 if diff > 0 else -1.0
                            mag = min(abs(diff), total_room)
                            for i in range(n):
                                adj[i] += step_sign * mag * (room[i] / total_room)
                        rebuilt = [0.0]
                        for i in range(1, n):
                            rebuilt.append(min(max_off, rebuilt[-1] + adj[i - 1]))
                        final_secs = rebuilt

                for sec, word in zip(final_secs, words):
                    raw_beats.append((round(sec * 1000.0, 2), word))
            elif len(scene.incremental_layers) == len(words):
                for ev, word in zip(scene.incremental_layers, words):
                    raw_beats.append((_clamp_off(ev.offset_sec * dur_scale), word))
            else:
                step_sec = eff_dur / float(max(1, len(words)))
                for idx, word in enumerate(words):
                    raw_beats.append((round(idx * step_sec * 1000.0, 2), word))
    else:
        for idx, ev in enumerate(scene.incremental_layers):
            if layer_offsets_sec is not None and idx < len(layer_offsets_sec):
                eff_sec = layer_offsets_sec[idx]
            else:
                eff_sec = ev.offset_sec * dur_scale
            if ev.label and ev.label.strip():
                raw_beats.append((_clamp_off(eff_sec), ev.label.strip().upper()))
        if not raw_beats and scene.kinetic_callouts:
            chunks: list[str] = []
            for callout in scene.kinetic_callouts:
                tokens = [t.upper() for t in callout.strip().split() if t]
                for i in range(0, len(tokens), 2):
                    chunks.append(" ".join(tokens[i : i + 2]))
            if chunks:
                step_sec = eff_dur / float(max(1, len(chunks)))
                for idx, chunk in enumerate(chunks):
                    raw_beats.append((round(idx * step_sec * 1000.0, 2), chunk))

    if not raw_beats:
        raw_beats = [(0.0, "FOCUS")]

    raw_beats.sort(key=lambda item: item[0])
    beats = [
        {
            "offset_ms": off_ms,
            "text": clean_txt,
            "is_focal": bool(_NUMERIC_SIGN_RE.search(clean_txt)),
        }
        for off_ms, txt in raw_beats
        if (clean_txt := _sanitize_flash_word(txt, single_word=single_word))
    ]
    if not beats:
        beats = [{"offset_ms": 0.0, "text": "FOCUS", "is_focal": False}]
    if not any(b["is_focal"] for b in beats) and len(beats) >= 2:
        beats[len(beats) // 2]["is_focal"] = True
    return beats


def _resolve_word_by_word_title_beats(
    scene: Scene,
    spec: WordByWordTitleSpec,
    *,
    duration_sec: float | None = None,
    word_timestamps: Sequence[WordTimestamp] | None = None,
    scene_start_sec: float = 0.0,
) -> list[dict[str, Any]]:
    """Resolve progressive reveal offsets (ms) for an optional word_by_word_title."""
    words = [w for w in spec.text.strip().split() if w]
    if not words:
        return []
    eff_dur = max(0.35, float(scene.duration_sec if duration_sec is None else duration_sec))
    max_off = max(0.0, eff_dur - 0.40)
    start_sec = max(0.0, min(max_off, float(spec.start_offset_sec)))
    highlight_toks = _tokenize_sync_words(spec.highlight_word or "")
    highlight_tok = highlight_toks[0] if highlight_toks else ""

    default_step = (
        float(spec.word_step_sec)
        if spec.word_step_sec is not None
        else min(0.32, max(0.18, (eff_dur * 0.40) / float(max(1, len(words)))))
    )
    if len(words) > 1:
        avail_span = max(0.0, max_off - start_sec)
        burst_step = (
            min(max(0.0, default_step), avail_span / float(len(words) - 1))
            if avail_span > 0.0
            else 0.0
        )
    else:
        burst_step = 0.0

    max_start_anchor = start_sec + 1.25
    max_gap_sec = 0.50
    offsets: list[float | None] = [None] * len(words)
    matched_count = 0
    if word_timestamps:
        cursor = 0
        prev_matched_idx: int | None = None
        prev_matched_sec = start_sec
        for idx, word in enumerate(words):
            wt_toks = _tokenize_sync_words(word)
            if not wt_toks:
                continue
            m = _match_phrase_in_word_timestamps(wt_toks, word_timestamps, cursor)
            if m is None:
                continue
            raw_rel = (word_timestamps[m[0]].start_sec - scene_start_sec) - 0.08
            cand = max(start_sec, min(max_off, raw_rel))
            if prev_matched_idx is None:
                if cand > max_start_anchor + idx * max_gap_sec:
                    continue
            else:
                if cand - prev_matched_sec > max_gap_sec * float(idx - prev_matched_idx) + 1e-4:
                    continue
            offsets[idx] = cand
            prev_matched_idx = idx
            prev_matched_sec = cand
            cursor = m[1]
            matched_count += 1

    min_needed = (len(words) + 1) // 2
    if matched_count < min_needed:
        final_secs = [min(max_off, start_sec + idx * burst_step) for idx in range(len(words))]
    else:
        if offsets[0] is None:
            offsets[0] = start_sec
        known_idxs = [i for i, val in enumerate(offsets) if val is not None]
        if len(known_idxs) == 1:
            final_secs = [
                min(max_off, float(offsets[0]) + idx * burst_step) for idx in range(len(words))
            ]
        else:
            step_fill = min(max(0.0, default_step), 0.35)
            for k in range(len(known_idxs)):
                li = known_idxs[k]
                lv = float(offsets[li] or start_sec)
                if k + 1 < len(known_idxs):
                    ri = known_idxs[k + 1]
                    rv = float(offsets[ri] or max_off)
                    gap = ri - li
                    for j in range(li + 1, ri):
                        offsets[j] = lv + (rv - lv) * ((j - li) / float(gap))
                else:
                    for j in range(li + 1, len(words)):
                        offsets[j] = min(max_off, lv + (j - li) * step_fill)
            final_secs = [max(start_sec, min(max_off, float(v or start_sec))) for v in offsets]

        for i in range(1, len(final_secs)):
            if final_secs[i] - final_secs[i - 1] > max_gap_sec:
                step_cap = min(max_gap_sec, max(0.18, default_step))
                final_secs[i] = min(max_off, final_secs[i - 1] + step_cap)

    if not (spec.word_step_sec is not None and spec.word_step_sec <= 0.0) and max_off > start_sec:
        for i in range(1, len(final_secs)):
            if final_secs[i] < final_secs[i - 1] + 0.06:
                final_secs[i] = min(max_off, final_secs[i - 1] + 0.06)

    beats: list[dict[str, Any]] = []
    for idx, (word, sec) in enumerate(zip(words, final_secs)):
        w_toks = _tokenize_sync_words(word)
        is_hl = bool(
            highlight_tok and any(_sync_tokens_match(highlight_tok, wt) for wt in w_toks)
        )
        beats.append(
            {
                "index": idx,
                "word": word,
                "offset_ms": round(sec * 1000.0, 2),
                "is_highlight": is_hl,
            }
        )
    return beats


def _build_rapid_word_flash_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    layer_offsets_sec: list[float] | None = None,
    duration_sec: float | None = None,
    word_timestamps: Sequence[WordTimestamp] | None = None,
    scene_start_sec: float = 0.0,
) -> str:
    """Build centered rapid_word_flash typography card defaulting to clean white + rounded sans."""
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    stroke_w = tp.stroke_width_px
    theme = resolve_scene_theme(episode, scene, cfg)
    canvas_style = theme.canvas_style
    font_family = theme.font_family
    font_face_css = _build_font_face_css(cfg)
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_top = int(round(h * 0.10))
    safe_bottom = int(round(h * 0.90))
    stage_w = w - 2 * safe_x
    stage_h = safe_bottom - safe_top

    bg_css = colors["clean_white"] if canvas_style == "clean_white" else colors["bg"]
    grain_html = "" if canvas_style == "clean_white" else '<div class="paper-grain"></div>'
    beats = _resolve_rapid_word_flash_beats(
        scene,
        layer_offsets_sec,
        duration_sec=duration_sec,
        word_timestamps=word_timestamps,
        scene_start_sec=scene_start_sec,
        single_word=theme.open_canvas,
    )
    root_vars = _css_root_vars(colors, colors["primary"])
    body_attrs = ""
    extra_lock_css = ""
    if theme.open_canvas:
        body_attrs += ' data-open-canvas="true"'
        extra_lock_css += (
            '\n  body[data-open-canvas="true"] .rapid-flash-word,\n'
            '  body[data-open-canvas="true"] .rapid-flash-word.is-focal {\n'
            "    background: transparent;\n"
            "    border: none;\n"
            "    border-radius: 0;\n"
            "    box-shadow: none;\n"
            "    color: var(--ink);\n"
            "    max-width: 100%;\n"
            "    overflow: hidden;\n"
            "    text-overflow: clip;\n"
            "  }"
        )
    if theme.static_camera_lock:
        body_attrs += ' data-camera-lock="static"'
        extra_lock_css += "\n" + _STATIC_CAMERA_LOCK_CSS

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
  .rapid-flash-stage {{
    position: absolute;
    left: {safe_x}px; top: {safe_top}px;
    width: {stage_w}px; height: {stage_h}px;
    padding: 20px;
    display: flex; align-items: center; justify-content: center;
    overflow: hidden;
  }}
  .rapid-flash-word {{
    margin: 0;
    max-width: {stage_w - 80}px;
    max-height: {stage_h - 88}px;
    padding: 14px 36px;
    border-radius: 22px;
    font-size: 124px;
    font-weight: {tp.callout_weight};
    line-height: 1.08;
    letter-spacing: -0.02em;
    text-align: center;
    text-transform: uppercase;
    color: var(--ink);
    white-space: nowrap;
    overflow: hidden;
    opacity: 1;
    transform: none;
  }}
  .rapid-flash-word.is-focal {{
    background: var(--thumb-yellow);
    color: var(--ink);
    border: {stroke_w + 1}px solid var(--ink);
    box-shadow: 0 10px 0 var(--ink);
  }}{extra_lock_css}
</style>
</head>
<body data-layout-variant="rapid_word_flash" data-canvas-style="{canvas_style}"{body_attrs}>
  {grain_html}
  <main class="rapid-flash-stage">
    <div id="rapid-flash-word" class="rapid-flash-word"
         data-beat-index="-1" data-focal="false"></div>
  </main>
  <script>
    const BEATS = {json.dumps(beats)};
    const wordEl = document.getElementById('rapid-flash-word');
    const MAX_W = {stage_w - 80};
    const MAX_H = {stage_h - 88};
    let renderedIdx = -1;

    function fitFlashWord() {{
      if (!wordEl) return;
      let size = 124;
      wordEl.style.fontSize = `${{size}}px`;
      let guard = 0;
      while (
        guard < 44 &&
        size > 48 &&
        (wordEl.scrollWidth > MAX_W + 1 ||
         wordEl.scrollHeight > MAX_H + 1 ||
         wordEl.scrollWidth > wordEl.clientWidth + 1 ||
         wordEl.scrollHeight > wordEl.clientHeight + 1)
      ) {{
        size -= 2;
        wordEl.style.fontSize = `${{size}}px`;
        guard++;
      }}
    }}
    if (document.fonts && document.fonts.ready) {{
      document.fonts.ready.then(() => {{
        if (renderedIdx >= 0) fitFlashWord();
      }});
    }}

    window.__SF_ON_TICK = (ms) => {{
      let activeIdx = 0;
      for (let i = 0; i < BEATS.length; i++) {{
        if (ms >= BEATS[i].offset_ms) {{
          activeIdx = i;
        }}
      }}
      const beat = BEATS[activeIdx];
      if (activeIdx !== renderedIdx) {{
        wordEl.textContent = beat.text;
        wordEl.classList.toggle('is-focal', Boolean(beat.is_focal));
        wordEl.setAttribute('data-focal', beat.is_focal ? 'true' : 'false');
        wordEl.setAttribute('data-beat-index', String(activeIdx));
        fitFlashWord();
        renderedIdx = activeIdx;
      }}
      const dt = Math.max(0, ms - beat.offset_ms);
      const p = Math.max(0, Math.min(1, dt / 120.0));
      const ease = 1 - Math.pow(1 - p, 3);
      if (activeIdx === 0) {{
        wordEl.style.opacity = '1';
        const sc = (0.94 + 0.06 * ease).toFixed(3);
        wordEl.style.transform = ease >= 1 ? 'none' : `scale(${{sc}})`;
      }} else {{
        const op = 0.85 + 0.15 * ease;
        wordEl.style.opacity = ease >= 1 ? '1' : op.toFixed(3);
        const sc = (0.92 + 0.08 * ease).toFixed(3);
        wordEl.style.transform = ease >= 1 ? 'none' : `scale(${{sc}})`;
      }}
    }};
    window.__SF_ON_TICK(0);
  </script>
</body>
</html>
"""


def _build_base_plate_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    speech_duration_sec: float | None = None,
    enable_microlife: bool | None = None,
) -> str:
    if scene.layout_template == "section_card":
        return _build_section_card_html(episode, scene, cfg, colors)
    if scene.layout_template == "impact_text":
        return _build_impact_text_html(episode, scene, cfg, colors)
    if scene.layout_template == "rapid_word_flash":
        return _build_rapid_word_flash_html(episode, scene, cfg, colors)
    if scene.layout_template in STICKY_STRUCTURED_LAYOUTS:
        return build_sticky_layout_html(
            episode,
            scene,
            cfg,
            colors,
            speech_duration_sec=speech_duration_sec,
            enable_microlife=enable_microlife,
        )
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    theme = resolve_scene_theme(episode, scene, cfg)
    eff_microlife = theme.enable_microlife if enable_microlife is None else bool(enable_microlife)
    canvas_style = theme.canvas_style
    font_family = theme.font_family
    font_face_css = _build_font_face_css(cfg)
    stroke_w = tp.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed
    rough_js = _load_rough_stage_js(cfg)

    cast_specs = _resolve_scene_cast(episode, scene, cfg, colors)
    lead = cast_specs[0]
    trait_color = lead["trait_color"]
    pose = lead["pose"]
    layout_variant = resolve_layout_variant(scene, pose)
    stage_props = resolve_stage_props(episode, scene)
    primary_prop_id: str | None = stage_props["primary"]
    secondary_prop_id: str | None = stage_props["secondary"]
    eff_framing = (
        "waist_up"
        if (theme.open_canvas and scene.layout_template in WAIST_UP_LAYOUT_TEMPLATES)
        else None
    )
    slots = compute_stage_slots(
        w,
        h,
        layout_variant,
        rope_prop_id=primary_prop_id,
        character_count=len(cast_specs),
        framing=eff_framing,
    )
    char_slots = slots["character_slots"]

    is_thumb_mirror = layout_variant == "thumbnail_mirror" and not is_media_clean_white_opening(
        episode, scene, cfg
    )
    is_spotlight = layout_variant == "spotlight_card"
    is_clean_white = canvas_style == "clean_white"
    is_night = scene.motion_tier == "type_B" and not is_clean_white

    char_divs: list[str] = []
    for idx, member in enumerate(cast_specs):
        if idx >= len(char_slots):
            break
        rect = char_slots[idx]
        eff_flip = slots["char_flip_x"] if member["flip_x"] is None else bool(member["flip_x"])
        cls = "char-stage flipped" if eff_flip else "char-stage"
        on_dark = is_night or (is_thumb_mirror and (rect["x"] + rect["w"] * 0.5) < w * 0.44)
        on_dark_attr = 'data-on-dark="true" ' if on_dark else ""
        member_svg = _build_character_svg(
            cfg,
            member["pose"],
            member["expression"],
            member["trait_kind"],
            member["trait_color"],
            style=member["style"],
            shirt_color=member["shirt_color"],
            micro_emotions=member["micro_emotions"],
            char_index=idx,
            hair_style=member.get("hair_style"),
            accessory=member.get("accessory"),
            rig_v2=theme.open_canvas,
        )
        char_divs.append(
            f'<div class="{cls}" {on_dark_attr}data-character-index="{idx}" '
            f'data-character-id="{html.escape(member["character_id"])}" '
            f'data-character-style="{member["style"]}" '
            f'style="left: {rect["x"]}px; top: {rect["y"]}px; '
            f'width: {rect["w"]}px; height: {rect["h"]}px;">{member_svg}</div>'
        )
    characters_html = "".join(char_divs)

    primary_face = _resolve_prop_face_overlay(scene, primary_prop_id, "primary")
    secondary_face = _resolve_prop_face_overlay(scene, secondary_prop_id, "secondary")
    primary_prop_svg = (
        _load_prop_svg(
            cfg,
            primary_prop_id,
            _resolve_prop_label(scene, primary_prop_id),
            face_overlay=primary_face,
        )
        if primary_prop_id
        else ""
    )
    secondary_prop_svg = (
        _load_prop_svg(
            cfg,
            secondary_prop_id,
            _resolve_prop_label(scene, secondary_prop_id),
            face_overlay=secondary_face,
        )
        if secondary_prop_id
        else ""
    )

    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    ground_y = slots["ground_y"]
    card_rect = slots["prop_stage_card"]
    p1_rect = slots["prop_primary"]
    p2_rect = slots["prop_secondary"]
    surface_bg = colors["clean_white"] if is_clean_white else colors["bg"]

    if is_thumb_mirror:
        split_pct = 44
        bg_css = (
            f"linear-gradient(90deg, {colors['thumb_navy']} 0%, "
            f"{colors['thumb_navy']} {split_pct}%, "
            f"{surface_bg} {split_pct}%, {surface_bg} 100%)"
        )
        figure_line = colors["thumb_white"]
        ground_stroke = colors["accent"]
    elif is_night:
        bg_css = colors["night"]
        figure_line = colors["thumb_white"]
        ground_stroke = colors["accent"]
    else:
        bg_css = surface_bg
        figure_line = colors["ink"]
        ground_stroke = colors["ink"]

    root_vars = _css_root_vars(colors, trait_color)
    halo_color = colors["thumb_yellow"] if is_thumb_mirror else colors["accent"]
    halo_opacity = "0.28" if is_thumb_mirror else "0.18"
    if is_night:
        card_bg = colors["bg"]
        card_border = f"border: {stroke_w + 1}px solid {colors['accent']};"
        card_shadow = "box-shadow: none;"
    elif is_spotlight and not is_clean_white:
        card_bg = colors["thumb_white"]
        card_border = f"border: {stroke_w + 2}px solid {colors['ink']};"
        card_shadow = f"box-shadow: 0 12px 0 {colors['ink']};"
    else:
        card_bg = "transparent"
        card_border = "border: none;"
        card_shadow = "box-shadow: none;"

    full_halo_size = int(round(min(card_rect["w"], card_rect["h"]) * 0.88))
    full_halo_left = card_rect["x"] + (card_rect["w"] - full_halo_size) // 2
    full_halo_top = card_rect["y"] + (card_rect["h"] - full_halo_size) // 2

    center_halo_on_primary = (
        is_clean_white
        and layout_variant in _SINGLE_PROP_HALO_VARIANTS
        and primary_prop_id is not None
        and secondary_prop_id is None
    )
    if center_halo_on_primary:
        p1_cx = p1_rect["x"] + p1_rect["w"] * 0.5
        p1_cy = p1_rect["y"] + p1_rect["h"] * 0.5
        halo_size = int(round(max(p1_rect["w"], p1_rect["h"]) * 1.12))
        halo_left = int(round(p1_cx - halo_size * 0.5))
        halo_top = int(round(p1_cy - halo_size * 0.5))
        halo_mode = "primary_centered"
    else:
        halo_size = full_halo_size
        halo_left = full_halo_left
        halo_top = full_halo_top
        halo_mode = "stage_centered"

    eff_speech_dur = (
        speech_duration_sec
        if speech_duration_sec is not None
        else (scene.duration_sec if scene.narration.strip() else 0.0)
    )
    speech_end_ms = max(0.0, float(eff_speech_dur) * 1000.0)

    grain_html = "" if is_clean_white else '<div class="paper-grain"></div>'
    ground_css = (
        "svg.stage-ground { position: absolute; inset: 0; pointer-events: none; }"
        if theme.show_ground_line
        else ""
    )
    ground_html = (
        f'<svg class="stage-ground" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
        f'    <path id="ground-path" fill="none" stroke="{ground_stroke}"\n'
        f'          stroke-width="{stroke_w + 1}" stroke-linecap="round" opacity="0.55" />\n'
        f'    <path id="ground-path-2" fill="none" stroke="{ground_stroke}"\n'
        f'          stroke-width="{stroke_w}" stroke-linecap="round" opacity="0.32" />\n'
        f"  </svg>"
        if theme.show_ground_line
        else ""
    )
    ground_js = (
        f"const pts = [[{safe_x}, {ground_y}], [{int(w * 0.35)}, {ground_y - 3}],\n"
        f"                 [{int(w * 0.68)}, {ground_y + 2}], [{w - safe_x}, {ground_y}]];\n"
        f"    const [d1, d2] = window.StoryRough.roughDoublePaths(\n"
        f"      pts, {seed}, {sl.rough_roughness}, {sl.rough_bowing}\n"
        f"    );\n"
        f"    document.getElementById('ground-path').setAttribute('d', d1);\n"
        f"    document.getElementById('ground-path-2').setAttribute('d', d2);"
        if theme.show_ground_line
        else ""
    )
    prop_card_css = (
        f".prop-stage-card {{\n"
        f"    position: absolute;\n"
        f'    left: {card_rect["x"]}px; top: {card_rect["y"]}px;\n'
        f'    width: {card_rect["w"]}px; height: {card_rect["h"]}px;\n'
        f"    border-radius: 36px;\n"
        f"    background: {card_bg};\n"
        f"    {card_border}\n"
        f"    {card_shadow}\n"
        f"    z-index: 0;\n"
        f"  }}"
        if theme.show_prop_card
        else ""
    )
    prop_card_html = '<div class="prop-stage-card"></div>' if theme.show_prop_card else ""
    focal_halo_css = (
        f".focal-halo {{\n"
        f"    position: absolute;\n"
        f"    left: {halo_left}px; top: {halo_top}px;\n"
        f"    width: {halo_size}px; height: {halo_size}px;\n"
        f"    border-radius: 50%; background: {halo_color}; opacity: {halo_opacity};\n"
        f"    z-index: 1;\n"
        f"  }}"
        if theme.show_focal_halo
        else ""
    )
    focal_halo_html = (
        f'<div id="focal-halo" class="focal-halo" data-halo-mode="{halo_mode}"></div>'
        if theme.show_focal_halo
        else ""
    )
    primary_html = (
        f'<div class="prop-primary">{primary_prop_svg}</div>' if primary_prop_svg else ""
    )
    secondary_html = (
        f'<div class="prop-secondary">{secondary_prop_svg}</div>' if secondary_prop_svg else ""
    )

    rope_svg_html = ""
    if pose == "bracing_pull" and layout_variant != "multi_character":
        ra = slots["rope_anchor"]
        rope_d = (
            f"M {ra['x0']} {ra['y0']} L {ra['x1']} {ra['y1']} "
            f"Q {ra['cx']} {ra['cy']} {ra['x2']} {ra['y2']}"
        )
        rope_fist_fill = "var(--figure-line)" if lead["style"] == "bobble" else "var(--white)"
        fists = "".join(
            f'<circle class="rope-grip" cx="{gx}" cy="{gy}" r="{ra["hand_r"]}" '
            f'fill="{rope_fist_fill}" stroke="var(--figure-line)" '
            f'stroke-width="{ra["hand_stroke"]}" />'
            for gx, gy in ((ra["x0"], ra["y0"]), (ra["x1"], ra["y1"]))
        )
        rope_svg_html = (
            f'<svg class="stage-rope" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'data-rope-prop="{ra["prop_id"]}">'
            f'<path id="pull-rope-outline" d="{rope_d}" fill="none" stroke="{colors["ink"]}" '
            f'stroke-width="{stroke_w + 9}" stroke-linecap="round" stroke-linejoin="round" '
            f'opacity="0.88" />'
            f'<path id="pull-rope-core" d="{rope_d}" fill="none" stroke="{colors["accent"]}" '
            f'stroke-width="{stroke_w + 4}" stroke-dasharray="14 8" stroke-linecap="round" '
            f'stroke-linejoin="round" />'
            f'<circle id="pull-rope-knot" cx="{ra["x2"]}" cy="{ra["y2"]}" r="9" '
            f'fill="{colors["accent"]}" stroke="{colors["ink"]}" stroke-width="4" />'
            f"{fists}"
            f"</svg>"
        )

    end_screen_note = (
        f'data-end-screen-safe="true" data-end-screen-x="{slots["end_screen_zone"]["x"]}"'
        if slots["end_screen_zone"]
        else ""
    )

    base_lock_css = f"\n{_STATIC_CAMERA_LOCK_CSS}" if theme.static_camera_lock else ""
    base_body_attrs = ""
    if theme.open_canvas:
        base_body_attrs += ' data-open-canvas="true"'
    if theme.static_camera_lock:
        base_body_attrs += ' data-camera-lock="static"'
    if eff_framing == "waist_up":
        base_body_attrs += ' data-framing="waist_up"'
        base_lock_css += (
            '\n  body[data-framing="waist_up"] {\n'
            "    overflow: hidden;\n"
            "  }\n"
            '  body[data-framing="waist_up"] .char-stage {\n'
            "    transform-origin: center bottom;\n"
            "  }"
        )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  {font_face_css}
  :root {{
    {root_vars}
    --figure-line: {figure_line};
  }}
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
  {ground_css}
  svg.stage-rope {{
    position: absolute; inset: 0; pointer-events: none; z-index: 3;
  }}
  {prop_card_css}
  {focal_halo_css}
  .char-stage {{
    position: absolute;
    display: flex; align-items: flex-end; justify-content: center;
    z-index: 2;
  }}
  .char-stage[data-on-dark="true"] {{
    --bobble-dark-rim: var(--white);
    --bobble-head-stroke: var(--ink);
  }}
  .char-stage[data-on-dark="true"] svg.sf-bobble-character {{
    filter: drop-shadow(0 0 10px rgba(255, 255, 255, 0.30));
  }}
  .char-stage.flipped svg {{ transform: scaleX(-1); }}
  .char-stage.flipped svg text {{
    transform-box: fill-box;
    transform-origin: center;
    transform: scaleX(-1);
  }}
  .prop-primary, .prop-secondary {{
    position: absolute; z-index: 2;
    display: flex; align-items: center; justify-content: center;
  }}
  .prop-primary {{
    left: {p1_rect["x"]}px; top: {p1_rect["y"]}px;
    width: {p1_rect["w"]}px; height: {p1_rect["h"]}px;
  }}
  .prop-secondary {{
    left: {p2_rect["x"]}px; top: {p2_rect["y"]}px;
    width: {p2_rect["w"]}px; height: {p2_rect["h"]}px;
  }}{base_lock_css}
</style>
</head>
<body data-layout-variant="{layout_variant}" data-canvas-style="{canvas_style}"
  {end_screen_note}{base_body_attrs}>
  {grain_html}
  {ground_html}
  {prop_card_html}
  {focal_halo_html}
  {characters_html}
  {primary_html}
  {secondary_html}
  {rope_svg_html}
  <script>
    {rough_js}
    {_build_bobble_microlife_js(speech_end_ms, enabled=eff_microlife)}
    {ground_js}

    window.__SF_ON_TICK = (ms) => {{
      {
        "if (typeof window.__SF_APPLY_BOBBLE_MICROLIFE === 'function') {"
        " window.__SF_APPLY_BOBBLE_MICROLIFE(ms); }"
        if eff_microlife
        else ""
    }
    }};
    window.__SF_ON_TICK(0);
  </script>
</body>
</html>
"""


def _resolve_speech_note_color(
    tone: str,
    is_night: bool,
    is_thumb_mirror: bool,
    rect: dict[str, int],
    w: int,
    colors: dict[str, str],
) -> str:
    on_dark = is_night or (is_thumb_mirror and (rect["x"] + rect["w"] * 0.5) < w * 0.44)
    if on_dark:
        return colors["thumb_white"]
    return {
        "warning": colors["speech_note_warning"],
        "positive": colors["speech_note_positive"],
        "primary": colors["cobalt"],
        "ink": colors["speech_note_ink"],
    }.get(tone, colors["speech_note_ink"])


def _build_overlay_html(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    layer_offsets_sec: list[float] | None = None,
    duration_sec: float | None = None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool | None = None,
    word_timestamps: Sequence[WordTimestamp] | None = None,
    scene_start_sec: float = 0.0,
) -> str:
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    theme = resolve_scene_theme(episode, scene, cfg)
    eff_microlife = theme.enable_microlife if enable_microlife is None else bool(enable_microlife)
    is_sticker_board = episode.visual_preset in STICKER_BOARD_PRESETS
    prop_in_ms = 100.0 if is_sticker_board else 380.0
    stamp_in_ms = 100.0 if is_sticker_board else 220.0
    note_in_ms = 100.0 if is_sticker_board else 240.0
    icon_in_ms = 100.0 if is_sticker_board else 340.0
    arrow_in_ms = 120.0 if is_sticker_board else 420.0
    wbw_in_ms = 100.0 if is_sticker_board else 180.0
    callout_pulse_ms = 110.0 if is_sticker_board else 320.0
    canvas_style = theme.canvas_style
    font_family = theme.font_family
    rounded_font = _format_css_font_family(tp.rounded_font)
    font_face_css = _build_font_face_css(cfg)
    callout_weight = tp.callout_weight
    stroke_w = tp.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed
    max_words = cfg.voice_profile.subtitles.kinetic_callout_max_words
    rough_js = _load_rough_stage_js(cfg)

    cast_specs = _resolve_scene_cast(episode, scene, cfg, colors)
    lead = cast_specs[0]
    trait_kind = lead["trait_kind"]
    trait_color = lead["trait_color"]
    root_vars = _css_root_vars(colors, trait_color)
    stage_props = resolve_stage_props(episode, scene)
    scene_props = stage_props["scene_props"]
    pose = lead["pose"]
    layout_variant = resolve_layout_variant(scene, pose)
    eff_framing = (
        "waist_up"
        if (theme.open_canvas and scene.layout_template in WAIST_UP_LAYOUT_TEMPLATES)
        else None
    )
    slots = compute_stage_slots(
        w,
        h,
        layout_variant,
        rope_prop_id=stage_props["primary"],
        character_count=len(cast_specs),
        framing=eff_framing,
    )
    char_rect = slots["character_slots"][0]
    p2_rect = slots["prop_secondary"]
    ground_y = slots["ground_y"]
    is_thumb_mirror = layout_variant == "thumbnail_mirror" and not is_media_clean_white_opening(
        episode, scene, cfg
    )
    is_clean_white = canvas_style == "clean_white"
    is_night = scene.motion_tier == "type_B" and not is_clean_white
    arrow_anchor_map = slots["arrow_anchors"]
    arrow_anchor_keys = tuple(arrow_anchor_map.keys())
    has_secondary_prop = bool(stage_props["has_secondary"])
    eligible_routes = (
        arrow_anchor_keys
        if has_secondary_prop
        else tuple(k for k in arrow_anchor_keys if "prop_secondary" not in k)
    )
    callout_band_justify = "flex-start" if slots["callout_band_side"] == "left" else "flex-end"

    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))
    callout_band_right = (
        (w - slots["end_screen_zone"]["x"] + 16) if slots["end_screen_zone"] else safe_x
    )

    surface_bg = colors["clean_white"] if is_clean_white else colors["bg"]
    swap_bg = colors["thumb_navy"] if is_thumb_mirror else surface_bg
    swap_figure_line = colors["thumb_white"] if is_thumb_mirror else colors["ink"]
    swap_ground_stroke = colors["accent"] if is_thumb_mirror else colors["ink"]
    swap_on_dark = is_night or (
        is_thumb_mirror and (char_rect["x"] + char_rect["w"] * 0.5) < w * 0.44
    )
    swap_on_dark_attr = 'data-on-dark="true" ' if swap_on_dark else ""
    swap_grain_html = "" if is_clean_white else '<div class="ov-char-grain"></div>'
    ground_pts = [
        [safe_x, ground_y],
        [int(w * 0.35), ground_y - 3],
        [int(w * 0.68), ground_y + 2],
        [w - safe_x, ground_y],
    ]
    ov_ground_css = (
        "svg.ov-char-ground { position: absolute; inset: 0; pointer-events: none; }"
        if theme.show_ground_line
        else ""
    )
    ov_ground_js = (
        f"const GROUND_PTS = {json.dumps(ground_pts)};\n"
        f"    const [swapGroundD1, swapGroundD2] = window.StoryRough.roughDoublePaths(\n"
        f"      GROUND_PTS, {seed}, {sl.rough_roughness}, {sl.rough_bowing}\n"
        f"    );\n"
        f"    for (const gp1 of document.querySelectorAll('.ov-ground-path-1')) {{\n"
        f"      gp1.setAttribute('d', swapGroundD1);\n"
        f"    }}\n"
        f"    for (const gp2 of document.querySelectorAll('.ov-ground-path-2')) {{\n"
        f"      gp2.setAttribute('d', swapGroundD2);\n"
        f"    }}"
        if theme.show_ground_line
        else ""
    )
    ov_sec_halo_css = (
        ".ov-secondary-halo {\n"
        "    position: absolute;\n"
        "    border-radius: 50%;\n"
        "    background: var(--accent);\n"
        "    opacity: 0;\n"
        "    pointer-events: none;\n"
        "    z-index: 1;\n"
        "  }"
        if theme.show_focal_halo
        else ""
    )

    def _exit_ms(exit_sec: float | None, start_ms: float) -> float | None:
        if exit_sec is None:
            return None
        return round(max(start_ms, float(exit_sec) * 1000.0), 2)

    events_spec: list[dict[str, Any]] = []
    prop_svgs_html: list[str] = []
    char_swaps_html: list[str] = []
    stat_badges_html: list[str] = []
    stamps_html: list[str] = []
    speech_notes_html: list[str] = []
    arrow_specs: list[dict[str, Any]] = []
    assigned_pose_callouts: set[str] = set()

    for idx, ev in enumerate(scene.incremental_layers):
        eff_sec = (
            layer_offsets_sec[idx]
            if layer_offsets_sec is not None and idx < len(layer_offsets_sec)
            else ev.offset_sec
        )
        eff_ms = max(0.0, eff_sec * 1000.0)
        ev_exit_ms = _exit_ms(ev.exit_offset_sec, eff_ms)
        label_txt = _resolve_layer_label(ev, idx, scene, max_words)

        if ev.layer_type == "prop_add":
            pid = _resolve_layer_prop(ev, scene_props)
            dom_id = f"ov-prop-{idx}"
            prop_label = _resolve_prop_label(scene, pid, ev)
            prop_face = _resolve_prop_face_overlay(scene, pid, "secondary", ev)
            prop_svgs_html.append(
                f'<div id="{dom_id}" class="ov-prop">'
                f"{_load_prop_svg(cfg, pid, prop_label, face_overlay=prop_face)}</div>"
            )
            events_spec.append(
                {
                    "id": dom_id,
                    "kind": "prop_add",
                    "offset_ms": eff_ms,
                    "exit_ms": ev_exit_ms,
                    "label": "",
                }
            )
        elif ev.layer_type == "stamp":
            stamp_id = ev.stamp_id if ev.stamp_id in VALID_STAMPS else "check"
            slot_name = ev.target_slot if ev.target_slot in VALID_NOTE_SLOTS else "prop_primary"
            s_rect = compute_stamp_rect(w, h, slots, slot_name, safe_x, safe_y)
            dom_id = f"ov-stamp-{idx}"
            stamps_html.append(
                f'<div id="{dom_id}" class="ov-stamp" data-stamp-id="{stamp_id}" '
                f'data-target-slot="{slot_name}" '
                f'style="left: {s_rect["x"]}px; top: {s_rect["y"]}px; '
                f'width: {s_rect["w"]}px; height: {s_rect["h"]}px;">'
                f"{_load_stamp_svg(cfg, stamp_id)}</div>"
            )
            events_spec.append(
                {
                    "id": dom_id,
                    "kind": "stamp",
                    "offset_ms": eff_ms,
                    "exit_ms": ev_exit_ms,
                    "label": "",
                }
            )
        elif ev.layer_type == "speech_note":
            note_text = ev.label.strip() if ev.label and ev.label.strip() else ""
            if note_text:
                slot_name = ev.target_slot if ev.target_slot in VALID_NOTE_SLOTS else "character"
                n_rect = compute_speech_note_rect(w, h, slots, slot_name, safe_x, safe_y)
                dom_id = f"ov-note-{idx}"
                note_color = _resolve_speech_note_color(
                    "ink", is_night, is_thumb_mirror, n_rect, w, colors
                )
                speech_notes_html.append(
                    f'<div id="{dom_id}" class="speech-note" '
                    f'data-target-slot="{slot_name}" '
                    f'style="left: {n_rect["x"]}px; top: {n_rect["y"]}px; '
                    f'width: {n_rect["w"]}px; height: {n_rect["h"]}px; '
                    f'color: {note_color};">{html.escape(note_text)}</div>'
                )
                events_spec.append(
                    {
                        "id": dom_id,
                        "kind": "speech_note",
                        "slot": slot_name,
                        "offset_ms": eff_ms,
                        "exit_ms": ev_exit_ms,
                        "label": note_text,
                    }
                )
        elif ev.layer_type == "icon":
            pid = _resolve_layer_prop(ev, ["warning_stamp"])
            dom_id = f"ov-stat-{idx}"
            badge_label = html.escape(label_txt) if label_txt else ""
            text_span = f'<span class="stat-label">{badge_label}</span>' if badge_label else ""
            stat_badges_html.append(
                f'<div id="{dom_id}" class="ov-stat">'
                f'<div class="stat-icon">{_load_prop_svg(cfg, pid)}</div>'
                f"{text_span}</div>"
            )
            events_spec.append(
                {
                    "id": dom_id,
                    "kind": "icon",
                    "offset_ms": eff_ms,
                    "exit_ms": ev_exit_ms,
                    "label": label_txt,
                }
            )
        elif ev.layer_type == "arrow_rough":
            dom_id = f"ov-arrow-{idx}"
            route_key = eligible_routes[(scene.scene_number + idx) % len(eligible_routes)]
            route = arrow_anchor_map[route_key]
            arrow_seed = seed + scene.scene_number * 17 + idx
            arrow_specs.append(
                {
                    "id": dom_id,
                    "route": route_key,
                    "seed": arrow_seed,
                    "x1": route["x1"],
                    "y1": route["y1"],
                    "cx": route["cx"],
                    "cy": route["cy"],
                    "x2": route["x2"],
                    "y2": route["y2"],
                }
            )
            events_spec.append(
                {
                    "id": dom_id,
                    "kind": "arrow_rough",
                    "offset_ms": eff_ms,
                    "exit_ms": ev_exit_ms,
                    "label": "",
                }
            )
        elif ev.layer_type == "pose_expression_change":
            if ev.label and ev.label.strip():
                pose_label = _clamp_callout_words(ev.label, max_words)
            else:
                pose_label = _resolve_unused_scene_callout(scene, max_words, assigned_pose_callouts)
            if pose_label:
                assigned_pose_callouts.add(pose_label)

            if pose_swap_feasible(scene, ev):
                target = _resolve_pose_change_target(scene, ev)
                assert target is not None
                target_pose, target_expr = target
                dom_id = f"ov-char-{idx}"
                swap_class = "ov-char-swap flipped" if slots["char_flip_x"] else "ov-char-swap"
                swap_svg = _build_character_svg(
                    cfg,
                    target_pose,
                    target_expr,
                    trait_kind,
                    trait_color,
                    style=lead["style"],
                    shirt_color=lead["shirt_color"],
                    micro_emotions=lead["micro_emotions"],
                    char_index=0,
                    hair_style=lead.get("hair_style"),
                    accessory=lead.get("accessory"),
                )
                cx, cy, cw, ch = (
                    char_rect["x"],
                    char_rect["y"],
                    char_rect["w"],
                    char_rect["h"],
                )
                swap_ground_html = (
                    f'<svg class="ov-char-ground" width="{cw}" height="{ch}" '
                    f'viewBox="{cx} {cy} {cw} {ch}">'
                    f'<path class="ov-ground-path-1" fill="none" stroke="{swap_ground_stroke}" '
                    f'stroke-width="{stroke_w + 1}" stroke-linecap="round" opacity="0.55" />'
                    f'<path class="ov-ground-path-2" fill="none" stroke="{swap_ground_stroke}" '
                    f'stroke-width="{stroke_w}" stroke-linecap="round" opacity="0.32" />'
                    f"</svg>"
                    if theme.show_ground_line
                    else ""
                )
                char_swaps_html.append(
                    f'<div id="{dom_id}" class="{swap_class}" {swap_on_dark_attr}'
                    f'data-target-pose="{target_pose}" data-target-expression="{target_expr}">'
                    f"{swap_grain_html}"
                    f"{swap_ground_html}"
                    f"{swap_svg}</div>"
                )
                events_spec.append(
                    {
                        "id": dom_id,
                        "kind": "pose_swap",
                        "offset_ms": eff_ms,
                        "exit_ms": ev_exit_ms,
                        "label": pose_label,
                    }
                )
            else:
                events_spec.append(
                    {
                        "id": "callout-banner",
                        "kind": "pose_beat",
                        "offset_ms": eff_ms,
                        "exit_ms": ev_exit_ms,
                        "label": pose_label,
                    }
                )
        else:
            events_spec.append(
                {
                    "id": "callout-banner",
                    "kind": "kinetic_callout",
                    "offset_ms": eff_ms,
                    "exit_ms": ev_exit_ms,
                    "label": label_txt,
                }
            )

    for n_idx, note in enumerate(scene.speech_notes):
        note_text = note.text.strip()
        if not note_text:
            continue
        slot_name = note.target_slot if note.target_slot in VALID_NOTE_SLOTS else "character"
        tone = note.tone if note.tone in VALID_NOTE_TONES else "ink"
        n_rect = compute_speech_note_rect(w, h, slots, slot_name, safe_x, safe_y)
        dom_id = f"ov-snote-{n_idx}"
        note_color = _resolve_speech_note_color(
            tone, is_night, is_thumb_mirror, n_rect, w, colors
        )
        n_off_ms = max(0.0, note.offset_sec * 1000.0)
        speech_notes_html.append(
            f'<div id="{dom_id}" class="speech-note" '
            f'data-target-slot="{slot_name}" '
            f'style="left: {n_rect["x"]}px; top: {n_rect["y"]}px; '
            f'width: {n_rect["w"]}px; height: {n_rect["h"]}px; '
            f'color: {note_color};">{html.escape(note_text)}</div>'
        )
        events_spec.append(
            {
                "id": dom_id,
                "kind": "speech_note",
                "slot": slot_name,
                "offset_ms": n_off_ms,
                "exit_ms": _exit_ms(note.exit_offset_sec, n_off_ms),
                "label": note_text,
            }
        )

    stat_badges_markup = "".join(stat_badges_html)
    if theme.show_callout_pill:
        initial_raw = (
            _clamp_callout_words(scene.kinetic_callouts[0], max_words)
            if scene.kinetic_callouts
            else ""
        )
        base_prop_labels = {
            lbl.strip().upper()
            for pid in (stage_props["primary"], stage_props["secondary"])
            if pid and (lbl := _resolve_prop_label(scene, pid))
        }
        for ev in scene.incremental_layers:
            if ev.layer_type == "prop_add":
                add_pid = ev.prop_id or _resolve_layer_prop(ev, stage_props["scene_props"])
                lbl = _resolve_prop_label(scene, add_pid, ev)
                if lbl:
                    base_prop_labels.add(lbl.strip().upper())
        if initial_raw and initial_raw.strip().upper() in base_prop_labels:
            initial_raw = ""
        initial_callout = html.escape(initial_raw)
        icon_labels = {e["label"] for e in events_spec if e["kind"] == "icon" and e["label"]}
        distinct_kinetic = any(
            e["kind"] in {"kinetic_callout", "pose_swap"}
            and e["label"]
            and e["label"] != initial_raw
            for e in events_spec
        )
        has_pose_beat = any(e["kind"] == "pose_beat" for e in events_spec)
        has_callout = (
            (bool(initial_raw) and (initial_raw not in icon_labels))
            or distinct_kinetic
            or has_pose_beat
        )
        callout_display = "flex" if has_callout else "none"
        callout_pill_html = f'<div id="callout-banner" class="callout-pill">{initial_callout}</div>'
        callout_band_inner = (
            f"{callout_pill_html}{stat_badges_markup}"
            if slots["callout_band_side"] == "left"
            else f"{stat_badges_markup}{callout_pill_html}"
        )
    else:
        initial_raw = ""
        has_callout = False
        callout_display = "none"
        callout_pill_html = ""
        callout_band_inner = stat_badges_markup
    callout_band_html = (
        f'<div class="top-callout-band">{callout_band_inner}</div>'
        if callout_band_inner
        else ""
    )

    arrow_paths_markup = "".join(
        f'<path id="{a["id"]}-shaft" fill="none" stroke="var(--warning)" '
        f'stroke-width="{stroke_w + 4}" stroke-linecap="round" '
        f'data-arrow-seed="{a["seed"]}" data-arrow-route="{a["route"]}" />'
        f'<path id="{a["id"]}-head" fill="none" stroke="var(--warning)" '
        f'stroke-width="{stroke_w + 4}" stroke-linecap="round" stroke-linejoin="round" />'
        for a in arrow_specs
    )

    eff_speech_dur = (
        speech_duration_sec
        if speech_duration_sec is not None
        else (scene.duration_sec if scene.narration.strip() else 0.0)
    )
    speech_end_ms = max(0.0, float(eff_speech_dur) * 1000.0)

    microlife_overlays_html: list[str] = []
    if eff_microlife and scene.motion_tier != "type_B":
        char_slots = slots["character_slots"]
        for c_idx, member in enumerate(cast_specs):
            if member["style"] != "bobble":
                continue
            rect = char_slots[c_idx]
            eff_flip = slots["char_flip_x"] if member["flip_x"] is None else bool(member["flip_x"])
            ml_cls = "ov-char-microlife flipped" if eff_flip else "ov-char-microlife"
            ml_svg = _build_bobble_microlife_overlay_svg(
                cfg,
                member["pose"],
                member["expression"],
                member["trait_kind"],
                member["trait_color"],
                member["micro_emotions"],
                char_index=c_idx,
                clip_suffix=f"s{scene.scene_number}",
            )
            microlife_overlays_html.append(
                f'<div id="ov-microlife-{c_idx}" class="{ml_cls}" '
                f'style="left: {rect["x"]}px; top: {rect["y"]}px; '
                f'width: {rect["w"]}px; height: {rect["h"]}px;">{ml_svg}</div>'
            )

    secondary_halo_html = ""
    if (
        theme.show_focal_halo
        and is_clean_white
        and layout_variant in _SINGLE_PROP_HALO_VARIANTS
        and stage_props["primary"]
        and not stage_props["secondary"]
        and stage_props["prop_add_ids"]
    ):
        sec_halo_size = int(round(max(p2_rect["w"], p2_rect["h"]) * 1.12))
        sec_halo_left = int(round(p2_rect["x"] + p2_rect["w"] * 0.5 - sec_halo_size * 0.5))
        sec_halo_top = int(round(p2_rect["y"] + p2_rect["h"] * 0.5 - sec_halo_size * 0.5))
        secondary_halo_html = (
            f'<div id="ov-secondary-halo" class="ov-secondary-halo" '
            f'style="left: {sec_halo_left}px; top: {sec_halo_top}px; '
            f'width: {sec_halo_size}px; height: {sec_halo_size}px;"></div>'
        )

    wbw_title_html = ""
    wbw_beats: list[dict[str, Any]] = []
    if scene.word_by_word_title is not None:
        wbw_spec = scene.word_by_word_title
        wbw_beats = _resolve_word_by_word_title_beats(
            scene,
            wbw_spec,
            duration_sec=duration_sec,
            word_timestamps=word_timestamps,
            scene_start_sec=scene_start_sec,
        )
        if wbw_beats:
            wbw_rect = compute_word_by_word_title_rect(
                w,
                h,
                slots,
                safe_x,
                safe_y,
                has_callout_band=has_callout or bool(stat_badges_html),
            )
            wbw_color = _resolve_speech_note_color(
                wbw_spec.tone, is_night, is_thumb_mirror, wbw_rect, w, colors
            )
            wbw_justify = {
                "left": "flex-start",
                "right": "flex-end",
            }.get(wbw_spec.align, "center")
            wbw_spans = "".join(
                f'<span class="wbw-word{" wbw-highlight" if b["is_highlight"] else ""}" '
                f'data-wbw-index="{b["index"]}">{html.escape(b["word"])}</span>'
                for b in wbw_beats
            )
            wbw_title_html = (
                f'<div id="wbw-title" class="wbw-title" '
                f'data-wbw-bounds="{wbw_rect["x"]},{wbw_rect["y"]},'
                f'{wbw_rect["x"] + wbw_rect["w"]},{wbw_rect["y"] + wbw_rect["h"]}" '
                f'style="left: {wbw_rect["x"]}px; top: {wbw_rect["y"]}px; '
                f'width: {wbw_rect["w"]}px; height: {wbw_rect["h"]}px; '
                f'justify-content: {wbw_justify}; color: {wbw_color};">'
                f"{wbw_spans}</div>"
            )

    overlay_refit_js = build_post_font_refit_js(
        "refitOverlayText",
        "    if (calloutEl && calloutEl.textContent.trim()) {\n"
        f"      window.StoryRough.shrinkToFit(calloutEl, {tp.callout_size_px}, 22);\n"
        "    }\n"
        "    if (wbwEl && wbwEl.textContent.trim()) {\n"
        "      window.StoryRough.shrinkToFit(wbwEl, 46, 24);\n"
        "    }\n"
        "    for (const statEl of document.querySelectorAll('.stat-label')) {\n"
        "      if (statEl.textContent.trim()) {\n"
        f"        window.StoryRough.shrinkToFit(statEl, {int(tp.callout_size_px * 0.85)}, 18);\n"
        "      }\n"
        "    }\n"
        "    for (const noteEl of document.querySelectorAll('.speech-note')) {\n"
        "      if (noteEl.textContent.trim()) {\n"
        "        window.StoryRough.shrinkToFit(noteEl, 34, 20);\n"
        "      }\n"
        "    }",
    )

    ov_v2_css = ""
    ov_body_attrs = ""
    floating_narration_html = ""
    if theme.open_canvas:
        ov_body_attrs += ' data-open-canvas="true"'
        if eff_framing == "waist_up":
            ov_body_attrs += ' data-framing="waist_up"'
        ov_v2_css += (
            '\n  body[data-open-canvas="true"] .callout-pill,\n'
            '  body[data-open-canvas="true"] .callout-pill.beat-emphasis {\n'
            "    background: transparent;\n"
            "    border: none;\n"
            "    border-radius: 0;\n"
            "    box-shadow: none;\n"
            "    padding: 4px 8px;\n"
            "  }\n"
            '  body[data-open-canvas="true"] .comic-reaction {\n'
            "    position: absolute;\n"
            "    display: flex; align-items: center; justify-content: center; gap: 6px;\n"
            "    background: transparent;\n"
            "    border: none;\n"
            "    border-radius: 0;\n"
            "    box-shadow: none;\n"
            "    pointer-events: none;\n"
            "    z-index: 5;\n"
            "  }\n"
            "  .comic-reaction-icon { width: 44px; height: 44px; flex: 0 0 auto; }\n"
            "  .comic-reaction-text {\n"
            f"    font-family: {rounded_font};\n"
            "    font-size: 30px; font-weight: 800; font-style: italic;\n"
            "    line-height: 1.05; color: var(--ink);\n"
            "  }\n"
            "  .floating-narration {\n"
            "    position: absolute;\n"
            f"    left: {safe_x}px; right: {safe_x}px; top: {safe_y}px;\n"
            f"    max-height: {int(h * 0.14)}px;\n"
            "    display: flex; align-items: center; justify-content: center;\n"
            "    text-align: center;\n"
            "    background: transparent;\n"
            "    border: none;\n"
            "    border-radius: 0;\n"
            "    box-shadow: none;\n"
            "    padding: 4px 16px;\n"
            f"    font-family: {rounded_font};\n"
            "    font-size: 38px; font-weight: 700; line-height: 1.18;\n"
            "    color: var(--ink);\n"
            "    overflow: hidden;\n"
            "    pointer-events: none;\n"
            "    z-index: 4;\n"
            "  }"
        )
        wbw_text = (
            " ".join(scene.word_by_word_title.text.strip().split())
            if (scene.word_by_word_title is not None and scene.word_by_word_title.text.strip())
            else ""
        )
        if not callout_band_html:
            floating_narration_html = (
                '<div id="floating-narration" class="floating-narration" '
                f'data-band="above-head">{html.escape(wbw_text)}</div>'
            )
    if theme.static_camera_lock:
        ov_body_attrs += ' data-camera-lock="static"'
        ov_v2_css += f"\n{_STATIC_CAMERA_LOCK_CSS}"

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  {font_face_css}
  :root {{ {root_vars} }}
  * {{ box-sizing: border-box; }}
  html, body {{
    background: transparent !important;
    margin: 0; padding: 0; width: {w}px; height: {h}px; overflow: hidden;
    font-family: {font_family};
  }}
  svg.rough-overlay {{ position: absolute; inset: 0; pointer-events: none; z-index: 2; }}
  .top-callout-band {{
    position: absolute; left: {safe_x}px; right: {callout_band_right}px; top: {safe_y}px;
    height: {int(h * 0.14)}px;
    display: flex; align-items: center; justify-content: {callout_band_justify};
    gap: {int(w * 0.02)}px;
    z-index: 3;
  }}
  .callout-pill {{
    display: {callout_display}; align-items: center; justify-content: center;
    max-width: {int(w * 0.42)}px; max-height: {int(h * 0.12)}px;
    padding: 14px 28px; border-radius: 18px;
    background: var(--highlight); color: var(--ink);
    border: {stroke_w + 1}px solid var(--ink);
    font-size: {tp.callout_size_px}px; font-weight: {callout_weight};
    letter-spacing: 0.02em; text-transform: uppercase;
    box-shadow: 0 8px 0 var(--ink);
    opacity: 0; transform: translateY(-10px);
    overflow: hidden; white-space: nowrap;
  }}
  .callout-pill.beat-emphasis {{
    border-color: var(--warning);
    box-shadow: 0 8px 0 var(--warning);
  }}
  .ov-stat {{
    display: flex; align-items: center; gap: 14px;
    padding: 12px 24px; border-radius: 18px;
    background: var(--white); color: var(--ink);
    border: {stroke_w + 1}px solid var(--ink);
    box-shadow: 0 8px 0 var(--ink);
    max-width: {int(w * 0.34)}px; max-height: {int(h * 0.12)}px;
    opacity: 0; transform: translateY(10px);
  }}
  .stat-icon {{ width: {int(h * 0.065)}px; height: {int(h * 0.065)}px; flex-shrink: 0; }}
  .stat-label {{
    font-size: {int(tp.callout_size_px * 0.85)}px; font-weight: {callout_weight};
    text-transform: uppercase; white-space: nowrap; overflow: hidden;
  }}
  .ov-char-swap {{
    --figure-line: {swap_figure_line};
    position: absolute;
    left: {char_rect["x"]}px; top: {char_rect["y"]}px;
    width: {char_rect["w"]}px; height: {char_rect["h"]}px;
    background: {swap_bg};
    display: flex; align-items: flex-end; justify-content: center;
    opacity: 0; pointer-events: none; overflow: hidden;
    z-index: 1;
  }}
  .ov-char-swap[data-on-dark="true"] {{
    --bobble-dark-rim: var(--white);
    --bobble-head-stroke: var(--ink);
  }}
  .ov-char-swap[data-on-dark="true"] svg.sf-bobble-character {{
    filter: drop-shadow(0 0 10px rgba(255, 255, 255, 0.30));
  }}
  .ov-char-grain {{
    position: absolute; inset: 0; pointer-events: none;
    background-image: radial-gradient(rgba(0, 0, 0, 0.03) 1px, transparent 1px);
    background-size: 28px 28px;
    background-position: -{char_rect["x"]}px -{char_rect["y"]}px;
  }}
  {ov_ground_css}
  {ov_sec_halo_css}
  .ov-char-swap svg.sf-character {{ position: relative; z-index: 1; }}
  .ov-char-swap.flipped svg.sf-character {{ transform: scaleX(-1); }}
  .ov-char-swap.flipped svg.sf-character text {{
    transform-box: fill-box;
    transform-origin: center;
    transform: scaleX(-1);
  }}
  .ov-prop-stage {{
    position: absolute;
    left: {p2_rect["x"]}px; top: {p2_rect["y"]}px;
    width: {p2_rect["w"]}px; height: {p2_rect["h"]}px;
    pointer-events: none;
    z-index: 2;
  }}
  .ov-prop {{
    position: absolute; inset: 0; opacity: 0; transform: translateY(-28px) scale(0.92);
    display: flex; align-items: center; justify-content: center;
  }}
  .ov-stamp {{
    position: absolute;
    display: flex; align-items: center; justify-content: center;
    opacity: 0; transform: scale(0.65);
    pointer-events: none;
    z-index: 4;
  }}
  .speech-note {{
    position: absolute;
    display: flex; flex-direction: column;
    align-items: center; justify-content: flex-end;
    text-align: center;
    padding: 6px 12px;
    background: transparent;
    border: none;
    box-shadow: none;
    font-family: {rounded_font};
    font-size: 34px;
    font-weight: 700;
    line-height: 1.18;
    letter-spacing: -0.01em;
    white-space: normal;
    overflow-wrap: break-word;
    word-break: break-word;
    overflow: hidden;
    opacity: 0;
    transform: translateY(10px) scale(0.92) rotate(-2.5deg);
    transform-origin: center bottom;
    pointer-events: none;
    z-index: 4;
  }}
  .ov-char-microlife {{
    position: absolute;
    display: flex; align-items: flex-end; justify-content: center;
    pointer-events: none;
    z-index: 1;
  }}
  .ov-char-microlife.flipped svg {{ transform: scaleX(-1); }}
  .wbw-title {{
    position: absolute;
    display: flex; flex-wrap: wrap;
    align-items: center;
    gap: 0 0.26em;
    font-family: {rounded_font};
    font-size: 46px;
    font-weight: 800;
    line-height: 1.15;
    letter-spacing: -0.02em;
    white-space: normal;
    word-break: keep-all;
    overflow: hidden;
    pointer-events: none;
    z-index: 3;
  }}
  .wbw-word {{
    display: inline-block;
    opacity: 0;
    transform: translateY(10px);
  }}
  .wbw-word.wbw-highlight {{
    background: var(--thumb-yellow);
    color: var(--ink);
    padding: 0 10px;
    border-radius: 10px;
  }}{ov_v2_css}
</style>
</head>
<body data-layout-variant="{layout_variant}" data-canvas-style="{canvas_style}"{ov_body_attrs}>
  {"".join(microlife_overlays_html)}
  {"".join(char_swaps_html)}
  {secondary_halo_html}
  <svg class="rough-overlay" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
    {arrow_paths_markup}
  </svg>
  {floating_narration_html}
  {callout_band_html}
  {wbw_title_html}
  <div class="ov-prop-stage">
    {"".join(prop_svgs_html)}
  </div>
  {"".join(stamps_html)}
  {"".join(speech_notes_html)}
  <script>
    {rough_js}
    {_build_bobble_microlife_js(speech_end_ms, enabled=eff_microlife)}
    const IS_STICKER_BOARD = {"true" if is_sticker_board else "false"};
    const PROP_IN_MS = {prop_in_ms:.1f};
    const STAMP_IN_MS = {stamp_in_ms:.1f};
    const NOTE_IN_MS = {note_in_ms:.1f};
    const ICON_IN_MS = {icon_in_ms:.1f};
    const ARROW_IN_MS = {arrow_in_ms:.1f};
    const WBW_IN_MS = {wbw_in_ms:.1f};
    const CALLOUT_PULSE_MS = {callout_pulse_ms:.1f};
    const EVENTS = {json.dumps(events_spec)};
    const ARROWS = {json.dumps(arrow_specs)};
    const INITIAL_CALLOUT = {json.dumps(initial_raw)};
    const WBW_BEATS = {json.dumps(wbw_beats)};
    const PROP_ADD_EVENTS = EVENTS
      .filter((e) => e.kind === 'prop_add')
      .slice()
      .sort((a, b) => a.offset_ms - b.offset_ms);
    const calloutEl = {
        "document.getElementById('callout-banner')" if theme.show_callout_pill else "null"
    };
    const wbwEl = document.getElementById('wbw-title');
    const wbwWordEls = wbwEl ? Array.from(wbwEl.querySelectorAll('.wbw-word')) : [];
    const secHaloEl = {
        "document.getElementById('ov-secondary-halo')" if theme.show_focal_halo else "null"
    };
    const mlLeadEl = {
        "document.getElementById('ov-microlife-0')" if eff_microlife else "null"
    };

    {overlay_refit_js}
    {ov_ground_js}

    const BADGE_ARROW_ROUTES = new Set([
      'top_badge_to_prop_primary',
      'callout_to_prop_secondary',
    ]);
    function measureSettledCalloutRect(el) {{
      if (!el || getComputedStyle(el).display === 'none' || !el.textContent.trim()) {{
        return null;
      }}
      const prevTransform = el.style.transform;
      el.style.transform = 'none';
      const rect = el.getBoundingClientRect();
      el.style.transform = prevTransform;
      return rect && rect.width > 0 && rect.height > 0 ? rect : null;
    }}
    const pillRect = measureSettledCalloutRect(calloutEl);

    const arrowLengths = {{}};
    for (const ar of ARROWS) {{
      let x1 = ar.x1;
      let y1 = ar.y1;
      let cx = ar.cx;
      let cy = ar.cy;
      if (pillRect && BADGE_ARROW_ROUTES.has(ar.route)) {{
        const padX = Math.min(24, pillRect.width * 0.25);
        const minX = pillRect.left + padX;
        const maxX = pillRect.right - padX;
        x1 = Math.max(minX, Math.min(maxX, ar.x2));
        y1 = pillRect.bottom + 12;
        const dx = ar.x2 - x1;
        const dy = ar.y2 - y1;
        if (Math.abs(dx) > 40) {{
          cx = x1 + dx * 0.55;
          cy = y1 + dy * 0.28;
        }} else {{
          const pillCx = (pillRect.left + pillRect.right) * 0.5;
          const bowSign = x1 >= pillCx ? 1 : -1;
          cx = (x1 + ar.x2) * 0.5 + bowSign * 18;
          cy = y1 + dy * 0.5;
        }}
      }}
      const geom = window.StoryRough.roughArrowGeometry(
        x1, y1, cx, cy, ar.x2, ar.y2, 24, ar.seed
      );
      const shaftEl = document.getElementById(`${{ar.id}}-shaft`);
      const headEl = document.getElementById(`${{ar.id}}-head`);
      if (shaftEl && headEl) {{
        shaftEl.setAttribute('d', geom.shaftD);
        headEl.setAttribute('d', geom.headD);
        arrowLengths[ar.id] = {{
          shaftEl,
          headEl,
          shaftLen: window.StoryRough.initStrokeDraw(shaftEl),
          headLen: window.StoryRough.initStrokeDraw(headEl),
        }};
      }}
    }}

    window.__SF_ON_TICK = (ms) => {{
      const introP = Math.max(0, Math.min(1, ms / 360.0));
      let activeLabel = INITIAL_CALLOUT;
      let beatActive = false;
      let beatTransform = '';
      let forceShowCallout = false;
      let anySwapActive = false;
      const activeNoteBySlot = {{}};

      for (const ev of EVENTS) {{
        const notExited = ev.exit_ms == null || ms < ev.exit_ms;
        if (ev.kind === 'speech_note' && ms >= ev.offset_ms && notExited) {{
          const prev = activeNoteBySlot[ev.slot];
          if (!prev || ev.offset_ms >= prev.offset_ms) {{
            activeNoteBySlot[ev.slot] = ev;
          }}
        }}
      }}

      for (let pi = 0; pi < PROP_ADD_EVENTS.length; pi++) {{
        const ev = PROP_ADD_EVENTS[pi];
        const el = document.getElementById(ev.id);
        if (!el) continue;
        const dt = ms - ev.offset_ms;
        const exited = ev.exit_ms != null && ms >= ev.exit_ms;
        const pIn = ev.offset_ms <= 1.0 ? 1.0 : Math.max(0, Math.min(1, dt / PROP_IN_MS));
        let pOut = 1.0;
        if (pi + 1 < PROP_ADD_EVENTS.length) {{
          const nextMs = PROP_ADD_EVENTS[pi + 1].offset_ms;
          if (ms >= nextMs) {{
            {
                "pOut = 0.0;"
                if is_sticker_board
                else "pOut = Math.max(0, 1.0 - (ms - nextMs) / 220.0);"
            }
          }}
        }}
        const alpha = exited ? 0.0 : (pIn * pOut);
        el.style.opacity = alpha.toFixed(3);
        if (pi === 0 && secHaloEl) {{
          secHaloEl.style.opacity = (0.18 * alpha).toFixed(3);
        }}
        if (ev.offset_ms <= 1.0) {{
          const p = Math.max(0, Math.min(1, ms / PROP_IN_MS));
          el.style.transform = p >= 1 ? 'none' : `translateY(${{(-18 * (1 - p)).toFixed(2)}}px)`;
        }} else {{
          const dy = (-28 * (1 - pIn)).toFixed(2);
          const sc = (0.92 + 0.08 * pIn).toFixed(3);
          el.style.transform = pIn >= 1 ? 'none' : `translateY(${{dy}}px) scale(${{sc}})`;
        }}
      }}

      for (const ev of EVENTS) {{
        const dt = ms - ev.offset_ms;
        const exited = ev.exit_ms != null && ms >= ev.exit_ms;
        if (ev.kind === 'prop_add') {{
          continue;
        }} else if (ev.kind === 'stamp') {{
          const el = document.getElementById(ev.id);
          if (!el) continue;
          if (exited) {{
            el.style.opacity = '0';
          }} else {{
            const p = Math.max(0, Math.min(1, dt / STAMP_IN_MS));
            const ease = 1 - Math.pow(1 - p, 3);
            el.style.opacity = ease.toFixed(3);
            const sc = (0.65 + 0.35 * ease).toFixed(3);
            el.style.transform = ease >= 1 ? 'none' : `scale(${{sc}})`;
          }}
        }} else if (ev.kind === 'speech_note') {{
          const el = document.getElementById(ev.id);
          if (!el) continue;
          const isActive = activeNoteBySlot[ev.slot] && activeNoteBySlot[ev.slot].id === ev.id;
          if (!isActive || dt < 0 || exited) {{
            el.style.opacity = '0';
          }} else {{
            const p = Math.max(0, Math.min(1, dt / NOTE_IN_MS));
            const ease = 1 - Math.pow(1 - p, 3);
            el.style.opacity = ease.toFixed(3);
            const ty = (10 * (1 - ease)).toFixed(2);
            const sc = (0.92 + 0.08 * ease).toFixed(3);
            el.style.transform =
              ease >= 1
                ? 'rotate(-2.5deg)'
                : `translateY(${{ty}}px) scale(${{sc}}) rotate(-2.5deg)`;
          }}
        }} else if (ev.kind === 'icon') {{
          const el = document.getElementById(ev.id);
          if (!el) continue;
          if (exited) {{
            el.style.opacity = '0';
          }} else {{
            const p = Math.max(0, Math.min(1, dt / ICON_IN_MS));
            el.style.opacity = String(p);
            el.style.transform = p >= 1 ? 'none' : `translateY(${{(10 * (1 - p)).toFixed(2)}}px)`;
            if (p > 0) {{
              const lbl = el.querySelector('.stat-label');
              if (lbl) window.StoryRough.shrinkToFit(lbl, {int(tp.callout_size_px * 0.85)}, 18);
            }}
          }}
        }} else if (ev.kind === 'arrow_rough') {{
          const arObj = arrowLengths[ev.id];
          if (!arObj) continue;
          if (exited) {{
            arObj.shaftEl.style.opacity = '0';
            arObj.headEl.style.opacity = '0';
          }} else {{
            arObj.shaftEl.style.opacity = '1';
            arObj.headEl.style.opacity = '1';
            const p = Math.max(0, Math.min(1, dt / ARROW_IN_MS));
            const shaftP = Math.min(1, p / 0.78);
            const headP = Math.max(0, Math.min(1, (p - 0.72) / 0.28));
            window.StoryRough.stepStrokeDraw(arObj.shaftEl, arObj.shaftLen, shaftP);
            window.StoryRough.stepStrokeDraw(arObj.headEl, arObj.headLen, headP);
          }}
        }} else if (ev.kind === 'pose_swap') {{
          const active = dt >= 0 && !exited;
          const el = document.getElementById(ev.id);
          if (el) {{
            el.style.opacity = dt >= 0 ? '1' : '0';
            if (exited) el.style.opacity = '0';
          }}
          if (active) {{
            anySwapActive = true;
          }}
          if (active && ev.label) {{
            activeLabel = ev.label;
            forceShowCallout = true;
            const pulse = Math.max(0, Math.min(1, dt / CALLOUT_PULSE_MS));
            const ps = (0.94 + 0.06 * pulse).toFixed(3);
            beatTransform = pulse >= 1 ? 'none' : `scale(${{ps}})`;
          }}
        }} else if (ev.kind === 'pose_beat' && dt >= 0 && !exited) {{
          beatActive = true;
          forceShowCallout = true;
          if (ev.label) activeLabel = ev.label;
          const bp = Math.max(0, Math.min(1, dt / CALLOUT_PULSE_MS));
          const bs = (1.0 + 0.06 * Math.sin(Math.PI * bp)).toFixed(3);
          beatTransform = bp >= 1 ? 'none' : `scale(${{bs}})`;
        }} else if (ev.kind === 'kinetic_callout' && dt >= 0 && !exited && ev.label) {{
          activeLabel = ev.label;
          forceShowCallout = true;
          const pulse = Math.max(0, Math.min(1, dt / CALLOUT_PULSE_MS));
          const ps = (0.94 + 0.06 * pulse).toFixed(3);
          beatTransform = pulse >= 1 ? 'none' : `scale(${{ps}})`;
        }}
      }}

      if (mlLeadEl) {{
        mlLeadEl.style.display = anySwapActive ? 'none' : '';
      }}

      for (let wi = 0; wi < wbwWordEls.length; wi++) {{
        const beat = WBW_BEATS[wi];
        const wEl = wbwWordEls[wi];
        if (!beat || !wEl) continue;
        const p = Math.max(0, Math.min(1, (ms - beat.offset_ms) / WBW_IN_MS));
        const ease = 1 - Math.pow(1 - p, 3);
        wEl.style.opacity = ease.toFixed(3);
        const wy = (10 * (1 - ease)).toFixed(2);
        wEl.style.transform = ease >= 1 ? 'none' : `translateY(${{wy}}px)`;
      }}

      if (calloutEl && calloutEl.style.display !== 'none') {{
        if (calloutEl.textContent !== activeLabel) {{
          calloutEl.textContent = activeLabel;
          if (activeLabel.trim()) {{
            window.StoryRough.shrinkToFit(calloutEl, {tp.callout_size_px}, 22);
          }}
        }}
        calloutEl.classList.toggle('beat-emphasis', beatActive);
        if (!activeLabel.trim()) {{
          calloutEl.style.opacity = '0';
          calloutEl.style.transform = 'translateY(-10px)';
        }} else if (forceShowCallout) {{
          calloutEl.style.opacity = '1';
          calloutEl.style.transform = beatTransform || 'none';
        }} else {{
          calloutEl.style.opacity = String(introP);
          const yOff = (-10 * (1 - introP)).toFixed(2);
          calloutEl.style.transform = introP >= 1 ? 'none' : `translateY(${{yOff}}px)`;
        }}
      }}

      {
        "if (typeof window.__SF_APPLY_BOBBLE_MICROLIFE === 'function') {"
        " window.__SF_APPLY_BOBBLE_MICROLIFE(ms); }"
        if eff_microlife
        else ""
    }
    }};
    window.__SF_ON_TICK(0);
  </script>
</body>
</html>
"""


def _default_chart_spec(scene: Scene) -> ChartSpec:
    if scene.chart_spec is not None:
        return scene.chart_spec
    return ChartSpec(
        x_label="Months",
        y_label="Total Paid",
        x_ticks=("0", "12", "24", "36"),
        y_ticks=("Low", "Mid", "High"),
        highlight_gap_label="EXTRA INTEREST",
        series=(
            ChartSeriesSpec(
                label="Minimum Payment",
                tone="warning",
                points=((0.0, 14.0), (25.0, 30.0), (50.0, 52.0), (75.0, 74.0), (100.0, 92.0)),
            ),
            ChartSeriesSpec(
                label="Full Payment",
                tone="positive",
                points=((0.0, 14.0), (25.0, 22.0), (50.0, 30.0), (75.0, 36.0), (100.0, 42.0)),
            ),
        ),
    )


def _tone_to_color(tone: str, colors: dict[str, str]) -> str:
    return {
        "warning": colors["warning"],
        "positive": colors["positive"],
        "primary": colors["primary"],
        "accent": colors["accent"],
    }.get(tone, colors["primary"])


def _build_type_c_html(
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    episode: EpisodeScript | None = None,
    duration_sec: float | None = None,
    speech_duration_sec: float | None = None,
    enable_microlife: bool | None = None,
) -> str:
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    theme = resolve_scene_theme(episode, scene, cfg)
    eff_microlife = theme.enable_microlife if enable_microlife is None else bool(enable_microlife)
    font_family = theme.font_family
    bg_css = "var(--clean-white)" if theme.canvas_style == "clean_white" else "var(--paper)"
    accent_fg = resolve_tone_foreground("accent", colors)
    gap_text_fill = colors["ink"] if accent_fg == "var(--ink)" else colors["thumb_white"]
    font_face_css = _build_font_face_css(cfg)
    callout_weight = tp.callout_weight
    stroke_w = tp.stroke_width_px
    seed = cfg.visual_style.playwright.rough_js_seed
    max_words = cfg.voice_profile.subtitles.kinetic_callout_max_words
    hold_ms = cfg.visual_style.motion_tiers.type_C_min_hold_sec * 1000.0
    eff_dur = scene.duration_sec if duration_sec is None else duration_sec
    total_ms = eff_dur * 1000.0
    draw_ms = max(400.0, total_ms - hold_ms)
    eff_speech_dur = (
        speech_duration_sec
        if speech_duration_sec is not None
        else (eff_dur if scene.narration.strip() else 0.0)
    )
    speech_end_ms = max(0.0, float(eff_speech_dur) * 1000.0)
    rough_js = _load_rough_stage_js(cfg)

    title_text = (
        _clamp_callout_words(scene.kinetic_callouts[0], max_words)
        if scene.kinetic_callouts
        else "COST OVER TIME"
    )
    chart = _default_chart_spec(scene)
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))

    char_html = ""
    trait_color = colors["primary"]
    if episode is not None:
        trait_kind, trait_color = _resolve_character_trait(episode, scene, colors)
        pose = _resolve_pose(scene)
        expr = _resolve_expression(scene)
        micro = tuple(m for m in scene.character_micro_emotions if m in VALID_MICRO_EMOTIONS)
        char_svg = _build_character_svg(
            cfg,
            pose,
            expr,
            trait_kind,
            trait_color,
            style=theme.character_style,
            shirt_color=_resolve_shirt_color(None, 0, colors),
            micro_emotions=micro,
            char_index=0,
        )
        char_html = (
            f'<div class="chart-char" data-character-style="{theme.character_style}">'
            f"{char_svg}</div>"
        )
    has_bobble_char = bool(char_html and theme.character_style == "bobble")

    root_vars = _css_root_vars(colors, trait_color)

    # SVG plot geometry inside a responsive chart canvas
    svg_w = int(round(w * 0.72)) if char_html else (w - 2 * safe_x)
    svg_h = int(round(h * 0.74))
    pad_l, pad_r, pad_t, pad_b = (
        int(svg_w * 0.11),
        int(svg_w * 0.21),
        int(svg_h * 0.08),
        int(svg_h * 0.15),
    )
    plot_x0, plot_x1 = pad_l, svg_w - pad_r
    plot_y0, plot_y1 = pad_t, svg_h - pad_b
    plot_w = plot_x1 - plot_x0
    plot_h = plot_y1 - plot_y0

    series_data: list[dict[str, Any]] = []
    all_x = [pt[0] for s in chart.series for pt in s.points]
    all_y = [pt[1] for s in chart.series for pt in s.points]
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(0.0, min(all_y)), max(all_y)
    span_x = max(1e-6, max_x - min_x)
    span_y = max(1e-6, max_y - min_y)

    for s_idx, sr in enumerate(chart.series):
        px_pts = [
            [
                round(plot_x0 + ((x_val - min_x) / span_x) * plot_w, 1),
                round(plot_y1 - ((y_val - min_y) / span_y) * plot_h, 1),
            ]
            for x_val, y_val in sr.points
        ]
        series_data.append(
            {
                "id": f"series-{s_idx}",
                "label": sr.label,
                "color": _tone_to_color(sr.tone, colors),
                "points": px_pts,
            }
        )

    # Shaded gap area polygon between first two series
    gap_polygon_pts = ""
    if len(series_data) >= 2:
        top_pts = series_data[0]["points"]
        bot_pts = list(reversed(series_data[1]["points"]))
        combined = top_pts + bot_pts
        gap_polygon_pts = " ".join(f"{p[0]},{p[1]}" for p in combined)

    grid_lines = "".join(
        f'<line x1="{plot_x0}" y1="{int(plot_y0 + plot_h * frac)}" '
        f'x2="{plot_x1}" y2="{int(plot_y0 + plot_h * frac)}" '
        f'stroke="{colors["ink"]}" stroke-width="1.5" stroke-dasharray="6 8" opacity="0.18" />'
        for frac in (0.0, 0.33, 0.66)
    )

    x_ticks = chart.x_ticks or ("0", "12", "24", "36")
    x_tick_markup = ""
    for ti, t_lbl in enumerate(x_ticks):
        frac = ti / float(max(1, len(x_ticks) - 1))
        tx = int(round(plot_x0 + frac * plot_w))
        x_tick_markup += (
            f'<line x1="{tx}" y1="{plot_y1}" x2="{tx}" y2="{plot_y1 + 10}" '
            f'stroke="{colors["ink"]}" stroke-width="3" />'
            f'<text x="{tx}" y="{plot_y1 + 36}" text-anchor="middle" '
            f'font-size="{tp.chart_label_size_px - 4}" font-weight="700" '
            f'fill="{colors["ink"]}">{html.escape(t_lbl)}</text>'
        )

    y_ticks = chart.y_ticks or ("", "", "")
    y_tick_markup = ""
    if any(y_ticks):
        for ti, t_lbl in enumerate(y_ticks):
            frac = ti / float(max(1, len(y_ticks) - 1))
            ty = int(round(plot_y1 - frac * plot_h))
            y_tick_markup += (
                f'<text x="{plot_x0 - 16}" y="{ty + 6}" text-anchor="end" '
                f'font-size="{tp.chart_label_size_px - 6}" font-weight="700" '
                f'fill="{colors["ink"]}" opacity="0.78">{html.escape(t_lbl)}</text>'
            )

    gap_label_html = ""
    if chart.highlight_gap_label and len(series_data) >= 2:
        mid_idx = len(series_data[0]["points"]) // 2
        gx = int(series_data[0]["points"][mid_idx][0])
        gy_top = series_data[0]["points"][mid_idx][1]
        gy_bot = series_data[1]["points"][min(mid_idx, len(series_data[1]["points"]) - 1)][1]
        gy = int(round((gy_top + gy_bot) * 0.5))
        gap_label_html = (
            f'<g id="gap-callout" opacity="0">'
            f'<rect x="{gx - 115}" y="{gy - 22}" width="230" height="42" rx="10" '
            f'fill="{colors["accent"]}" stroke="{colors["ink"]}" stroke-width="3" />'
            f'<text x="{gx}" y="{gy + 6}" text-anchor="middle" '
            f'font-size="{tp.chart_label_size_px - 5}" font-weight="800" '
            f'fill="{gap_text_fill}">{html.escape(chart.highlight_gap_label)}</text>'
            f"</g>"
        )

    series_paths_markup = "".join(
        f'<path id="{sr["id"]}" fill="none" stroke="{sr["color"]}" '
        f'stroke-width="{stroke_w + 5}" stroke-linecap="round" />'
        f'<g id="{sr["id"]}-tag" opacity="0">'
        f'<circle cx="{sr["points"][-1][0]}" cy="{sr["points"][-1][1]}" r="8" '
        f'fill="{sr["color"]}" stroke="{colors["ink"]}" stroke-width="3" />'
        f'<text x="{sr["points"][-1][0] + 16}" y="{sr["points"][-1][1] + 7}" '
        f'font-size="{tp.chart_label_size_px - 2}" font-weight="800" '
        f'fill="{sr["color"]}">{html.escape(sr["label"])}</text></g>'
        for sr in series_data
    )

    subtitle_pill = (
        f'<div class="chart-sub">{html.escape(chart.subtitle_tag)}</div>'
        if chart.subtitle_tag
        else ""
    )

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
  .chart-header {{
    position: absolute; left: {safe_x}px; right: {safe_x}px; top: {safe_y}px;
    height: {int(h * 0.11)}px; display: flex; align-items: center;
    justify-content: space-between; gap: 24px;
  }}
  .chart-title {{
    margin: 0; font-size: {tp.stat_size_px}px; font-weight: {callout_weight};
    color: var(--ink); max-width: {int(w * 0.68)}px; max-height: {int(h * 0.10)}px;
    overflow: hidden; white-space: nowrap;
  }}
  .chart-sub {{
    padding: 10px 22px; border-radius: 14px; background: var(--accent); color: {accent_fg};
    border: {stroke_w}px solid var(--ink); font-size: {tp.chart_label_size_px}px;
    font-weight: {callout_weight}; white-space: nowrap;
  }}
  .chart-char {{
    position: absolute; left: {safe_x}px; bottom: {int(h * 0.08)}px;
    width: {int(w * 0.18)}px; height: {int(h * 0.46)}px;
    display: flex; align-items: flex-end; justify-content: center;
  }}
  .chart-canvas {{
    position: absolute; right: {safe_x}px; top: {int(h * 0.18)}px;
    width: {svg_w}px; height: {svg_h}px;
  }}
</style>
</head>
<body data-canvas-style="{theme.canvas_style}">
  <div class="chart-header">
    <h1 id="chart-title" class="chart-title">{html.escape(title_text)}</h1>
    {subtitle_pill}
  </div>
  {char_html}
  <div class="chart-canvas">
    <svg width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">
      {grid_lines}
      <polygon id="gap-area" points="{gap_polygon_pts}" fill="{colors["warning"]}" opacity="0" />
      <path id="axis-x" fill="none" stroke="{colors["ink"]}" stroke-width="{stroke_w + 2}"
            stroke-linecap="round" />
      <path id="axis-y" fill="none" stroke="{colors["ink"]}" stroke-width="{stroke_w + 2}"
            stroke-linecap="round" />
      {x_tick_markup}
      {y_tick_markup}
      <text x="{int((plot_x0 + plot_x1) * 0.5)}" y="{svg_h - 14}" text-anchor="middle"
            font-size="{tp.chart_label_size_px}" font-weight="800" fill="{colors["ink"]}">
        {html.escape(chart.x_label)}
      </text>
      <text x="{int(pad_l * 0.28)}" y="{int((plot_y0 + plot_y1) * 0.5)}" text-anchor="middle"
            transform="rotate(-90 {int(pad_l * 0.28)} {int((plot_y0 + plot_y1) * 0.5)})"
            font-size="{tp.chart_label_size_px}" font-weight="800" fill="{colors["ink"]}">
        {html.escape(chart.y_label)}
      </text>
      {series_paths_markup}
      {gap_label_html}
    </svg>
  </div>
  <script>
    {rough_js}
    {_build_bobble_microlife_js(speech_end_ms, enabled=eff_microlife and has_bobble_char)}
    const titleEl = document.getElementById('chart-title');
    {build_post_font_refit_js(
        "refitChartText",
        f"    if (titleEl) window.StoryRough.shrinkToFit(titleEl, {tp.stat_size_px}, 28);",
    )}

    const axX = window.StoryRough.roughStrokePath(
      [[{plot_x0}, {plot_y1}], [{plot_x1}, {plot_y1}]], {seed}, 0.9, 0.8
    );
    const axY = window.StoryRough.roughStrokePath(
      [[{plot_x0}, {plot_y0}], [{plot_x0}, {plot_y1}]], {seed + 3}, 0.9, 0.8
    );
    document.getElementById('axis-x').setAttribute('d', axX);
    document.getElementById('axis-y').setAttribute('d', axY);

    const SERIES = {json.dumps(series_data)};
    const DRAW_MS = {draw_ms:.2f};
    const curves = SERIES.map((sr, idx) => {{
      const el = document.getElementById(sr.id);
      const tag = document.getElementById(`${{sr.id}}-tag`);
      const dPath = window.StoryRough.roughStrokePath(sr.points, {seed} + idx * 11, 1.0, 0.9);
      el.setAttribute('d', dPath);
      const len = window.StoryRough.initStrokeDraw(el);
      return {{ el, tag, len }};
    }});
    const gapArea = document.getElementById('gap-area');
    const gapCallout = document.getElementById('gap-callout');

    window.__SF_ON_TICK = (ms) => {{
      const p = Math.max(0, Math.min(1, ms / DRAW_MS));
      for (const c of curves) {{
        window.StoryRough.stepStrokeDraw(c.el, c.len, p);
        if (c.tag) {{
          const tagP = Math.max(0, Math.min(1, (p - 0.75) / 0.25));
          c.tag.style.opacity = String(tagP);
        }}
      }}
      if (gapArea) {{
        gapArea.style.opacity = String(0.16 * Math.max(0, Math.min(1, (p - 0.35) / 0.65)));
      }}
      if (gapCallout) {{
        gapCallout.style.opacity = String(Math.max(0, Math.min(1, (p - 0.65) / 0.35)));
      }}
      {
        "if (typeof window.__SF_APPLY_BOBBLE_MICROLIFE === 'function') {"
        " window.__SF_APPLY_BOBBLE_MICROLIFE(ms); }"
        if (eff_microlife and has_bobble_char)
        else ""
    }
    }};
    window.__SF_ON_TICK(0);
  </script>
</body>
</html>
"""


def _default_column_cards(scene: Scene, max_words: int) -> ColumnCardsSpec:
    if scene.column_cards is not None:
        return scene.column_cards
    left_title = (
        _clamp_callout_words(scene.kinetic_callouts[0], max_words)
        if len(scene.kinetic_callouts) > 0
        else "INTUITION"
    )
    right_title = (
        _clamp_callout_words(scene.kinetic_callouts[1], max_words)
        if len(scene.kinetic_callouts) > 1
        else "MECHANISM"
    )
    props = [p for p in scene.prop_ids if _is_valid_prop_or_sticker(p)]
    left_prop = props[0] if len(props) > 0 else "credit_statement"
    right_prop = props[1] if len(props) > 1 else "iron_anchor"
    return ColumnCardsSpec(
        left=ColumnCardSide(title=left_title, prop_id=left_prop),
        right=ColumnCardSide(title=right_title, prop_id=right_prop),
    )


def _render_column_side_html(
    side: ColumnCardSide,
    side_id: str,
    cfg: ChannelConfig,
    is_dark: bool,
) -> str:
    prop_html = (
        f'<div class="col-prop">{_load_prop_svg(cfg, side.prop_id)}</div>'
        if side.prop_id
        else ""
    )
    metric_html = (
        f'<div id="{side_id}-metric" class="col-metric">{html.escape(side.metric)}</div>'
        if side.metric
        else ""
    )
    pts_html = (
        "".join(
            f'<li id="{side_id}-pt-{idx}" class="col-point">{html.escape(p)}</li>'
            for idx, p in enumerate(side.points)
        )
        if side.points
        else ""
    )
    ul_html = f'<ul class="col-list">{pts_html}</ul>' if pts_html else ""
    cls = "col col-right" if is_dark else "col col-left"
    return (
        f'<div id="{side_id}" class="{cls}">'
        f"<h2>{html.escape(side.title)}</h2>"
        f"{prop_html}{metric_html}{ul_html}</div>"
    )


def compute_type_d_beats(
    scene: Scene,
    cfg: ChannelConfig,
    *,
    duration_sec: float | None = None,
) -> dict[str, Any]:
    """Compute single-source progressive reveal schedule (ms) for type_D comparison cards."""
    max_words = cfg.voice_profile.subtitles.kinetic_callout_max_words
    cards = _default_column_cards(scene, max_words)
    dur = float(scene.duration_sec if duration_sec is None else duration_sec)
    dur_ms = max(1000.0, dur * 1000.0)
    end_cap_ms = min(dur_ms * 0.82, max(600.0, dur_ms - 550.0))

    left_subs: list[str] = []
    if cards.left.metric:
        left_subs.append("col-l-metric")
    for idx in range(len(cards.left.points)):
        left_subs.append(f"col-l-pt-{idx}")

    right_subs: list[str] = []
    if cards.right.metric:
        right_subs.append("col-r-metric")
    for idx in range(len(cards.right.points)):
        right_subs.append(f"col-r-pt-{idx}")

    seq = [*left_subs, "col-r", *right_subs]
    total_k = len(seq)
    timing_map: dict[str, float] = {}
    for idx, el_id in enumerate(seq):
        timing_map[el_id] = round(min(end_cap_ms, (idx + 1) * dur_ms / float(total_k + 1)), 2)

    sub_anims = [{"id": eid, "offset_ms": timing_map[eid]} for eid in (*left_subs, *right_subs)]
    right_col_ms = timing_map["col-r"]
    all_beats_ms = sorted(
        {
            0.0,
            right_col_ms,
            *(s["offset_ms"] for s in sub_anims),
        }
    )
    return {
        "left_col_ms": 0.0,
        "right_col_ms": right_col_ms,
        "sub_anims": sub_anims,
        "all_beats_ms": all_beats_ms,
    }


def compute_type_d_active_windows(
    scene: Scene,
    cfg: ChannelConfig,
    *,
    duration_sec: float | None = None,
) -> list[tuple[float, float]]:
    """Return active animation time windows (ms) covering every progressive type_D reveal."""
    step_ms = 1000.0 / float(cfg.fps)
    beats = compute_type_d_beats(scene, cfg, duration_sec=duration_sec)
    return [(t_ms, t_ms + 360.0 + step_ms) for t_ms in beats["all_beats_ms"]]


def compute_overlay_active_windows(
    scene: Scene,
    cfg: ChannelConfig,
    *,
    duration_sec: float | None = None,
    layer_offsets_sec: list[float] | None = None,
    word_timestamps: Sequence[WordTimestamp] | None = None,
    scene_start_sec: float = 0.0,
    episode: EpisodeScript | None = None,
) -> list[tuple[float, float]]:
    """Return active animation windows (ms) for overlay entrances, exits, and WBW titles."""
    step_ms = 1000.0 / float(cfg.fps)
    dur = scene.duration_sec if duration_sec is None else duration_sec
    windows: list[tuple[float, float]] = [(0.0, 440.0 + step_ms)]
    for idx, ev in enumerate(scene.incremental_layers):
        off = (
            layer_offsets_sec[idx]
            if layer_offsets_sec is not None and idx < len(layer_offsets_sec)
            else ev.offset_sec
        )
        t_ms = max(0.0, off * 1000.0)
        windows.append((t_ms, t_ms + 460.0 + step_ms))
        if ev.exit_offset_sec is not None:
            exit_ms = max(t_ms, float(ev.exit_offset_sec) * 1000.0)
            windows.append((max(0.0, exit_ms - step_ms), exit_ms + 120.0 + step_ms))
    for note in scene.speech_notes:
        t_ms = max(0.0, note.offset_sec * 1000.0)
        windows.append((t_ms, t_ms + 320.0 + step_ms))
        if note.exit_offset_sec is not None:
            exit_ms = max(t_ms, float(note.exit_offset_sec) * 1000.0)
            windows.append((max(0.0, exit_ms - step_ms), exit_ms + 120.0 + step_ms))
    if scene.word_by_word_title is not None:
        wbw_beats = _resolve_word_by_word_title_beats(
            scene,
            scene.word_by_word_title,
            duration_sec=dur,
            word_timestamps=word_timestamps,
            scene_start_sec=scene_start_sec,
        )
        for beat in wbw_beats:
            t_ms = max(0.0, float(beat["offset_ms"]))
            windows.append((t_ms, t_ms + 260.0 + step_ms))
    sub_beats = resolve_scene_sub_beats(episode, scene, duration_sec=dur)
    if sub_beats:
        windows.extend(compute_sub_beat_active_windows(sub_beats, cfg.fps))
    return windows


def _build_type_d_html(
    scene: Scene,
    cfg: ChannelConfig,
    colors: dict[str, str],
    *,
    episode: EpisodeScript | None = None,
    duration_sec: float | None = None,
) -> str:
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    theme = resolve_scene_theme(episode, scene, cfg)
    is_v2 = bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS)
    font_family = theme.font_family
    bg_css = "var(--clean-white)" if theme.canvas_style == "clean_white" else "var(--paper)"
    accent_fg = resolve_tone_foreground("accent", colors)
    font_face_css = _build_font_face_css(cfg)
    callout_weight = tp.callout_weight
    stroke_w = tp.stroke_width_px
    max_words = cfg.voice_profile.subtitles.kinetic_callout_max_words
    cards = _default_column_cards(scene, max_words)
    beats = compute_type_d_beats(scene, cfg, duration_sec=duration_sec)
    right_col_ms = float(beats["right_col_ms"])
    sub_anims = beats["sub_anims"]
    col_dur_ms = 110.0 if is_v2 else 320.0
    sub_dur_ms = 110.0 if is_v2 else 240.0
    root_vars = _css_root_vars(colors, colors["primary"])
    rough_js = _load_rough_stage_js(cfg)
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))

    left_html = _render_column_side_html(cards.left, "col-l", cfg, is_dark=False)
    right_html = _render_column_side_html(cards.right, "col-r", cfg, is_dark=True)

    type_d_refit_js = build_post_font_refit_js(
        "refitTypeDText",
        "    for (const h2El of document.querySelectorAll('.col h2')) {\n"
        "      if (h2El.textContent.trim()) {\n"
        f"        window.StoryRough.shrinkToFit(h2El, {tp.stat_size_px}, 26);\n"
        "      }\n"
        "    }\n"
        "    for (const mEl of document.querySelectorAll('.col-metric')) {\n"
        "      if (mEl.textContent.trim()) {\n"
        f"        window.StoryRough.shrinkToFit(mEl, {tp.callout_size_px}, 22);\n"
        "      }\n"
        "    }\n"
        "    for (const pEl of document.querySelectorAll('.col-point')) {\n"
        "      if (pEl.textContent.trim()) {\n"
        f"        window.StoryRough.shrinkToFit(pEl, {tp.chart_label_size_px + 4}, 18);\n"
        "      }\n"
        "    }",
    )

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
  .cols {{
    position: absolute; left: {safe_x}px; right: {safe_x}px;
    top: {safe_y}px; bottom: {safe_y}px;
    display: grid; grid-template-columns: 1fr 1fr; gap: {int(w * 0.03)}px;
  }}
  .col {{
    border-radius: 26px; padding: {int(h * 0.05)}px {int(w * 0.03)}px;
    border: {stroke_w + 2}px solid var(--ink);
    display: flex; flex-direction: column; align-items: center;
    justify-content: center; gap: {int(h * 0.03)}px;
    text-align: center; opacity: 0; transform: translateY(16px);
  }}
  .col-left {{ background: var(--white); color: var(--ink); }}
  .col-right {{
    background: var(--night); color: var(--white);
    border-color: var(--accent);
  }}
  .col h2 {{
    font-size: {tp.stat_size_px}px; font-weight: {callout_weight};
    margin: 0; text-transform: uppercase; max-width: 100%; overflow: hidden;
  }}
  .col-prop {{ width: {int(w * 0.14)}px; height: {int(w * 0.14)}px; }}
  .col-metric {{
    padding: 10px 26px; border-radius: 14px;
    background: var(--accent); color: {accent_fg};
    font-size: {tp.callout_size_px}px; font-weight: {callout_weight};
    max-width: 100%; overflow: hidden;
    opacity: 0; transform: translateY(10px);
  }}
  .col-list {{
    list-style: none; padding: 0; margin: 0;
    display: flex; flex-direction: column; gap: 12px;
    max-width: 100%;
  }}
  .col-point {{
    font-size: {tp.chart_label_size_px + 4}px; font-weight: 700;
    max-width: 100%; overflow: hidden;
    opacity: 0; transform: translateY(10px);
  }}
</style>
</head>
<body data-canvas-style="{theme.canvas_style}">
  <div class="cols">
    {left_html}
    {right_html}
  </div>
  <script>
    {rough_js}
    const RIGHT_COL_MS = {right_col_ms:.2f};
    const SUB_ANIMS = {json.dumps(sub_anims)};
    const COL_DUR_MS = {col_dur_ms:.1f};
    const SUB_DUR_MS = {sub_dur_ms:.1f};
    {type_d_refit_js}
    const colL = document.getElementById('col-l');
    const colR = document.getElementById('col-r');
    const subEls = SUB_ANIMS.map((s) => document.getElementById(s.id));
    window.__SF_ON_TICK = (ms) => {{
      const p1 = Math.max(0, Math.min(1, ms / COL_DUR_MS));
      const p2 = Math.max(0, Math.min(1, (ms - RIGHT_COL_MS) / COL_DUR_MS));
      colL.style.opacity = String(p1);
      colL.style.transform = p1 >= 1 ? 'none' : `translateY(${{((1 - p1) * 16).toFixed(2)}}px)`;
      colR.style.opacity = String(p2);
      colR.style.transform = p2 >= 1 ? 'none' : `translateY(${{((1 - p2) * 16).toFixed(2)}}px)`;
      for (let i = 0; i < SUB_ANIMS.length; i++) {{
        const el = subEls[i];
        if (!el) continue;
        const sp = Math.max(0, Math.min(1, (ms - SUB_ANIMS[i].offset_ms) / SUB_DUR_MS));
        el.style.opacity = sp.toFixed(3);
        el.style.transform = sp >= 1 ? 'none' : `translateY(${{((1 - sp) * 10).toFixed(2)}}px)`;
      }}
    }};
    window.__SF_ON_TICK(0);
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
    tp = cfg.visual_style.typography
    tw, th_h = th.width, th.height
    ts = th.text_style
    font_family = _format_css_font_family(tp.primary_font)
    font_face_css = _build_font_face_css(cfg)
    rough_js = _load_rough_stage_js(cfg)

    trait_kind, trait_color = _resolve_character_trait(episode, None, colors)
    root_vars = _css_root_vars(colors, trait_color)

    if variant.variant_type == "A_visual_conflict_split_contrast":
        bg_css = (
            f"linear-gradient(95deg, {colors['thumb_navy']} 0%, {colors['thumb_navy']} 48%, "
            f"{colors['thumb_yellow']} 48%, {colors['thumb_yellow']} 100%)"
        )
        figure_line = colors["thumb_white"]
        pose = "bracing_pull"
        expr = "worried"
        prop_primary = "iron_anchor"
        prop_secondary = "credit_statement"
        spotlight = colors["thumb_white"]
        spotlight_opacity = "0.24"
        spotlight_border = "none"
    elif variant.variant_type == "B_extreme_emotion_mystery_object":
        bg_css = (
            f"radial-gradient(circle at 72% 42%, {colors['thumb_yellow']}38 0%, "
            f"{colors['thumb_green']} 58%)"
        )
        figure_line = colors["thumb_white"]
        pose = "pointing_callout"
        expr = "shocked"
        prop_primary = "iron_anchor"
        prop_secondary = "warning_stamp"
        spotlight = colors["thumb_white"]
        spotlight_opacity = "0.24"
        spotlight_border = "none"
    else:
        bg_css = (
            f"linear-gradient(90deg, {colors['thumb_white']} 0%, {colors['thumb_white']} 46%, "
            f"{colors['thumb_black']} 46%, {colors['thumb_black']} 100%)"
        )
        figure_line = colors["thumb_black"]
        pose = "straining_lift"
        expr = "worried"
        prop_primary = "iron_anchor"
        prop_secondary = "coin_stack"
        spotlight = colors["thumb_white"]
        spotlight_opacity = "0.94"
        spotlight_border = f"10px solid {colors['thumb_red']}"

    char_svg = _build_character_svg(cfg, pose, expr, trait_kind, trait_color)
    main_prop_svg = _load_prop_svg(cfg, prop_primary)
    sub_prop_svg = _load_prop_svg(cfg, prop_secondary)

    max_thumb_words = th.max_words
    text_upper = html.escape(_clamp_callout_words(variant.thumbnail_text, max_thumb_words))

    # Non-overlapping layout zones keeping bottom-right (x >= 78%, y >= 80%) 100% empty
    txt_left = int(round(tw * 0.038))
    txt_top = int(round(th_h * 0.05))
    txt_w = int(round(tw * 0.50))
    txt_h = int(round(th_h * 0.30))

    char_left = int(round(tw * 0.034))
    char_bottom = int(round(th_h * 0.033))
    char_w = int(round(tw * 0.31))
    char_h = int(round(th_h * 0.60))

    prop_right = int(round(tw * 0.045))
    prop_top = int(round(th_h * 0.12))
    prop_w = int(round(tw * 0.42))
    prop_h = int(round(th_h * 0.61))

    thumb_refit_js = build_post_font_refit_js(
        "refitThumbnailText",
        "    if (textEl) {\n"
        "      window.StoryRough.shrinkToFit(\n"
        f"        textEl, {tp.thumb_title_max_px}, {tp.thumb_title_min_px}\n"
        "      );\n"
        "    }",
    )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  {font_face_css}
  :root {{
    {root_vars}
    --figure-line: {figure_line};
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0; width: {tw}px; height: {th_h}px; overflow: hidden;
    font-family: {font_family};
    background: {bg_css};
  }}
  .text-zone {{
    position: absolute; left: {txt_left}px; top: {txt_top}px;
    width: {txt_w}px; height: {txt_h}px;
    display: flex; align-items: flex-start; justify-content: flex-start;
    font-size: {tp.thumb_title_max_px}px; font-weight: 900; line-height: 1.02;
    color: {ts.fill};
    -webkit-text-stroke: 5px {ts.outline};
    paint-order: stroke fill;
    text-shadow: 0 7px 0 {ts.outline}, 0 12px 22px rgba(0, 0, 0, 0.45);
    letter-spacing: -0.02em;
    overflow: hidden;
  }}
  .foreground-left {{
    position: absolute; left: {char_left}px; bottom: {char_bottom}px;
    width: {char_w}px; height: {char_h}px;
    display: flex; align-items: flex-end; justify-content: center;
  }}
  .conflict-right {{
    position: absolute; right: {prop_right}px; top: {prop_top}px;
    width: {prop_w}px; height: {prop_h}px;
    display: flex; align-items: center; justify-content: center;
  }}
  .thumb-spotlight {{
    position: absolute; width: {int(prop_w * 0.78)}px; height: {int(prop_w * 0.78)}px;
    border-radius: 50%; background: {spotlight}; opacity: {spotlight_opacity};
    border: {spotlight_border};
  }}
  .thumb-prop-main {{
    position: relative; z-index: 2;
    width: {int(prop_w * 0.68)}px; height: {int(prop_w * 0.68)}px;
  }}
  .thumb-prop-sub {{
    position: absolute; left: 0; bottom: 0; z-index: 1;
    width: {int(prop_w * 0.42)}px; height: {int(prop_w * 0.42)}px;
    transform: rotate(-7deg);
  }}
</style>
</head>
<body>
  <div id="thumb-text" class="text-zone">{text_upper}</div>
  <div class="foreground-left">{char_svg}</div>
  <div class="conflict-right">
    <div class="thumb-spotlight"></div>
    <div class="thumb-prop-sub">{sub_prop_svg}</div>
    <div class="thumb-prop-main">{main_prop_svg}</div>
  </div>
  <script>
    {rough_js}
    const textEl = document.getElementById('thumb-text');
    {thumb_refit_js}
  </script>
</body>
</html>
"""


@contextmanager
def launch_stage_browser(cfg: ChannelConfig) -> Iterator[Browser]:
    """Container-safe headless Chromium launcher matching channel='chromium' invariant."""
    from playwright.sync_api import sync_playwright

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
        page.evaluate("() => (document.fonts ? document.fonts.ready.then(() => true) : true)")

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
        theme = resolve_scene_theme(episode, scene, self.cfg)
        html_doc = _build_base_plate_html(
            episode,
            scene,
            self.cfg,
            colors,
            enable_microlife=theme.enable_microlife,
        )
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

    def _count_live_bobble_characters(
        self,
        episode: EpisodeScript,
        scene: Scene,
        *,
        force_overlay: bool = False,
    ) -> int:
        if scene.layout_template in TYPOGRAPHY_CARD_LAYOUTS and not force_overlay:
            return 0
        theme = resolve_scene_theme(episode, scene, self.cfg)
        if not theme.enable_microlife:
            return 0
        if scene.layout_template in STICKY_STRUCTURED_LAYOUTS and not force_overlay:
            payload = scene.layout_payload
            if scene.layout_template in {"chalkboard_stage", "numbered_list_stage"}:
                show_char = (
                    bool(payload.show_character)
                    if (payload is not None and payload.show_character is not None)
                    else bool(scene.characters_in_scene or scene.character_cast)
                )
                if not show_char:
                    return 0
                ref = payload.character if payload is not None else None
                if ref is None and scene.character_cast:
                    ref = scene.character_cast[0]
                style = (
                    ref.style
                    if (ref is not None and ref.style in VALID_CHARACTER_STYLES)
                    else theme.character_style
                )
                return 1 if style == "bobble" else 0
            if scene.layout_template == "hub_spoke_stage":
                center = payload.center if payload is not None else None
                if center is not None:
                    use_char = bool(center.use_character or center.character is not None)
                else:
                    use_char = bool(not scene.prop_ids and scene.characters_in_scene)
                if not use_char:
                    return 0
                ref = center.character if center is not None else None
                if ref is None and scene.character_cast:
                    ref = scene.character_cast[0]
                style = (
                    ref.style
                    if (ref is not None and ref.style in VALID_CHARACTER_STYLES)
                    else theme.character_style
                )
                return 1 if style == "bobble" else 0
            return 0
        if scene.motion_tier == "type_B":
            return 0
        if force_overlay or scene.motion_tier in {"type_A", "static_layered"}:
            colors = resolve_palette_colors(episode, self.cfg)
            cast_specs = _resolve_scene_cast(episode, scene, self.cfg, colors)
            return sum(1 for m in cast_specs if m["style"] == "bobble")
        if scene.motion_tier == "type_C":
            return 1 if theme.character_style == "bobble" else 0
        return 0

    def render_scene_frames(
        self,
        browser: Browser,
        episode: EpisodeScript,
        scene: Scene,
        frames_dir: Path,
        *,
        duration_sec: float | None = None,
        num_frames: int | None = None,
        force_overlay: bool = False,
        layer_offsets_sec: list[float] | None = None,
        speech_duration_sec: float | None = None,
        word_timestamps: Sequence[WordTimestamp] | None = None,
        scene_start_sec: float = 0.0,
    ) -> tuple[Path, int]:
        """Render deterministic PNG frame sequence via virtual JS clock."""
        frames_dir.mkdir(parents=True, exist_ok=True)
        colors = resolve_palette_colors(episode, self.cfg)
        theme = resolve_scene_theme(episode, scene, self.cfg)
        pw_cfg = self.cfg.visual_style.playwright
        dur = scene.duration_sec if duration_sec is None else duration_sec
        eff_speech_dur = (
            speech_duration_sec
            if speech_duration_sec is not None
            else (dur if scene.narration.strip() else 0.0)
        )
        eff_speech_end_ms = max(0.0, float(eff_speech_dur) * 1000.0)
        frame_total = (
            num_frames if num_frames is not None else max(1, int(round(dur * self.cfg.fps)))
        )
        step_ms = 1000.0 / float(self.cfg.fps)

        if scene.layout_template == "section_card" and not force_overlay:
            transparent = False
            html_doc = _build_section_card_html(
                episode,
                scene,
                self.cfg,
                colors,
                layer_offsets_sec=layer_offsets_sec,
            )
            active_windows: list[tuple[float, float]] = [(0.0, 900.0 + step_ms)]
            for idx, ev in enumerate(scene.incremental_layers):
                off = (
                    layer_offsets_sec[idx]
                    if layer_offsets_sec is not None and idx < len(layer_offsets_sec)
                    else ev.offset_sec
                )
                t_ms = max(0.0, off * 1000.0)
                active_windows.append((t_ms, t_ms + 500.0 + step_ms))
        elif scene.layout_template == "impact_text" and not force_overlay:
            transparent = False
            html_doc = _build_impact_text_html(
                episode,
                scene,
                self.cfg,
                colors,
                layer_offsets_sec=layer_offsets_sec,
            )
            active_windows = [(0.0, 1000.0 + step_ms)]
            for idx, ev in enumerate(scene.incremental_layers):
                off = (
                    layer_offsets_sec[idx]
                    if layer_offsets_sec is not None and idx < len(layer_offsets_sec)
                    else ev.offset_sec
                )
                t_ms = max(0.0, off * 1000.0)
                active_windows.append((t_ms, t_ms + 1000.0 + step_ms))
        elif scene.layout_template == "rapid_word_flash" and not force_overlay:
            transparent = False
            html_doc = _build_rapid_word_flash_html(
                episode,
                scene,
                self.cfg,
                colors,
                layer_offsets_sec=layer_offsets_sec,
                duration_sec=dur,
                word_timestamps=word_timestamps,
                scene_start_sec=scene_start_sec,
            )
            beats = _resolve_rapid_word_flash_beats(
                scene,
                layer_offsets_sec,
                duration_sec=dur,
                word_timestamps=word_timestamps,
                scene_start_sec=scene_start_sec,
            )
            active_windows = [(0.0, 220.0 + step_ms)]
            for beat in beats:
                t_ms = max(0.0, float(beat["offset_ms"]))
                active_windows.append((t_ms, t_ms + 220.0 + step_ms))
        elif scene.layout_template in STICKY_STRUCTURED_LAYOUTS and not force_overlay:
            transparent = False
            html_doc = build_sticky_layout_html(
                episode,
                scene,
                self.cfg,
                colors,
                duration_sec=dur,
                layer_offsets_sec=layer_offsets_sec,
                speech_duration_sec=eff_speech_dur,
                enable_microlife=theme.enable_microlife,
            )
            active_windows = compute_sticky_layout_active_windows(
                scene,
                self.cfg,
                duration_sec=dur,
                layer_offsets_sec=layer_offsets_sec,
                episode=episode,
            )
        elif force_overlay or scene.motion_tier in {"type_A", "static_layered"}:
            transparent = pw_cfg.omit_background
            html_doc = _build_overlay_html(
                episode,
                scene,
                self.cfg,
                colors,
                layer_offsets_sec=layer_offsets_sec,
                duration_sec=dur,
                speech_duration_sec=eff_speech_dur,
                enable_microlife=theme.enable_microlife,
                word_timestamps=word_timestamps,
                scene_start_sec=scene_start_sec,
            )
            html_doc = apply_sub_beat_progression(
                html_doc,
                resolve_scene_sub_beats(episode, scene, duration_sec=dur),
            )
            active_windows = compute_overlay_active_windows(
                scene,
                self.cfg,
                duration_sec=dur,
                layer_offsets_sec=layer_offsets_sec,
                word_timestamps=word_timestamps,
                scene_start_sec=scene_start_sec,
                episode=episode,
            )
        elif scene.motion_tier == "type_C":
            transparent = False
            html_doc = _build_type_c_html(
                scene,
                self.cfg,
                colors,
                episode=episode,
                duration_sec=dur,
                speech_duration_sec=eff_speech_dur,
                enable_microlife=theme.enable_microlife,
            )
            hold_ms = self.cfg.visual_style.motion_tiers.type_C_min_hold_sec * 1000.0
            draw_ms = max(400.0, dur * 1000.0 - hold_ms)
            active_windows = [(0.0, draw_ms + 2.0 * step_ms)]
        else:
            transparent = False
            html_doc = _build_type_d_html(
                scene, self.cfg, colors, episode=episode, duration_sec=dur
            )
            active_windows = compute_type_d_active_windows(scene, self.cfg, duration_sec=dur)

        bobble_count = self._count_live_bobble_characters(
            episode, scene, force_overlay=force_overlay
        )
        html_file = frames_dir / "_stage.html"
        ctx, page = self._new_page(browser, self.cfg.width, self.cfg.height)
        try:
            self._load_html(page, html_file, html_doc)
            last_captured: Path | None = None
            prev_ml_state: tuple[tuple[bool, bool], ...] | None = None
            for idx in range(frame_total):
                t_ms = idx * step_ms
                page.evaluate(f"window.__SF_STEP_TO({t_ms:.4f})")
                frame_path = frames_dir / f"frame_{idx:06d}.png"
                ml_state = (
                    compute_bobble_microlife_state(t_ms, eff_speech_end_ms, bobble_count)
                    if bobble_count > 0
                    else ()
                )
                ml_changed = bobble_count > 0 and ml_state != prev_ml_state
                is_active = (
                    idx == 0
                    or idx == (frame_total - 1)
                    or ml_changed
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
                prev_ml_state = ml_state
        finally:
            ctx.close()
            if html_file.exists():
                html_file.unlink()
        return frames_dir, frame_total

    def render_thumbnails(
        self,
        episode: EpisodeScript,
        output_dir: Path,
    ) -> list[dict[str, Any]]:
        """Render and Pillow/OpenCV polish all 3 thumbnail variants (A/B/C)."""
        from scripts.render.opencv_compositor import polish_thumbnail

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
