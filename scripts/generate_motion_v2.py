#!/usr/bin/env python3
"""
generate_motion_v2.py — Minimalist v2 Editorial Paper Motion Generator (1920x1080 HTML/SVG).

Consumes normalized v2 `motion_spec` rows from `scripts/scene_schema.py` and design tokens
from `config/motion_tokens.json` to emit 100% offline-safe, self-contained `1920x1080`
HTML/SVG motion cards (`motion/motion_NNN.html`) for 5 locked Editorial Paper archetypes:
  - stat_hero     : 1 dominant number (`hero_stat`) + 3–6 word `label_short`
  - split_compare : 2-column `A vs B` comparison (parses `A vs B` or `A | B`)
  - meter_bar     : 1 animated horizontal progress bar + single percentage/value + short label
  - flow_3step    : max 3 short sequential steps with directional arrows
  - rule_badge    : 1 actionable viewer takeaway rule card

Zero external dependencies (Python 3.12 standard library only) and zero external URLs in output.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
DEFAULT_TOKENS_PATH = REPO_ROOT / "config" / "motion_tokens.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from scene_schema import (  # noqa: E402
    load_normalized_scenes_csv,
    normalize_motion_payload,
)

ALLOWED_ARCHETYPES: Tuple[str, ...] = (
    "stat_hero",
    "split_compare",
    "meter_bar",
    "flow_3step",
    "rule_badge",
)

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SPLIT_COMPARE_RE = re.compile(r"\s+(?:vs\.?|versus)\s+|\s*\|\s*", re.IGNORECASE)
FLOW_SPLIT_RE = re.compile(r"\s*(?:->|→|\||;|>)\s*")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
FRACTION_RE = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)")
MULTIPLIER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*x\b", re.IGNORECASE)
STEP_PREFIX_RE = re.compile(r"^\s*(?:step\s*)?\d+\s*[\.\):\-]\s*", re.IGNORECASE)


def load_motion_tokens(tokens_path: Path = DEFAULT_TOKENS_PATH) -> Dict[str, Any]:
    """Load and validate Editorial Paper design tokens from JSON."""
    if not tokens_path.is_file():
        raise FileNotFoundError(f"Motion tokens file not found: {tokens_path}")
    tokens = json.loads(tokens_path.read_text(encoding="utf-8"))
    if not isinstance(tokens, dict):
        raise ValueError(f"Invalid motion tokens JSON object: {tokens_path}")
    return tokens


def _word_count(text: str) -> int:
    return len([w for w in (text or "").strip().split() if w])


def _resolve_accent(accent: str, tokens: Dict[str, Any]) -> Tuple[str, str]:
    """Resolve accent token name or #RRGGBB hex to (hex_color, tint_hex)."""
    palette = tokens["palette"]
    accents = palette["accents"]
    tints = palette.get("accent_tints", {})
    default_name = palette.get("default_accent", "cobalt")

    cleaned = (accent or "").strip()
    low = cleaned.lower()
    if low in accents:
        return accents[low], tints.get(low, palette["canvas"])
    if HEX_COLOR_RE.match(cleaned):
        return cleaned.upper(), palette["canvas"]
    return accents[default_name], tints.get(default_name, palette["canvas"])


def validate_v2_spec_for_render(
    motion_spec: Dict[str, Any],
    tokens: Dict[str, Any],
    context: str = "motion_spec",
) -> Dict[str, str]:
    """Strictly validate a normalized v2 motion_spec against locked archetypes and label caps."""
    constraints = tokens.get("constraints", {})
    allowed = tuple(constraints.get("allowed_archetypes", ALLOWED_ARCHETYPES))
    max_words = int(constraints.get("label_short_max_words", 8))

    archetype = str(motion_spec.get("motion_archetype") or "").strip().lower()
    hero_stat = str(motion_spec.get("hero_stat") or "").strip()
    label_short = str(motion_spec.get("label_short") or "").strip()
    accent = str(motion_spec.get("accent") or "").strip()

    if archetype not in allowed:
        raise ValueError(
            f"{context}: invalid motion_archetype '{archetype}' "
            f"(must be one of {list(allowed)})"
        )
    if not hero_stat and not label_short:
        raise ValueError(f"{context}: at least one of hero_stat or label_short must be non-empty")

    wc = _word_count(label_short)
    if wc > max_words:
        raise ValueError(
            f"{context}: label_short has {wc} words (exceeds max {max_words} words; target 3-6)"
        )

    return {
        "motion_archetype": archetype,
        "hero_stat": hero_stat,
        "label_short": label_short,
        "accent": accent or tokens["palette"].get("default_accent", "cobalt"),
    }


def _wrap_text(text: str, max_chars: int, max_lines: int = 2) -> List[str]:
    """Deterministic word wrapper for SVG <text>/<tspan> lines."""
    words = (text or "").strip().split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = words[0]
    for word in words[1:]:
        candidate = f"{cur} {word}"
        if len(candidate) <= max_chars or len(lines) + 1 >= max_lines:
            cur = candidate
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines[:max_lines]


def _render_svg_text_lines(
    lines: List[str],
    x: float,
    y_start: float,
    line_height: float,
    font_size: int,
    font_weight: int,
    fill: str,
    anchor: str = "middle",
    extra_attrs: str = "",
) -> str:
    """Render 1 or more SVG <text> lines safely escaped for XML."""
    parts: List[str] = []
    attr_suffix = f" {extra_attrs.strip()}" if extra_attrs.strip() else ""
    for idx, line in enumerate(lines):
        y = y_start + (idx * line_height)
        parts.append(
            f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" '
            f'font-size="{font_size}" font-weight="{font_weight}" fill="{fill}"{attr_suffix}>'
            f"{html.escape(line, quote=True)}</text>"
        )
    return "\n    ".join(parts)


def _auto_stat_font_size(text: str, tokens: Dict[str, Any], max_px: Optional[int] = None) -> int:
    scale = tokens["typography"]["scale_px"]
    n = len((text or "").strip())
    if n <= 5:
        size = int(scale["hero_stat_xl"])
    elif n <= 9:
        size = int(scale["hero_stat_lg"])
    elif n <= 14:
        size = int(scale["hero_stat_md"])
    else:
        size = int(scale["hero_stat_sm"])
    return min(size, max_px) if max_px is not None else size


def _parse_labeled_side(raw: str, fallback_kicker: str) -> Tuple[str, str]:
    cleaned = (raw or "").strip()
    if ":" in cleaned:
        kicker, val = cleaned.split(":", 1)
        if kicker.strip() and val.strip():
            return kicker.strip().upper(), val.strip()
    return fallback_kicker, cleaned or "—"


def parse_split_compare(hero_stat: str, label_short: str) -> Dict[str, str]:
    """Parse `A vs B` or `A | B` strings cleanly into 2 editorial comparison columns."""
    stat_parts = [p.strip() for p in SPLIT_COMPARE_RE.split(hero_stat or "") if p.strip()]
    label_parts = [p.strip() for p in SPLIT_COMPARE_RE.split(label_short or "") if p.strip()]

    if len(stat_parts) >= 2:
        raw_left, raw_right = stat_parts[0], stat_parts[1]
    elif len(stat_parts) == 1:
        raw_left, raw_right = stat_parts[0], "—"
    else:
        raw_left, raw_right = "A", "B"

    left_kicker, left_val = _parse_labeled_side(raw_left, "OPTION A")
    right_kicker, right_val = _parse_labeled_side(raw_right, "OPTION B")

    headline = (label_short or "").strip()
    if len(label_parts) >= 2:
        if left_kicker == "OPTION A":
            left_kicker = label_parts[0].upper()
        if right_kicker == "OPTION B":
            right_kicker = label_parts[1].upper()
        headline = f"{label_parts[0]} vs {label_parts[1]}"

    return {
        "headline": headline,
        "left_kicker": left_kicker,
        "left_value": left_val,
        "right_kicker": right_kicker,
        "right_value": right_val,
    }


def parse_meter_ratio(hero_stat: str) -> Tuple[float, bool]:
    """Extract normalized progress ratio in [0.04, 1.0] and whether scale is percent-based."""
    text = (hero_stat or "").strip()
    m_pct = PERCENT_RE.search(text)
    if m_pct:
        pct = float(m_pct.group(1))
        return max(0.04, min(1.0, pct / 100.0)), True
    m_frac = FRACTION_RE.search(text)
    if m_frac:
        num, den = float(m_frac.group(1)), float(m_frac.group(2))
        if den > 0:
            return max(0.04, min(1.0, num / den)), False
    m_mult = MULTIPLIER_RE.search(text)
    if m_mult:
        val = float(m_mult.group(1))
        return max(0.15, min(1.0, val / 5.0)), False
    return 0.72, False


def parse_flow_steps(hero_stat: str, label_short: str, max_steps: int = 3) -> Tuple[str, List[str]]:
    """Parse up to 3 sequential short steps from hero_stat or label_short."""
    raw_steps = [
        STEP_PREFIX_RE.sub("", s).strip()
        for s in FLOW_SPLIT_RE.split(hero_stat or "")
        if s.strip()
    ]
    headline = (label_short or "").strip()

    if len(raw_steps) < 2:
        label_steps = [
            STEP_PREFIX_RE.sub("", s).strip()
            for s in FLOW_SPLIT_RE.split(label_short or "")
            if s.strip()
        ]
        if len(label_steps) >= 2:
            raw_steps = label_steps
            headline = (hero_stat or "").strip()
        elif raw_steps:
            raw_steps = [raw_steps[0], headline or "Act"] if headline else [raw_steps[0]]

    steps = [s for s in raw_steps if s][:max_steps]
    if not steps:
        steps = ["Step One", "Step Two", "Step Three"][:max_steps]
    return headline, steps


def _build_stat_hero_svg(
    spec: Dict[str, str],
    tokens: Dict[str, Any],
    accent_hex: str,
    accent_tint: str,
) -> Tuple[str, str]:
    pal = tokens["palette"]
    scale = tokens["typography"]["scale_px"]
    stat_text = spec["hero_stat"] or spec["label_short"]
    label_text = spec["label_short"]

    stat_size = _auto_stat_font_size(stat_text, tokens)
    label_lines = _wrap_text(label_text, max_chars=28, max_lines=2)
    label_y = 664 if len(label_lines) == 1 else 646
    label_svg = _render_svg_text_lines(
        lines=label_lines,
        x=960,
        y_start=label_y,
        line_height=56,
        font_size=int(scale["label_short"]),
        font_weight=600,
        fill=pal["ink_primary"],
    )

    body_svg = f"""
  <g id="cardFrame" opacity="0" transform="translate(0 28)">
    <rect x="300" y="254" width="1320" height="576" rx="16" fill="{pal['border']}" opacity="0.45"/>
    <rect x="300" y="246" width="1320" height="576" rx="16" fill="{pal['surface']}" stroke="{pal['border']}" stroke-width="1.5"/>
    <rect x="300" y="246" width="1320" height="6" rx="3" fill="{accent_tint}"/>
    <rect id="topRule" x="300" y="246" width="0" height="6" rx="3" fill="{accent_hex}"/>
  </g>
  <g id="heroGroup" opacity="0" transform="translate(0 30)">
    <text x="960" y="534" text-anchor="middle" font-size="{stat_size}" font-weight="800" fill="{accent_hex}" class="num" letter-spacing="-2">{html.escape(stat_text, quote=True)}</text>
  </g>
  <g id="ruleGroup" opacity="0">
    <rect id="midRule" x="960" y="582" width="0" height="4" rx="2" fill="{accent_hex}"/>
  </g>
  <g id="labelGroup" opacity="0" transform="translate(0 20)">
    {label_svg}
  </g>"""

    anim_js = """
    const eCard = ease(seg(p, 0.00, 0.28));
    setOp('cardFrame', eCard);
    setTy('cardFrame', lerp(28, 0, eCard));
    setAttr('topRule', 'width', lerp(0, 1320, ease(seg(p, 0.04, 0.42))).toFixed(1));

    const eHero = ease(seg(p, STAGGER * 1, STAGGER * 1 + 0.34));
    setOp('heroGroup', eHero);
    setTy('heroGroup', lerp(30, 0, eHero));

    const eRule = ease(seg(p, STAGGER * 2, STAGGER * 2 + 0.28));
    setOp('ruleGroup', eRule);
    const rw = lerp(0, 180, eRule);
    setAttr('midRule', 'x', (960 - rw / 2).toFixed(1));
    setAttr('midRule', 'width', rw.toFixed(1));

    const eLabel = ease(seg(p, STAGGER * 3, STAGGER * 3 + 0.32));
    setOp('labelGroup', eLabel);
    setTy('labelGroup', lerp(20, 0, eLabel));
    """
    return body_svg, anim_js


def _build_split_compare_svg(
    spec: Dict[str, str],
    tokens: Dict[str, Any],
    accent_hex: str,
    accent_tint: str,
) -> Tuple[str, str]:
    pal = tokens["palette"]
    scale = tokens["typography"]["scale_px"]
    parsed = parse_split_compare(spec["hero_stat"], spec["label_short"])

    left_size = _auto_stat_font_size(parsed["left_value"], tokens, max_px=int(scale["compare_stat"]))
    right_size = _auto_stat_font_size(parsed["right_value"], tokens, max_px=int(scale["compare_stat"]))
    head_lines = _wrap_text(parsed["headline"], max_chars=36, max_lines=2)
    head_y = 260 if len(head_lines) == 1 else 238
    head_svg = _render_svg_text_lines(
        lines=head_lines,
        x=960,
        y_start=head_y,
        line_height=54,
        font_size=int(scale["headline"]),
        font_weight=700,
        fill=pal["ink_primary"],
    )

    body_svg = f"""
  <g id="headGroup" opacity="0" transform="translate(0 20)">
    {head_svg}
  </g>
  <g id="colLeft" opacity="0" transform="translate(-26 0)">
    <rect x="210" y="348" width="630" height="456" rx="16" fill="{pal['border']}" opacity="0.40"/>
    <rect x="210" y="340" width="630" height="456" rx="16" fill="{pal['surface']}" stroke="{pal['border']}" stroke-width="1.5"/>
    <rect x="210" y="340" width="630" height="6" rx="3" fill="{pal['ink_muted']}" opacity="0.45"/>
    <text x="525" y="428" text-anchor="middle" font-size="{int(scale['eyebrow'])}" font-weight="700" fill="{pal['ink_muted']}" letter-spacing="2.2">{html.escape(parsed['left_kicker'], quote=True)}</text>
    <text x="525" y="608" text-anchor="middle" font-size="{left_size}" font-weight="800" fill="{pal['ink_primary']}" class="num" letter-spacing="-1.5">{html.escape(parsed['left_value'], quote=True)}</text>
  </g>
  <g id="vsBadge" opacity="0" transform="translate(0 14)">
    <circle cx="960" cy="568" r="40" fill="{pal['canvas']}" stroke="{pal['border']}" stroke-width="2"/>
    <text x="960" y="577" text-anchor="middle" font-size="24" font-weight="800" fill="{pal['ink_muted']}" letter-spacing="1.5">VS</text>
  </g>
  <g id="colRight" opacity="0" transform="translate(26 0)">
    <rect x="1080" y="348" width="630" height="456" rx="16" fill="{pal['border']}" opacity="0.45"/>
    <rect x="1080" y="340" width="630" height="456" rx="16" fill="{pal['surface']}" stroke="{accent_hex}" stroke-width="2"/>
    <rect x="1080" y="340" width="630" height="8" rx="4" fill="{accent_hex}"/>
    <rect x="1255" y="394" width="280" height="46" rx="23" fill="{accent_tint}"/>
    <text x="1395" y="425" text-anchor="middle" font-size="{int(scale['eyebrow'])}" font-weight="700" fill="{accent_hex}" letter-spacing="2.2">{html.escape(parsed['right_kicker'], quote=True)}</text>
    <text x="1395" y="608" text-anchor="middle" font-size="{right_size}" font-weight="800" fill="{accent_hex}" class="num" letter-spacing="-1.5">{html.escape(parsed['right_value'], quote=True)}</text>
  </g>"""

    anim_js = """
    const eHead = ease(seg(p, 0.00, 0.26));
    setOp('headGroup', eHead);
    setTy('headGroup', lerp(20, 0, eHead));

    const eLeft = ease(seg(p, STAGGER * 1, STAGGER * 1 + 0.34));
    setOp('colLeft', eLeft);
    setTx('colLeft', lerp(-26, 0, eLeft));

    const eVs = ease(seg(p, STAGGER * 2, STAGGER * 2 + 0.24));
    setOp('vsBadge', eVs);
    setTy('vsBadge', lerp(14, 0, eVs));

    const eRight = ease(seg(p, STAGGER * 3, STAGGER * 3 + 0.36));
    setOp('colRight', eRight);
    setTx('colRight', lerp(26, 0, eRight));
    """
    return body_svg, anim_js


def _build_meter_bar_svg(
    spec: Dict[str, str],
    tokens: Dict[str, Any],
    accent_hex: str,
    accent_tint: str,
) -> Tuple[str, str]:
    pal = tokens["palette"]
    scale = tokens["typography"]["scale_px"]
    stat_text = spec["hero_stat"] or "75%"
    label_text = spec["label_short"]

    ratio, is_percent = parse_meter_ratio(stat_text)
    stat_size = _auto_stat_font_size(stat_text, tokens, max_px=int(scale["meter_stat"]))
    label_lines = _wrap_text(label_text, max_chars=26, max_lines=2)
    label_y = 408 if len(label_lines) == 1 else 386
    label_svg = _render_svg_text_lines(
        lines=label_lines,
        x=310,
        y_start=label_y,
        line_height=54,
        font_size=int(scale["label_short"]),
        font_weight=700,
        fill=pal["ink_primary"],
        anchor="start",
    )

    track_x = 310
    track_w = 1300
    inner_max_w = track_w - 8
    target_w = round(inner_max_w * ratio, 1)

    ticks_svg = ""
    if is_percent:
        tick_elems = []
        for pct in (0, 25, 50, 75, 100):
            tx = track_x + (track_w * pct / 100.0)
            anchor = "start" if pct == 0 else ("end" if pct == 100 else "middle")
            tick_elems.append(
                f'<line x1="{tx:g}" y1="612" x2="{tx:g}" y2="626" stroke="{pal["border"]}" stroke-width="2"/>'
            )
            tick_elems.append(
                f'<text x="{tx:g}" y="660" text-anchor="{anchor}" font-size="{int(scale["eyebrow"])}" '
                f'font-weight="600" fill="{pal["ink_muted"]}" class="num">{pct}%</text>'
            )
        ticks_svg = "\n    ".join(tick_elems)

    body_svg = f"""
  <g id="meterCard" opacity="0" transform="translate(0 24)">
    <rect x="230" y="274" width="1460" height="536" rx="16" fill="{pal['border']}" opacity="0.42"/>
    <rect x="230" y="266" width="1460" height="536" rx="16" fill="{pal['surface']}" stroke="{pal['border']}" stroke-width="1.5"/>
  </g>
  <g id="meterHeader" opacity="0" transform="translate(0 18)">
    {label_svg}
    <text x="1610" y="424" text-anchor="end" font-size="{stat_size}" font-weight="800" fill="{accent_hex}" class="num" letter-spacing="-2">{html.escape(stat_text, quote=True)}</text>
  </g>
  <g id="meterTrackGroup" opacity="0">
    <rect x="{track_x}" y="514" width="{track_w}" height="82" rx="12" fill="{accent_tint}" stroke="{pal['border']}" stroke-width="1.5"/>
    <rect id="meterFill" x="{track_x + 4}" y="518" width="0" height="74" rx="9" fill="{accent_hex}"/>
  </g>
  <g id="meterTicks" opacity="0">
    {ticks_svg}
  </g>"""

    anim_js = f"""
    const eCard = ease(seg(p, 0.00, 0.24));
    setOp('meterCard', eCard);
    setTy('meterCard', lerp(24, 0, eCard));

    const eHead = ease(seg(p, STAGGER * 1, STAGGER * 1 + 0.28));
    setOp('meterHeader', eHead);
    setTy('meterHeader', lerp(18, 0, eHead));

    const eTrack = ease(seg(p, STAGGER * 2, STAGGER * 2 + 0.22));
    setOp('meterTrackGroup', eTrack);

    const eFill = ease(seg(p, STAGGER * 3, STAGGER * 3 + 0.44));
    setAttr('meterFill', 'width', lerp(0, {target_w}, eFill).toFixed(1));

    const eTicks = ease(seg(p, STAGGER * 4, STAGGER * 4 + 0.24));
    setOp('meterTicks', eTicks);
    """
    return body_svg, anim_js


def _build_flow_3step_svg(
    spec: Dict[str, str],
    tokens: Dict[str, Any],
    accent_hex: str,
    accent_tint: str,
) -> Tuple[str, str]:
    pal = tokens["palette"]
    scale = tokens["typography"]["scale_px"]
    max_steps = int(tokens.get("constraints", {}).get("flow_max_steps", 3))
    headline, steps = parse_flow_steps(spec["hero_stat"], spec["label_short"], max_steps=max_steps)

    head_lines = _wrap_text(headline, max_chars=38, max_lines=2) if headline else []
    head_svg = ""
    if head_lines:
        head_y = 266 if len(head_lines) == 1 else 244
        head_svg = _render_svg_text_lines(
            lines=head_lines,
            x=960,
            y_start=head_y,
            line_height=54,
            font_size=int(scale["headline"]),
            font_weight=700,
            fill=pal["ink_primary"],
        )

    n_steps = len(steps)
    card_w = 416 if n_steps == 3 else 520
    card_h = 340
    gap = 96
    total_w = (n_steps * card_w) + ((n_steps - 1) * gap)
    start_x = (1920 - total_w) / 2.0
    card_y = 390

    step_blocks: List[str] = []
    arrow_blocks: List[str] = []
    anim_lines: List[str] = [
        "const eHead = ease(seg(p, 0.00, 0.24));",
        "setOp('flowHead', eHead);",
        "setTy('flowHead', lerp(18, 0, eHead));",
    ]

    for idx, step_text in enumerate(steps):
        cx = start_x + idx * (card_w + gap)
        center_x = cx + (card_w / 2.0)
        is_last = idx == n_steps - 1
        stroke_col = accent_hex if is_last else pal["border"]
        stroke_w = "2" if is_last else "1.5"
        pill_bg = accent_hex if is_last else accent_tint
        pill_fg = pal["surface"] if is_last else accent_hex
        lines = _wrap_text(step_text, max_chars=18 if n_steps == 3 else 22, max_lines=3)
        text_y = card_y + 186 - ((len(lines) - 1) * 22)
        text_svg = _render_svg_text_lines(
            lines=lines,
            x=center_x,
            y_start=text_y,
            line_height=46,
            font_size=int(scale["step_body"]),
            font_weight=700,
            fill=pal["ink_primary"],
        )

        step_blocks.append(f"""
  <g id="step{idx}" opacity="0" transform="translate(0 26)">
    <rect x="{cx:g}" y="{card_y + 8:g}" width="{card_w:g}" height="{card_h:g}" rx="16" fill="{pal['border']}" opacity="0.40"/>
    <rect x="{cx:g}" y="{card_y:g}" width="{card_w:g}" height="{card_h:g}" rx="16" fill="{pal['surface']}" stroke="{stroke_col}" stroke-width="{stroke_w}"/>
    <rect x="{cx + 32:g}" y="{card_y + 32:g}" width="64" height="40" rx="20" fill="{pill_bg}"/>
    <text x="{cx + 64:g}" y="{card_y + 60:g}" text-anchor="middle" font-size="22" font-weight="800" fill="{pill_fg}" class="num">0{idx + 1}</text>
    {text_svg}
  </g>""")

        slot = idx * 2 + 1
        anim_lines.append(f"const eS{idx} = ease(seg(p, STAGGER * {slot}, STAGGER * {slot} + 0.30));")
        anim_lines.append(f"setOp('step{idx}', eS{idx});")
        anim_lines.append(f"setTy('step{idx}', lerp(26, 0, eS{idx}));")

        if idx < n_steps - 1:
            ax1 = cx + card_w + 18
            ax2 = cx + card_w + gap - 18
            ay = card_y + (card_h / 2.0)
            arrow_blocks.append(f"""
  <g id="arrow{idx}" opacity="0" transform="translate(-14 0)">
    <line x1="{ax1:g}" y1="{ay:g}" x2="{ax2 - 12:g}" y2="{ay:g}" stroke="{accent_hex}" stroke-width="4" stroke-linecap="round"/>
    <polyline points="{ax2 - 22:g},{ay - 12:g} {ax2 - 6:g},{ay:g} {ax2 - 22:g},{ay + 12:g}" fill="none" stroke="{accent_hex}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
  </g>""")
            a_slot = idx * 2 + 2
            anim_lines.append(f"const eA{idx} = ease(seg(p, STAGGER * {a_slot}, STAGGER * {a_slot} + 0.22));")
            anim_lines.append(f"setOp('arrow{idx}', eA{idx});")
            anim_lines.append(f"setTx('arrow{idx}', lerp(-14, 0, eA{idx}));")

    body_svg = f"""
  <g id="flowHead" opacity="0" transform="translate(0 18)">
    {head_svg}
  </g>{"".join(step_blocks)}{"".join(arrow_blocks)}"""
    return body_svg, "\n    ".join(anim_lines)


def _build_rule_badge_svg(
    spec: Dict[str, str],
    tokens: Dict[str, Any],
    accent_hex: str,
    accent_tint: str,
) -> Tuple[str, str]:
    pal = tokens["palette"]
    scale = tokens["typography"]["scale_px"]
    rule_title = spec["hero_stat"] or "ACTION RULE"
    takeaway = spec["label_short"]

    title_size = _auto_stat_font_size(rule_title, tokens, max_px=int(scale["rule_title"]))
    title_lines = _wrap_text(rule_title, max_chars=24, max_lines=2)
    title_y = 468 if len(title_lines) == 1 else 440
    title_svg = _render_svg_text_lines(
        lines=title_lines,
        x=504,
        y_start=title_y,
        line_height=76,
        font_size=title_size,
        font_weight=800,
        fill=pal["ink_primary"],
        anchor="start",
    )

    label_lines = _wrap_text(takeaway, max_chars=34, max_lines=2)
    label_y = 650 if len(label_lines) == 1 else 632
    label_svg = _render_svg_text_lines(
        lines=label_lines,
        x=378,
        y_start=label_y,
        line_height=56,
        font_size=int(scale["label_short"]),
        font_weight=600,
        fill=pal["ink_muted"],
        anchor="start",
    )

    body_svg = f"""
  <g id="ruleCard" opacity="0" transform="translate(0 28)">
    <rect x="270" y="284" width="1380" height="520" rx="16" fill="{pal['border']}" opacity="0.45"/>
    <rect x="270" y="276" width="1380" height="520" rx="16" fill="{pal['surface']}" stroke="{pal['border']}" stroke-width="1.5"/>
    <rect id="accentBar" x="304" y="316" width="10" height="0" rx="5" fill="{accent_hex}"/>
  </g>
  <g id="badgeIcon" opacity="0" transform="translate(0 16)">
    <circle cx="424" cy="444" r="46" fill="{accent_tint}" stroke="{accent_hex}" stroke-width="3"/>
    <path id="checkMark" d="M 402 446 L 418 462 L 448 428" fill="none" stroke="{accent_hex}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="76" stroke-dashoffset="76"/>
  </g>
  <g id="ruleTitle" opacity="0" transform="translate(0 18)">
    <text x="504" y="382" text-anchor="start" font-size="{int(scale['eyebrow'])}" font-weight="700" fill="{accent_hex}" letter-spacing="2.4">TAKEAWAY RULE</text>
    {title_svg}
  </g>
  <g id="ruleDivider" opacity="0">
    <line id="divLine" x1="378" y1="556" x2="378" y2="556" stroke="{pal['border']}" stroke-width="2"/>
  </g>
  <g id="ruleTakeaway" opacity="0" transform="translate(0 18)">
    {label_svg}
  </g>"""

    anim_js = """
    const eCard = ease(seg(p, 0.00, 0.26));
    setOp('ruleCard', eCard);
    setTy('ruleCard', lerp(28, 0, eCard));
    setAttr('accentBar', 'height', lerp(0, 440, ease(seg(p, 0.04, 0.36))).toFixed(1));

    const eBadge = ease(seg(p, STAGGER * 1, STAGGER * 1 + 0.28));
    setOp('badgeIcon', eBadge);
    setTy('badgeIcon', lerp(16, 0, eBadge));
    setAttr('checkMark', 'stroke-dashoffset', lerp(76, 0, ease(seg(p, STAGGER * 2, STAGGER * 2 + 0.32))).toFixed(1));

    const eTitle = ease(seg(p, STAGGER * 2, STAGGER * 2 + 0.30));
    setOp('ruleTitle', eTitle);
    setTy('ruleTitle', lerp(18, 0, eTitle));

    const eDiv = ease(seg(p, STAGGER * 3, STAGGER * 3 + 0.24));
    setOp('ruleDivider', eDiv);
    setAttr('divLine', 'x2', lerp(378, 1560, eDiv).toFixed(1));

    const eTake = ease(seg(p, STAGGER * 4, STAGGER * 4 + 0.32));
    setOp('ruleTakeaway', eTake);
    setTy('ruleTakeaway', lerp(18, 0, eTake));
    """
    return body_svg, anim_js


ARCHETYPE_BUILDERS = {
    "stat_hero": _build_stat_hero_svg,
    "split_compare": _build_split_compare_svg,
    "meter_bar": _build_meter_bar_svg,
    "flow_3step": _build_flow_3step_svg,
    "rule_badge": _build_rule_badge_svg,
}


def render_motion_v2_html(
    motion_spec: Dict[str, Any],
    tokens: Dict[str, Any],
    scene_num: Optional[int] = None,
    title: Optional[str] = None,
) -> str:
    """Render a complete, 100% offline 1920x1080 Editorial Paper HTML/SVG motion card."""
    spec = validate_v2_spec_for_render(
        motion_spec,
        tokens,
        context=f"Scene {scene_num}" if scene_num is not None else "motion_spec",
    )
    pal = tokens["palette"]
    typo = tokens["typography"]
    layout = tokens["layout"]
    physics = tokens["physics"]

    canvas_w = int(layout["canvas_width"])
    canvas_h = int(layout["canvas_height"])
    safe_x = int(layout["safe_margin_x"])
    safe_y = int(layout["safe_margin_y"])
    safe_w = int(layout["safe_box"]["width"])
    grain_op = float(physics["paper_grain_opacity"])
    grain_freq = float(physics.get("paper_grain_base_frequency", 0.82))
    stagger_ms = int(physics["stagger_ms"])
    ref_dur_ms = int(physics.get("reference_duration_ms", 2400))
    stagger_norm = round(stagger_ms / float(max(1, ref_dur_ms)), 4)
    p1x, p1y, p2x, p2y = [float(v) for v in physics["easing_points"]]
    easing_css = str(physics["easing"])
    font_stack = str(typo["font_family"])

    accent_hex, accent_tint = _resolve_accent(spec["accent"], tokens)
    builder = ARCHETYPE_BUILDERS[spec["motion_archetype"]]
    body_svg, anim_js = builder(spec, tokens, accent_hex, accent_tint)

    doc_title = title or (
        f"Motion {scene_num:03d} — {spec['motion_archetype']}"
        if scene_num is not None
        else f"Motion v2 — {spec['motion_archetype']}"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{html.escape(doc_title, quote=True)}</title>
<style>
  :root {{
    --canvas: {pal['canvas']};
    --surface: {pal['surface']};
    --border: {pal['border']};
    --ink-primary: {pal['ink_primary']};
    --ink-muted: {pal['ink_muted']};
    --accent: {accent_hex};
    --ease-editorial: {easing_css};
  }}
  html, body {{
    margin: 0;
    padding: 0;
    overflow: hidden;
    width: {canvas_w}px;
    height: {canvas_h}px;
    background: var(--canvas);
    font-family: {font_stack};
    font-variant-numeric: {typo['font_variant_numeric']};
    -webkit-font-smoothing: antialiased;
  }}
  svg {{
    display: block;
    width: {canvas_w}px;
    height: {canvas_h}px;
    font-family: {font_stack};
  }}
  .num {{
    font-variant-numeric: tabular-nums;
    font-feature-settings: "tnum" 1;
  }}
</style>
</head>
<body data-schema-version="v2" data-theme="{html.escape(str(tokens.get('theme', 'editorial_paper')), quote=True)}" data-archetype="{spec['motion_archetype']}">
<svg id="scene" viewBox="0 0 {canvas_w} {canvas_h}" width="{canvas_w}" height="{canvas_h}">
  <defs>
    <filter id="paperGrain" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="{grain_freq}" numOctaves="3" stitchTiles="stitch"/>
      <feColorMatrix type="saturate" values="0"/>
    </filter>
  </defs>

  <!-- Editorial Paper Base Canvas (>=40% enforced whitespace around safe box) -->
  <rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="{pal['canvas']}"/>

  <!-- Editorial Hairline Header Chrome -->
  <g id="editorialChrome" opacity="0">
    <line x1="{safe_x}" y1="{safe_y}" x2="{safe_x + safe_w}" y2="{safe_y}" stroke="{pal['border']}" stroke-width="1.5"/>
    <rect x="{safe_x}" y="{safe_y - 3}" width="72" height="6" rx="2" fill="{accent_hex}"/>
    <line x1="{safe_x}" y1="{canvas_h - safe_y}" x2="{safe_x + safe_w}" y2="{canvas_h - safe_y}" stroke="{pal['border']}" stroke-width="1.5"/>
  </g>
{body_svg}

  <!-- Subtle 3% Offline SVG Paper-Grain Overlay -->
  <rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" filter="url(#paperGrain)" opacity="{grain_op:g}" pointer-events="none"/>
</svg>
<script>
(function() {{
  const STAGGER_MS = {stagger_ms};
  const STAGGER = {stagger_norm};

  function clamp(v, a, b) {{ return Math.max(a, Math.min(b, v)); }}
  function lerp(a, b, t) {{ return a + (b - a) * t; }}
  function seg(p, a, b) {{ return clamp((p - a) / Math.max(1e-6, b - a), 0, 1); }}

  function makeCubicBezier(p1x, p1y, p2x, p2y) {{
    function sampleX(t) {{ return ((1 - 3 * p2x + 3 * p1x) * t + (3 * p2x - 6 * p1x)) * t * t + 3 * p1x * t; }}
    function sampleY(t) {{ return ((1 - 3 * p2y + 3 * p1y) * t + (3 * p2y - 6 * p1y)) * t * t + 3 * p1y * t; }}
    function sampleDX(t) {{ return (3 * (1 - 3 * p2x + 3 * p1x) * t + 2 * (3 * p2x - 6 * p1x)) * t + 3 * p1x; }}
    return function(u) {{
      u = clamp(u, 0, 1);
      if (u <= 0) return 0;
      if (u >= 1) return 1;
      let t = u;
      for (let i = 0; i < 6; i++) {{
        const x = sampleX(t) - u;
        const dx = sampleDX(t);
        if (Math.abs(x) < 1e-6 || Math.abs(dx) < 1e-6) break;
        t = clamp(t - x / dx, 0, 1);
      }}
      return sampleY(t);
    }};
  }}

  const ease = makeCubicBezier({p1x}, {p1y}, {p2x}, {p2y});
  const byId = function(id) {{ return document.getElementById(id); }};
  const setOp = function(id, v) {{ const el = byId(id); if (el) el.setAttribute('opacity', clamp(v, 0, 1).toFixed(3)); }};
  const setTy = function(id, y) {{ const el = byId(id); if (el) el.setAttribute('transform', 'translate(0 ' + y.toFixed(1) + ')'); }};
  const setTx = function(id, x) {{ const el = byId(id); if (el) el.setAttribute('transform', 'translate(' + x.toFixed(1) + ' 0)'); }};
  const setAttr = function(id, name, val) {{ const el = byId(id); if (el) el.setAttribute(name, String(val)); }};

  window.MOTION_V2_META = {{
    schema_version: 'v2',
    archetype: {json.dumps(spec['motion_archetype'])},
    stagger_ms: STAGGER_MS,
    easing: {json.dumps(easing_css)}
  }};

  window.renderFrame = function(p) {{
    p = clamp(Number(p) || 0, 0, 1);
    setOp('editorialChrome', ease(seg(p, 0.00, 0.18)));
    {anim_js.strip()}
  }};

  let initialP = 0;
  const hashMatch = /p=([0-9.]+)/.exec(window.location.hash || window.location.search || '');
  if (hashMatch) {{
    initialP = clamp(parseFloat(hashMatch[1]), 0, 1);
  }}
  window.renderFrame(initialP);
}})();
</script>
</body>
</html>
"""


def generate_episode_motion_v2(
    csv_path: Path,
    out_dir: Path,
    tokens: Dict[str, Any],
    force_v2: bool = False,
) -> List[Path]:
    """Generate motion/motion_NNN.html files for all v2 motion scenes in a 04_scenes.csv."""
    loaded = load_normalized_scenes_csv(csv_path, default_visual_type="scene", strict=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    for scene in loaded["scenes"]:
        if scene["visual_type"] != "motion":
            continue
        if scene["schema_version"] != "v2" and not force_v2:
            continue
        spec = scene.get("motion_spec") or {}
        scene_num = int(scene["scene_num"])
        html_doc = render_motion_v2_html(
            motion_spec=spec,
            tokens=tokens,
            scene_num=scene_num,
        )
        out_path = out_dir / f"motion_{scene_num:03d}.html"
        out_path.write_text(html_doc, encoding="utf-8")
        written.append(out_path)

    return written


def build_preview_gallery_html(tokens: Dict[str, Any]) -> str:
    """Build a 100% offline, self-contained HTML preview gallery of all 5 archetypes side-by-side."""
    pal = tokens["palette"]
    typo = tokens["typography"]
    easing_css = str(tokens["physics"]["easing"])

    samples = [
        {
            "scene_num": 1,
            "motion_archetype": "stat_hero",
            "hero_stat": "84%",
            "label_short": "Pick The Pricier Upgrade Option",
            "accent": "crimson",
        },
        {
            "scene_num": 2,
            "motion_archetype": "split_compare",
            "hero_stat": "Cash: $42 vs Card: $68",
            "label_short": "Same Cart, Higher Spend",
            "accent": "cobalt",
        },
        {
            "scene_num": 3,
            "motion_archetype": "meter_bar",
            "hero_stat": "73%",
            "label_short": "Skip Reading Small Print Terms",
            "accent": "amber",
        },
        {
            "scene_num": 4,
            "motion_archetype": "flow_3step",
            "hero_stat": "See Decoy -> Anchor Up -> Overpay",
            "label_short": "How Three-Tier Pricing Works",
            "accent": "crimson",
        },
        {
            "scene_num": 5,
            "motion_archetype": "rule_badge",
            "hero_stat": "48-HOUR RULE",
            "label_short": "Wait Two Days Before Any Upgrade",
            "accent": "emerald",
        },
    ]

    cards_html: List[str] = []
    for sample in samples:
        normalized = normalize_motion_payload(
            {
                "schema_version": "v2",
                "motion_archetype": sample["motion_archetype"],
                "hero_stat": sample["hero_stat"],
                "label_short": sample["label_short"],
                "accent": sample["accent"],
            },
            strict=True,
        )
        frame_html = render_motion_v2_html(
            motion_spec=normalized["motion_spec"],
            tokens=tokens,
            scene_num=sample["scene_num"],
        )
        # Render finished state by default inside the preview gallery
        frame_html_end = frame_html.replace("let initialP = 0;", "let initialP = 1;")
        srcdoc = html.escape(frame_html_end, quote=True)
        cards_html.append(f"""
    <article class="card">
      <div class="card-head">
        <span class="tag">{sample['motion_archetype']}</span>
        <span class="meta">accent: {sample['accent']} &middot; 1920&times;1080</span>
      </div>
      <div class="stage">
        <iframe class="preview-frame" title="{sample['motion_archetype']}" srcdoc="{srcdoc}"></iframe>
      </div>
      <div class="card-foot">
        <code>hero_stat="{html.escape(sample['hero_stat'], quote=True)}"</code>
        <code>label_short="{html.escape(sample['label_short'], quote=True)}"</code>
      </div>
    </article>""")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Motion v2 — Editorial Paper 5-Archetype Preview Gallery</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 32px;
    background: {pal['canvas']};
    color: {pal['ink_primary']};
    font-family: {typo['font_family']};
    font-variant-numeric: {typo['font_variant_numeric']};
  }}
  header {{
    max-width: 1680px;
    margin: 0 auto 24px auto;
    padding-bottom: 16px;
    border-bottom: 1.5px solid {pal['border']};
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  h1 {{ margin: 0; font-size: 24px; font-weight: 800; }}
  .sub {{ color: {pal['ink_muted']}; font-size: 14px; margin-top: 4px; }}
  .controls {{
    display: flex;
    align-items: center;
    gap: 12px;
    background: {pal['surface']};
    border: 1px solid {pal['border']};
    border-radius: 10px;
    padding: 10px 14px;
  }}
  .controls button {{
    background: {pal['ink_primary']};
    color: {pal['surface']};
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 700;
    cursor: pointer;
    transition: opacity 180ms {easing_css};
  }}
  .controls button:hover {{ opacity: 0.85; }}
  .grid {{
    max-width: 1680px;
    margin: 0 auto;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(480px, 1fr));
    gap: 24px;
  }}
  .card {{
    background: {pal['surface']};
    border: 1.5px solid {pal['border']};
    border-radius: 14px;
    overflow: hidden;
  }}
  .card-head {{
    padding: 12px 16px;
    border-bottom: 1px solid {pal['border']};
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .tag {{
    font-weight: 800;
    font-size: 13px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }}
  .meta {{ color: {pal['ink_muted']}; font-size: 12px; }}
  .stage {{
    position: relative;
    width: 100%;
    aspect-ratio: 16 / 9;
    overflow: hidden;
    background: {pal['canvas']};
  }}
  .preview-frame {{
    position: absolute;
    top: 0;
    left: 0;
    width: 1920px;
    height: 1080px;
    border: 0;
    transform-origin: 0 0;
    pointer-events: none;
  }}
  .card-foot {{
    padding: 10px 16px;
    border-top: 1px solid {pal['border']};
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
    color: {pal['ink_muted']};
  }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Editorial Paper v2 — 5 Locked Motion Archetypes</h1>
    <div class="sub">100% Offline SVG/HTML &middot; 1920&times;1080 &middot; {easing_css} &middot; 90ms stagger</div>
  </div>
  <div class="controls">
    <label for="scrub">renderFrame(p):</label>
    <input id="scrub" type="range" min="0" max="1" step="0.01" value="1">
    <span id="pval">1.00</span>
    <button id="replay" type="button">Replay</button>
  </div>
</header>
<main class="grid">{"".join(cards_html)}
</main>
<script>
(function() {{
  function fitFrames() {{
    document.querySelectorAll('.stage').forEach(function(stage) {{
      const scale = stage.clientWidth / 1920;
      const frame = stage.querySelector('iframe');
      if (frame) frame.style.transform = 'scale(' + scale.toFixed(5) + ')';
    }});
  }}
  function setAll(p) {{
    document.getElementById('pval').textContent = p.toFixed(2);
    document.querySelectorAll('iframe.preview-frame').forEach(function(frame) {{
      try {{
        if (frame.contentWindow && frame.contentWindow.renderFrame) {{
          frame.contentWindow.renderFrame(p);
        }}
      }} catch (e) {{}}
    }});
  }}
  const scrub = document.getElementById('scrub');
  scrub.addEventListener('input', function() {{ setAll(parseFloat(scrub.value)); }});
  document.getElementById('replay').addEventListener('click', function() {{
    const start = performance.now();
    const dur = 1600;
    function step(now) {{
      const p = Math.min(1, (now - start) / dur);
      scrub.value = p.toFixed(2);
      setAll(p);
      if (p < 1) requestAnimationFrame(step);
    }}
    requestAnimationFrame(step);
  }});
  window.addEventListener('resize', fitFrames);
  window.addEventListener('load', function() {{ fitFrames(); setAll(1); }});
  fitFrames();
}})();
</script>
</body>
</html>
"""


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="generate_motion_v2.py",
        description=(
            "Generate minimalist 1920x1080 Editorial Paper HTML/SVG motion cards "
            "from v2 scene_schema rows or a standalone spec JSON."
        ),
    )
    parser.add_argument(
        "--tokens",
        type=Path,
        default=DEFAULT_TOKENS_PATH,
        help="Path to motion_tokens.json (default: config/motion_tokens.json).",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--episode",
        type=Path,
        help="Episode directory containing 04_scenes.csv (writes to <episode>/motion/).",
    )
    mode.add_argument(
        "--csv",
        type=Path,
        help="Path to a 04_scenes*.csv manifest (pair with --out-dir).",
    )
    mode.add_argument(
        "--spec-json",
        type=Path,
        help="Path to a standalone v2 motion_spec JSON file (pair with --out).",
    )
    mode.add_argument(
        "--preview-gallery",
        type=Path,
        help="Write a self-contained side-by-side HTML preview gallery of all 5 archetypes.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Output directory for generated motion_NNN.html files when using --csv.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Output HTML path when using --spec-json.",
    )
    parser.add_argument(
        "--force-v2",
        action="store_true",
        help="Render all visual_type=motion rows in CSV even if schema_version is omitted.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        tokens = load_motion_tokens(args.tokens)

        if args.preview_gallery is not None:
            gallery_html = build_preview_gallery_html(tokens)
            args.preview_gallery.parent.mkdir(parents=True, exist_ok=True)
            args.preview_gallery.write_text(gallery_html, encoding="utf-8")
            print(
                f"PREVIEW GALLERY OK | archetypes={len(ALLOWED_ARCHETYPES)} | "
                f"out={args.preview_gallery}"
            )
            return 0

        if args.spec_json is not None:
            if args.out is None:
                raise ValueError("--out is required when using --spec-json")
            raw = json.loads(args.spec_json.read_text(encoding="utf-8"))
            normalized = normalize_motion_payload(raw, strict=True)
            if normalized["schema_version"] != "v2" or not normalized.get("motion_spec"):
                raise ValueError("Standalone --spec-json payload must be schema_version='v2'")
            scene_num = raw.get("scene_num")
            html_doc = render_motion_v2_html(
                motion_spec=normalized["motion_spec"],
                tokens=tokens,
                scene_num=int(scene_num) if isinstance(scene_num, int) else None,
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(html_doc, encoding="utf-8")
            print(
                f"MOTION V2 OK | archetype={normalized['motion_spec']['motion_archetype']} | "
                f"out={args.out}"
            )
            return 0

        if args.episode is not None:
            csv_path = args.episode / "04_scenes.csv"
            out_dir = args.out_dir or (args.episode / "motion")
        else:
            assert args.csv is not None
            csv_path = args.csv
            out_dir = args.out_dir or (csv_path.parent / "motion")

        written = generate_episode_motion_v2(
            csv_path=csv_path,
            out_dir=out_dir,
            tokens=tokens,
            force_v2=bool(args.force_v2),
        )
        print(
            f"MOTION V2 BATCH OK | csv={csv_path} | generated={len(written)} | out_dir={out_dir}"
        )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
