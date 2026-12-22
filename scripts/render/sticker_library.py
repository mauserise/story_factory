"""Strangler-Fig loader for assets/stickers/catalog.json and static pill_bobble character poses."""

from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path

from scripts.core.contracts import StickerCatalogEntry, StickerLabelSlot

DEFAULT_CATALOG_REL_PATH = Path("assets/stickers/catalog.json")
PILL_BOBBLE_REL_DIR = Path("assets/svg/characters/pill_bobble")

LEGACY_TO_PILL_BOBBLE_POSE: dict[str, str] = {
    "standing_explain": "pointing_explain",
    "pointing_callout": "pointing_explain",
    "head_scratch": "thinking",
    "arms_crossed_skeptic": "confident_arms_crossed",
    "leaning_inspect": "thinking",
    "bracing_pull": "holding_cart",
    "straining_lift": "sweating_nervous",
}

_PROP_LABEL_SLOT_RE = re.compile(
    r'(<g\s+data-slot="prop-label"[^>]*>)(.*?)(</g>)',
    re.DOTALL,
)
_ROOT_SVG_OPEN_RE = re.compile(r"<svg\b([^>]*)>", re.IGNORECASE)
_STYLE_ATTR_RE = re.compile(r'(?<![\w-])style\s*=\s*(["\'])(.*?)\1', re.DOTALL | re.IGNORECASE)
_RASTER_IMAGE_RE = re.compile(r"<\s*image\b", re.IGNORECASE)
_EXTERNAL_URL_RE = re.compile(r"(?:https?://|data\s*:\s*image/)", re.IGNORECASE)
_HEX_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")
_SAFE_VAR_RE = re.compile(
    r"^var\(\s*--[a-z0-9-]+(?:\s*,\s*#[0-9A-Fa-f]{3,6})?\s*\)$", re.IGNORECASE
)
_TOKEN_NAME_RE = re.compile(r"^[a-z0-9_]+$")
_UNSAFE_CSS_RE = re.compile(r"[;{}\r\n<>]|url\s*\(", re.IGNORECASE)
_PROP_LABEL_MAX_CHARS = 12
_GLYPH_EM_WIDTHS: dict[str, float] = {
    "I": 0.42,
    "1": 0.56,
    " ": 0.34,
    ".": 0.34,
    ",": 0.34,
    "-": 0.42,
    "/": 0.50,
    "W": 1.06,
    "M": 1.00,
    "%": 0.98,
    "$": 0.72,
    "O": 0.88,
    "Q": 0.88,
    "G": 0.86,
    "C": 0.84,
    "D": 0.84,
}


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _resolve_root(repo_root: Path | None) -> Path:
    return (repo_root if repo_root is not None else _default_repo_root()).resolve()


_ALLOWED_NS_URIS = (
    'xmlns="http://www.w3.org/2000/svg"',
    "xmlns='http://www.w3.org/2000/svg'",
    'xmlns:xlink="http://www.w3.org/1999/xlink"',
    "xmlns:xlink='http://www.w3.org/1999/xlink'",
)


def _validate_safe_svg(raw: str, source_label: str) -> None:
    if _RASTER_IMAGE_RE.search(raw):
        raise ValueError(f"SVG {source_label!r} contains forbidden <image> element")
    cleaned = raw
    for ns in _ALLOWED_NS_URIS:
        cleaned = cleaned.replace(ns, "")
    if _EXTERNAL_URL_RE.search(cleaned):
        raise ValueError(f"SVG {source_label!r} contains forbidden external/data-image URL")


def _estimate_label_width(text: str, font_px: float) -> float:
    ems = sum(_GLYPH_EM_WIDTHS.get(ch, 0.78) for ch in text)
    return ems * font_px * 1.10


def _fit_label_font(text: str, slot: StickerLabelSlot) -> tuple[int, bool]:
    for px in range(slot.max_px, slot.min_px - 1, -1):
        if _estimate_label_width(text, float(px)) <= slot.safe_w:
            return px, False
    return slot.min_px, True


def _build_label_text_svg(label_text: str, slot: StickerLabelSlot) -> str:
    clean = label_text.strip().upper()
    escaped = html.escape(clean)
    font_px, clamp = _fit_label_font(clean, slot)
    clamp_attr = f'textLength="{slot.safe_w:g}" lengthAdjust="spacingAndGlyphs" ' if clamp else ""
    rot_attr = (
        f'transform="rotate({slot.rotate_deg:g} {slot.cx:g} {slot.cy:g})" '
        if slot.rotate_deg
        else ""
    )
    return (
        f'<text x="{slot.cx:g}" y="{slot.cy:g}" text-anchor="middle" '
        f'dominant-baseline="central" {rot_attr}font-size="{font_px}" font-weight="900" '
        f'fill="var(--ink)" {clamp_attr}data-safe-w="{slot.safe_w:g}">{escaped}</text>'
    )


def _normalize_css_color(raw_color: str, *, shirt_token_fallback: bool = False) -> str:
    cleaned = raw_color.strip()
    if not cleaned or _UNSAFE_CSS_RE.search(cleaned):
        raise ValueError(f"Unsafe or empty CSS color token: {raw_color!r}")
    if _HEX_RE.fullmatch(cleaned) or _SAFE_VAR_RE.fullmatch(cleaned):
        return cleaned
    if _TOKEN_NAME_RE.fullmatch(cleaned):
        css_name = cleaned.replace("_", "-")
        if shirt_token_fallback and not cleaned.startswith("bobble_shirt_"):
            return f"var(--bobble-shirt-{css_name}, var(--{css_name}))"
        return f"var(--{css_name})"
    raise ValueError(f"Unsupported CSS color token: {raw_color!r}")


def _inject_root_svg_styles(raw_svg: str, declarations: dict[str, str]) -> str:
    if not declarations:
        return raw_svg
    decl_str = "; ".join(f"{k}: {html.escape(v, quote=True)}" for k, v in declarations.items())
    match = _ROOT_SVG_OPEN_RE.search(raw_svg)
    if not match:
        raise ValueError("Invalid SVG: missing root <svg> tag")
    attrs = match.group(1)
    style_match = _STYLE_ATTR_RE.search(attrs)
    if style_match:
        existing = style_match.group(2).strip().rstrip(";")
        merged = f"{existing}; {decl_str};" if existing else f"{decl_str};"
        new_attrs = (
            f"{attrs[:style_match.start()]}"
            f'style="{merged}"'
            f"{attrs[style_match.end():]}"
        )
    else:
        new_attrs = f'{attrs} style="{decl_str};"'
    return f"{raw_svg[:match.start()]}<svg{new_attrs}>{raw_svg[match.end():]}"


@lru_cache(maxsize=16)
def _load_catalog_cached(root_str: str) -> dict[str, StickerCatalogEntry]:
    root = Path(root_str)
    catalog_path = root / DEFAULT_CATALOG_REL_PATH
    if not catalog_path.is_file():
        raise FileNotFoundError(f"Missing sticker catalog: {catalog_path}")
    payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    raw_stickers = payload.get("stickers")
    if not isinstance(raw_stickers, dict):
        raise ValueError("Sticker catalog must contain a 'stickers' object")
    entries: dict[str, StickerCatalogEntry] = {}
    for sticker_id, raw in raw_stickers.items():
        if sticker_id in entries:
            raise ValueError(f"Duplicate sticker ID in catalog: {sticker_id!r}")
        entries[sticker_id] = StickerCatalogEntry.from_dict(sticker_id, raw)
    return entries


def load_sticker_catalog(repo_root: Path | None = None) -> dict[str, StickerCatalogEntry]:
    """Load and return a copy of the validated sticker catalog keyed by sticker ID."""
    return dict(_load_catalog_cached(str(_resolve_root(repo_root))))


def list_sticker_ids(repo_root: Path | None = None) -> tuple[str, ...]:
    """Return all registered sticker IDs sorted lexicographically."""
    return tuple(sorted(_load_catalog_cached(str(_resolve_root(repo_root))).keys()))


def get_sticker_path(sticker_id: str, repo_root: Path | None = None) -> Path | None:
    """Resolve the filesystem path for a catalog sticker ID, or None if unknown."""
    root = _resolve_root(repo_root)
    entry = _load_catalog_cached(str(root)).get(sticker_id)
    if entry is None:
        return None
    return root / entry.path


def resolve_sticker_svg(
    sticker_id: str,
    *,
    label: str | None = None,
    repo_root: Path | None = None,
    fallback_id: str | None = None,
) -> str:
    """Load a catalog sticker SVG safely, optionally filling its declarative label slot."""
    root = _resolve_root(repo_root)
    catalog = _load_catalog_cached(str(root))
    eff_id = sticker_id if sticker_id in catalog else fallback_id
    if eff_id is None or eff_id not in catalog:
        raise KeyError(f"Unknown sticker ID: {sticker_id!r}")
    entry = catalog[eff_id]
    svg_path = root / entry.path
    if not svg_path.is_file():
        raise FileNotFoundError(f"Sticker SVG missing for {eff_id!r}: {svg_path}")
    raw = svg_path.read_text(encoding="utf-8")
    _validate_safe_svg(raw, eff_id)
    if (
        entry.has_label_slot
        and entry.label_slot is not None
        and label
        and 0 < len(label.strip()) <= _PROP_LABEL_MAX_CHARS
        and _PROP_LABEL_SLOT_RE.search(raw)
    ):
        text_markup = _build_label_text_svg(label, entry.label_slot)
        raw = _PROP_LABEL_SLOT_RE.sub(
            lambda m: f"{m.group(1)}{text_markup}{m.group(3)}",
            raw,
            count=1,
        )
    return raw


def list_pill_bobble_poses(repo_root: Path | None = None) -> tuple[str, ...]:
    """Return all available static pill_bobble pose IDs sorted lexicographically."""
    pose_dir = _resolve_root(repo_root) / PILL_BOBBLE_REL_DIR
    if not pose_dir.is_dir():
        return ()
    return tuple(sorted(p.stem for p in pose_dir.glob("*.svg") if p.is_file()))


def get_pill_bobble_pose_path(pose_id: str, repo_root: Path | None = None) -> Path | None:
    """Return the path to a static pill_bobble pose SVG, or None if missing."""
    pose_path = _resolve_root(repo_root) / PILL_BOBBLE_REL_DIR / f"{pose_id}.svg"
    return pose_path if pose_path.is_file() else None


_HEAD_TRANSLATE_RE = re.compile(
    r'<g\b[^>]*data-bobble-head="pill_bobble"[^>]*'
    r'transform="translate\(\s*([-\d.]+)[ ,]+([-\d.]+)\s*\)"'
)
_HEAD_OPEN_RE = re.compile(r'<g\b[^>]*data-bobble-head="pill_bobble"')
_IDENTITY_STROKE = 'stroke="var(--figure-line, var(--ink, #1A1D24))"'
# Head-local overlay geometry (head shell circle r=68 centred at the group origin).
PILL_BOBBLE_HAIR_BACK: dict[str, str] = {
    "bob_hair": (
        '<path d="M -74 -6 Q -80 -78 0 -82 Q 80 -78 74 -6 L 74 40 Q 60 50 52 30 '
        'L -52 30 Q -60 50 -74 40 Z" fill="var(--hair-color, #3F2A1D)" '
        f'{_IDENTITY_STROKE} stroke-width="6" stroke-linejoin="round"/>'
    ),
    "ponytail": (
        '<path d="M 52 -40 Q 112 -36 104 34 Q 98 66 80 74 Q 92 30 60 -4 Z" '
        f'fill="var(--hair-color, #7C3F1D)" {_IDENTITY_STROKE} stroke-width="6" '
        'stroke-linejoin="round"/>'
    ),
}
PILL_BOBBLE_HAIR_FRONT: dict[str, str] = {
    "bob_hair": (
        '<path d="M -66 -20 Q -60 -74 0 -76 Q 60 -74 66 -20 Q 30 -54 -10 -50 '
        'Q -40 -48 -66 -20 Z" fill="var(--hair-color, #3F2A1D)" '
        f'{_IDENTITY_STROKE} stroke-width="5" stroke-linejoin="round"/>'
    ),
    "ponytail": (
        '<path d="M -64 -24 Q -58 -76 4 -76 Q 62 -72 66 -26 Q 20 -52 -24 -42 '
        'Q -48 -36 -64 -24 Z" fill="var(--hair-color, #7C3F1D)" '
        f'{_IDENTITY_STROKE} stroke-width="5" stroke-linejoin="round"/>'
        '<circle cx="62" cy="-40" r="9" fill="var(--accent-tie, #EF4444)" '
        f'{_IDENTITY_STROKE} stroke-width="4"/>'
    ),
    "short_spiky": (
        '<path d="M -62 -30 L -58 -66 L -40 -56 L -30 -84 L -12 -62 L 2 -90 L 16 -62 '
        'L 34 -84 L 42 -56 L 60 -66 L 62 -30 Q 0 -50 -62 -30 Z" '
        f'fill="var(--hair-color, #1F2937)" {_IDENTITY_STROKE} stroke-width="5" '
        'stroke-linejoin="round"/>'
    ),
}
PILL_BOBBLE_ACCESSORY: dict[str, str] = {
    "glasses": (
        '<g fill="none" stroke="var(--ink, #1A1D24)" stroke-width="4.5">'
        '<rect x="-40" y="-16" width="30" height="24" rx="9"/>'
        '<rect x="10" y="-16" width="30" height="24" rx="9"/>'
        '<line x1="-10" y1="-6" x2="10" y2="-6"/></g>'
    ),
    "cap": (
        '<path d="M -64 -34 Q -60 -86 0 -88 Q 60 -86 64 -34 Z" '
        f'fill="var(--cap-color, #EF4444)" {_IDENTITY_STROKE} stroke-width="6" '
        'stroke-linejoin="round"/>'
        '<path d="M 30 -36 Q 80 -40 100 -28 Q 78 -20 40 -24 Z" '
        f'fill="var(--cap-color, #EF4444)" {_IDENTITY_STROKE} stroke-width="5" '
        'stroke-linejoin="round"/>'
    ),
}
VALID_HAIR_STYLES = frozenset({"none", *PILL_BOBBLE_HAIR_FRONT})
VALID_ACCESSORIES = frozenset({"none", *PILL_BOBBLE_ACCESSORY})


def apply_pill_bobble_identity(
    raw_svg: str, *, hair_style: str | None = None, accessory: str | None = None
) -> str:
    """Anchor optional hair/accessory overlays to the pill_bobble head (no brow paths added)."""
    hair = hair_style or "none"
    acc = accessory or "none"
    if hair not in VALID_HAIR_STYLES:
        raise ValueError(f"Unsupported pill_bobble hair_style: {hair_style!r}")
    if acc not in VALID_ACCESSORIES:
        raise ValueError(f"Unsupported pill_bobble accessory: {accessory!r}")
    if hair == "none" and acc == "none":
        return raw_svg
    m = _HEAD_TRANSLATE_RE.search(raw_svg)
    head_open = _HEAD_OPEN_RE.search(raw_svg)
    if m is None or head_open is None:
        raise ValueError("pill_bobble SVG missing translated head anchor group")
    tx, ty = m.group(1), m.group(2)
    data = f'data-hair-style="{hair}" data-accessory="{acc}"'
    back = PILL_BOBBLE_HAIR_BACK.get(hair, "")
    front = PILL_BOBBLE_HAIR_FRONT.get(hair, "") + PILL_BOBBLE_ACCESSORY.get(acc, "")
    if back:
        back_g = (
            f'<g class="identity-overlay identity-back" {data} '
            f'transform="translate({tx}, {ty})">{back}</g>'
        )
        idx = head_open.start()
        raw_svg = raw_svg[:idx] + back_g + raw_svg[idx:]
    front_g = (
        f'<g class="identity-overlay identity-front" {data} '
        f'transform="translate({tx}, {ty})">{front}</g>'
    )
    close_idx = raw_svg.rfind("</svg>")
    return raw_svg[:close_idx] + front_g + raw_svg[close_idx:]


def resolve_pill_bobble_pose_svg(
    pose_id: str,
    *,
    shirt_color: str | None = None,
    skin_color: str | None = None,
    repo_root: Path | None = None,
    fallback_pose: str | None = None,
    hair_style: str | None = None,
    accessory: str | None = None,
) -> str:
    """Load a static pill_bobble pose SVG and apply validated CSS color variable overrides."""
    root = _resolve_root(repo_root)
    pose_path = get_pill_bobble_pose_path(pose_id, repo_root=root)
    eff_pose = pose_id
    if pose_path is None:
        if fallback_pose is not None:
            fb_path = get_pill_bobble_pose_path(fallback_pose, repo_root=root)
            if fb_path is not None:
                pose_path = fb_path
                eff_pose = fallback_pose
        if pose_path is None:
            raise KeyError(f"Unknown pill_bobble pose: {pose_id!r}")
    raw = pose_path.read_text(encoding="utf-8")
    _validate_safe_svg(raw, eff_pose)
    styles: dict[str, str] = {}
    if shirt_color is not None:
        styles["--shirt-color"] = _normalize_css_color(shirt_color, shirt_token_fallback=True)
    if skin_color is not None:
        styles["--skin-color"] = _normalize_css_color(skin_color)
    raw = apply_pill_bobble_identity(raw, hair_style=hair_style, accessory=accessory)
    return _inject_root_svg_styles(raw, styles)
