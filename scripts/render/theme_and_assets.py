"""Single-source theme resolution, asset constants, contrast, refit JS, and payload traversal."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Iterator, Sequence

from scripts.core.contracts import ChannelConfig, EpisodeScript, Scene
from scripts.render.sticker_library import list_sticker_ids

STICKY_STRUCTURED_LAYOUTS = frozenset(
    {
        "chalkboard_stage",
        "numbered_list_stage",
        "split_divider_stage",
        "flow_diagram_stage",
        "hub_spoke_stage",
        "equation_stage",
        "evidence_card",
        "media_spotlight",
    }
)
TYPOGRAPHY_CARD_LAYOUTS = frozenset({"section_card", "impact_text", "rapid_word_flash"})
LAYOUT_INTRINSIC_STICKY_DEFAULTS = STICKY_STRUCTURED_LAYOUTS | frozenset({"rapid_word_flash"})
STICKY_VISUAL_PRESETS = frozenset({"sticky_academy", "sticky_academy_v2"})
STICKER_BOARD_PRESETS = frozenset({"sticky_academy_v2"})
CARD_FRAME_LAYOUTS = frozenset({"evidence_card", "numbered_list_stage", "chart_focus"})

VALID_CHARACTER_STYLES = frozenset({"stick", "bobble", "pill_bobble"})
VALID_CANVAS_STYLES = frozenset({"paper", "clean_white"})
VALID_FONT_STYLES = frozenset({"primary", "rounded"})
VALID_POSES = frozenset(
    {
        "standing_explain",
        "bracing_pull",
        "pointing_callout",
        "leaning_inspect",
        "head_scratch",
        "arms_crossed_skeptic",
        "straining_lift",
    }
)
VALID_PILL_BOBBLE_POSES = frozenset(
    {
        "thinking",
        "happy_wave",
        "shocked",
        "crying_oops",
        "sweating_nervous",
        "facepalm",
        "shrug_confused",
        "pointing_explain",
        "teacher_board",
        "holding_cart",
        "confident_arms_crossed",
        "dizzy_overwhelmed",
    }
)
ALL_VALID_POSES = VALID_POSES | VALID_PILL_BOBBLE_POSES
VALID_EXPRESSIONS = frozenset(
    {"curious", "worried", "shocked", "realization", "calm", "confident"}
)


def valid_sticker_ids(repo_root: Path | None = None) -> frozenset[str]:
    """Return all sticker IDs registered in assets/stickers/catalog.json."""
    return frozenset(list_sticker_ids(repo_root=repo_root))

BUNDLED_FONT_FILES = (
    "Fredoka-SemiBold.woff2",
    "Fredoka-Bold.woff2",
    "Fredoka-Variable.ttf",
)

_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{6})$")
_DEFAULT_FONT_STACK = '"Inter", "DejaVu Sans", "Liberation Sans", sans-serif'
_TONE_COLOR_KEY_MAP: dict[str, str] = {
    "primary": "cobalt",
    "cobalt": "cobalt",
    "warning": "warning",
    "positive": "positive",
    "accent": "accent",
    "highlight": "highlight",
    "yellow": "thumb_yellow",
    "thumb_yellow": "thumb_yellow",
    "ink": "ink",
}
_LIGHT_TONE_FALLBACKS = frozenset({"accent", "highlight", "yellow", "thumb_yellow"})


@dataclass(frozen=True)
class ResolvedSceneTheme:
    canvas_style: str
    font_style: str
    font_family: str
    character_style: str
    show_ground_line: bool = True
    show_prop_card: bool = True
    show_focal_halo: bool = True
    show_callout_pill: bool = True
    enable_microlife: bool = True
    open_canvas: bool = False
    static_camera_lock: bool = False


def is_static_camera_locked(
    episode: EpisodeScript | None,
    scene: Scene | None = None,
) -> bool:
    """Return True when Static Camera Lock applies (sticky_academy_v2)."""
    del scene
    return bool(episode is not None and episode.visual_preset in STICKER_BOARD_PRESETS)


def format_css_font_family(raw_stack: str) -> str:
    """Sanitize a CSS font-family stack without HTML-escaping quotes inside <style>."""
    cleaned = re.sub(r"[<>;{}\r\n]", "", raw_stack).strip()
    if not cleaned:
        return _DEFAULT_FONT_STACK
    lower_tail = cleaned.rsplit(",", 1)[-1].strip().lower()
    if lower_tail != "sans-serif":
        cleaned = f"{cleaned}, sans-serif"
    return cleaned


def resolve_scene_theme(
    episode: EpisodeScript | None,
    scene: Scene,
    cfg: ChannelConfig,
) -> ResolvedSceneTheme:
    """Resolve canvas, font, and character style using strict 4-tier precedence."""
    sl = cfg.visual_style.stage_layout
    tp = cfg.visual_style.typography
    ch = cfg.visual_style.characters

    preset = episode.visual_preset if episode is not None else None
    is_sticky_preset = preset in STICKY_VISUAL_PRESETS
    is_sticker_board = preset in STICKER_BOARD_PRESETS
    is_layout_sticky = (
        scene.layout_template in LAYOUT_INTRINSIC_STICKY_DEFAULTS
        and preset != "classic_stick"
    )
    use_sticky_defaults = is_sticky_preset or is_layout_sticky

    if scene.canvas_style in VALID_CANVAS_STYLES:
        canvas_style = scene.canvas_style
    elif use_sticky_defaults:
        canvas_style = "clean_white"
    elif sl.canvas_surface in VALID_CANVAS_STYLES:
        canvas_style = sl.canvas_surface
    else:
        canvas_style = "paper"

    if scene.font_style in VALID_FONT_STYLES:
        font_style = scene.font_style
    elif use_sticky_defaults:
        font_style = "rounded"
    elif sl.use_rounded_font:
        font_style = "rounded"
    else:
        font_style = "primary"

    if scene.character_style in VALID_CHARACTER_STYLES:
        character_style = scene.character_style
    elif use_sticky_defaults:
        character_style = "bobble"
    elif ch.style in VALID_CHARACTER_STYLES:
        character_style = ch.style
    else:
        character_style = "stick"

    default_chrome = not is_sticker_board
    chrome = scene.stage_chrome
    show_ground_line = (
        bool(chrome.show_ground_line)
        if chrome is not None and chrome.show_ground_line is not None
        else default_chrome
    )
    show_prop_card = (
        bool(chrome.show_prop_card)
        if chrome is not None and chrome.show_prop_card is not None
        else default_chrome
    )
    show_focal_halo = (
        bool(chrome.show_focal_halo)
        if chrome is not None and chrome.show_focal_halo is not None
        else default_chrome
    )
    show_callout_pill = (
        bool(chrome.show_callout_pill)
        if chrome is not None and chrome.show_callout_pill is not None
        else default_chrome
    )
    enable_microlife = (
        bool(scene.enable_microlife)
        if scene.enable_microlife is not None
        else (not is_sticker_board)
    )

    open_canvas = is_sticker_board and (scene.layout_template not in CARD_FRAME_LAYOUTS)
    static_camera_lock = is_static_camera_locked(episode, scene)

    raw_stack = tp.rounded_font if font_style == "rounded" else tp.primary_font
    return ResolvedSceneTheme(
        canvas_style=canvas_style,
        font_style=font_style,
        font_family=format_css_font_family(raw_stack),
        character_style=character_style,
        show_ground_line=show_ground_line,
        show_prop_card=show_prop_card,
        show_focal_halo=show_focal_halo,
        show_callout_pill=show_callout_pill,
        enable_microlife=enable_microlife,
        open_canvas=open_canvas,
        static_camera_lock=static_camera_lock,
    )


def iter_layout_payload_refs(scene: Scene) -> Iterator[tuple[str, Any]]:
    """Yield (kind, value) asset and character references from scene.layout_payload."""
    payload = scene.layout_payload
    if payload is None:
        return

    for item in payload.items:
        if item.prop_id:
            yield ("prop", item.prop_id)
        if item.stamp_id:
            yield ("stamp", item.stamp_id)

    for col in (payload.left, payload.right):
        if col is None:
            continue
        if col.prop_id:
            yield ("prop", col.prop_id)
        if col.stamp_id:
            yield ("stamp", col.stamp_id)
        if col.quantity_grid is not None:
            if col.quantity_grid.prop_id:
                yield ("prop", col.quantity_grid.prop_id)
            if col.quantity_grid.face_overlay:
                yield ("face_overlay", col.quantity_grid.face_overlay)

    for node in payload.nodes:
        if node.prop_id:
            yield ("prop", node.prop_id)
        if node.stamp_id:
            yield ("stamp", node.stamp_id)

    if payload.center is not None and payload.center.prop_id:
        yield ("prop", payload.center.prop_id)

    for spoke in payload.spokes:
        if spoke.prop_id:
            yield ("prop", spoke.prop_id)
        if spoke.stamp_id:
            yield ("stamp", spoke.stamp_id)

    rhs_terms = (payload.rhs,) if payload.rhs is not None else ()
    for term in (*payload.lhs, *rhs_terms):
        if term.prop_id:
            yield ("prop", term.prop_id)
        if term.stamp_id:
            yield ("stamp", term.stamp_id)

    for st in payload.stamps:
        if st.stamp_id:
            yield ("stamp", st.stamp_id)

    for ref in (
        payload.character,
        payload.center.character if payload.center is not None else None,
    ):
        if ref is not None:
            yield ("character", ref)


def iter_layout_payload_offsets(scene: Scene) -> Iterator[tuple[str, float]]:
    """Yield (field_path, offset_sec) for every explicit offset inside scene.layout_payload."""
    payload = scene.layout_payload
    if payload is None:
        return

    for idx, item in enumerate(payload.items):
        if item.offset_sec is not None:
            yield (f"layout_payload.items[{idx}]", float(item.offset_sec))

    if payload.left is not None and payload.left.offset_sec is not None:
        yield ("layout_payload.left", float(payload.left.offset_sec))
    if payload.right is not None and payload.right.offset_sec is not None:
        yield ("layout_payload.right", float(payload.right.offset_sec))

    for idx, node in enumerate(payload.nodes):
        if node.offset_sec is not None:
            yield (f"layout_payload.nodes[{idx}]", float(node.offset_sec))
    for idx, edge in enumerate(payload.edges):
        if edge.offset_sec is not None:
            yield (f"layout_payload.edges[{idx}]", float(edge.offset_sec))
    for idx, spoke in enumerate(payload.spokes):
        if spoke.offset_sec is not None:
            yield (f"layout_payload.spokes[{idx}]", float(spoke.offset_sec))
    for idx, term in enumerate(payload.lhs):
        if term.offset_sec is not None:
            yield (f"layout_payload.lhs[{idx}]", float(term.offset_sec))
    if payload.rhs is not None and payload.rhs.offset_sec is not None:
        yield ("layout_payload.rhs", float(payload.rhs.offset_sec))
    for idx, st in enumerate(payload.stamps):
        if st.offset_sec is not None:
            yield (f"layout_payload.stamps[{idx}]", float(st.offset_sec))


def wcag_relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.x relative luminance for a 6-digit RGB hex color string."""
    match = _HEX_RE.fullmatch(hex_color.strip())
    if not match:
        raise ValueError(f"Invalid 6-digit hex color: {hex_color!r}")
    raw = match.group(1)
    channels = [int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def wcag_contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute WCAG 2.x contrast ratio between two 6-digit RGB hex colors."""
    la = wcag_relative_luminance(hex_a)
    lb = wcag_relative_luminance(hex_b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def resolve_tone_foreground(tone: str | None, colors: dict[str, str]) -> str:
    """Return high-contrast CSS foreground var ('var(--ink)' or 'var(--white)') for a tone fill."""
    raw = (tone or "primary").strip()
    low = raw.lower()
    if raw.startswith("#"):
        bg_hex = raw
    else:
        mapped_key = _TONE_COLOR_KEY_MAP.get(low, low)
        bg_hex = colors.get(mapped_key, "")
        if not bg_hex and low == "yellow":
            bg_hex = colors.get("accent") or colors.get("highlight") or ""
        elif not bg_hex and low == "primary":
            bg_hex = colors.get("primary") or ""

    ink_hex = colors.get("ink", "")
    white_hex = colors.get("thumb_white") or colors.get("clean_white") or ""
    ink_lum = wcag_relative_luminance(ink_hex) if _HEX_RE.fullmatch(ink_hex.strip()) else 0.0123
    white_lum = (
        wcag_relative_luminance(white_hex) if _HEX_RE.fullmatch(white_hex.strip()) else 1.0
    )

    if _HEX_RE.fullmatch(bg_hex.strip()):
        bg_lum = wcag_relative_luminance(bg_hex)
        cr_ink = (max(bg_lum, ink_lum) + 0.05) / (min(bg_lum, ink_lum) + 0.05)
        cr_white = (max(bg_lum, white_lum) + 0.05) / (min(bg_lum, white_lum) + 0.05)
        return "var(--ink)" if cr_ink >= cr_white else "var(--white)"

    return "var(--ink)" if low in _LIGHT_TONE_FALLBACKS else "var(--white)"


def build_post_font_refit_js(refit_fn_name: str, body_js: str) -> str:
    """Build JS running text refit immediately and again once document.fonts.ready resolves."""
    return (
        f"function {refit_fn_name}() {{\n"
        f"{body_js}\n"
        f"}}\n"
        f"{refit_fn_name}();\n"
        f"if (document.fonts && document.fonts.ready) {{\n"
        f"  document.fonts.ready.then({refit_fn_name});\n"
        f"}}"
    )


DEFAULT_SUB_BEAT_MIN_SEC = 2.5
DEFAULT_SUB_BEAT_MAX_SEC = 3.5
DEFAULT_SUB_BEAT_TARGET_SEC = 3.0

SUB_BEAT_STEP_CSS = (
    '  body[data-sub-beats="enabled"] [data-beat] {\n'
    "    transition: none !important;\n"
    "    animation: none !important;\n"
    "  }\n"
    '  body[data-sub-beats="enabled"] [data-beat].beat-hidden {\n'
    "    opacity: 0 !important;\n"
    "    visibility: hidden !important;\n"
    "  }"
)


@dataclass(frozen=True)
class SubBeat:
    """Deterministic sub-beat slot with exact scene duration conservation."""

    index: int
    start_sec: float
    duration_sec: float
    end_sec: float
    label: str = ""


def compute_sub_beats(
    duration_sec: float,
    *,
    visual_preset: str | None = None,
    min_beat_sec: float = DEFAULT_SUB_BEAT_MIN_SEC,
    max_beat_sec: float = DEFAULT_SUB_BEAT_MAX_SEC,
    target_beat_sec: float = DEFAULT_SUB_BEAT_TARGET_SEC,
) -> tuple[SubBeat, ...]:
    """Partition a scene duration into progressive sub-beats for sticky_academy_v2.

    Returns an empty tuple for non-v2 presets or non-positive durations.
    Guarantees exact duration conservation: ``sum(b.duration_sec) == duration_sec``.
    """
    if visual_preset not in STICKER_BOARD_PRESETS:
        return ()
    dur = float(duration_sec)
    if dur <= 0.0:
        return ()
    lo = max(0.1, float(min_beat_sec))
    hi = max(lo, float(max_beat_sec))
    target = min(hi, max(lo, float(target_beat_sec)))

    if dur <= hi:
        count = 1
    else:
        min_n = max(1, math.ceil(dur / hi - 1e-9))
        max_n = max(1, math.floor(dur / lo + 1e-9))
        if min_n <= max_n:
            desired = max(min_n, min(max_n, int(round(dur / target))))
            count = desired
        else:
            # Edge window (e.g. 3.5s < dur < 5.0s): keep beats <= max_beat_sec
            # and strictly positive without violating duration conservation.
            count = min_n

    step = dur / float(count)
    beats: list[SubBeat] = []
    acc = 0.0
    for idx in range(count):
        start = acc
        if idx == count - 1:
            beat_dur = max(0.0, dur - acc)
            end = dur
        else:
            beat_dur = step
            end = start + beat_dur
        acc = end
        beats.append(
            SubBeat(
                index=idx,
                start_sec=start,
                duration_sec=beat_dur,
                end_sec=end,
                label=f"beat_{idx}",
            )
        )
    return tuple(beats)


def resolve_scene_sub_beats(
    episode: EpisodeScript | None,
    scene: Scene,
    *,
    duration_sec: float | None = None,
    min_beat_sec: float = DEFAULT_SUB_BEAT_MIN_SEC,
    max_beat_sec: float = DEFAULT_SUB_BEAT_MAX_SEC,
    target_beat_sec: float = DEFAULT_SUB_BEAT_TARGET_SEC,
) -> tuple[SubBeat, ...]:
    """Resolve deterministic sub-beats strictly gated behind sticky_academy_v2."""
    preset = episode.visual_preset if episode is not None else None
    if preset not in STICKER_BOARD_PRESETS:
        return ()
    dur = float(scene.duration_sec if duration_sec is None else duration_sec)
    return compute_sub_beats(
        dur,
        visual_preset=preset,
        min_beat_sec=min_beat_sec,
        max_beat_sec=max_beat_sec,
        target_beat_sec=target_beat_sec,
    )


def compute_sub_beat_active_windows(
    sub_beats: Sequence[SubBeat],
    fps: float,
) -> list[tuple[float, float]]:
    """Return crisp single-frame active windows (ms) at each sub-beat boundary."""
    if not sub_beats:
        return []
    step_ms = 1000.0 / max(1.0, float(fps))
    return [(b.start_sec * 1000.0, b.start_sec * 1000.0 + step_ms) for b in sub_beats]


def build_sub_beat_driver_js(sub_beats: Sequence[SubBeat]) -> str:
    """Build instant state-toggle JS (zero fade, zero shake, zero SFX) for sub-beats."""
    payload = [
        {"index": b.index, "startMs": round(b.start_sec * 1000.0, 3)}
        for b in sub_beats
    ]
    beats_json = json.dumps(payload, separators=(",", ":"))
    return (
        "(() => {\n"
        f"  const SF_SUB_BEATS = {beats_json};\n"
        "  const beatEls = Array.from(document.querySelectorAll('[data-beat]'));\n"
        "  const applyBeat = (ms) => {\n"
        "    let active = 0;\n"
        "    for (let i = 0; i < SF_SUB_BEATS.length; i++) {\n"
        "      if (ms + 0.001 >= SF_SUB_BEATS[i].startMs) active = SF_SUB_BEATS[i].index;\n"
        "    }\n"
        "    if (document.body) {\n"
        "      document.body.setAttribute('data-active-beat', String(active));\n"
        "    }\n"
        "    for (const el of beatEls) {\n"
        "      const req = parseInt(el.getAttribute('data-beat') || '0', 10);\n"
        "      const visible = Number.isNaN(req) ? true : active >= req;\n"
        "      el.classList.toggle('beat-hidden', !visible);\n"
        "      el.setAttribute('data-beat-visible', visible ? 'true' : 'false');\n"
        "    }\n"
        "  };\n"
        "  const origStep = window.__SF_STEP_TO;\n"
        "  if (typeof origStep === 'function') {\n"
        "    window.__SF_STEP_TO = (ms) => {\n"
        "      applyBeat(ms);\n"
        "      return origStep(ms);\n"
        "    };\n"
        "  }\n"
        "  applyBeat(0);\n"
        "})();"
    )


def apply_sub_beat_progression(html_doc: str, sub_beats: Sequence[SubBeat]) -> str:
    """Inject sticky_academy_v2 sub-beat attributes, step CSS, and driver JS into HTML."""
    if not sub_beats:
        return html_doc
    attr_str = (
        f' data-sub-beats="enabled" data-sub-beat-count="{len(sub_beats)}"'
        ' data-active-beat="0"'
    )
    out = re.sub(r"<body([^>]*)>", rf"<body\1{attr_str}>", html_doc, count=1)
    if "</style>" in out:
        out = out.replace("</style>", f"{SUB_BEAT_STEP_CSS}\n</style>", 1)
    driver_tag = f"<script>\n{build_sub_beat_driver_js(sub_beats)}\n</script>\n"
    if "</body>" in out:
        out = out.replace("</body>", f"{driver_tag}</body>", 1)
    return out


ASSET_MANIFEST_REL_PATH = Path("assets/manifest.json")
BACKDROP_CATALOG_REL_PATH = Path("assets/backdrops/catalog.json")
PATTERN_INTERRUPT_MIN_SEC = 60.0
PATTERN_INTERRUPT_MAX_SEC = 90.0
PATTERN_INTERRUPT_TARGET_SEC = 75.0
PATTERN_INTERRUPT_LAYOUTS = ("full_bleed_scene", "chalkboard_stage", "media_spotlight")


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _resolve_repo_root(repo_root: Path | None) -> Path:
    return Path(repo_root).resolve() if repo_root is not None else _default_repo_root()


def resolve_asset_path_safe(rel_path: str, repo_root: Path | None = None) -> Path:
    """Resolve an asset path relative to repo_root/assets, rejecting traversal."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError("Asset path must be a non-empty string")
    raw = rel_path.strip().replace("\\", "/")
    if "://" in raw:
        raise ValueError(f"Asset path must be local relative, not URL: {rel_path!r}")
    pure = PurePosixPath(raw)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"Asset path escapes assets/: {rel_path!r}")
    root = _resolve_repo_root(repo_root)
    assets_dir = (root / "assets").resolve()
    parts = pure.parts
    if parts and parts[0] == "assets":
        candidate = (root / pure).resolve()
    else:
        candidate = (assets_dir / pure).resolve()
    if not candidate.is_relative_to(assets_dir):
        raise ValueError(f"Resolved asset path escapes assets/: {rel_path!r}")
    return candidate


@lru_cache(maxsize=8)
def _load_asset_manifest_cached(root_str: str) -> dict[str, Any]:
    path = Path(root_str) / ASSET_MANIFEST_REL_PATH
    if not path.is_file():
        return {"schema_version": "0.0.0", "counts": {"total": 0}, "assets": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"schema_version": "0.0.0", "counts": {"total": 0}, "assets": []}
    if not isinstance(data, dict):
        return {"schema_version": "0.0.0", "counts": {"total": 0}, "assets": []}
    return data


def load_asset_manifest(repo_root: Path | None = None) -> dict[str, Any]:
    """Load and cache assets/manifest.json safely."""
    root = _resolve_repo_root(repo_root)
    return _load_asset_manifest_cached(str(root))


def query_manifest_assets(
    *,
    layer_type: str | None = None,
    category: str | None = None,
    tags: Sequence[str] | None = None,
    mood: str | None = None,
    repo_root: Path | None = None,
) -> list[dict[str, Any]]:
    """Query assets/manifest.json by layer_type, category, tags, and optional mood.

    Never requires ``mood`` to be present on manifest entries (0/75 vector entries
    currently declare ``mood``). Rejects/skips any entry whose path escapes ``assets/``.
    """
    root = _resolve_repo_root(repo_root)
    manifest = _load_asset_manifest_cached(str(root))
    raw_entries = manifest.get("assets", [])
    if not isinstance(raw_entries, list):
        return []
    req_layer = layer_type.strip().lower() if isinstance(layer_type, str) else None
    req_cat = category.strip().lower() if isinstance(category, str) else None
    req_mood = mood.strip().lower() if isinstance(mood, str) else None
    req_tags = {t.strip().lower() for t in (tags or ()) if isinstance(t, str) and t.strip()}

    matches: list[dict[str, Any]] = []
    for entry in raw_entries:
        if not isinstance(entry, dict):
            continue
        if req_layer and str(entry.get("layer_type", "")).strip().lower() != req_layer:
            continue
        if req_cat and str(entry.get("category", "")).strip().lower() != req_cat:
            continue
        if req_mood is not None:
            entry_mood = entry.get("mood")
            if not isinstance(entry_mood, str) or entry_mood.strip().lower() != req_mood:
                continue
        if req_tags:
            raw_tags = entry.get("tags")
            entry_tags = (
                {t.strip().lower() for t in raw_tags if isinstance(t, str)}
                if isinstance(raw_tags, list)
                else set()
            )
            if not req_tags.issubset(entry_tags):
                continue
        rel_path = entry.get("path")
        if not isinstance(rel_path, str):
            continue
        try:
            resolve_asset_path_safe(rel_path, repo_root=root)
        except ValueError:
            continue
        matches.append(dict(entry))
    return matches


@lru_cache(maxsize=8)
def _load_backdrop_catalog_cached(root_str: str) -> tuple[dict[str, Any], ...]:
    path = Path(root_str) / BACKDROP_CATALOG_REL_PATH
    if not path.is_file():
        return ()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ()
    raw_entries = data.get("entries", []) if isinstance(data, dict) else []
    if not isinstance(raw_entries, list):
        return ()
    return tuple(dict(e) for e in raw_entries if isinstance(e, dict))


def load_backdrop_catalog(repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Load and cache assets/backdrops/catalog.json entries."""
    root = _resolve_repo_root(repo_root)
    return list(_load_backdrop_catalog_cached(str(root)))


def resolve_backdrop_asset(
    backdrop_id: str | None = None,
    *,
    category: str | None = None,
    mood: str | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any] | None:
    """Resolve a real backdrop entry safely, or return None when backdrops are empty."""
    root = _resolve_repo_root(repo_root)
    req_id = backdrop_id.strip() if isinstance(backdrop_id, str) and backdrop_id.strip() else None
    req_cat = category.strip().lower() if isinstance(category, str) and category.strip() else None
    req_mood = mood.strip().lower() if isinstance(mood, str) and mood.strip() else None

    for entry in _load_backdrop_catalog_cached(str(root)):
        if req_id and str(entry.get("id", "")).strip() != req_id:
            continue
        if req_cat and str(entry.get("category", "")).strip().lower() != req_cat:
            continue
        if req_mood is not None:
            em = entry.get("mood")
            if not isinstance(em, str) or em.strip().lower() != req_mood:
                continue
        rel_file = entry.get("file") or entry.get("path")
        if not isinstance(rel_file, str) or not rel_file.strip():
            continue
        rel_norm = (
            rel_file
            if rel_file.startswith(("assets/", "backdrops/"))
            else f"backdrops/{rel_file}"
        )
        try:
            resolved = resolve_asset_path_safe(rel_norm, repo_root=root)
        except ValueError:
            continue
        if not resolved.is_file():
            continue
        out = dict(entry)
        out["resolved_path"] = resolved
        return out

    manifest_hits = query_manifest_assets(
        layer_type="backdrop",
        category=category,
        mood=mood,
        repo_root=root,
    )
    for entry in manifest_hits:
        if req_id and str(entry.get("id", "")).strip() != req_id:
            continue
        rel_path = entry.get("path")
        if not isinstance(rel_path, str):
            continue
        try:
            resolved = resolve_asset_path_safe(rel_path, repo_root=root)
        except ValueError:
            continue
        if not resolved.is_file():
            continue
        out = dict(entry)
        out["resolved_path"] = resolved
        return out
    return None


@dataclass(frozen=True)
class PatternInterruptWindow:
    """Deterministic pattern-interrupt slot scheduled on a 60-90s cadence."""

    index: int
    start_sec: float
    end_sec: float
    layout_hint: str
    scene_number: int | None = None
    trigger_reason: str = "cadence"


def _extract_timeline_spans(
    scenes_or_durations: Sequence[Any],
) -> list[tuple[float, float, int | None]]:
    spans: list[tuple[float, float, int | None]] = []
    cursor = 0.0
    for item in scenes_or_durations:
        scene_num: int | None = None
        if isinstance(item, (int, float)):
            dur = float(item)
        elif isinstance(item, dict):
            dur = float(item.get("duration_sec", 0.0))
            raw_num = item.get("scene_number")
            scene_num = int(raw_num) if raw_num is not None else None
        else:
            dur = float(getattr(item, "duration_sec", 0.0))
            raw_num = getattr(item, "scene_number", None)
            scene_num = int(raw_num) if raw_num is not None else None
        if dur <= 0.0:
            continue
        spans.append((cursor, cursor + dur, scene_num))
        cursor += dur
    return spans


def schedule_pattern_interrupts(
    scenes_or_durations: Sequence[Any],
    *,
    visual_preset: str | None = None,
    min_interval_sec: float = PATTERN_INTERRUPT_MIN_SEC,
    max_interval_sec: float = PATTERN_INTERRUPT_MAX_SEC,
    target_interval_sec: float = PATTERN_INTERRUPT_TARGET_SEC,
    layouts: Sequence[str] = PATTERN_INTERRUPT_LAYOUTS,
) -> tuple[PatternInterruptWindow, ...]:
    """Deterministically schedule pattern interrupts every 60-90s for sticky_academy_v2.

    Returns an empty tuple for legacy presets or timelines shorter than ``min_interval_sec``.
    """
    if visual_preset not in STICKER_BOARD_PRESETS:
        return ()
    spans = _extract_timeline_spans(scenes_or_durations)
    if not spans:
        return ()
    total_sec = spans[-1][1]
    lo = max(1.0, float(min_interval_sec))
    hi = max(lo, float(max_interval_sec))
    target = min(hi, max(lo, float(target_interval_sec)))
    if total_sec < lo:
        return ()
    layout_pool = tuple(layouts) or PATTERN_INTERRUPT_LAYOUTS

    windows: list[PatternInterruptWindow] = []
    last_sec = 0.0
    while last_sec + lo <= total_sec + 1e-6:
        win_lo = last_sec + lo
        win_hi = min(total_sec, last_sec + hi)
        ideal = min(total_sec, last_sec + target)
        candidates = [s for s in spans if win_lo - 1e-6 <= s[0] <= win_hi + 1e-6]
        if candidates:
            chosen = min(candidates, key=lambda s: abs(s[0] - ideal))
            start, end, scene_num = chosen
        else:
            start = ideal
            matching = [s for s in spans if s[0] <= start < s[1]]
            end = matching[0][1] if matching else total_sec
            scene_num = matching[0][2] if matching else None
            if end <= start:
                break
        idx = len(windows)
        windows.append(
            PatternInterruptWindow(
                index=idx,
                start_sec=round(start, 3),
                end_sec=round(end, 3),
                layout_hint=layout_pool[idx % len(layout_pool)],
                scene_number=scene_num,
                trigger_reason="cadence",
            )
        )
        last_sec = start
        if last_sec + lo > total_sec + 1e-6:
            break
    return tuple(windows)


