---
name: shorts-repurposer
description: Repurposes a 9-minute 16:9 story_factory episode into 2–3 standalone 35–55s vertical clips across 3 native platforms (YouTube Shorts, Instagram Reels, Facebook Unified Reels) using scripts/shorts_clipper.py, scripts/hookscore.py, and scripts/social_pack_lint.py. Enforces the 2026 Universal 9:16 Safe Box (x: 65–888, y: 288–1248), 3 framing modes, <=5 IG hashtags, $0 Meta Business Suite native "Comment to message" DM automation, watermark-free exports, and locked Global Cast + pure white skin compliance. Use whenever asked to "cut this into shorts", "repurpose for reels", "clip this episode", or build 3-platform vertical social packs. Don't use for producing a new 9-minute long-form episode (use new-episode instead) or designing 16:9 YouTube thumbnail prompts (use thumbnail-prompt-architect instead).
---

# 3-Platform Vertical Repurposer (YouTube Shorts + Instagram Reels + Facebook Unified Reels)

> Adapted from `https://github.com/utillayer/youtube-agent-skill` (`skills/yt-shorts/SKILL.md`) — MIT License, Copyright (c) 2026 UtilLayer; Copyright (c) 2026 Jake Schincariol.

A high-performing vertical clip from a 9-minute explainer is **not** simply the episode's loudest moment. It is a **35–55 second self-contained turn** that makes complete sense with zero prior context across **all 3 vertical platforms: YouTube Shorts, Instagram Reels, and Facebook Unified Reels** — on a strict **`$0.00/month`** budget.

> **Black-Box CLI Policy:** Invoke `scripts/shorts_clipper.py`, `scripts/hookscore.py`, and `scripts/social_pack_lint.py` as black-box CLIs (`python3 scripts/<tool>.py --help` to inspect flags) rather than reading script source code into context.

> **`$0.00/month` Budget & Native Automation Lock:** For Instagram/Facebook keyword DM automation, standardize strictly on **Meta Business Suite native "Comment to message"** (`$0.00` unlimited) + **Pinned Comment / Bio Link** fallback. Strictly **zero** paid third-party DM bots or paid SaaS automation tools.

---

## Step 1 — Extract 2–3 Standalone Clip Candidates (35–55s)

Run `scripts/shorts_clipper.py` on the episode's timestamped transcript (`.srt`, `.vtt`, or Whisper `.json`) from the repository root:

```bash
# Inspect CLI flags (black-box)
python3 scripts/shorts_clipper.py --help

# Default shortlist tuned for 35–55s vertical clips (pick the best 2–3 turns)
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5

# Machine-readable JSON output for automated slicing
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5 --json
```

- **Transcript Quality Note:** Auto-captions (`.vtt`) lack punctuation, so sentence endings are estimated from pauses (`shorts_clipper.py` flags this automatically). Prefer a punctuated Whisper `.srt`/`.json` transcript when available.
- **Pre-Render Mode (No Transcript Yet):** If repurposing directly from `episodes/<ep>/02_story_final.md` and `episodes/<ep>/04_scenes.csv` before audio export, pull the 3 pre-planned `35–55s` (`~85–135` words at ~150 wpm) vertical beats and verify every opening hook with `scripts/hookscore.py`.
- **Strict 35–55s Span:** Stay strictly between **35 and 55 seconds**. Shorter spans maximize rewatch loops across all 3 platforms, and staying under 60s avoids YouTube Shorts Content ID music blocks.

### Selection Rubric (All 3 Required to Keep a Clip)
1. **Fresh Thought:** Never open on a dangling connector (`and`, `but`, `so`, `because`, `this`, `that`, `they`) relying on prior context.
2. **Clear Psychological Turn:** A crisp `BUT / THEREFORE` flip — a relatable money habit or assumption, then the concrete dollar/percentage mechanism that flips it.
3. **Hard Landing Line:** Ends on a punchy finished sentence, never trailing off mid-explanation.

Select **2–3 non-overlapping clips** per 9-minute episode (target: 1 contrarian myth-buster, 1 concrete math/mechanic reveal, 1 emotional twist or practical fix).

---

## Step 2 — Rewrite Hook, Mute-First Visual Banner & Seamless Loop

Rewrite each clip's entry and exit for cold-feed viewers scrolling without audio:

### 1. Rewritten 1–2s Spoken Opening Hook
- Keep it **6–14 words**, Grade `<= 5` readability, zero greetings or filler, naming the viewer (`you`/`your`) and a concrete number or stake immediately.
- Score every candidate rewrite with `scripts/hookscore.py` (target **`STRONG` (`>= 72`)**; iterate if `< 65`):

```bash
python3 scripts/hookscore.py --help
python3 scripts/hookscore.py --hook 'You lose $2,400 a year from one tiny tap and never notice.'
python3 scripts/hookscore.py --json --hook 'Why does a $5,000 raise vanish in 90 days?'
```

### 2. Distinct Mute-First Visual Hook (`0:00–0:02` FB / `0:00–0:03` IG `< 30%` Skip Rate)
- Most **Facebook Reels** and **Instagram Reels** autoplay **muted**. Instagram penalizes clips whose 3-second skip rate climbs above `30%`.
- Write a **2–5 word visual banner** (`mute_first_hook`) shown during `0:00–0:02` (holding cleanly through `0:03` for IG) in **different words** from the spoken hook (zero verbatim repetition; high-contrast bold sans-serif white text with thick black outline + active visual motion in frame 1).
- Example pairing:
  - Spoken (`0:00–0:02`): `"Your brain ignores this $7 charge every morning."`
  - Mute-First Banner (`0:00–0:03`): `"THE $2,555 BLIND SPOT"`

### 3. Seamless Loop Ending
- Rewrite or trim the final line so the closing clause flows straight back into the `0:00` spoken opening — creating a seamless rewatch loop that drives `>100%` retention on YouTube Shorts, Instagram Reels, and Facebook Reels.

---

## Step 3 — 2026 Universal 9:16 Safe Box (`1080x1920`) & 3 Framing Modes

Every vertical clip MUST place all essential visuals (faces, focal props, mute-first banner, burnt-in captions, and `motion/*.html` charts) strictly inside the **2026 Universal 9:16 Safe Box** so a single clean master file clears YouTube Shorts, Instagram Reels, and Facebook Unified Reels overlays simultaneously:

| Zone (`1080x1920` Canvas) | Exact Pixel Bounds | Reason |
| :--- | :--- | :--- |
| **Top NO-GO (`288px`)** | `y = 0` to `287` | Clears YouTube Shorts top search/header chrome (`288px`), mobile status bar, and Reels top bar. |
| **Bottom NO-GO (`35%` / `672px`)** | `y = 1249` to `1920` | Clears Meta/IG/FB Reels bottom `35%` (`672px`) captions, audio pill, handle, CTA bar, and Shorts title stack. |
| **Right NO-GO (`192px`)** | `x = 889` to `1080` | Clears YouTube Shorts & Reels right-side action rail (`192px`: Like, Comment, Share, Remix, Audio). |
| **Left Edge Margin (`65px`)** | `x = 0` to `64` | Prevents edge clipping on curved screens and left-aligned caption bleed. |
| **2026 Universal Safe Box (STRICT)** | **`x: 65–888`**, **`y: 288–1248`** | **`823x960` safe canvas.** Every clip's `safe_box` MUST satisfy `x_min >= 65`, `x_max <= 888`, `y_min >= 288`, `y_max <= 1248`. |
| **Instagram `3:4` Grid Cover Check** | `x: 0–1080`, `y: 240–1680` (keep cover headline inside `x: 65–888`, `y: 420–1200`) | Ensures the profile-grid `3:4` cover thumbnail never slices off the character's head or cover text. |

### Mandatory Framing Mode Classification (Pick 1 Per Clip)
Assign one exact `framing_mode` to every clip based on what a `16:9 -> 9:16` crop loses from `04_scenes.csv` / `motion/*.html`:
1. **`center_crop`**: Direct `16:9 -> 9:16` center extraction (optional subtle keyframed horizontal pan) when the character face and single focal prop already sit cleanly inside the center slice with zero lost side graphics.
2. **`split_stack`**: Two-panel vertical stack (top panel + bottom panel inside `y: 288–1248`) for side-by-side `16:9` comparisons, before/after contrasts, or pairing a character reaction (top) with a `motion/*.html` counter/chart (bottom).
3. **`vertical_native`**: Rebuilt native `9:16` Google Flow static scenes and/or native `1080x1920` offline SVG `motion/*.html` — mandatory whenever wide charts, multi-character blocking, or dense visual math cannot survive cropping or stacking.

---

## Step 4 — `story_factory` Cast & Visual Invariant Compliance (`ep06+`)

Any newly generated or reframed vertical scene/prompt MUST obey the global visual invariants:
- **Locked 9-Character Cast Only (`config/character_cast.json`):** `Sam` (`@CHAR_REF`), `Claire` (`@CHAR_REF_CLAIRE`), `Victor` (`@CHAR_REF_VICTOR`), `Ben` (`@CHAR_REF_BEN`), `Hannah` (`@CHAR_REF_HANNAH`), `Leo` (`@CHAR_REF_LEO`), `Clara` (`@CHAR_REF_CLARA`), `Doctor Grant` (`@CHAR_REF_GRANT`), and `Dealer` (`@CHAR_REF_DEALER`). Never invent new named characters; `Marcus` is `legacy_only`; avoid pairing `Claire` and `Clara`.
- **Mandatory `@CHAR_REF_BG`:** Attach `@CHAR_REF_BG` to every static vertical scene depicting any unnamed/background human (omit on zero-human prop scenes).
- **Pure White Skin Invariant:** ALL human characters (named and unnamed) MUST be fully clothed 2D stick figures with **pure white round heads and pure white skin** (strictly NO tan, peach, beige, or brown skin tones; female = small minimalist nose, male = zero nose; PG-13 policy-safe phrasing).

---

## Step 5 — 3-Platform Native Packaging Matrix (`$0.00/month`)

Export **one clean, watermark-free master (`watermark_free: true`)** per clip and upload natively to each platform (never cross-post downloaded files carrying another platform's watermark):

| Element | YouTube Shorts | Instagram Reels | Facebook Unified Reels |
| :--- | :--- | :--- | :--- |
| **Aspect / Surface** | `9:16` vertical (`1080x1920`, Safe Box `x: 65–888, y: 288–1248`) | `9:16` vertical (`1080x1920`) + **`3:4` grid cover** check (`1080x1440` center crop) | **Unified Reels** (`9:16` vertical clips + `16:9` native long-form cross-post; zero watermarks) |
| **Mute-First Hook** | Bold `0:00–0:02` motion + burnt-in captions inside Safe Box | **`0–3s` mute-first visual hook** targeting **`< 30%` 3s skip rate** | **Mute-first `0–2s` visual banner** (distinct wording from spoken line) |
| **Title / Caption** | Curiosity title (`<= 50 chars`) | Short scroll-stop caption (`<= 125 chars` before fold) + keyword CTA | Conversational 1-line hook + debate question (keep external links OUT of caption) |
| **Hashtags** | `2–3` focused tags (`#moneypsychology #personalfinance #shorts`) | **Strict `<= 5` hashtags** (hard cap enforced by linter) | `2–4` focused discovery tags (`#MoneyPsychology #PersonalFinance #Habits`) |
| **Traffic / Conversion CTA (`$0`)** | **Related Video** link to parent 9-min episode + **Pinned Comment** | **Meta Business Suite native "Comment to message"** keyword CTA (`$0` unlimited) + **Pinned Comment / Bio Link** fallback | **First-Comment Link** to parent episode/checklist + optional Meta Business Suite native "Comment to message" keyword |

---

## Step 6 — Mandatory Structured Outputs (`ep06+`)

For every repurposed `ep06+` episode, write **both** deliverables inside `episodes/<ep>/`:

### Deliverable 1: `episodes/<ep>/07_social_repurpose_pack.md`
Include ready-to-paste copy for all 2–3 clips:
- Clip header (`clip_id`, source window `start_s–end_s`, duration `35–55s`, `framing_mode`, Safe Box confirmation, Cast & pure-white-skin check).
- Rewritten `1–2s` spoken hook (with `hookscore.py` score), distinct `0–2s/0–3s` mute-first banner, and seamless loop bridge.
- **YouTube Shorts:** Ready-to-paste title (`<= 50 chars`), Related Video target, Pinned Comment text, `2–3` hashtags.
- **Instagram Reels:** Ready-to-paste caption, **strict `<= 5` IG hashtags**, **Meta Business Suite native "Comment to message"** `dm_keyword` + exact `$0` auto-DM reply copy, Pinned Comment / Bio Link fallback, and **`3:4` grid cover crop notes**.
- **Facebook Unified Reels:** Ready-to-paste caption (`9:16` vertical + `16:9` parent cross-post note), `0–2s` mute-first banner note, **First-Comment Link** text, and confirmation of zero cross-platform watermarks.

### Deliverable 2: `episodes/<ep>/07_vertical_clips.json`
Write deterministic JSON matching this exact contract (validated by `scripts/social_pack_lint.py`):

```json
{
  "episode_id": "ep06_example_slug",
  "canvas": "1080x1920",
  "dm_automation": "Meta Business Suite native Comment to message ($0/mo)",
  "clips": [
    {
      "clip_id": "clip_01",
      "start_s": 42,
      "end_s": 88,
      "duration_s": 46,
      "framing_mode": "split_stack",
      "safe_box": {
        "x_min": 65,
        "x_max": 888,
        "y_min": 288,
        "y_max": 1248
      },
      "platforms": ["yt_shorts", "ig_reels", "fb_reels"],
      "ig_hashtags": [
        "#moneypsychology",
        "#personalfinance",
        "#spendinghabits",
        "#financialliteracy",
        "#moneymindset"
      ],
      "dm_keyword": "TRAP",
      "mute_first_hook": "THE $2,555 BLIND SPOT",
      "watermark_free": true
    }
  ]
}
```

---

## Step 7 — Deterministic Lint Gate & Pre-Delivery Self-Audit

Run `scripts/social_pack_lint.py` (black-box CLI) on every `ep06+` social pack until `STATUS: PASS (0 errors)`:

```bash
python3 scripts/social_pack_lint.py --help
python3 scripts/social_pack_lint.py episodes/<ep>/07_vertical_clips.json --pack episodes/<ep>/07_social_repurpose_pack.md
python3 scripts/social_pack_lint.py episodes/<ep>/07_vertical_clips.json --pack episodes/<ep>/07_social_repurpose_pack.md --json
```

Confirm all 7 checks pass before handoff:
1. **2–3 Non-Overlapping Clips:** Each strictly **35–55s** with a fresh opener, psychological turn, and hard landing.
2. **Hook & Loop Verified:** Every spoken opener scored via `scripts/hookscore.py` and loops seamlessly from the final line.
3. **2026 Safe Box Verified:** All clip `safe_box` bounds strictly inside `x: 65–888`, `y: 288–1248` (`1080x1920`), plus IG `3:4` grid cover check documented.
4. **3-Platform Native Coverage:** Every clip specifies `["yt_shorts", "ig_reels", "fb_reels"]`, valid `framing_mode` (`center_crop` / `split_stack` / `vertical_native`), and `watermark_free: true`.
5. **IG `<= 5` Hashtags & `$0` DM Automation:** Strictly `<= 5` IG hashtags; Meta Business Suite native "Comment to message" `dm_keyword` + Pinned Comment / Bio Link fallback only (zero paid third-party DM tools).
6. **Cast & Pure White Skin Lock:** Only locked cast from `config/character_cast.json`, `@CHAR_REF_BG` on unnamed-human static scenes, and pure white round heads / pure white skin throughout.
7. **Linter Green:** `scripts/social_pack_lint.py` exits `0` (`STATUS: PASS`).

End your handoff with one question: **lock these 3-platform vertical packs as-is, or run another hook/loop pass?**
