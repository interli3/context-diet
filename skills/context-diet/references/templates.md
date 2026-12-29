# Reusable Templates

## 1. L1 Global Index (`memory/INDEX.md`)

```markdown
# Project Memory Index

> Read only the single project dossier relevant to the current request. Never bulk-read archives or raw logs.

## Active Projects

| Project | Current Status | Dossier Path | Updated |
| --- | --- | --- | --- |
| Demo-Project | Phase 2 in progress; waiting on final review | `memory/projects/demo-project.md` | 2026-01-15 |

## Archived / Paused

- `memory/archive/legacy-demo.md` (Paused; pointer only)

## Open TODOs

- [ ] Verify final build artifacts for Demo-Project.
```

---

## 2. L3 Single-Page Dual-Anchor Handoff (`memory/HANDOFF.md`)

Keep strictly within `1–40` non-empty lines and `<= 8 KiB`. Both English and Chinese keys are supported by `scripts/context_brief.py start`.

### English Format

```markdown
Status: Phase 2 ready; production render paused pending user sign-off
Prohibitions: Do not overwrite v1 assets, modify global settings, or publish externally
Review: Technical check PASS; Independent review PENDING; User sign-off PENDING
Next: Inspect missing frames in batch 2 and report exact frame indices before rendering
Decision: D03
Source-SHA256: <64-char-lowercase-sha256-of-authoritative-doc>

- Authoritative source: `memory/projects/demo-project.md`
- Deliverables & hashes: `outputs/batch2/manifest.json`
- Cold archive pointer: `memory/archive/handoffs/`
```

### Chinese Format（中文格式）

```markdown
状态：第二阶段就绪，正式渲染暂停等待确认
禁令：不覆盖 v1 原件、不改全局设置、不对外发送
审核：技术检查通过；独立复核待审；用户验收待审
下一步：核对第二批缺帧清单并汇报帧号，获准后再补渲
决定：D03
正文指纹：<正式文档完整64位小写SHA-256>

- 正式文档：`memory/projects/demo-project.md`
- 本轮产物与指纹：`outputs/batch2/manifest.json`
- 旧交接归档：`memory/archive/handoffs/`
```

*Authoritative source marker*: include a standalone line `Effective-Decision: D03` (or `生效决定：D03`) in the `--source` Markdown file. Compute its SHA-256 via `sha256sum` (Linux/macOS) or `Get-FileHash -Algorithm SHA256` (Windows PowerShell).

---

## 3. 7-Item Minimum Subagent Task Brief (`<= 800` Words)

Use with clean cold-start subagents (`fork_turns="none"` when supported):

1. **Boundaries & Prohibitions (First!)**: Pause/freeze status, forbidden actions, and who holds sign-off authority.
2. **Active Decision Anchor**: Current decision ID, one-sentence intent, and source path + line number.
3. **Single Responsibility & Write Allowlist**: Exact deliverable and the only paths this agent may write.
4. **Precise Inputs (2–4 Paths)**: Same-version artifact/script paths and hashes. Never attach stale failed frames or huge logs.
5. **Acceptance Criteria**: Verifiable pass/fail criteria; preserve originals. *(For first-pass independent reviewers, omit the author's self-evaluation to prevent anchoring bias.)*
6. **Stop & Escalation Conditions**: Define done, revision routing, and the two-strike rule (stop and reassess after 2 consecutive failures on the same root cause).
7. **Compact Return Format**: Text-only summary (`Verdict | Evidence Paths | Key Metrics | Suspect Frame/Line IDs | Unverified Items | Follow-up Reviewer`).

---

## 4. Drop-In Rules Snippet (`AGENTS.md` / `GEMINI.md`)

See `examples/AGENTS.snippet.md` for the ready-to-paste 6-rule block.
