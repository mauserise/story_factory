---
name: shorts-repurposer
description: Repurposes a 9-minute 16:9 story_factory episode into 2–3 standalone 35–55s vertical clips for both YouTube Shorts and Facebook Reels using scripts/shorts_clipper.py and scripts/hookscore.py. Enforces rewritten 1–2s hooks, distinct mute-first 2s on-screen hook text, seamless loop endings, 9:16 (1080x1920) safe zones, and locked Global Cast + pure white skin compliance. Use whenever asked to "cut this into shorts", "repurpose for reels", "clip this episode", or create vertical spin-offs. Don't use for producing a new 9-minute long-form episode (use new-episode instead) or designing 16:9 YouTube thumbnail prompts (use thumbnail-prompt-architect instead).
---

# Shorts & Reels Repurposer (YouTube Shorts + Facebook Reels)

> Adapted from `https://github.com/utillayer/youtube-agent-skill` (`skills/yt-shorts/SKILL.md`) — MIT License, Copyright (c) 2026 UtilLayer; Copyright (c) 2026 Jake Schincariol.

A high-performing vertical clip from a 9-minute explainer is **not** simply the episode's loudest moment. It is a **35–55 second self-contained turn** that makes complete sense with zero prior context on **both YouTube Shorts and Facebook Reels**.

> **Black-Box CLI Policy:** Invoke `scripts/shorts_clipper.py` and `scripts/hookscore.py` as black-box CLIs (`python3 scripts/<tool>.py --help` to inspect flags) rather than reading script source code into context.

---

## Step 1 — Extract 2–3 Standalone Clip Candidates (35–55s)

Run `scripts/shorts_clipper.py` on the episode's timestamped transcript (`.srt`, `.vtt`, or Whisper `.json`) from the repository root:

```bash
# Default shortlist tuned for 35–55s vertical clips (pick the best 2–3 turns)
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5

# Machine-readable JSON output for automated slicing
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5 --json
```

- **Transcript Quality Note:** Auto-captions (`.vtt`) lack punctuation, so sentence endings are estimated from pauses (`shorts_clipper.py` flags this automatically). Prefer a punctuated Whisper `.srt`/`.json` transcript when available.
- **No Transcript Yet (Pre-Render Mode):** If repurposing directly from `episodes/<ep>/02_story_final.md` and `episodes/<ep>/04_scenes.csv` before audio export, select 2–3 contiguous scene windows totaling **~85–135 words (~35–55s at ~150 wpm)** and verify every candidate's opening hook with `scripts/hookscore.py`.
- **Under-60s Rule:** Stay strictly inside **35–55 seconds**. Shorter spans maximize completion and rewatch loops on both platforms, and staying under 60s avoids YouTube Shorts Content ID music blocks.

### Selection Rubric (All 3 Required to Keep a Clip)
1. **Fresh Thought:** Never open on a dangling connector (`and`, `but`, `so`, `because`, `this`, `that`, `they`) that relies on the previous minute.
2. **Clear Psychological Turn:** A crisp `BUT / THEREFORE` flip — a relatable money habit or assumption, then the concrete dollar/percentage mechanism that flips it.
3. **Hard Landing Line:** Ends on a punchy finished sentence, never trailing off mid-explanation.

Select **2–3 non-overlapping clips** per 9-minute episode (target: 1 hook/contrarian myth-buster, 1 concrete math/mechanic reveal, 1 emotional twist or practical fix).

---

## Step 2 — Rewrite the 1–2s Hook, Mute-First Banner & Seamless Loop

The long-form video's opening line almost always leans on prior setup. Rewrite each clip's entry and exit for cold-feed viewers:

### 1. Rewritten 1–2s Spoken Opening Hook
- Keep it **6–14 words**, Grade `<= 5` readability, zero greetings or filler, naming the viewer (`you`/`your`) and a concrete number or stake immediately.
- Score every candidate rewrite with `scripts/hookscore.py` (target **`STRONG` (`>= 72`)**; iterate if `< 65`):

```bash
python3 scripts/hookscore.py --hook 'You lose $2,400 a year from one tiny tap and never notice.'
python3 scripts/hookscore.py --json --hook 'Why does a $5,000 raise vanish in 90 days?'
```

### 2. Distinct Mute-First 2-Second On-Screen Hook Text (Critical for Facebook Reels)
- Most **Facebook Reels** (and many YouTube Shorts) autoplay **muted**.
- Write a **2–5 word visual banner** shown during `0:00–0:02` in **different words** from the spoken hook (zero verbatim repetition; high contrast bold sans-serif white text with thick black outline).
- Example pairing:
  - Spoken (`0:00–0:02`): `"Your brain ignores this $7 charge every morning."`
  - On-Screen Banner (`0:00–0:02`): `"THE $2,555 BLIND SPOT"`

### 3. Seamless Loop Ending
- Rewrite or trim the final line so the last clause flows straight back into the rewritten `0:00` spoken opening — creating a seamless rewatch loop that boosts average view duration (`>100%`) on both YouTube Shorts and Facebook Reels.
- Pattern: End on a setup clause (`"...which is the exact reason..."` → loops into `"...your brain ignores this $7 charge..."`) OR a crisp punchline that reframes the opening question.

---

## Step 3 — 9:16 (1080×1920) Safe Zones & Vertical Reframe

Every vertical clip MUST respect the combined **YouTube Shorts + Facebook Reels UI Safe Zones** on a `1080x1920` canvas:

| Zone | Coordinates (`1080x1920`) | Rule |
| :--- | :--- | :--- |
| **Bottom 25% (NO-GO)** | `y = 1440px` to `1920px` | Keep 100% clear of Shorts/Reels captions, title/description, audio bar, and Facebook Reels CTA buttons. |
| **Right 15% (NO-GO)** | `x = 918px` to `1080px` | Keep 100% clear of Like, Comment, Share, Remix, and Profile action rail icons. |
| **Top 12% (Header Margin)** | `y = 0px` to `230px` | Avoid placing essential text here (blocked by mobile status bar, Reels camera/back buttons, and Shorts search). |
| **Primary Safe Box** | `x = 60px–918px`, `y = 230px–1440px` | Place all 2D stick-figure faces, focal props, Mute-First 2s Hook Text, burnt-in captions, and `motion/*.html` charts strictly inside this box. |

### 16:9 → 9:16 Vertical Crop Audit
For every selected clip, explicitly document:
- **What the center 9:16 crop loses** from the original 16:9 scene (`04_scenes.csv` / `motion/*.html`).
- **Action needed:** `Center-crop OK`, `Keyframed pan/split-stack`, or `Rebuild vertical 9:16 prompt/SVG` (required whenever a left-vs-right split comparison or wide data chart gets clipped).

---

## Step 4 — `story_factory` Cast & Visual Invariant Compliance (`ep06+`)

Any newly generated or reframed vertical scene/prompt MUST obey the repository's global visual invariants:
- **Locked 9-Character Cast Only (`config/character_cast.json`):** `Sam` (`@CHAR_REF`), `Claire` (`@CHAR_REF_CLAIRE`), `Victor` (`@CHAR_REF_VICTOR`), `Ben` (`@CHAR_REF_BEN`), `Hannah` (`@CHAR_REF_HANNAH`), `Leo` (`@CHAR_REF_LEO`), `Clara` (`@CHAR_REF_CLARA`), `Doctor Grant` (`@CHAR_REF_GRANT`), and `Dealer` (`@CHAR_REF_DEALER`). Never invent new named characters; `Marcus` is `legacy_only`; avoid pairing `Claire` and `Clara` in the same clip.
- **Mandatory `@CHAR_REF_BG`:** Attach `@CHAR_REF_BG` to any static vertical scene depicting unnamed/background humans (omit on pure zero-human prop scenes).
- **Pure White Skin Invariant:** ALL human characters (named and unnamed) MUST be fully clothed 2D stick figures with **pure white round heads and pure white skin** (strictly NO realistic, tan, peach, beige, or brown skin tones; female = small minimalist nose, male = zero nose; zero policy-blocklisted terms).

---

## Step 5 — Platform Packaging Differences (YouTube Shorts vs. Facebook Reels)

| Element | YouTube Shorts | Facebook Reels |
| :--- | :--- | :--- |
| **Mute Autoplay Priority** | Medium-High (captions + bold 0–2s visual motion) | **Critical** (most feeds start muted — 0–2s on-screen banner must sell the whole hook silently) |
| **Title / Caption** | Short curiosity title (`<= 50 chars`) + link to parent 9-min episode via Related Video | Conversational 1-line hook caption + question prompt for comments (`<= 120 chars` before fold) |
| **Hashtags** | `2–3` focused tags (`#moneypsychology #personalfinance #shorts`) | `3–5` broad + niche discovery tags (`#MoneyPsychology #PersonalFinance #Reels #Habits`) |
| **Loop Payoff** | Seamless audio + visual loop drives `>100%` retention | Seamless loop + punchy last-frame graphic drives shares/saves |

---

## Copy-Ready Output Format (2–3 Clips per Episode)

Present each selected clip in this exact structure:

```markdown
### Clip <N>: <Working Clip Title>
- **Source Window:** `<mm:ss> -> <mm:ss>` (`<XX>s`) | **Source Scenes:** `<S0XX–S0YY>`
- **Core Turn:** `<1 sentence: Setup -> BUT/THEREFORE Twist>`
- **Rewritten 1–2s Spoken Hook:** `"<6–14 word hook>"` *(hookscore: `<score>/100 <BAND>`, `<formula>`)*
- **Mute-First 2s On-Screen Text (`0:00–0:02`):** `"<2–5 DISTINCT WORDS>"` *(placed inside `x:60–918, y:280–460`)*
- **Seamless Loop Bridge:** `<Last spoken line> -> <How it bridges back into 0:00 spoken hook>`
- **9:16 Safe-Zone & Reframe Note:** `<What 16:9 crop loses + Center-crop / Split-stack / Rebuild decision; confirms bottom 25% & right 15% clear>`
- **Cast & Skin Check:** `<Locked cast tags used + @CHAR_REF_BG if unnamed humans present; pure white round heads & pure white skin verified>`
- **YouTube Shorts Copy:** Title (`<= 50 chars`) + Related Video link note + 2–3 hashtags
- **Facebook Reels Copy:** 1-line scroll-stop caption + comment question + 3–5 hashtags
```

---

## Pre-Delivery QA Self-Audit
1. **2–3 Non-Overlapping Clips:** Each clip is **35–55 seconds** with a genuine psychological turn and zero dangling openers.
2. **Hook Scored:** Every rewritten opening hook was verified with `scripts/hookscore.py`.
3. **Mute-First Text Distinct:** Every clip's `0:00–0:02` on-screen banner uses **different words** from its spoken opening hook.
4. **Loop Verified:** Every clip's closing line loops cleanly back into its opening line.
5. **9:16 Safe Zones Clear:** Bottom 25% (`y >= 1440`) and right 15% (`x >= 918`) contain zero vital text, numbers, or character faces.
6. **Cast & Pure White Skin Lock:** Only locked cast members from `config/character_cast.json`, `@CHAR_REF_BG` on unnamed-human static scenes, and pure white round heads / pure white skin throughout.

End your handoff with one question: **lock these clips as-is, or run another hook/loop pass?**
