#!/usr/bin/env python3
"""
Permanent 5-Pillar Pipeline Compatibility Test Suite ($0, Python 3.12 stdlib unittest only).

Covers:
  Pillar 1 — Legacy v1 Backward Compatibility (ep01–ep07, strictly read-only)
  Pillar 2 — v2 Motion & Schema Compatibility (ep08+ Editorial Paper)
  Pillar 3 — Dual GPU/CPU, /dev/shm & Safe Stream Copy (hardware_profile + render_episode + render_vertical)
  Pillar 4 — 5 Red Lines Regression Lock (config/locked_preferences.json)
  Pillar 5 — Repo, JSON, Rule & Index Hygiene

Runs fast and 100% offline without requiring GPU, Playwright, or FFmpeg binaries.
"""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import generate_motion_v2  # noqa: E402
import hardware_profile  # noqa: E402
import render_episode  # noqa: E402
import render_vertical  # noqa: E402
import scene_schema  # noqa: E402
import validate_build  # noqa: E402

DiskUsage = namedtuple("DiskUsage", ["total", "used", "free"])

LEGACY_EPISODES_V1 = (
    "ep01_how_humans_invented_clocks",
    "ep02_faking_rich_neighbor",
    "ep03_hidden_money_leaks",
    "ep04_why_raises_disappear",
    "ep05_tap_to_pay_trap",
    "ep06_free_shipping_trap",
    "ep07_decoy_menu_trap",
)

STRICT_VALIDATED_LEGACY_EPISODES = LEGACY_EPISODES_V1[1:]  # ep02–ep07

V2_ARCHETYPES = (
    "stat_hero",
    "split_compare",
    "meter_bar",
    "flow_3step",
    "rule_badge",
)

V2_ARCHETYPE_SAMPLES = {
    "stat_hero": {
        "motion_archetype": "stat_hero",
        "hero_stat": "84%",
        "label_short": "Pick The Pricier Upgrade Option",
        "accent": "crimson",
    },
    "split_compare": {
        "motion_archetype": "split_compare",
        "hero_stat": "Cash: $42 vs Card: $68",
        "label_short": "Same Cart, Higher Spend",
        "accent": "cobalt",
    },
    "meter_bar": {
        "motion_archetype": "meter_bar",
        "hero_stat": "73%",
        "label_short": "Skip Reading Small Print Terms",
        "accent": "amber",
    },
    "flow_3step": {
        "motion_archetype": "flow_3step",
        "hero_stat": "See Decoy -> Anchor Up -> Overpay",
        "label_short": "How Three Tier Pricing Works",
        "accent": "crimson",
    },
    "rule_badge": {
        "motion_archetype": "rule_badge",
        "hero_stat": "48-HOUR RULE",
        "label_short": "Wait Two Days Before Any Upgrade",
        "accent": "emerald",
    },
}

SVG_BLOCK_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SNAKE_CASE_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def _run_script(script_name: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script_name), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )


def _create_clean_ep08_fixture(
    parent_dir: Path,
    *,
    ep_name: str = "ep08_synthetic_compat",
    scene_overrides: dict[int, dict[str, str]] | None = None,
    story_overrides: dict[int, str] | None = None,
    bible_extra: dict | None = None,
    render_config: dict | None = None,
    motion_html_patch: str | None = None,
    lock_title_override: str | None = None,
) -> Path:
    """Build a minimal, strictly compliant synthetic ep08+ v2 episode in a temp directory."""
    ep_dir = parent_dir / ep_name
    ep_dir.mkdir(parents=True, exist_ok=True)

    cast_data = json.loads((REPO_ROOT / "config" / "character_cast.json").read_text(encoding="utf-8"))
    sam_entry = next(
        c for c in cast_data["characters"] if c.get("handle") == "@CHAR_REF"
    )
    sam_sheet = sam_entry["reference_sheet_prompt"]

    locked_title = lock_title_override or "Why Checkout Counters Make Shoppers Overspend"

    packaging_lock = {
        "episode_id": ep_name,
        "fact_id": "decoy-effect-medium-size",
        "locked_title": locked_title,
        "thumbnail_text": "HIDDEN BAIT",
        "thumb_primary_subject": (
            "Clothed stick figure in cobalt-blue sweater recoiling wide-eyed beside a glowing "
            "amber checkout basket and a crimson price arrow"
        ),
        "thumb_color_palette": (
            "Cobalt blue (#2563EB), bright amber gold (#F59E0B), and crimson red (#EF4444) "
            "under crisp spotlight rim lighting against muted cool slate-gray"
        ),
        "thumb_key_prop": "Glowing amber checkout basket with a crimson price tag",
        "expectation_contract": (
            "Within 0:00-0:05, confirm verbally and visually that checkout displays quietly "
            "nudge shoppers into bigger orders without assuming personal losses."
        ),
        "exceed_mechanism": (
            "Within 0:05-0:20, explain the 84% menu upgrade test with clean Editorial Paper "
            "SVG motion graphics."
        ),
        "variant_packages": [
            {
                "variant": "A",
                "title": locked_title,
                "thumbnail_text": "HIDDEN BAIT",
            },
            {
                "variant": "B",
                "title": "The Checkout Trick Stores Use Every Day",
                "thumbnail_text": "PRICE TRAP",
            },
            {
                "variant": "C",
                "title": "Why Small Carts Turn Into Big Bills",
                "thumbnail_text": "CART SHIFT",
            },
        ],
    }
    (ep_dir / "00_packaging_lock.json").write_text(
        json.dumps(packaging_lock, indent=2), encoding="utf-8"
    )

    bible = {
        "episode_id": ep_name,
        "title": f"EP08: {locked_title}",
        "total_scenes": 6,
        "style_lock": (
            "Clean bright 2D minimalist explainer illustration, stick figures with pure white "
            "round head and pure white skin (strictly NO realistic, tan, peach, beige, or brown "
            "skin tones), thick uniform crisp black outlines and clear expressive faces, vibrant "
            "contrasting flat colors, clean uncluttered backgrounds, well-lit daytime indoor lighting."
        ),
        "character_ref_handle": "@CHAR_REF",
        "character_sheet_prompt": sam_sheet,
        "main_character_lock": (
            "Sam (@CHAR_REF), a medium-height slim stick figure with pure white round head and "
            "pure white skin (strictly no nose), wearing a cobalt-blue sweater, charcoal trousers, "
            "and white sneakers."
        ),
        "secondary_characters": {},
        "forbidden_anachronisms": ["spaceship", "medieval sword"],
        "lighting_timeline": [
            {"start_scene": 1, "end_scene": 6, "lighting": "bright indoor daylight"},
        ],
    }
    if bible_extra:
        bible.update(bible_extra)
    (ep_dir / "03_story_bible.json").write_text(
        json.dumps(bible, indent=2), encoding="utf-8"
    )

    if render_config is not None:
        (ep_dir / "render_config.json").write_text(
            json.dumps(render_config, indent=2), encoding="utf-8"
        )

    base_scenes = [
        {
            "global_scene_number": "1",
            "narration_part": "Checkout shelves steer shoppers fast.",
            "visual_prompt": (
                "@CHAR_REF with pure white round head and pure white skin recoils beside a "
                "glowing amber checkout basket under cobalt and crimson spotlight rim lighting."
            ),
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+10%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "scene",
            "schema_version": "v2",
            "motion_archetype": "",
            "hero_stat": "",
            "label_short": "",
            "accent": "",
            "audio_cue": "voice-first clean",
        },
        {
            "global_scene_number": "2",
            "narration_part": "Stores place bright snacks nearby.",
            "visual_prompt": (
                "@CHAR_REF with pure white round head and pure white skin points toward a neat "
                "shelf of wrapped snacks near a quiet checkout counter."
            ),
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+10%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "scene",
            "schema_version": "v2",
            "motion_archetype": "",
            "hero_stat": "",
            "label_short": "",
            "accent": "",
            "audio_cue": "voice-first clean",
        },
        {
            "global_scene_number": "3",
            "narration_part": "Sam grabs a small basket.",
            "visual_prompt": (
                "@CHAR_REF with pure white round head and pure white skin holds a simple cobalt "
                "shopping basket in a clean bright grocery aisle."
            ),
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+10%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "scene",
            "schema_version": "v2",
            "motion_archetype": "",
            "hero_stat": "",
            "label_short": "",
            "accent": "",
            "audio_cue": "voice-first clean",
        },
        {
            "global_scene_number": "4",
            "narration_part": "One study showed eighty-four percent pick larger tiers.",
            "visual_prompt": "Editorial paper stat hero card displaying 84% upgrade rate.",
            "has_main_character": "false",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+8%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "motion",
            "schema_version": "v2",
            "motion_archetype": "stat_hero",
            "hero_stat": "84%",
            "label_short": "Pick The Larger Tier Option",
            "accent": "crimson",
            "audio_cue": "soft ducked bgm",
        },
        {
            "global_scene_number": "5",
            "narration_part": "Sam checks his short list first.",
            "visual_prompt": (
                "@CHAR_REF with pure white round head and pure white skin reads a blank paper "
                "notepad beside his basket under bright indoor daylight."
            ),
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+10%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "scene",
            "schema_version": "v2",
            "motion_archetype": "",
            "hero_stat": "",
            "label_short": "",
            "accent": "",
            "audio_cue": "soft ducked bgm",
        },
        {
            "global_scene_number": "6",
            "narration_part": "A simple list stops sudden buys.",
            "visual_prompt": (
                "@CHAR_REF with pure white round head and pure white skin walks out calmly "
                "holding one small paper bag in bright indoor daylight."
            ),
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+10%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "visual_type": "scene",
            "schema_version": "v2",
            "motion_archetype": "",
            "hero_stat": "",
            "label_short": "",
            "accent": "",
            "audio_cue": "soft ducked bgm",
        },
    ]

    if scene_overrides:
        for row in base_scenes:
            s_num = int(row["global_scene_number"])
            if s_num in scene_overrides:
                row.update(scene_overrides[s_num])

    fieldnames = list(base_scenes[0].keys())
    for row in base_scenes[1:]:
        for k in row.keys():
            if k not in fieldnames:
                fieldnames.append(k)
    csv_path = ep_dir / "04_scenes.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(base_scenes)

    story_sentences = [row["narration_part"] for row in base_scenes]
    if story_overrides:
        for idx_1based, text in story_overrides.items():
            story_sentences[idx_1based - 1] = text
    (ep_dir / "02_story_final.md").write_text(
        "\n\n".join(story_sentences) + "\n", encoding="utf-8"
    )

    tokens = generate_motion_v2.load_motion_tokens()
    motion_paths = generate_motion_v2.generate_episode_motion_v2(
        csv_path=csv_path,
        out_dir=ep_dir / "motion",
        tokens=tokens,
    )
    if motion_html_patch and motion_paths:
        target_html = motion_paths[0]
        patched = target_html.read_text(encoding="utf-8").replace(
            "</style>", f"\n{motion_html_patch}\n</style>", 1
        )
        target_html.write_text(patched, encoding="utf-8")

    thumb_md = f"""# Google Flow Thumbnail Prompts — `{ep_name}`

## Variant A — Split Contrast / Visual Conflict

- **Target Title:** `{locked_title}`
- **Thumbnail Text:** `HIDDEN BAIT`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Low-angle medium shot with stark split contrast. On the left foreground, a fully clothed male stick figure with pure white round head and pure white skin, zero nose, wearing a cobalt-blue sweater recoils wide-eyed while reaching toward a glowing amber checkout basket. Separated clearly on the right side, a towering crimson price arrow lifts green bills under bright spotlight rim lighting and crisp shadows. Desaturated muted slate-gray store background with one faint aisle outline. Upper-left negative space holds massive bold white sans-serif text with thick black outline: "HIDDEN BAIT". Avoid: flat dull lighting, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```

## Variant B — Extreme Emotion + Single Mystery Object

- **Target Title:** `The Checkout Trick Stores Use Every Day`
- **Thumbnail Text:** `PRICE TRAP`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Tight eye-level close-up of raw disbelief. On the left foreground, a fully clothed male stick figure with pure white round head and pure white skin, zero nose, wearing a cobalt-blue sweater recoils wide-eyed while gripping a glowing amber checkout basket tilted toward a bright crimson arrow on the right foreground under sharp spotlight rim lighting and crisp shadows. Simplified desaturated muted slate-gray backdrop with one faint counter silhouette. Upper-right negative space holds massive bold white sans-serif text with thick black outline: "PRICE TRAP". Avoid: flat dull lighting, calm neutral pose, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```

## Variant C — Contrarian / Scale Shock

- **Target Title:** `Why Small Carts Turn Into Big Bills`
- **Thumbnail Text:** `CART SHIFT`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Dramatic high-angle wide shot emphasizing overwhelming scale. On the lower-left foreground, a fully clothed male stick figure with pure white round head and pure white skin, zero nose, wearing a cobalt-blue sweater leans back bracing actively against a giant crimson price arrow pushing a glowing amber checkout basket dominating the right side under spotlight rim lighting and crisp shadows. Desaturated muted slate-gray floor background with one subtle shelf silhouette. Upper-left negative space holds massive bold white sans-serif text with thick black outline: "CART SHIFT". Avoid: flat dull lighting, tiny flat scale, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```
"""
    (ep_dir / "06_thumbnail_prompt.md").write_text(thumb_md, encoding="utf-8")

    # Compile 05_scene_prompts.md cleanly for this temp fixture
    _run_script("validate_build.py", [str(ep_dir)])

    return ep_dir


class TestPillar1LegacyV1Compatibility(unittest.TestCase):
    """Pillar 1 — Legacy v1 Backward Compatibility (ep01–ep07, strictly read-only)."""

    def test_ep01_through_ep07_csv_parse_as_v1(self) -> None:
        for ep_name in LEGACY_EPISODES_V1:
            with self.subTest(episode=ep_name):
                csv_path = REPO_ROOT / "episodes" / "_archive" / ep_name / "04_scenes.csv"
                self.assertTrue(csv_path.is_file(), f"Missing {csv_path}")
                parsed = scene_schema.load_normalized_scenes_csv(csv_path, strict=True)
                self.assertEqual(parsed["schema_version"], "v1")
                self.assertGreater(parsed["scene_count"], 0)
                self.assertEqual(parsed["v2_scene_count"], 0)
                for row in parsed["scenes"]:
                    self.assertEqual(row["schema_version"], "v1")

    def test_ep07_render_dry_run_cpu_legacy_unlocked(self) -> None:
        proc = _run_script(
            "render_episode.py",
            [
                "--episode",
                "episodes/_archive/ep07_decoy_menu_trap",
                "--encoder",
                "cpu",
                "--dry-run",
                "--json",
            ],
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"render_episode.py dry-run failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )
        report = json.loads(proc.stdout)
        self.assertEqual(report["mode"], "dry_run")
        self.assertEqual(report["schema_version"], "v1")
        self.assertIs(report["locked_preferences_enforced"], False)
        self.assertEqual(report["encoder_detected"], "libx264")
        self.assertGreater(report["scene_count"], 0)

    def test_ep02_through_ep07_validate_build_strict_thumbnails_readonly(self) -> None:
        for ep_name in STRICT_VALIDATED_LEGACY_EPISODES:
            with self.subTest(episode=ep_name):
                proc = _run_script(
                    "validate_build.py",
                    [f"episodes/_archive/{ep_name}", "--check", "--strict-thumbnails"],
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"validate_build.py failed on {ep_name}:\n{proc.stdout}\n{proc.stderr}",
                )
                self.assertIn("STATUS: PASS (0 errors)", proc.stdout)


class TestPillar2V2MotionAndSchema(unittest.TestCase):
    """Pillar 2 — v2 Motion & Schema Compatibility (ep08+ Editorial Paper)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tokens = generate_motion_v2.load_motion_tokens()

    def test_all_five_v2_archetypes_generate_valid_offline_html_svg(self) -> None:
        self.assertEqual(tuple(generate_motion_v2.ALLOWED_ARCHETYPES), V2_ARCHETYPES)
        expected_easing = self.tokens["physics"]["easing"]

        for idx, archetype in enumerate(V2_ARCHETYPES, start=1):
            with self.subTest(archetype=archetype):
                sample = V2_ARCHETYPE_SAMPLES[archetype]
                html_doc = generate_motion_v2.render_motion_v2_html(
                    motion_spec=sample,
                    tokens=self.tokens,
                    scene_num=idx,
                )
                self.assertIn('viewBox="0 0 1920 1080"', html_doc)
                self.assertIn('width="1920"', html_doc)
                self.assertIn('height="1080"', html_doc)
                self.assertIn('data-schema-version="v2"', html_doc)
                self.assertIn(f'data-archetype="{archetype}"', html_doc)
                self.assertIn("window.renderFrame", html_doc)
                self.assertIn(expected_easing, html_doc)
                self.assertIsNone(
                    re.search(r"https?://", html_doc, re.IGNORECASE),
                    f"{archetype} output must contain zero http:// or https:// URLs",
                )
                self.assertIsNone(
                    re.search(r"\blinear\b", html_doc, re.IGNORECASE),
                    f"{archetype} output must contain zero linear easing",
                )

                svg_match = SVG_BLOCK_RE.search(html_doc)
                self.assertIsNotNone(svg_match, f"{archetype} missing <svg> block")
                root = ET.fromstring(svg_match.group(0))
                self.assertEqual(root.attrib.get("width"), "1920")
                self.assertEqual(root.attrib.get("height"), "1080")
                self.assertEqual(root.attrib.get("viewBox"), "0 0 1920 1080")

    def test_unknown_archetype_fails_validation(self) -> None:
        bad_spec = {
            "motion_archetype": "unknown_carousel",
            "hero_stat": "50%",
            "label_short": "Simple Short Label",
            "accent": "cobalt",
        }
        with self.assertRaises(ValueError):
            generate_motion_v2.validate_v2_spec_for_render(bad_spec, self.tokens)

        allowed, max_words = validate_build.load_v2_motion_constraints()
        errors: list[str] = []
        validate_build.validate_v2_motion_row(
            s_num=1,
            norm_v2={"schema_version": "v2", "motion_spec": bad_spec},
            v_type="motion",
            allowed_archetypes=allowed,
            max_label_words=max_words,
            errors=errors,
            force_v2=True,
        )
        self.assertTrue(
            any("invalid v2 motion_archetype" in e for e in errors),
            f"Expected invalid motion_archetype error, got: {errors}",
        )

    def test_label_short_over_8_words_fails_validation(self) -> None:
        too_long = {
            "motion_archetype": "stat_hero",
            "hero_stat": "84%",
            "label_short": "One Two Three Four Five Six Seven Eight Nine",
            "accent": "crimson",
        }
        with self.assertRaises(ValueError):
            generate_motion_v2.validate_v2_spec_for_render(too_long, self.tokens)

        allowed, max_words = validate_build.load_v2_motion_constraints()
        errors: list[str] = []
        validate_build.validate_v2_motion_row(
            s_num=2,
            norm_v2={"schema_version": "v2", "motion_spec": too_long},
            v_type="motion",
            allowed_archetypes=allowed,
            max_label_words=max_words,
            errors=errors,
            force_v2=True,
        )
        self.assertTrue(
            any("label_short" in e and "exceeds max 8" in e for e in errors),
            f"Expected label_short word cap error, got: {errors}",
        )

    def test_injected_external_urls_fail_validation(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_v2_url_") as tmp:
            ep_dir = Path(tmp)
            motion_dir = ep_dir / "motion"
            motion_dir.mkdir(parents=True, exist_ok=True)

            base_html = generate_motion_v2.render_motion_v2_html(
                motion_spec=V2_ARCHETYPE_SAMPLES["stat_hero"],
                tokens=self.tokens,
                scene_num=1,
            )

            # Case 1: CDN <link> tag
            cdn_html = base_html.replace(
                "</head>",
                '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">\n</head>',
                1,
            )
            (motion_dir / "motion_001.html").write_text(cdn_html, encoding="utf-8")
            rows = [(1, {}, False, "motion")]
            cdn_errors: list[str] = []
            validate_build.validate_motion_files(
                ep_dir, rows, cdn_errors.append, v2_scene_nums={1}
            )
            self.assertTrue(
                any("external CDN/URL" in e for e in cdn_errors),
                f"Expected CDN URL rejection, got: {cdn_errors}",
            )

            # Case 2: Raw https:// URL inside script/markup (v2 strict scan)
            raw_url_html = base_html.replace(
                "</body>",
                "<!-- https://example.com/tracker -->\n</body>",
                1,
            )
            (motion_dir / "motion_001.html").write_text(raw_url_html, encoding="utf-8")
            raw_errors: list[str] = []
            validate_build.validate_motion_files(
                ep_dir, rows, raw_errors.append, v2_scene_nums={1}
            )
            self.assertTrue(
                any("external URL" in e for e in raw_errors),
                f"Expected v2 raw URL rejection, got: {raw_errors}",
            )

    def test_preview_gallery_cli_exits_zero_and_includes_all_five_archetypes(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_gallery_") as tmp:
            gallery_path = Path(tmp) / "gallery.html"
            proc = _run_script(
                "generate_motion_v2.py", ["--preview-gallery", str(gallery_path)]
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"--preview-gallery failed:\n{proc.stdout}\n{proc.stderr}",
            )
            self.assertTrue(gallery_path.is_file())
            gallery_html = gallery_path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"https?://", gallery_html, re.IGNORECASE))
            for archetype in V2_ARCHETYPES:
                self.assertIn(archetype, gallery_html)


class TestPillar3HardwareShmAndStreamCopy(unittest.TestCase):
    """Pillar 3 — Dual GPU/CPU, /dev/shm & Safe Stream Copy."""

    def test_hardware_profile_zero_gpu_cpu_fallback(self) -> None:
        with (
            mock.patch.object(hardware_profile, "_require_binary", return_value="/usr/bin/ffmpeg"),
            mock.patch.object(hardware_profile, "probe_nvidia_gpus", return_value=[]),
            mock.patch.object(
                hardware_profile, "probe_nvenc_device", return_value=(False, "No NVENC device")
            ),
            mock.patch.object(hardware_profile.os, "cpu_count", return_value=8),
            mock.patch.object(
                hardware_profile, "select_work_dir_root", return_value=(Path("/tmp"), False)
            ),
        ):
            profile = hardware_profile.detect_hardware_profile(preference="auto")
            self.assertEqual(profile.mode, "cpu")
            self.assertEqual(profile.encoder, "libx264")
            self.assertEqual(profile.gpu_count, 0)
            self.assertEqual(profile.gpu_indices, [])
            self.assertEqual(profile.max_workers, 4)
            self.assertEqual(profile.base_encoder_args, list(hardware_profile.CPU_BASE_ARGS))
            worker_args = hardware_profile.encoder_args_for_worker(profile, worker_slot=0)
            self.assertEqual(worker_args, list(hardware_profile.CPU_BASE_ARGS))
            self.assertNotIn("-gpu", worker_args)

            with self.assertRaises(RuntimeError):
                hardware_profile.detect_hardware_profile(preference="nvenc")

    def test_hardware_profile_single_gpu_nvenc(self) -> None:
        with (
            mock.patch.object(hardware_profile, "_require_binary", return_value="/usr/bin/ffmpeg"),
            mock.patch.object(
                hardware_profile, "probe_nvidia_gpus", return_value=[(0, "Tesla T4")]
            ),
            mock.patch.object(hardware_profile, "probe_nvenc_device", return_value=(True, "")),
            mock.patch.object(hardware_profile.os, "cpu_count", return_value=4),
            mock.patch.object(
                hardware_profile, "select_work_dir_root", return_value=(Path("/dev/shm"), True)
            ),
        ):
            profile = hardware_profile.detect_hardware_profile(preference="auto")
            self.assertEqual(profile.mode, "nvenc")
            self.assertEqual(profile.encoder, "h264_nvenc")
            self.assertEqual(profile.gpu_count, 1)
            self.assertEqual(profile.gpu_indices, [0])
            self.assertEqual(profile.max_workers, 2)
            self.assertEqual(profile.base_encoder_args, list(hardware_profile.NVENC_BASE_ARGS))

            slot0 = hardware_profile.encoder_args_for_worker(profile, worker_slot=0)
            slot1 = hardware_profile.encoder_args_for_worker(profile, worker_slot=1)
            self.assertEqual(slot0[:4], ["-c:v", "h264_nvenc", "-gpu", "0"])
            self.assertEqual(slot1[:4], ["-c:v", "h264_nvenc", "-gpu", "0"])

    def test_hardware_profile_dual_gpu_round_robin(self) -> None:
        with (
            mock.patch.object(hardware_profile, "_require_binary", return_value="/usr/bin/ffmpeg"),
            mock.patch.object(
                hardware_profile,
                "probe_nvidia_gpus",
                return_value=[(0, "Tesla T4"), (1, "Tesla T4")],
            ),
            mock.patch.object(hardware_profile, "probe_nvenc_device", return_value=(True, "")),
            mock.patch.object(hardware_profile.os, "cpu_count", return_value=4),
            mock.patch.object(
                hardware_profile, "select_work_dir_root", return_value=(Path("/dev/shm"), True)
            ),
        ):
            profile = hardware_profile.detect_hardware_profile(preference="auto")
            self.assertEqual(profile.mode, "nvenc")
            self.assertEqual(profile.encoder, "h264_nvenc")
            self.assertEqual(profile.gpu_count, 2)
            self.assertEqual(profile.gpu_indices, [0, 1])
            self.assertEqual(profile.max_workers, 4)

            expected_gpus = ["0", "1", "0", "1"]
            for slot, expected_gpu in enumerate(expected_gpus):
                w_args = hardware_profile.encoder_args_for_worker(profile, worker_slot=slot)
                self.assertEqual(w_args[:4], ["-c:v", "h264_nvenc", "-gpu", expected_gpu])

    def test_shm_work_dir_selection_and_tmp_fallback(self) -> None:
        gb = 1024 * 1024 * 1024
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_shm_") as tmp:
            fake_shm = Path(tmp) / "shm"
            fake_shm.mkdir()

            with mock.patch.object(
                hardware_profile.shutil,
                "disk_usage",
                return_value=DiskUsage(total=8 * gb, used=5 * gb, free=3 * gb),
            ):
                root, is_ram = hardware_profile.select_work_dir_root(shm_path=fake_shm)
                self.assertEqual(root, fake_shm)
                self.assertTrue(is_ram)

            with mock.patch.object(
                hardware_profile.shutil,
                "disk_usage",
                return_value=DiskUsage(total=8 * gb, used=7 * gb, free=1 * gb),
            ):
                root, is_ram = hardware_profile.select_work_dir_root(shm_path=fake_shm)
                self.assertEqual(root, Path(tempfile.gettempdir()))
                self.assertFalse(is_ram)

            missing_shm = Path(tmp) / "nonexistent_shm"
            root, is_ram = hardware_profile.select_work_dir_root(shm_path=missing_shm)
            self.assertEqual(root, Path(tempfile.gettempdir()))
            self.assertFalse(is_ram)

    def test_mix_and_master_video_safe_stream_copy_guard(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_mix_") as tmp:
            tmp_dir = Path(tmp)
            video_in = tmp_dir / "input.mp4"
            out_mp4 = tmp_dir / "out.mp4"
            sfx_dir = tmp_dir / "sfx"
            sfx_dir.mkdir()
            video_in.write_bytes(b"")
            (sfx_dir / "bgm_bed.wav").write_bytes(b"")

            captured_cmds: list[list[str]] = []

            def fake_run(cmd, **_kwargs):
                captured_cmds.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            with (
                mock.patch.object(render_episode, "ensure_sfx_pack", return_value=sfx_dir),
                mock.patch.object(render_episode, "probe_duration", return_value=60.0),
                mock.patch.object(render_episode.subprocess, "run", side_effect=fake_run),
            ):
                # 1. Harmonized + endscreen already applied + no pacing guard -> lossless -c:v copy
                res_copy = render_episode.mix_and_master_video(
                    video_in=video_in,
                    out_mp4=out_mp4,
                    sfx_dir=sfx_dir,
                    encoder_args=list(hardware_profile.CPU_BASE_ARGS),
                    video_already_harmonized=True,
                    endscreen_already_applied=True,
                    apply_pacing_guard=False,
                    endscreen_safe=True,
                )
                cmd_copy = captured_cmds[-1]
                self.assertTrue(res_copy["video_stream_copied"])
                cv_idx = cmd_copy.index("-c:v")
                self.assertEqual(cmd_copy[cv_idx + 1], "copy")
                self.assertIn("0:v:0", cmd_copy)
                self.assertNotIn("libx264", cmd_copy)

                # 2. Explicit non-1.0 endscreen_scale with endscreen_already_applied=False -> must re-encode to apply End-Screen filter
                res_es = render_episode.mix_and_master_video(
                    video_in=video_in,
                    out_mp4=out_mp4,
                    sfx_dir=sfx_dir,
                    encoder_args=list(hardware_profile.CPU_BASE_ARGS),
                    video_already_harmonized=True,
                    endscreen_already_applied=False,
                    apply_pacing_guard=False,
                    endscreen_safe=True,
                    endscreen_scale=0.68,
                )
                cmd_es = captured_cmds[-1]
                self.assertFalse(res_es["video_stream_copied"])
                self.assertTrue(res_es["endscreen_safe_applied"])
                cv_idx = cmd_es.index("-c:v")
                self.assertEqual(cmd_es[cv_idx + 1], "libx264")
                fg_es = cmd_es[cmd_es.index("-filter_complex") + 1]
                self.assertIn("[es_mat]", fg_es)

                # 2b. Default endscreen_scale=1.0 -> strict 1920x1080 full-frame lock (no shrink, keeps -c:v copy)
                res_es_lock = render_episode.mix_and_master_video(
                    video_in=video_in,
                    out_mp4=out_mp4,
                    sfx_dir=sfx_dir,
                    encoder_args=list(hardware_profile.CPU_BASE_ARGS),
                    video_already_harmonized=True,
                    endscreen_already_applied=False,
                    apply_pacing_guard=False,
                    endscreen_safe=True,
                )
                cmd_es_lock = captured_cmds[-1]
                self.assertTrue(res_es_lock["video_stream_copied"])
                self.assertFalse(res_es_lock["endscreen_safe_applied"])
                self.assertEqual(res_es_lock["endscreen_scale"], 1.0)
                self.assertEqual(res_es_lock["bgm_source"], "procedural_fallback")
                self.assertEqual(res_es_lock["bgm_db"], -22.0)
                self.assertTrue(str(res_es_lock["bgm_path"]).endswith("bgm_bed.wav"))
                fg_lock = cmd_es_lock[cmd_es_lock.index("-filter_complex") + 1]
                self.assertNotIn("[es_mat]", fg_lock)
                self.assertIn("volume=-22.0dB", fg_lock)

                # 3. apply_pacing_guard=True -> must re-encode to apply pacing guard filter
                res_pg = render_episode.mix_and_master_video(
                    video_in=video_in,
                    out_mp4=out_mp4,
                    sfx_dir=sfx_dir,
                    encoder_args=list(hardware_profile.CPU_BASE_ARGS),
                    video_already_harmonized=True,
                    endscreen_already_applied=True,
                    apply_pacing_guard=True,
                    endscreen_safe=True,
                )
                cmd_pg = captured_cmds[-1]
                self.assertFalse(res_pg["video_stream_copied"])
                self.assertTrue(res_pg["pacing_guard_applied"])
                cv_idx = cmd_pg.index("-c:v")
                self.assertEqual(cmd_pg[cv_idx + 1], "libx264")
                fg_pg = cmd_pg[cmd_pg.index("-filter_complex") + 1]
                self.assertIn("[v_punch]", fg_pg)

    def test_endscreen_lock_final_16s_type_a_guard_and_default_bgm_resolution(self) -> None:
        # 1. CLI default --endscreen-scale is 1.0
        parsed = render_episode.parse_args([])
        self.assertEqual(parsed.endscreen_scale, 1.0)
        self.assertFalse(parsed.no_bgm)
        self.assertIsNone(parsed.bgm)

        # 2. _append_endscreen_safe_filter is a strict no-op at scale=1.0
        parts, lbl = render_episode._append_endscreen_safe_filter(
            "[v_base]", duration_s=10.0, fps=30, endscreen_local_start=0.0, endscreen_scale=1.0
        )
        self.assertEqual(parts, [])
        self.assertEqual(lbl, "[v_base]")

        # 3. Final-16s type_a overlay suppression guard
        self.assertFalse(render_episode._is_in_final_overlay_guard(0.0, 3.5, total_dur=20.0))
        self.assertTrue(render_episode._is_in_final_overlay_guard(12.0, 15.0, total_dur=20.0))
        self.assertTrue(render_episode._is_in_final_overlay_guard(3.0, 5.0, total_dur=20.0))

        # 4. config/audio_specs.json & BGM resolution priority (repo binary removed in PR #1)
        specs = render_episode.load_audio_specs()
        self.assertEqual(specs["hard_constraints"]["transition_sfx_count"], 0)
        self.assertIs(specs["hard_constraints"]["sfx_enabled"], False)
        self.assertEqual(specs["ffmpeg_mastering"]["default_bgm_path"], "assets/bgm/default_ambient.mp3")
        self.assertEqual(specs["ffmpeg_mastering"]["default_bgm_db"], -22.0)

        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_bgm_") as tmp:
            tmp_dir = Path(tmp)
            ep_dir = tmp_dir / "ep_test"
            ep_dir.mkdir()

            # Without repo binary or sfx_dir fallback -> ("none")
            bgm_none, src_none = render_episode.resolve_bgm_source(
                explicit_bgm=None, episode_dir=ep_dir, audio_specs=specs, ensure_fallback=False
            )
            self.assertIsNone(bgm_none)
            self.assertEqual(src_none, "none")

            # Configured default_bgm_path resolves when present
            synth_default = tmp_dir / "default_ambient.mp3"
            synth_default.write_bytes(b"fake-default-bgm")
            specs_custom = json.loads(json.dumps(specs))
            specs_custom["ffmpeg_mastering"]["default_bgm_path"] = str(synth_default)
            bgm_p, bgm_src = render_episode.resolve_bgm_source(
                explicit_bgm=None, episode_dir=ep_dir, audio_specs=specs_custom, ensure_fallback=False
            )
            self.assertEqual(bgm_src, "default_ambient")
            self.assertEqual(bgm_p.resolve(), synth_default.resolve())

            # Episode-local bgm.mp3 overrides default
            ep_bgm = ep_dir / "bgm.mp3"
            ep_bgm.write_bytes(b"fake-ep-bgm")
            bgm_p2, bgm_src2 = render_episode.resolve_bgm_source(
                explicit_bgm=None, episode_dir=ep_dir, audio_specs=specs, ensure_fallback=False
            )
            self.assertEqual(bgm_src2, "episode")
            self.assertEqual(bgm_p2, ep_bgm)

            # Explicit --bgm overrides episode-local BGM
            explicit_bgm = tmp_dir / "custom.mp3"
            explicit_bgm.write_bytes(b"fake-custom-bgm")
            bgm_p3, bgm_src3 = render_episode.resolve_bgm_source(
                explicit_bgm=explicit_bgm, episode_dir=ep_dir, audio_specs=specs, ensure_fallback=False
            )
            self.assertEqual(bgm_src3, "explicit")
            self.assertEqual(bgm_p3, explicit_bgm)

    def test_render_vertical_safe_box_and_contract_validation(self) -> None:
        valid_box = {"x_min": 65, "x_max": 888, "y_min": 288, "y_max": 1248}
        self.assertEqual(render_vertical.validate_safe_box(valid_box, "clip_01"), valid_box)

        with self.assertRaises(ValueError):
            render_vertical.validate_safe_box(
                {"x_min": 40, "x_max": 888, "y_min": 288, "y_max": 1248}, "clip_bad_x"
            )

        valid_clip = {
            "clip_id": "clip_01",
            "watermark_free": True,
            "framing_mode": "center_crop",
            "start_s": 0.0,
            "end_s": 42.0,
            "duration_s": 42.0,
            "safe_box": valid_box,
            "mute_first_hook": "STOP OVERPAYING",
        }
        spec = render_vertical.validate_clip_contract(valid_clip, master_duration_s=120.0)
        self.assertEqual(spec["clip_id"], "clip_01")
        self.assertTrue(spec["watermark_free"])

        bad_clip = dict(valid_clip, watermark_free=False)
        with self.assertRaises(ValueError):
            render_vertical.validate_clip_contract(bad_clip, master_duration_s=120.0)


class TestPillar4RedLinesRegressionLock(unittest.TestCase):
    """Pillar 4 — 5 Red Lines Regression Lock (config/locked_preferences.json)."""

    def test_locked_preferences_loads_identically_in_validator_and_renderer(self) -> None:
        disk_prefs = json.loads(
            (REPO_ROOT / "config" / "locked_preferences.json").read_text(encoding="utf-8")
        )
        val_prefs = validate_build.load_locked_preferences()
        ren_prefs = render_episode.load_locked_preferences()

        self.assertEqual(val_prefs, disk_prefs)
        self.assertEqual(ren_prefs, disk_prefs)
        self.assertEqual(disk_prefs["applies_from_episode"], "ep08")
        self.assertIs(disk_prefs["allow_screen_shake"], False)
        self.assertIs(disk_prefs["allow_transition_audio"], False)
        self.assertIs(disk_prefs["allow_stray_opening_text"], False)
        self.assertIs(disk_prefs["allow_arbitrary_dollar_figures"], False)
        self.assertEqual(disk_prefs["target_english_level"], "B1")

    def test_clean_synthetic_ep08_fixture_passes_validator_and_renderer(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_ep08_clean_") as tmp:
            ep_dir = _create_clean_ep08_fixture(Path(tmp))

            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertEqual(
                val_proc.returncode,
                0,
                f"Clean ep08 fixture failed validate_build.py:\n{val_proc.stdout}\n{val_proc.stderr}",
            )
            self.assertIn("STATUS: PASS (0 errors)", val_proc.stdout)

            ren_proc = _run_script(
                "render_episode.py",
                ["--episode", str(ep_dir), "--encoder", "cpu", "--dry-run", "--json"],
            )
            self.assertEqual(
                ren_proc.returncode,
                0,
                f"Clean ep08 fixture failed render_episode.py:\n{ren_proc.stdout}\n{ren_proc.stderr}",
            )
            report = json.loads(ren_proc.stdout)
            self.assertIs(report["locked_preferences_enforced"], True)
            self.assertEqual(report["schema_version"], "v2")

    def test_rl1_screen_shake_ken_burns_static_punch_keyframes_fail_on_ep08(self) -> None:
        # 1. --enable-ken-burns CLI flag on ep08+
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl1_kb_") as tmp:
            ep_dir = _create_clean_ep08_fixture(Path(tmp))
            proc = _run_script(
                "render_episode.py",
                [
                    "--episode",
                    str(ep_dir),
                    "--encoder",
                    "cpu",
                    "--enable-ken-burns",
                    "--dry-run",
                ],
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("RL-1", proc.stderr)

        # 2. render_config screen_shake=true
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl1_cfg_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp), render_config={"screen_shake": True}
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-1", val_proc.stdout)

            ren_proc = _run_script(
                "render_episode.py",
                ["--episode", str(ep_dir), "--encoder", "cpu", "--dry-run"],
            )
            self.assertNotEqual(ren_proc.returncode, 0)
            self.assertIn("RL-1", ren_proc.stderr)

        # 3. camera_motion=static_punch in 04_scenes.csv
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl1_cam_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp), scene_overrides={2: {"camera_motion": "static_punch"}}
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-1", val_proc.stdout)

            ren_proc = _run_script(
                "render_episode.py",
                ["--episode", str(ep_dir), "--encoder", "cpu", "--dry-run"],
            )
            self.assertNotEqual(ren_proc.returncode, 0)
            self.assertIn("RL-1", ren_proc.stderr)

        # 4. @keyframes shake in motion/*.html
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl1_css_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                motion_html_patch="@keyframes shake { 0% { transform: translateX(0); } 50% { transform: translateX(4px); } }",
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-1", val_proc.stdout)

    def test_rl2_transition_audio_enable_sfx_whoosh_fail_on_ep08(self) -> None:
        # 1. --enable-sfx CLI flag on ep08+
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl2_cli_") as tmp:
            ep_dir = _create_clean_ep08_fixture(Path(tmp))
            proc = _run_script(
                "render_episode.py",
                [
                    "--episode",
                    str(ep_dir),
                    "--encoder",
                    "cpu",
                    "--enable-sfx",
                    "--dry-run",
                ],
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("RL-2", proc.stderr)

        # 2. render_config transition_audio=true
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl2_cfg_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp), render_config={"transition_audio": True}
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-2", val_proc.stdout)

            ren_proc = _run_script(
                "render_episode.py",
                ["--episode", str(ep_dir), "--encoder", "cpu", "--dry-run"],
            )
            self.assertNotEqual(ren_proc.returncode, 0)
            self.assertIn("RL-2", ren_proc.stderr)

        # 3. sfx_tag=whoosh in 04_scenes.csv
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl2_sfx_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp), scene_overrides={3: {"sfx_tag": "whoosh"}}
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-2", val_proc.stdout)

            ren_proc = _run_script(
                "render_episode.py",
                ["--episode", str(ep_dir), "--encoder", "cpu", "--dry-run"],
            )
            self.assertNotEqual(ren_proc.returncode, 0)
            self.assertIn("RL-2", ren_proc.stderr)

    def test_rl3_stray_opening_text_fails_on_ep08(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl3_txt_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    1: {
                        "visual_prompt": (
                            "@CHAR_REF with pure white round head and pure white skin stands "
                            "under a giant title card beside a glowing amber checkout basket "
                            "and cobalt crimson spotlight rim lighting."
                        )
                    }
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("RL-3", val_proc.stdout)

    def test_rl4_assumed_viewer_dollars_fails_on_ep08(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl4_usd_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    2: {"narration_part": "You waste $500 at checkout counters."}
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("assumed viewer dollar", val_proc.stdout.lower())

    def test_rl5_c1_c2_jargon_fails_on_ep08(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_rl5_b1_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    5: {"narration_part": "This ubiquitous cognitive dissonance drives buys."}
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("cefr b1", val_proc.stdout.lower())

    def test_qg1_spoken_narration_rejects_raw_digits_symbols_and_multipliers(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg1_fail_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    2: {"narration_part": "Buyers paid 3.5x more in the 80s."},
                    3: {"narration_part": "Tags jumped between $144 and $74 fast."},
                    5: {"narration_part": "Stores flash 50% off signs daily."},
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            out = val_proc.stdout
            self.assertIn("QG-1", out)
            self.assertIn("3.5x", out)
            self.assertIn("80s", out)
            self.assertIn("$144", out)
            self.assertIn("$74", out)
            self.assertIn("50%", out)

    def test_qg2_currency_word_repetition_fails_same_scene_and_rolling_window(self) -> None:
        # 1. Back-to-back 'dollars' inside the same scene
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg2_same_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    3: {
                        "narration_part": "Sam compares fifty dollars and thirty dollars now."
                    }
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("QG-2", val_proc.stdout)
            self.assertIn("2 times in one scene", val_proc.stdout)

        # 2. Exceeds 2 mentions in a rolling 4-scene window (Scenes 1..4 -> 3 mentions)
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg2_win_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    1: {"narration_part": "Checkout shelves cost twenty dollars extra."},
                    2: {"narration_part": "Bright snacks add ten dollars fast."},
                    3: {"narration_part": "Sam pays five dollars for water."},
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("QG-2", val_proc.stdout)
            self.assertIn("4-scene window", val_proc.stdout)

    def test_qg3_multi_name_researcher_citation_fails_while_lead_plus_colleagues_passes(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg3_fail_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    2: {
                        "narration_part": "Dan Ariely, George Loewenstein, and Drazen Prelec tested this."
                    },
                    5: {
                        "narration_part": "Daniel Kahneman and Amos Tversky proved this bias."
                    },
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("QG-3", val_proc.stdout)
            self.assertIn("Dan Ariely, George Loewenstein, and Drazen Prelec", val_proc.stdout)
            self.assertIn("Daniel Kahneman and Amos Tversky", val_proc.stdout)

    def test_qg7_flat_banned_transitions_fail(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg7_fail_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                scene_overrides={
                    2: {"narration_part": "Now let's talk about shelf placement tricks."},
                    5: {"narration_part": "Moving on to grocery receipt checks."},
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertNotEqual(val_proc.returncode, 0)
            self.assertIn("QG-7", val_proc.stdout)
            self.assertIn("Now let's talk about", val_proc.stdout)
            self.assertIn("Moving on to", val_proc.stdout)

    def test_qg_clean_spoken_narration_pass_fixture(self) -> None:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="compat_qg_pass_") as tmp:
            ep_dir = _create_clean_ep08_fixture(
                Path(tmp),
                ep_name="ep09_clean_spoken_quality",
                scene_overrides={
                    2: {
                        "narration_part": "Back in the eighties, John Jones and his colleagues tested this.",
                        "micro_cut": "true",
                    },
                    3: {
                        "narration_part": "Tags sat at one hundred forty-four and seventy-four dollars.",
                        "micro_cut": "true",
                    },
                    4: {
                        "narration_part": "Buyers still paid three and a half times more.",
                        "hero_stat": "3.5x",
                        "label_short": "Higher Price Paid On Impulse",
                    },
                    5: {
                        "narration_part": "Wait, why did shoppers ignore that difference?",
                        "pause_ms": "400",
                        "micro_cut": "true",
                    },
                    6: {
                        "narration_part": "One hidden label tricks your brain every time.",
                        "micro_cut": "true",
                    },
                },
            )
            val_proc = _run_script(
                "validate_build.py", [str(ep_dir), "--check", "--strict-thumbnails"]
            )
            self.assertEqual(
                val_proc.returncode,
                0,
                f"Clean spoken-word ep09 fixture failed:\n{val_proc.stdout}\n{val_proc.stderr}",
            )
            self.assertIn("STATUS: PASS (0 errors)", val_proc.stdout)
            self.assertIn("EP08+ Narration QG Gate: STRICT (ep08+)", val_proc.stdout)

    def test_existing_ep08_fake_discount_trap_remains_grandfathered_and_passing(self) -> None:
        ep08_dir = REPO_ROOT / "episodes" / "_archive" / "ep08_fake_discount_trap"
        self.assertTrue(ep08_dir.is_dir(), f"Missing archived ep08 directory: {ep08_dir}")
        val_proc = _run_script(
            "validate_build.py",
            [str(ep08_dir), "--check", "--strict-thumbnails"],
        )
        self.assertEqual(
            val_proc.returncode,
            0,
            f"Pre-existing ep08_fake_discount_trap regressed:\n{val_proc.stdout}\n{val_proc.stderr}",
        )
        self.assertIn("STATUS: PASS (0 errors)", val_proc.stdout)
        self.assertIn("GRANDFATHERED (ep08_fake_discount_trap)", val_proc.stdout)


class TestPillar5RepoAndHygiene(unittest.TestCase):
    """Pillar 5 — Repo, JSON, Rule & Index Hygiene."""

    def test_no_legacy_dot_agent_dir_and_valid_json_configs(self) -> None:
        self.assertFalse(
            (REPO_ROOT / ".agent").exists(),
            "Legacy .agent/ directory must not exist",
        )
        json_targets = sorted((REPO_ROOT / "config").rglob("*.json")) + [
            REPO_ROOT / ".agents" / "environment.json"
        ]
        self.assertGreater(len(json_targets), 0)
        for path in json_targets:
            with self.subTest(json_file=str(path.relative_to(REPO_ROOT))):
                self.assertTrue(path.is_file(), f"Missing JSON file: {path}")
                parsed = json.loads(path.read_text(encoding="utf-8"))
                self.assertIsInstance(parsed, (dict, list))

    def test_agents_rules_size_frontmatter_and_quoted_globs(self) -> None:
        rules_dir = REPO_ROOT / ".agents" / "rules"
        rule_files = sorted(rules_dir.glob("*.md"))
        self.assertGreater(len(rule_files), 0)

        for rule_path in rule_files:
            with self.subTest(rule=rule_path.name):
                size = rule_path.stat().st_size
                self.assertLess(
                    size,
                    16000,
                    f"{rule_path.name} exceeds 16,000 byte budget ({size} bytes)",
                )
                text = rule_path.read_text(encoding="utf-8")
                lines = text.splitlines()
                self.assertGreaterEqual(len(lines), 4)
                self.assertEqual(lines[0].strip(), "---", f"{rule_path.name}: missing YAML opening ---")
                try:
                    end_idx = lines.index("---", 1)
                except ValueError:
                    self.fail(f"{rule_path.name}: missing closing YAML frontmatter ---")

                fm_lines = [ln for ln in lines[1:end_idx] if ln.strip()]
                self.assertGreater(len(fm_lines), 0, f"{rule_path.name}: empty YAML frontmatter")

                fm_map: dict[str, str] = {}
                for fm_line in fm_lines:
                    self.assertIn(":", fm_line, f"{rule_path.name}: invalid YAML line '{fm_line}'")
                    key, val = fm_line.split(":", 1)
                    key = key.strip()
                    val = val.strip()
                    self.assertRegex(
                        key,
                        SNAKE_CASE_KEY_RE,
                        f"{rule_path.name}: frontmatter key '{key}' must be snake_case",
                    )
                    fm_map[key] = val

                self.assertIn("trigger", fm_map, f"{rule_path.name}: missing 'trigger' in frontmatter")
                self.assertIn("description", fm_map, f"{rule_path.name}: missing 'description' in frontmatter")

                if fm_map["trigger"] == "glob":
                    self.assertIn("globs", fm_map, f"{rule_path.name}: trigger=glob requires 'globs'")
                if "globs" in fm_map:
                    gval = fm_map["globs"]
                    is_quoted = (
                        (len(gval) >= 2 and gval[0] == '"' and gval[-1] == '"')
                        or (len(gval) >= 2 and gval[0] == "'" and gval[-1] == "'")
                    )
                    self.assertTrue(
                        is_quoted,
                        f"{rule_path.name}: globs value must be quoted (got: {gval!r})",
                    )

    def test_agents_md_and_v2_rule_shard_size_caps(self) -> None:
        agents_path = REPO_ROOT / "AGENTS.md"
        self.assertTrue(agents_path.is_file(), "Missing root AGENTS.md")
        self.assertGreater(agents_path.stat().st_size, 0, "Root AGENTS.md is empty")

        capped_groups = [
            sorted((REPO_ROOT / ".agents" / "rules").glob("*.md")),
            sorted((REPO_ROOT / "config" / "study_bank").glob("*.json")),
            sorted((REPO_ROOT / "config" / "topic_roadmap").glob("*.json")),
        ]
        for group in capped_groups:
            self.assertGreater(len(group), 0)
            for path in group:
                with self.subTest(path=str(path.relative_to(REPO_ROOT))):
                    size = path.stat().st_size
                    self.assertGreater(size, 0, f"Empty file: {path}")
                    self.assertLess(
                        size,
                        16384,
                        f"{path.relative_to(REPO_ROOT)} exceeds 16,384 byte cap ({size} bytes)",
                    )


class TestPR3VisualMotionAndOverlays(unittest.TestCase):
    """PR #3 — 35% Subtle float32 Motion, Progressive Text [2-4], Kinetic Overlays & Speech Bubbles."""

    def test_motion_specs_pr3_schema_and_bounds(self) -> None:
        specs = render_episode.load_motion_specs()
        sm = specs["subtle_motion"]
        self.assertAlmostEqual(float(sm["target_ratio"]), 0.35, places=4)
        self.assertEqual(int(sm["max_consecutive_motion"]), 1)
        self.assertIs(sm["no_repeat_style"], True)
        self.assertEqual(sm["precision"], "float32")
        styles = sm["styles"]
        self.assertEqual(set(styles.keys()), {"pan_x", "drift_diag", "micro_zoom"})
        self.assertAlmostEqual(
            sum(float(styles[k]["weight"]) for k in styles), 1.0, places=4
        )
        self.assertEqual(int(styles["pan_x"]["px"]), 18)
        self.assertEqual(int(styles["drift_diag"]["px_x"]), 10)
        self.assertEqual(int(styles["drift_diag"]["px_y"]), 8)
        self.assertAlmostEqual(float(styles["micro_zoom"]["end_scale"]), 1.035, places=4)

        pt = specs["progressive_text"]
        self.assertEqual(int(pt["beats_min"]), 2)
        self.assertEqual(int(pt["beats_max"]), 4)
        self.assertEqual(int(pt["top_safe_band_pct"]), 25)
        self.assertAlmostEqual(float(pt["backdrop_gradient_opacity"]), 0.45, places=4)
        self.assertIs(pt["replace_white_stat_cards"], True)

        sb = specs["speech_bubbles"]
        self.assertEqual(int(sb["max_per_episode"]), 5)
        self.assertEqual(int(sb["max_words"]), 3)

        ko = specs["kinetic_overlays"]
        self.assertIs(ko["enabled"], True)

    def test_optional_csv_columns_and_legacy_ep05_ep10_backward_compat(self) -> None:
        # Legacy ep05 (v1) and ep10 (v3) parse with zero errors and safe empty defaults
        for ep_name, expected_ver in (
            ("ep05_tap_to_pay_trap", "v1"),
            ("ep10_why_luxury_brands_make_you_wait", "v3"),
        ):
            csv_path = REPO_ROOT / "episodes" / "_archive" / ep_name / "04_scenes.csv"
            self.assertTrue(csv_path.is_file(), f"Missing archived CSV: {csv_path}")
            parsed = scene_schema.load_normalized_scenes_csv(csv_path, strict=True)
            self.assertEqual(parsed["schema_version"], expected_ver)
            self.assertEqual(parsed["speech_bubble_count"], 0)
            for row in parsed["scenes"]:
                self.assertEqual(row["motion_style"], "")
                self.assertEqual(row["progressive_text"], "")
                self.assertEqual(row["overlay_effect"], "")
                self.assertEqual(row["speech_bubble"], "")

        # Valid PR #3 optional columns parse cleanly
        sample_row = {
            "global_scene_number": "1",
            "narration_part": "A waitlist turns delay into a trophy.",
            "visual_prompt": "Minimalist luxury boutique interior.",
            "has_main_character": "true",
            "lighting": "bright indoor daylight",
            "pause_ms": "0",
            "tts_rate": "+6%",
            "sfx_tag": "none",
            "camera_motion": "static",
            "motion_style": "pan_x",
            "progressive_text": "|WAITLIST|WAITLIST = TROPHY",
            "overlay_effect": "strike:DELAY->TROPHY",
            "speech_bubble": "Wait...",
        }
        norm = scene_schema.normalize_scene_row(sample_row, strict=True)
        self.assertEqual(norm["motion_style"], "pan_x")
        self.assertEqual(norm["progressive_text_beats"], ["", "WAITLIST", "WAITLIST = TROPHY"])
        self.assertEqual(
            norm["overlay_effect_parsed"],
            {"type": "strikethrough", "old": "DELAY", "new": "TROPHY"},
        )
        self.assertEqual(norm["speech_bubble"], "Wait...")

        # Invalid beats (<2 or >4) and invalid motion_style fail strict validation
        bad_beats = dict(sample_row, progressive_text="ONLY ONE BEAT")
        with self.assertRaises(ValueError):
            scene_schema.normalize_scene_row(bad_beats, strict=True)
        bad_style = dict(sample_row, motion_style="shaky_cam")
        with self.assertRaises(ValueError):
            scene_schema.normalize_scene_row(bad_style, strict=True)

    def test_deterministic_35_65_motion_distribution_no_back_to_back_repeat(self) -> None:
        plans = [
            render_episode.ScenePlan(
                scene_num=i,
                visual_type="scene",
                camera_motion="static",
                start_s=float(i * 4),
                duration_s=4.0,
                gap_after_s=0.16,
                is_guillotine=False,
                is_chapter_seam=False,
                bgm_silence_drop=False,
                sfx_tag="none",
                sfx_file=None,
                anti_freeze_beats=1,
                narration_words=10,
                motion_style="auto",
            )
            for i in range(1, 101)
        ]
        specs = render_episode.load_motion_specs()
        assigned_1 = render_episode.assign_subtle_motion_styles(plans, motion_specs=specs)
        assigned_2 = render_episode.assign_subtle_motion_styles(plans, motion_specs=specs)
        self.assertEqual(assigned_1, assigned_2, "Motion assignment must be 100% deterministic")

        motion_seq = [assigned_1[i] for i in range(1, 101)]
        non_static = [s for s in motion_seq if s != "static"]
        self.assertEqual(len(non_static), 35, f"Expected exact 35% motion out of 100, got {len(non_static)}")
        self.assertEqual(motion_seq.count("static"), 65)

        # Max 1 consecutive motion scene (no back-to-back motion)
        for a, b in zip(motion_seq, motion_seq[1:]):
            self.assertFalse(a != "static" and b != "static", f"Back-to-back motion detected: {a}, {b}")

        # No back-to-back identical motion styles across motion scenes
        for a, b in zip(non_static, non_static[1:]):
            self.assertNotEqual(a, b, f"Repeated consecutive motion style: {a}")

    def test_speech_bubble_cap_enforced_at_five(self) -> None:
        plans = [
            render_episode.ScenePlan(
                scene_num=i,
                visual_type="scene",
                camera_motion="static",
                start_s=float(i * 3),
                duration_s=3.0,
                gap_after_s=0.16,
                is_guillotine=False,
                is_chapter_seam=False,
                bgm_silence_drop=False,
                sfx_tag="none",
                sfx_file=None,
                anti_freeze_beats=1,
                narration_words=8,
                speech_bubble=f"Whoa {i}",
            )
            for i in range(1, 9)
        ]
        suppressed = render_episode.enforce_speech_bubble_cap(plans)
        self.assertEqual(suppressed, [6, 7, 8])
        kept = [p.scene_num for p in plans if p.speech_bubble]
        self.assertEqual(kept, [1, 2, 3, 4, 5])

        # Also verify CSV strict loader rejects >5 speech bubbles
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="pr3_sb_cap_") as tmp:
            csv_path = Path(tmp) / "04_scenes.csv"
            fields = list(scene_schema.V1_REQUIRED_COLUMNS) + ["speech_bubble"]
            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
                writer.writeheader()
                for i in range(1, 7):
                    writer.writerow(
                        {
                            "global_scene_number": str(i),
                            "narration_part": "Short line here.",
                            "visual_prompt": "Clean bright room.",
                            "has_main_character": "true",
                            "lighting": "bright daylight",
                            "pause_ms": "0",
                            "tts_rate": "+6%",
                            "sfx_tag": "none",
                            "camera_motion": "static",
                            "speech_bubble": "Wait...",
                        }
                    )
            with self.assertRaises(ValueError):
                scene_schema.load_normalized_scenes_csv(csv_path, strict=True)

    def test_progressive_beat_timestamps_whisper_and_fallback(self) -> None:
        beats = ["", "WAITLIST", "WAITLIST = TROPHY"]
        even = render_episode.compute_progressive_beat_timestamps(beats, duration_s=6.0)
        self.assertEqual(even, [0.0, 2.0, 4.0])

        word_ts = [
            {"word": "A", "start": 0.1, "end": 0.2},
            {"word": "waitlist", "start": 1.15, "end": 1.65},
            {"word": "becomes", "start": 1.70, "end": 2.10},
            {"word": "a", "start": 2.15, "end": 2.25},
            {"word": "trophy.", "start": 2.85, "end": 3.40},
        ]
        synced = render_episode.compute_progressive_beat_timestamps(
            beats, duration_s=6.0, word_timestamps=word_ts
        )
        self.assertEqual(synced, [0.0, 1.15, 2.85])


if __name__ == "__main__":
    unittest.main(verbosity=2)
