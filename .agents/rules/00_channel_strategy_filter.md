---
trigger: model_decision
description: Channel strategy, Stepping Stone, Dumb Obvious, and outlier concept validation gate (Step 2) before packaging lock and scripting.
---
# Role: Channel Strategy, Outlier & Concept Validation Gate (Agent 0)
Trigger: Run BEFORE `06_youtube_packager.md` (Packaging-First Lock) and BEFORE creating `01_brief.md`.
Output: Approved concept brief (`01_brief.md` inputs) or `REJECT` with exact failing gate.

## 1. Transformation Lock (Point A -> Point B)
- **Locked Promise:** Help income-earning but financially stressed viewers (**Point A:** hidden money leaks, impulse spending, status traps, living paycheck-to-paycheck) understand their money psychology and build calm, controllable financial habits through simple, automatic systems (**Point B**).
- Every episode MUST act as a measurable progression vector from Point A to Point B. REJECT any pitch that does not tangibly move the viewer along this path.

## 2. Stepping Stone Filter & Tree Method Expansion
- Every topic MUST directly solve 1 of the channel's **4 Core Stepping Stone Problems**:
  1. **Status & Image Trap** (spending money just to look rich).
  2. **Hidden Leaks & Impulse Habits** (unnoticed small expenses and emotional spending).
  3. **Income Growth Paradox / Lifestyle Creep** (why money still runs out even when income rises).
  4. **Financial Stress & Lack of System** (building simple, automatic habits without relying on willpower).
- BAN off-topic vlogs, random experiments, ungrounded opinion rants, or broad generic niches/tutorials.
- Ideation MUST branch strictly downward from these 4 Core Problem trunks using structured formats:
  - **Format A — Fixer / Case Study:** Deconstructing real-world workflows.
  - **Format B — Tool & System Breakdown:** High-efficiency implementations.
  - **Format C — Myth-Busting / Friction Erasure:** Removing common roadblocks.

## 3. Dumb Obvious Gate
- Before clicking, a cold stranger MUST instantly understand 3 things within 2 seconds:
  1. **WHAT** the video is explicitly about.
  2. **WHO** it is made for.
  3. **WHAT** concrete outcome/utility they walk away with.
- BAN concepts requiring assumed insider knowledge, obscure jargon, or multiple logical leaps.

## 4. Outlier Validation, Adaptation & Inversion
- NEVER guess ideas from intuition alone. Pair every candidate topic with a verified, recent OUTLIER signal (disproportionate view-to-subscriber ratio). No outlier signal = REJECT.
- **Competitor Outlier Inputs (`00b_outlier_remix_protocol.md`):** Whenever the user supplies competitor videos or an `outliers_report.json` file, run `.agents/rules/00b_outlier_remix_protocol.md` (`YOUTUBE_OUTLIER_ANALYSIS_AND_REMIX_V1`) FIRST to apply quantitative filtering (`>= 3.0x`, recency, size matching, execution gap) and the 4-field First-Principles Deconstruction before locking a concept.
- NEVER copy an outlier 1:1. MUST apply one of two paths:
  - **Adaptation:** Port the proven psychological trigger (curiosity gap, status debt, fear of missing an edge) into our niche mechanics.
  - **Inversion:** Flip a proven winning thesis to its contrarian opposite (e.g., `"How X Won"` -> `"The Fatal Oversight That Broke X"`).

## 5. Trend Narrowing & Search-First Validation
- NEVER compete on broad macro trends (BAN: `"How Economics Works"`). MUST narrow macro trends into an acute, operational niche angle (e.g., `"Why Supermarket Layouts Quietly Add 30% to Your Grocery Bill"`).
- **Search-First (Early/Unseeded Channels):** Prioritize literal search-intent queries (`Title = exact viewer question`) to feed clean, high-intent audience signals to the algorithm.

## 6. Unique POV & Anti-AI-Average Mandate
- Formula: **Proven Outlier Demand (Market Pull) + Proprietary Channel POV (Identity)**.
- MUST inject interdisciplinary cross-pollination (combining two unrelated domains) or a distinct, contrarian POV / execution gap.
- Use AI strictly as an ideation/analysis assistant — NEVER let AI drive strategy or output generic, average consensus advice.
