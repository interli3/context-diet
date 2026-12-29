# context-diet

**Long-horizon memory layering, context diet, and quota-protection skill pack for AI coding & multimodal agents (Antigravity, Codex, Claude Code, OpenCode).**

[简体中文说明 (Chinese README)](./README.zh-CN.md)

---

## Why `context-diet`?

When running multi-hour or multi-agent projects (large codebases, 3D/Blender video pipelines, UI audits), weekly quotas rarely disappear because of "old global memory." Real-world session forensics show quota bleed is almost always driven by **Context Size × Turn Multiplication**:

1. **Image bloat in long sessions**: Hundreds of full-resolution PNGs injected directly into the main thread get replayed on every subsequent tool turn.
2. **Micro-polling & chatty tool loops**: Calling `wait(1000ms)` or running fragmented single commands hundreds of times inside a `200K+` context window burns massive tokens even at `98%+` cache hit rate.
3. **Subagents inheriting bloated parent history**: Spawning workers without explicit non-forking options clones `150K–230K` tokens (including old images) into every child agent at Turn 0.
4. **Append-only handoff drift**: Endless handoff documents grow to dozens of kilobytes, causing stale approvals and outdated constraints to contradict current decisions.

`context-diet` fixes these root causes **without downgrading model tiers, deleting history, or removing independent review**.

---

## Core Architecture

```text
L0  Global Rules (AGENTS.md / GEMINI.md)         ~3 KB   Permanent rules & pointers only
L1  Global Index (memory/INDEX.md)               ~3 KB   1-line-per-project routing table
L2  Project Dossiers (memory/projects/*.md)     On-demand Read only the 1 active project
L3  Single-Page Handoff (memory/HANDOFF.md)     <= 40 lines Overwritten + dual-anchor verified
L4  Cold Archives & Blackbox Index              Never auto-loaded; queried locally via script
```

### Five Pillars

| Pillar | Practice |
| --- | --- |
| **1. Five-Layer Memory** | Separate permanent rules (L0), routing index (L1), project dossiers (L2), single-page overwritten handoff (L3), and zero-token blackbox/cold logs (L4). |
| **2. Dual-Anchor Anti-Drift** | Bind the single-page handoff to both the latest **Effective Decision ID** and the **full-file SHA-256** of the authoritative project document. Abort immediately on mismatch. |
| **3. Subagent Cold-Start** | Spawn independent workers with zero inherited history (`fork_turns="none"` where supported) and a **7-Item Minimum Task Brief** (`<= 800` words). |
| **4. 3-Tier Visual Review (L1/L2/L3)** | Scripts check technical metrics (L1) → compressed contact sheets locate suspect frames (L2) → original full-res crops & native-speed clips inspect fine detail and motion (L3). Keep raw image floods out of the main thread. |
| **5. Batch & Compact Output** | Bundle mechanical steps into local scripts; cap routine stdout to `<= 20` lines / `8 KiB`; dump verbose logs to disk; use long-wait polling (`60s–300s`) instead of 1-second loops. |

---

## Repository Structure

```text
context-diet/
├── skills/context-diet/               # Drop-in Agent Skill folder
│   ├── SKILL.md                       # Compact trigger & operating rules
│   ├── references/
│   │   ├── five-layer-memory.md       # Memory layering & 3-track conflict resolution
│   │   ├── templates.md               # Copy-paste templates (L1/L3/7-Item Brief/Rules)
│   │   └── visual-review-sop.md       # L1/L2/L3 multimodal & video review protocol
│   └── scripts/
│       ├── context_brief.py           # Dual-anchor start, bounded find, contact sheet, JSONL audit
│       ├── memory_search.mjs          # Zero-dependency 4-tier local memory search (Node.js)
│       └── memory_guard_hook.mjs      # Optional SessionStart/Stop blackbox & reminder hook (Node.js)
├── examples/
│   ├── AGENTS.snippet.md              # Drop-in 6 hard rules for AGENTS.md / GEMINI.md
│   ├── hooks.example.json             # Example hook wiring for hook-capable agents
│   └── demo-workspace/                # Ready-to-run mock workspace
└── tests/
    ├── test_context_brief.py          # Automated Python test suite
    ├── test_node_scripts.mjs          # Automated Node.js test suite
    └── privacy_audit.py               # Pre-release sensitive-info scanner
```

---

## Quick Start

### 1. Install the Skill

Copy `skills/context-diet` into your agent's skill directory:

- **Shared / Codex / Antigravity**: `~/.agents/skills/context-diet` (or `<project>/.agents/skills/context-diet`)
- **Claude Code**: `~/.claude/skills/context-diet`

Optionally paste the 6 rules from [`examples/AGENTS.snippet.md`](./examples/AGENTS.snippet.md) into your global or project `AGENTS.md` / `GEMINI.md`.

### 2. Try the Local CLI Tools on the Demo Workspace

Requirements: Python 3.10+ (Pillow required only for `sheet`), Node.js 18+ (for `.mjs` scripts, zero npm dependencies).

```bash
# 1) Verify a single-page handoff against its authoritative source (dual-anchor check)
python -B -X utf8 skills/context-diet/scripts/context_brief.py start \
  --source examples/demo-workspace/memory/projects/demo-project.md \
  examples/demo-workspace/memory/HANDOFF.md

# 2) Case-insensitive bounded multi-term search (max 8 hits, rejects huge logs)
python -B -X utf8 skills/context-diet/scripts/context_brief.py find \
  "freeze batch" examples/demo-workspace/memory/projects/demo-project.md

# 3) Generate a labeled contact sheet (480 / 640 / 960 px per tile, never overwrites originals)
python -B -X utf8 skills/context-diet/scripts/context_brief.py sheet \
  --width 640 preview_sheet.jpg frame_001.png frame_002.png

# 4) Stream-audit JSONL sessions of any size (images, short waits, fork_turns, tokens)
python -B -X utf8 skills/context-diet/scripts/context_brief.py audit \
  --results accepted.json session_a.jsonl session_b.jsonl

# 5) Run 4-tier local memory search across a workspace
node skills/context-diet/scripts/memory_search.mjs --root examples/demo-workspace/memory D03
```

### 3. Run All Verification Tests

```bash
python -B -X utf8 tests/test_context_brief.py
node tests/test_node_scripts.mjs
python -B -X utf8 tests/privacy_audit.py
```

---

## Verified vs. Advisory Scope

- **Battle-tested in daily production**: 5-layer memory separation, `SessionStart` index injection + `Stop` zero-token blackbox indexing, 4-tier local regex search, compact `<= 8 KiB` tool outputs, and keeping bulk images out of long threads.
- **Co-designed & offline-verified**: Dual-anchor `start` verification, streaming multi-hundred-MB JSONL `audit`, CJK-safe contact-sheet generator, `fork_turns="none"` cold-start workflow, and long-wait polling policy. Measure real quota impact via controlled A/B runs on your own workload.

---

## Credits & License

Co-designed and cross-reviewed by Antigravity and Codex workflows during real-world large-scale production debugging. Released under the [MIT License](./LICENSE).
