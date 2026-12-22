"""Strangler-Fig media_spotlight layout: CC0 photo cards, HTML/CSS mockups, and mini stat charts."""

from __future__ import annotations

import base64
import html
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from scripts.core.contracts import ChannelConfig, EpisodeScript, MediaCardSpec, Scene
from scripts.render.theme_and_assets import STICKER_BOARD_PRESETS

MEDIA_CARD_KINDS = frozenset({"photo_card", "retail_aisle_sign", "receipt_card", "mini_stat_chart"})
ALLOWED_PHOTO_LICENSES = frozenset({"CC0", "Unsplash", "Pexels", "Wikimedia-CC0", "Public-Domain"})
PHOTO_MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                    ".webp": "image/webp"}
ATTRIBUTION_FILENAME = "attribution.json"
MEDIA_BANK_REL_DIR = Path("assets/media_bank")
CARD_POP_MS = 120.0

_EXTRA_MEDIA_ROOTS: list[Path] = []


def is_media_clean_white_opening(episode: EpisodeScript, scene: Scene, cfg: ChannelConfig) -> bool:
    """True when the thumbnail_mirror opening must render on the clean white v2 canvas."""
    del scene, cfg
    return getattr(episode, "visual_preset", None) in STICKER_BOARD_PRESETS


@contextmanager
def extra_media_root(root: Path) -> Iterator[Path]:
    """Temporarily register an extra local media root (used by synthetic DOM/unit fixtures)."""
    resolved = Path(root).resolve()
    _EXTRA_MEDIA_ROOTS.append(resolved)
    try:
        yield resolved
    finally:
        _EXTRA_MEDIA_ROOTS.remove(resolved)


def register_media_root(root: Path) -> Path:
    """Register a process-wide extra local media root (synthetic DOM matrix fixtures)."""
    resolved = Path(root).resolve()
    if resolved not in _EXTRA_MEDIA_ROOTS:
        _EXTRA_MEDIA_ROOTS.append(resolved)
    return resolved


def write_synthetic_photo_fixture(root: Path, rel_file: str = "synthetic_shelf.png") -> str:
    """Write a tiny deterministic solid-colour PNG plus CC0 attribution (tests/DOM matrix only)."""
    import struct
    import zlib

    root.mkdir(parents=True, exist_ok=True)
    w, h = 64, 40
    raw = b"".join(
        b"\x00" + b"".join(bytes((200 - y, 160 + (x % 16) * 4, 110)) for x in range(w))
        for y in range(h)
    )

    def _chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )
    (root / rel_file).write_bytes(png)
    (root / ATTRIBUTION_FILENAME).write_text(
        json.dumps({"assets": [{"file": rel_file, "source": "synthetic-test-fixture",
                                "license": "CC0", "is_ai_generated": False}]}),
        encoding="utf-8",
    )
    return rel_file


def media_search_roots(episode: EpisodeScript, cfg: ChannelConfig) -> list[Path]:
    repo = Path(cfg.repo_root)
    ep_dir = repo / "episodes" / f"{episode.episode_id}_{episode.slug}" / "media"
    return [*_EXTRA_MEDIA_ROOTS, ep_dir, repo / MEDIA_BANK_REL_DIR]


def validate_photo_attribution(root: Path, rel_file: str) -> dict[str, object]:
    """Return the attribution entry for rel_file or raise if missing, AI-made, or unlicensed."""
    attr_path = root / ATTRIBUTION_FILENAME
    if not attr_path.is_file():
        raise ValueError(f"Missing {ATTRIBUTION_FILENAME} beside media root {root}")
    payload = json.loads(attr_path.read_text(encoding="utf-8"))
    entries = payload.get("assets", []) if isinstance(payload, dict) else payload
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("file") != rel_file:
            continue
        if not str(entry.get("source", "")).strip():
            raise ValueError(f"Attribution for {rel_file!r} lacks a source")
        if entry.get("license") not in ALLOWED_PHOTO_LICENSES:
            raise ValueError(f"Attribution for {rel_file!r} has disallowed license "
                             f"{entry.get('license')!r}")
        if entry.get("is_ai_generated") is not False:
            raise ValueError(f"Photo {rel_file!r} must declare is_ai_generated: false")
        return entry
    raise ValueError(f"No attribution entry for photo {rel_file!r} in {attr_path}")


def resolve_photo_data_uri(episode: EpisodeScript, cfg: ChannelConfig, rel_file: str) -> str:
    """Resolve a local attributed photo into an offline-safe data: URI (no remote URLs)."""
    pure = PurePosixPath(rel_file)
    if pure.is_absolute() or ".." in pure.parts or "://" in rel_file:
        raise ValueError(f"Photo path must be a local relative path: {rel_file!r}")
    mime = PHOTO_MIME_TYPES.get(pure.suffix.lower())
    if mime is None:
        raise ValueError(f"Unsupported photo extension: {rel_file!r}")
    for root in media_search_roots(episode, cfg):
        candidate = root / pure
        if candidate.is_file():
            validate_photo_attribution(root, rel_file)
            encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{encoded}"
    raise FileNotFoundError(f"Photo {rel_file!r} not found in local media roots")


def _esc(text: str | None) -> str:
    return html.escape((text or "").strip())


def _card_step_ids(card: MediaCardSpec) -> list[str]:
    """Return ordered DOM ids for real progressive sub-element reveals inside a card."""
    if card.kind == "mini_stat_chart":
        pts = [r for r in card.rows[:4] if r.amount is not None]
        ids = [f"mc-bar-{idx}" for idx in range(len(pts))]
        if len(pts) >= 2:
            ids.append("mc-val-last")
        if card.delta_label:
            ids.append("mc-delta")
        return ids
    if card.kind == "receipt_card":
        ids = [f"mc-rrow-{idx}" for idx in range(len(card.rows[:6]))]
        if card.total:
            ids.append("mc-rc-total")
        if card.stamp:
            ids.append("mc-rc-stamp")
        return ids
    if card.kind == "retail_aisle_sign":
        ids = ["mc-shelf-top", "mc-sign"]
        if card.subheader:
            ids.append("mc-sign-sub")
        ids.append("mc-shelf-low")
        if card.highlight:
            ids.append("mc-sign-arrow")
        return ids
    if card.kind == "photo_card":
        ids = []
        if card.highlight:
            ids.append("mc-photo-arrow")
        if card.caption:
            ids.append("mc-photo-caption")
        return ids
    return []


def compute_media_spotlight_beats(scene: Scene, duration_sec: float) -> dict[str, object]:
    """Single source of truth for rendered reveal timestamps in media_spotlight scenes."""
    dur = max(0.0, float(duration_sec))
    payload = scene.layout_payload
    cards = payload.media_cards if payload is not None else ()
    if not cards:
        return {"focal_ms": 0.0, "side_ms": None, "step_beats": [], "all_beats_ms": [0.0]}

    focal_sec = float(cards[0].offset_sec) if cards[0].offset_sec is not None else 0.15
    focal_sec = max(0.0, min(max(0.0, dur - 0.12), focal_sec))
    focal_ms = round(focal_sec * 1000.0, 1)

    side_ms: float | None = None
    if len(cards) > 1:
        side_default = max(0.4, dur * 0.35)
        side_sec = float(cards[1].offset_sec) if cards[1].offset_sec is not None else side_default
        side_sec = max(0.0, min(max(0.0, dur - 0.12), side_sec))
        side_ms = round(side_sec * 1000.0, 1)

    step_ids = _card_step_ids(cards[0])
    step_beats: list[tuple[str, float]] = []
    if step_ids and dur > 3.5:
        end_sec = max(focal_sec + 0.5, dur - 0.6)
        # Keep the primary focal content visible immediately with the card open (0.0-0.2s)
        # while spreading remaining real progressive reveals across the scene.
        immediate_count = 2 if (cards[0].kind == "retail_aisle_sign" and len(step_ids) >= 2) else 1
        for idx in range(immediate_count):
            t_sec = min(max(0.0, dur - 0.12), focal_sec + idx * 0.05)
            step_beats.append((step_ids[idx], round(t_sec * 1000.0, 1)))
        later_ids = step_ids[immediate_count:]
        if later_ids:
            later_start = min(end_sec, focal_sec + (immediate_count - 1) * 0.05)
            span = max(0.0, end_sec - later_start)
            for idx, dom_id in enumerate(later_ids, start=1):
                t_sec = later_start + span * (idx / (len(later_ids) + 1))
                t_sec = max(later_start, min(max(0.0, dur - 0.12), t_sec))
                step_beats.append((dom_id, round(t_sec * 1000.0, 1)))

    all_ms = [0.0, focal_ms]
    if side_ms is not None:
        all_ms.append(side_ms)
    all_ms.extend(t_ms for _, t_ms in step_beats)
    return {
        "focal_ms": focal_ms,
        "side_ms": side_ms,
        "step_beats": step_beats,
        "all_beats_ms": sorted(set(all_ms)),
    }


def _arrow_svg(cls: str, el_id: str = "") -> str:
    id_attr = f' id="{el_id}"' if el_id else ""
    return (
        f'<svg{id_attr} class="{cls}" viewBox="0 0 120 80" aria-hidden="true">'
        '<path d="M 8 66 Q 50 70 96 22" fill="none" stroke="var(--thumb-red)" '
        'stroke-width="9" stroke-linecap="round"/>'
        '<path d="M 74 18 L 102 14 L 98 42" fill="none" stroke="var(--thumb-red)" '
        'stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def build_photo_card_html(card: MediaCardSpec, data_uri: str) -> str:
    if not data_uri.startswith("data:image/"):
        raise ValueError("photo_card requires an embedded local data: URI")
    caption = (
        f'<div class="mc-caption" id="mc-photo-caption">{_esc(card.caption)}</div>'
        if card.caption else ""
    )
    arrow = _arrow_svg("mc-arrow", "mc-photo-arrow") if card.highlight else ""
    return (
        '<div class="mc-card mc-photo" data-card-kind="photo_card">'
        f'<div class="mc-photo-frame"><img class="mc-photo-img" alt="" src="{data_uri}">'
        f'{arrow}</div>{caption}</div>'
    )


def build_retail_aisle_sign_html(card: MediaCardSpec) -> str:
    header = _esc(card.header or "LIMIT 12 PER CUSTOMER")
    sub = (
        f'<div class="mc-sign-sub" id="mc-sign-sub">{_esc(card.subheader)}</div>'
        if card.subheader else ""
    )
    ring = " mc-ring" if card.highlight else ""
    arrow = _arrow_svg("mc-arrow mc-sign-arrow", "mc-sign-arrow") if card.highlight else ""
    can_cls = ("mc-can-a", "mc-can-b", "mc-can-c")
    top_cans = "".join(f'<span class="mc-can {can_cls[i % 3]}"></span>' for i in range(7))
    low_cans = "".join(f'<span class="mc-can {can_cls[(i + 1) % 3]}"></span>' for i in range(7))
    return (
        '<div class="mc-card mc-aisle" data-card-kind="retail_aisle_sign">'
        f'<div id="mc-shelf-top"><div class="mc-shelf-row">{top_cans}</div>'
        '<div class="mc-shelf-lip"></div></div>'
        f'<div class="mc-sign{ring}" id="mc-sign">'
        f'<div class="mc-sign-head">{header}</div>{sub}</div>'
        f'{arrow}<div id="mc-shelf-low"><div class="mc-shelf-row mc-shelf-low">{low_cans}</div>'
        '<div class="mc-shelf-lip"></div></div></div>'
    )


def build_receipt_card_html(card: MediaCardSpec) -> str:
    rows = []
    for idx, row in enumerate(card.rows[:6]):
        cls = "mc-rc-row is-hl" if row.highlight else "mc-rc-row"
        rows.append(
            f'<div class="{cls}" id="mc-rrow-{idx}">'
            f'<span>{_esc(row.label)}</span><span>{_esc(row.value)}</span></div>'
        )
    total = (
        '<div class="mc-rc-total" id="mc-rc-total">'
        f'<span>TOTAL</span><span>{_esc(card.total)}</span></div>'
        if card.total else ""
    )
    stamp = (
        f'<div class="mc-rc-stamp" id="mc-rc-stamp">{_esc(card.stamp)}</div>'
        if card.stamp else ""
    )
    return (
        '<div class="mc-card mc-receipt" data-card-kind="receipt_card">'
        f'<div class="mc-rc-head">{_esc(card.header or "STORE RECEIPT")}</div>'
        f'<div class="mc-rc-rule"></div>{"".join(rows)}<div class="mc-rc-rule"></div>'
        f'{total}{stamp}</div>'
    )


def build_mini_stat_chart_svg(card: MediaCardSpec) -> str:
    """Programmatic vertical bar comparison chart with an optional delta badge."""
    pts = [r for r in card.rows[:4] if r.amount is not None]
    if not pts:
        raise ValueError("mini_stat_chart requires rows with numeric amount values")
    vw, vh, base_y, top_y = 800, 460, 380, 70
    peak = max(float(r.amount or 0.0) for r in pts) or 1.0
    slot = vw / len(pts)
    bar_w = min(150.0, slot * 0.5)
    parts = [f'<line x1="40" y1="{base_y}" x2="{vw - 40}" y2="{base_y}" stroke="var(--ink)" '
             'stroke-width="5" stroke-linecap="round"/>']
    for idx, row in enumerate(pts):
        bh = (base_y - top_y) * float(row.amount or 0.0) / peak
        x = slot * idx + (slot - bar_w) / 2
        fill = "var(--thumb-red)" if row.highlight else "var(--cobalt)"
        value = _esc(row.value or f"{row.amount:g}{(' ' + card.unit) if card.unit else ''}")
        val_id = ' id="mc-val-last"' if (len(pts) >= 2 and idx == len(pts) - 1) else ""
        parts.append(
            f'<g id="mc-bar-{idx}">'
            f'<rect class="mc-bar" x="{x:.1f}" y="{base_y - bh:.1f}" width="{bar_w:.1f}" '
            f'height="{bh:.1f}" rx="14" fill="{fill}" stroke="var(--ink)" stroke-width="5"/>'
            f'<text{val_id} x="{x + bar_w / 2:.1f}" y="{base_y - bh - 16:.1f}" '
            'text-anchor="middle" '
            f'font-size="40" font-weight="900" fill="var(--ink)">{value}</text>'
            f'<text x="{x + bar_w / 2:.1f}" y="{base_y + 50}" text-anchor="middle" '
            f'font-size="32" font-weight="800" fill="var(--ink)">{_esc(row.label)}</text>'
            '</g>'
        )
    badge = (
        f'<div class="mc-delta" id="mc-delta">{_esc(card.delta_label)}</div>'
        if card.delta_label else ""
    )
    title = f'<div class="mc-chart-title">{_esc(card.header)}</div>' if card.header else ""
    return (
        '<div class="mc-card mc-chart" data-card-kind="mini_stat_chart">'
        f'{title}<svg class="mc-chart-svg" viewBox="0 0 {vw} {vh + 20}" '
        f'preserveAspectRatio="xMidYMid meet">{"".join(parts)}</svg>{badge}</div>'
    )


def build_media_card_html(
    episode: EpisodeScript, cfg: ChannelConfig, card: MediaCardSpec
) -> str:
    if card.kind not in MEDIA_CARD_KINDS:
        raise ValueError(f"Unknown media card kind: {card.kind!r}")
    if card.kind == "photo_card":
        if not card.file:
            raise ValueError("photo_card requires a local 'file'")
        return build_photo_card_html(card, resolve_photo_data_uri(episode, cfg, card.file))
    if card.kind == "retail_aisle_sign":
        return build_retail_aisle_sign_html(card)
    if card.kind == "receipt_card":
        return build_receipt_card_html(card)
    return build_mini_stat_chart_svg(card)


_MEDIA_CSS = """
  .media-layout { flex: 1; min-height: 0; width: 100%; display: flex; gap: 28px;
    align-items: stretch; }
  .media-focal { flex: 0 0 64%; min-width: 0; min-height: 0; display: flex; opacity: 0; }
  .media-aside { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 20px; }
  .media-side { flex: 0 0 46%; min-height: 0; display: flex; opacity: 0; }
  .media-char { flex: 1; min-height: 0; display: flex; align-items: flex-end;
    justify-content: center; }
  .media-char svg { display: block; width: 100%; height: 100%; }
  .media-title { margin: 0 0 14px 0; font-size: 46px; font-weight: 900; color: var(--ink);
    white-space: nowrap; overflow: hidden; }
  .mc-card { position: relative; flex: 1; min-width: 0; min-height: 0; display: flex;
    flex-direction: column; background: __WHITE__; border: 4px solid var(--ink);
    border-radius: 26px; box-shadow: 0 10px 26px rgba(26, 29, 36, 0.14); overflow: hidden; }
  .mc-photo-frame { position: relative; flex: 1; min-height: 0; margin: 14px 14px 0 14px;
    border-radius: 16px; overflow: hidden; }
  .mc-photo-img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .mc-caption { flex-shrink: 0; padding: 12px 18px; font-size: 30px; font-weight: 800;
    color: var(--ink); white-space: nowrap; overflow: hidden; }
  .mc-arrow { position: absolute; right: 18px; bottom: 18px; width: 120px; height: 80px; }
  .mc-aisle { justify-content: center; gap: 10px; padding: 22px 26px; }
  .mc-shelf-row { display: flex; gap: 14px; justify-content: center; }
  .mc-can { width: 56px; height: 76px; border-radius: 10px; border: 4px solid var(--ink);
    box-shadow: inset 0 6px 0 rgba(255, 255, 255, 0.55); }
  .mc-can-a { background: linear-gradient(to bottom, var(--surface-card-border) 0 17%,
    var(--thumb-red) 17% 54%, __WHITE__ 54% 83%, var(--surface-card-border) 83% 100%); }
  .mc-can-b { background: linear-gradient(to bottom, var(--surface-card-border) 0 17%,
    var(--cobalt) 17% 54%, __WHITE__ 54% 83%, var(--surface-card-border) 83% 100%); }
  .mc-can-c { background: linear-gradient(to bottom, var(--surface-card-border) 0 17%,
    var(--thumb-yellow) 17% 54%, __WHITE__ 54% 83%, var(--surface-card-border) 83% 100%); }
  .mc-shelf-lip { height: 16px; border-radius: 8px; background: var(--surface-card-border); }
  .mc-sign { align-self: center; padding: 14px 30px; border-radius: 14px;
    border: 5px solid var(--ink); background: var(--thumb-yellow); text-align: center; }
  .mc-sign.mc-ring { outline: 8px solid var(--thumb-red); outline-offset: 8px; }
  .mc-sign-head { font-size: 50px; font-weight: 900; color: var(--ink); white-space: nowrap; }
  .mc-sign-sub { font-size: 34px; font-weight: 800; color: var(--ink); }
  .mc-sign-arrow { right: 20px; bottom: auto; top: 58%; transform: scaleX(-1) rotate(-14deg); }
  .mc-shelf-low { margin-top: 8px; }
  .mc-receipt { align-self: center; flex: 0 1 auto; width: 78%; height: auto; max-height: 100%;
    padding: 26px 36px 24px 36px; font-variant-numeric: tabular-nums; gap: 14px; }
  .mc-rc-head { font-size: 36px; font-weight: 900; text-align: center; color: var(--ink); }
  .mc-rc-rule { border-top: 4px dashed var(--ink); }
  .mc-rc-row, .mc-rc-total { display: flex; justify-content: space-between; font-size: 30px;
    font-weight: 700; color: var(--ink); padding: 4px 10px; border-radius: 8px; }
  .mc-rc-row.is-hl { background: var(--thumb-yellow); font-weight: 900; }
  .mc-rc-total { font-size: 38px; font-weight: 900; }
  .mc-rc-stamp { align-self: flex-end; margin-top: 8px; padding: 6px 18px;
    border: 5px solid var(--thumb-red); border-radius: 12px; color: var(--ink);
    font-size: 30px; font-weight: 900; transform: rotate(-8deg); }
  .mc-chart { padding: 18px 22px; }
  .mc-chart-title { font-size: 34px; font-weight: 900; color: var(--ink); }
  .mc-chart-svg { flex: 1; min-height: 0; width: 100%; }
  .mc-delta { position: absolute; top: 18px; right: 22px; padding: 8px 20px;
    border-radius: 999px; border: 4px solid var(--ink); background: var(--thumb-yellow);
    color: var(--ink); font-size: 36px; font-weight: 900; }
"""


def build_media_spotlight_html(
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
    """Full-canvas clean-white focal media card + reacting character + optional side card."""
    from scripts.render import sticky_layouts as sl

    pw = sl._pw()
    del layer_offsets_sec
    payload = scene.layout_payload
    cards = payload.media_cards if payload is not None else ()
    if not cards:
        raise ValueError(f"media_spotlight scene {scene.scene_number} requires media_cards")
    safe = sl.compute_sticky_safe_rect(cfg)
    canvas_style, font_family, _, grain_html = sl._resolve_surface_and_font(
        episode, scene, cfg, colors
    )
    white = colors["clean_white"]
    focal_html = build_media_card_html(episode, cfg, cards[0])
    side_html = build_media_card_html(episode, cfg, cards[1]) if len(cards) > 1 else ""
    char_svg, trait_color = sl._render_char_svg_from_ref(
        episode, scene, cfg, colors,
        payload.character if payload is not None else None,
        default_style="pill_bobble", default_pose="pointing_explain",
    )
    beat_plan = compute_media_spotlight_beats(scene, duration_sec)
    focal_ms = float(beat_plan["focal_ms"])
    side_ms = float(beat_plan["side_ms"]) if beat_plan["side_ms"] is not None else 0.0
    step_beats: list[tuple[str, float]] = list(beat_plan["step_beats"])
    step_decls = "\n".join(
        f"    const stepEl{i} = document.getElementById('{dom_id}');"
        for i, (dom_id, _) in enumerate(step_beats)
    )
    step_reveals = "\n".join(
        f"      sfRevealEl(stepEl{i}, ms, {t_ms:.1f}, {CARD_POP_MS:.1f}, 0, 0.96);"
        for i, (_, t_ms) in enumerate(step_beats)
    )
    step_css = (
        "\n".join(f"  #{dom_id} {{ opacity: 0; }}" for dom_id, _ in step_beats)
        if step_beats else ""
    )
    is_v2 = getattr(episode, "visual_preset", None) in STICKER_BOARD_PRESETS
    title = (
        f'<h1 class="media-title">{_esc(payload.title)}</h1>'
        if payload is not None and payload.title else ""
    )
    focal_beat = ' data-beat="0"' if is_v2 else ""
    side_beat = ' data-beat="1"' if is_v2 else ""
    side_block = (
        f'<div class="media-side" id="media-side"{side_beat}>{side_html}</div>'
        if side_html else ""
    )
    body_html = (
        f'{title}<div class="media-layout">'
        f'<div class="media-focal" id="media-focal"{focal_beat}>{focal_html}</div>'
        f'<div class="media-aside">{side_block}'
        f'<div class="char-box media-char" id="media-char">{char_svg}</div></div></div>'
    )
    refit_js = sl.build_post_font_refit_js(
        "refitMediaText",
        "    const titleEl = document.querySelector('.media-title');\n"
        "    if (titleEl) window.StoryRough.shrinkToFit(titleEl, 46, 28);",
    )
    script_js = f"""
    {refit_js}
    const focalEl = document.getElementById('media-focal');
    const sideEl = document.getElementById('media-side');
{step_decls}
    window.__SF_ON_TICK = (ms) => {{
      sfRevealEl(focalEl, ms, {focal_ms:.1f}, {CARD_POP_MS:.1f}, 0, 0.96);
      sfRevealEl(sideEl, ms, {side_ms:.1f}, {CARD_POP_MS:.1f}, 0, 0.96);
{step_reveals}
    }};
"""
    return sl._wrap_sticky_document(
        layout_name="media_spotlight",
        canvas_style=canvas_style,
        font_family=font_family,
        bg_css=white,
        grain_html="" if canvas_style == "clean_white" else grain_html,
        root_vars=sl._build_sticky_root_vars(colors, trait_color),
        w=cfg.width,
        h=cfg.height,
        safe=safe,
        extra_css=_MEDIA_CSS.replace("__WHITE__", white) + step_css,
        body_html=body_html,
        script_js=script_js,
        rough_js=pw._load_rough_stage_js(cfg),
        font_face_css=pw._build_font_face_css(cfg),
        speech_duration_sec=speech_duration_sec,
        enable_microlife=enable_microlife,
        static_camera_lock=sl.is_static_camera_locked(episode, scene),
    )


def has_attributed_media_file(root: Path, rel_file: str) -> bool:
    """Return True when rel_file exists under root with a valid attribution.json entry."""
    pure = PurePosixPath(rel_file)
    if not rel_file or pure.is_absolute() or ".." in pure.parts or "://" in rel_file:
        return False
    candidate = root / pure
    try:
        if not candidate.is_file():
            return False
        if not candidate.resolve().is_relative_to(root.resolve()):
            return False
        validate_photo_attribution(root, rel_file)
        return True
    except (OSError, ValueError):
        return False


def _format_beat_attr(beat_index: int | None) -> str:
    if beat_index is None:
        return ""
    clamped = max(0, min(3, int(beat_index)))
    return f' data-beat="{clamped}"'


def build_media_callout_slot_html(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    *,
    rel_file: str | None = None,
    label: str = "",
    beat_index: int | None = None,
    kind: str = "media_callout",
) -> str:
    """Render an attributed media_callout/meme/logo slot with safe empty-bank fallback.

    Emits zero ``<img>`` tags and raises zero exceptions when ``assets/media_bank/`` is
    empty, missing, or unattributed. Opt-in ``data-beat="0".."3"`` hooks align with
    ``apply_sub_beat_progression``.
    """
    safe_kind = _esc(kind or "media_callout")
    safe_label = _esc(label)
    beat_attr = _format_beat_attr(beat_index)
    data_uri = ""
    if rel_file:
        try:
            data_uri = resolve_photo_data_uri(episode, cfg, rel_file)
        except (FileNotFoundError, OSError, ValueError):
            data_uri = ""
    if data_uri:
        caption = f'<div class="sf-media-callout-label">{safe_label}</div>' if safe_label else ""
        return (
            f'<div class="sf-media-callout" data-slot-kind="{safe_kind}"{beat_attr}>'
            f'<img class="sf-media-callout-img" src="{data_uri}" alt="{safe_label}" />'
            f"{caption}</div>"
        )
    fallback_body = (
        f'<div class="sf-media-callout-label">{safe_label}</div>' if safe_label else ""
    )
    return (
        f'<div class="sf-media-callout sf-media-callout-empty" '
        f'data-slot-kind="{safe_kind}" data-fallback="true"{beat_attr}>'
        f"{fallback_body}</div>"
    )

