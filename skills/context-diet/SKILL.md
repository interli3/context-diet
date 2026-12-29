---
name: context-diet
description: Manage long-horizon project memory, prevent context bloat, and stop quota burn in multi-turn, multi-agent, or multimodal/video workflows without downgrading models or skipping independent review. Trigger when setting up project memory, creating handoffs, auditing token/image/polling waste, spawning subagents cleanly, or organizing visual review pipelines.
---

# Context Diet & Layered Memory Operating Skill

Keep context lean, deterministic, and drift-free across long sessions and multiple agents.

## Core Operating Rules

1. **Layer Memory (L0–L4), Never Dump Everything**
   - **L0 (`AGENTS.md` / `GEMINI.md`)**: Permanent cross-project rules & entry pointers only. No project logs.
   - **L1 (`INDEX.md`)**: One line per active project (`Project | Status | Path | Updated`). Keep under 4 KB.
   - **L2 (`projects/<name>.md`)**: Open **only** the 1 dossier relevant to the current task. Move finished/stopped projects to `archive/`.
   - **L3 (`HANDOFF.md`)**: Overwrite-in-place single-page handoff (`<= 40` non-empty lines). Bind it to the authoritative L2 document via **Decision ID + full-file SHA-256** (dual-anchor).
   - **L4 (`logs/` & transcripts)**: Cold storage. Never auto-load; query locally via `scripts/memory_search.mjs` or `scripts/context_brief.py find`.

2. **Three-Track Conflict Prevention**
   - **Current State** → Overwrite in one canonical card (single source of truth).
   - **Decisions** → Append numbered decisions; explicitly mark superseded entries (`Superseded by Dxx`); never let a newer machine summary override an explicit user decision.
   - **Reusable Techniques** → Distill project-agnostic lessons into skills or script assertions; keep failed trial logs in cold archive.
   - Always re-read the latest shared file on disk before editing to prevent multi-window overwrites.

3. **Zero Raw Image Floods in Long Main Threads**
   - Do not paste batches of full-resolution PNGs/frames into a long main conversation.
   - Follow the 3-tier visual review protocol (`references/visual-review-sop.md`):
     - **L1 Local scripts**: Check missing frames, black frames, resolution, FPS, hashes (`0` vision tokens).
     - **L2 Contact sheets**: Pack 1–9 frames per JPEG via `scripts/context_brief.py sheet` to locate suspect frames.
     - **L3 Native-res & native-speed**: Inspect fine detail (faces, hands, small text, artifacts) at 100% crop and motion/sync at native speed. Contact sheets never replace final sign-off.

4. **Cold-Start Subagents & Reviewer Continuity**
   - When spawning independent workers, explicitly disable parent history inheritance (e.g., `fork_turns="none"` where supported) and pass the **7-Item Minimum Task Brief** (`<= 800` words, see `references/templates.md`).
   - Preserve original reviewers for revision checks to keep standards consistent; if a reviewer approaches `~100K` tokens, consolidate a structured issue checklist before passing only targeted diffs/crops.

5. **Batching, Compact Output & Anti-Polling**
   - Combine independent reads, edits, and checks in the same turn.
   - Keep routine tool stdout to `<= 20` lines / `8 KiB`; redirect verbose logs to `logs/` and return status + anomalies + log path.
   - Bundle "execute → wait → verify → summarize" inside one local script. Avoid 1-second polling loops; use event notifications or `60s–300s` wait intervals with user-interrupt support.
   - At `~150K` tokens, review remaining work and handoff cost; at `180K–200K` or phase boundaries, write an anchored handoff and open a fresh session unless only 1–2 final steps remain.

## Local Scripts (On-Demand)

- `scripts/context_brief.py`:
  - `start --source <authoritative.md> <handoff.md>`: Validate required fields + dual anchors (decision ID + SHA-256).
  - `find "<terms>" <file1.md> [file2.md ...]`: Case-insensitive bounded search (max 8 hits, rejects large logs).
  - `sheet [--width 480|640|960] <out.jpg> <frame1.png> [...]`: CJK-safe contact sheet generator (never overwrites targets or sources).
  - `audit [--results accepted.json] <session1.jsonl> [...]`: Streaming JSONL audit (tokens, unique images, short waits, `fork_turns`, pre-first-turn bloat).
- `scripts/memory_search.mjs`: 4-tier local search across `INDEX.md`, project dossiers, archives, logs, and transcripts.
- `scripts/memory_guard_hook.mjs`: Reference `SessionStart` / `Stop` hook for zero-token blackbox logging and memory-update reminders.

## References (Load Only When Needed)

- Layering & conflict rules: `references/five-layer-memory.md`
- Copy-paste templates (L1/L3/7-Item Brief/Rules): `references/templates.md`
- Multimodal & video L1/L2/L3 review SOP: `references/visual-review-sop.md`
