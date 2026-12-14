#!/usr/bin/env python3
"""
test_sprite_v2.py — $0 stdlib unittest suite for Step 3A programmatic 2D sprite renderer (beats_v2).
"""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import render_sprite_v2 as rsv2  # noqa: E402


def _sample_episode() -> dict:
    return {
        "episode_id": "ep_test_v2",
        "title": "Why Subscriptions Drain You",
        "voice": "am_michael",
        "speed": 1.05,
        "fps": 30,
        "bgm_path": "assets/bgm/default_ambient.mp3",
        "bgm_db": -24,
        "beats": [
            {
                "id": "b01",
                "text": "You think you spend fifty dollars a month on apps.",
                "character": "narrator",
                "pose": "explaining",
                "shirt_color": "#1D4ED8",
                "accessory": "glasses",
                "layout": "split_explain",
                "camera": "zoom_in",
                "transition": "slide_left",
                "callout": "THE HIDDEN LEAK",
                "visual": {
                    "type": "counter",
                    "props": {"from": 0, "to": 273, "prefix": "$", "suffix": "/mo", "label": "Real average"},
                },
                "cues": [
                    {"word": "fifty", "fallback_pct": 0.45, "action": "reveal_visual"},
                    {"word": "apps", "fallback_pct": 0.85, "action": "pose_change", "value": "shocked"},
                ],
                "sfx": "pop",
                "bgm": "continue",
                "midroll_pause": False,
                "duration": 2.4,
            },
            {
                "id": "b02",
                "text": "Wait until you see the bank statement.",
                "character": "narrator",
                "pose": "shocked",
                "accessory": "none",
                "layout": "dialogue_bubble",
                "camera": "screen_shake",
                "transition": "pop",
                "callout": None,
                "speech_bubble": "Wait... $273 EVERY month?!",
                "visual": {"type": "none", "props": {}},
                "sfx": "smash_cut",
                "bgm": "stop",
                "midroll_pause": True,
                "duration": 2.0,
            },
            {
                "id": "b03",
                "text": "Let us compare what you remember versus what you pay.",
                "character": "narrator",
                "pose": "pointing",
                "accessory": "tie",
                "layout": "vs_table",
                "camera": "pan_left",
                "transition": "slide_up",
                "visual": {
                    "type": "vs_columns",
                    "props": {
                        "left_title": "Guess",
                        "left_items": ["$50 / month"],
                        "right_title": "Reality",
                        "right_items": ["$273 / month"],
                    },
                },
                "cues": [{"word": "Reality", "fallback_pct": 0.6, "action": "highlight"}],
                "sfx": "chime",
                "bgm": "resume",
                "midroll_pause": False,
                "duration": 2.2,
            },
            {
                "id": "b04",
                "text": "Here is the exact breakdown across categories.",
                "character": "narrator",
                "pose": "neutral",
                "layout": "center_focus",
                "camera": "zoom_out",
                "transition": "cut",
                "visual": {
                    "type": "pie_chart",
                    "props": {
                        "title": "Monthly Drain",
                        "center_label": "$273",
                        "slices": [
                            {"label": "Streaming", "value": 45, "color": "crimson"},
                            {"label": "Cloud & Apps", "value": 55, "color": "cobalt"},
                        ],
                    },
                },
                "bgm": "continue",
                "duration": 2.0,
            },
            {
                "id": "b05",
                "text": "And here is what your inbox looks like every Monday.",
                "character": "narrator",
                "pose": "broke_sad",
                "layout": "full_cutaway",
                "camera": "pan_right",
                "transition": "cut",
                "cutaway_img": "missing_meme.jpg",
                "bgm": "continue",
                "duration": 2.0,
            },
        ],
    }


def _write_tone_wav(path: Path, dur_s: float = 0.8, freq: float = 220.0, sr: int = 48000) -> None:
    n = int(dur_s * sr)
    buf = bytearray(n * 4)
    for i in range(n):
        val = int(round(0.25 * math.sin(2.0 * math.pi * freq * i / sr) * 32767))
        struct.pack_into("<hh", buf, i * 4, val, val)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(buf)


class TestSpriteV2Engine(unittest.TestCase):
    def test_schema_file_valid_and_synced(self) -> None:
        schema_path = REPO_ROOT / "config" / "beats_v2_schema.json"
        self.assertTrue(schema_path.is_file())
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        beat_props = schema["$defs"]["beat"]["properties"]
        self.assertEqual(tuple(beat_props["pose"]["enum"]), rsv2.VALID_POSES)
        self.assertEqual(tuple(beat_props["layout"]["enum"]), rsv2.VALID_LAYOUTS)
        self.assertEqual(tuple(beat_props["camera"]["enum"]), rsv2.VALID_CAMERAS)
        self.assertEqual(tuple(beat_props["transition"]["enum"]), rsv2.VALID_TRANSITIONS)
        self.assertEqual(tuple(beat_props["accessory"]["enum"]), rsv2.VALID_ACCESSORIES)
        self.assertEqual(tuple(beat_props["bgm"]["enum"]), rsv2.VALID_BGM_MODES)

    def test_cli_help_stdlib_only(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "render_sprite_v2.py"), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--validate-only", proc.stdout)
        self.assertIn("--dry-run", proc.stdout)
        self.assertIn("--export-html", proc.stdout)
        self.assertIn("--preview", proc.stdout)

    def test_validation_pass_and_fail(self) -> None:
        ep = _sample_episode()
        res = rsv2.validate_beats_v2(ep)
        self.assertTrue(res.ok, res.errors)

        bad = _sample_episode()
        bad["beats"][0]["layout"] = "invalid_layout"
        bad["beats"][1]["id"] = "b01"  # duplicate id
        res_bad = rsv2.validate_beats_v2(bad)
        self.assertFalse(res_bad.ok)
        self.assertGreaterEqual(len(res_bad.errors), 2)

    def test_capability1_word_micro_sync_whisper_and_fallback(self) -> None:
        cues = [
            {"word": "fifty", "fallback_pct": 0.45, "action": "reveal_visual", "value": None},
            {"word": "unmatched", "fallback_pct": 0.70, "action": "highlight", "value": None},
        ]
        timings = [("You", 0.0, 0.2), ("spend", 0.2, 0.5), ("fifty", 0.55, 0.85), ("dollars.", 0.85, 1.3)]
        resolved = rsv2.resolve_beat_cues(cues, speech_dur=2.0, word_timings=timings)
        self.assertEqual(resolved[0]["source"], "whisper")
        self.assertAlmostEqual(resolved[0]["trigger_s"], 0.55, places=3)
        self.assertEqual(resolved[1]["source"], "fallback")
        self.assertAlmostEqual(resolved[1]["trigger_s"], 1.4, places=3)

    def test_capability2_3_4_5_html_export_and_sprite_embedding(self) -> None:
        ep = rsv2.normalize_episode(_sample_episode())
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            # Create a real SVG sprite for narrator/explaining and a cutaway SVG
            sp_dir = tmp_dir / "sprites" / "narrator"
            sp_dir.mkdir(parents=True)
            (sp_dir / "explaining.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>',
                encoding="utf-8",
            )
            cut_img = tmp_dir / "cut.svg"
            cut_img.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>',
                encoding="utf-8",
            )
            ep["beats"][4]["cutaway_img"] = str(cut_img)

            timeline = rsv2.build_timeline(ep)
            sprites = rsv2.collect_sprite_bank(ep, tmp_dir / "sprites")
            cutaways = rsv2.collect_cutaway_bank(ep, tmp_dir)

            self.assertIn("narrator/explaining", sprites)
            self.assertTrue(sprites["narrator/explaining"].startswith("data:image/svg+xml;base64,"))
            # Missing pose falls back to built-in SVG rig (not in bank)
            self.assertNotIn("narrator/shocked", sprites)
            self.assertIn(str(cut_img), cutaways)

            html_doc = rsv2.build_html_renderer(timeline, rsv2.DEFAULT_MOTION_TOKENS, sprites, cutaways)
            self.assertIn("window.renderAt", html_doc)
            self.assertIn("layout-split_explain", html_doc)
            self.assertIn("layout-dialogue_bubble", html_doc)
            self.assertIn("layout-vs_table", html_doc)
            self.assertIn("layout-center_focus", html_doc)
            self.assertIn("layout-full_cutaway", html_doc)
            stripped_ns = html_doc.replace("http://www.w3.org/2000/svg", "")
            self.assertNotIn("http://", stripped_ns)
            self.assertNotIn("https://", stripped_ns)

    def test_capability6_timeline_pauses_bgm_mute_and_preview_gate(self) -> None:
        ep = rsv2.normalize_episode(_sample_episode())
        tl = rsv2.build_timeline(ep)
        # b01 has normal 0.25s pause, b02 has midroll 1.0s pause
        self.assertAlmostEqual(tl["beats"][0]["pause_s"], 0.25, places=3)
        self.assertAlmostEqual(tl["beats"][1]["pause_s"], 1.00, places=3)
        # b02 stops BGM, b03 resumes BGM -> 1 mute segment spanning b02
        self.assertEqual(len(tl["bgm_mute_segments"]), 1)
        s0, e0 = tl["bgm_mute_segments"][0]
        self.assertAlmostEqual(s0, tl["beats"][1]["start_s"], places=3)
        self.assertAlmostEqual(e0, tl["beats"][2]["start_s"], places=3)
        expr = rsv2.build_bgm_mute_expr(tl["bgm_mute_segments"])
        self.assertIn("between(t,", expr)

        # Preview gate truncates cleanly at 3.5s without mutating input
        tl_prev = rsv2.build_timeline(ep, preview_sec=3.5)
        self.assertAlmostEqual(tl_prev["total_duration_s"], 3.5, places=3)
        self.assertLess(len(tl_prev["beats"]), len(tl["beats"]))
        self.assertEqual(len(ep["beats"]), 5)

    def test_cli_validate_dryrun_export_html_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            beats_file = tmp_dir / "beats_v2.json"
            html_out = tmp_dir / "preview.html"
            beats_file.write_text(json.dumps(_sample_episode(), indent=2), encoding="utf-8")

            p1 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "render_sprite_v2.py"), str(beats_file), "--validate-only", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            self.assertEqual(json.loads(p1.stdout)["status"], "PASS")

            p2 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "render_sprite_v2.py"),
                    str(beats_file),
                    "--dry-run",
                    "--preview",
                    "4.0",
                    "--export-html",
                    str(html_out),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            report = json.loads(p2.stdout)
            self.assertEqual(report["status"], "DRY_RUN_PASS")
            self.assertAlmostEqual(report["total_duration_s"], 4.0, places=3)
            self.assertTrue(html_out.is_file())

    def test_audio_mastering_v2_ffmpeg_pipeline(self) -> None:
        if shutil.which("ffmpeg") is None:
            self.skipTest("ffmpeg not installed")
        ep = rsv2.normalize_episode(_sample_episode())
        ep["beats"] = ep["beats"][:2]  # 2 beats (normal pause + midroll pause + bgm stop + sfx)
        with tempfile.TemporaryDirectory() as tmp:
            work_dir = Path(tmp)
            beat_wavs = {}
            beat_durs = {}
            for idx, b in enumerate(ep["beats"]):
                wpath = work_dir / f"{b['id']}.wav"
                _write_tone_wav(wpath, dur_s=0.6, freq=220.0 + idx * 80.0)
                beat_wavs[b["id"]] = wpath
                beat_durs[b["id"]] = 0.6
            tl = rsv2.build_timeline(ep, beat_durations=beat_durs)
            master_wav = rsv2.master_audio_v2(
                tl, beat_wavs, work_dir, rsv2.DEFAULT_AUDIO_SPECS, work_dir
            )
            self.assertTrue(master_wav.is_file())
            with wave.open(str(master_wav), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                self.assertEqual(wf.getframerate(), 48000)
                dur = wf.getnframes() / float(wf.getframerate())
                self.assertGreater(dur, 2.0)


if __name__ == "__main__":
    unittest.main()
