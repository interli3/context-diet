# Five-Layer Memory Architecture & Conflict Resolution

## 1. The Five Layers (L0–L4)

| Layer | File Role | Size Budget | Lifecycle & Read Rule |
| --- | --- | --- | --- |
| **L0** | Global rules (`AGENTS.md` / `GEMINI.md`) | `<= 5 KB` | Loaded every session. Stable habits, safety boundaries, and memory entry pointers only. |
| **L1** | Global project index (`INDEX.md`) | `<= 4 KB` | One row per active project (`Name \| Status \| Path \| Updated`) plus top open TODOs. Read at session start. |
| **L2** | Per-project dossier (`projects/<name>.md`) | Moderate | Read **only** the 1 file matching the active topic. Move completed/paused projects to `archive/`. |
| **L3** | Single-page handoff (`HANDOFF.md`) | `<= 40` non-empty lines / `<= 8 KiB` | Overwritten on each handoff. Anchored to the authoritative L2 file via decision ID + SHA-256. Old handoffs move to `archive/handoffs/`. |
| **L4** | Blackbox index & raw logs (`logs/`) | Unbounded (cold) | Never auto-injected. Queried locally via `memory_search.mjs` or `context_brief.py find` returning short snippets + line numbers. |

## 2. Dual-Anchor Anti-Drift Protocol

A single-page handoff is a **derived hot view**, never an independent source of truth.

1. Maintain an explicit single-line marker in the authoritative L2 document (e.g., `Effective-Decision: D03` or `生效决定：D03`).
2. Record that exact decision ID and the full lowercase SHA-256 digest of the authoritative file in `HANDOFF.md`.
3. Before starting work in a new window, run `context_brief.py start --source <L2.md> <HANDOFF.md>`.
4. If the authoritative file changed by even a single byte, `start` exits non-zero and blocks blind continuation until the maintainer reconciles the delta and updates the handoff.

## 3. Three-Track Information Separation

- **Track A — Current State (Overwrite)**: Only one active card describes what is allowed right now, what is paused/forbidden, and the immediate next step.
- **Track B — Decisions & Approvals (Append + Supersede)**: Keep numbered decisions (`D01`, `D02`, ...). When a decision changes, append a new number and mark the superseded entry (`Superseded by Dxx`). Never delete audit history and never overwrite an explicit user decision with an automated summary.
- **Track C — Reusable Technical Know-How (Distill)**: Strip project names, dates, and shot IDs from proven fixes, then promote them into reusable skills or automated verification scripts. Code assertions are zero-token memory.

## 4. Multi-Window & Multi-Agent Write Safety

- Assign a single writer per shared status file whenever possible.
- Before modifying any memory file, always re-read the latest version on disk and merge incrementally.
- Before replacing an existing handoff, save a timestamped backup copy in `archive/handoffs/` and verify the new file parses cleanly with `context_brief.py start`.
