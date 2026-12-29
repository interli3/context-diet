# Drop-In Context Diet Rules (`AGENTS.md` / `GEMINI.md`)

Paste either the English or Chinese block below into your global or project-level agent instructions.

---

## English Version

### Context & Quota Hygiene (Long-Horizon Projects)

1. **No Raw Image Floods in Main Threads**: Never load batches of full-resolution frames/screenshots directly into a long planning thread. Use local scripts for technical checks (L1), compact contact sheets for screening (L2), and targeted 100% crops + native-speed playback for fine detail/motion (L3). Keep visual review notes text-only in the main thread.
2. **Cold-Start Subagents**: Spawn independent workers with zero inherited parent history (`fork_turns="none"` where supported) and a 7-item minimum task brief (`<= 800` words). Preserve original reviewers for revision checks; consolidate an issue checklist if reviewer context nears `~100K` tokens.
3. **8 KiB Compact Tool Output**: Redirect verbose render/build/test logs to `logs/`. Print `<= 20` lines of structured summary (`PASS/FAIL`, key metrics, anomalies, log path) to stdout.
4. **Batching & Anti-Polling**: Combine independent reads/edits/checks in one turn. Bundle "run → wait → verify → summarize" inside one local script. Avoid 1-second polling loops; use notifications or `60s–300s` wait intervals with user-interrupt support.
5. **Dual-Anchor Overwrite Handoff & Context Checkpoints**: Keep a single-page handoff (`<= 40` non-empty lines) bound to the authoritative document's decision ID + full SHA-256. Evaluate handoff vs. continuation at `~150K` tokens and proactively checkpoint at `180K–200K` or phase boundaries.
6. **Three-Track Memory Separation**: Overwrite current state in one card; append numbered decisions with explicit superseding markers; distill project-agnostic fixes into reusable skills or scripts. Always re-read shared files before editing.

---

## 中文版

### 上下文与额度管理硬红线（长任务通用）

1. **主对话不批量塞原图**：主对话及制作子代理严禁批量加载高清原图/原始帧。遵循三级视觉审查：本地脚本验技术指标（L1）→ 拼图缩略页定位疑点（L2）→ 疑点原幅裁切与原速视频验细节和运动（L3），主对话仅收纯文本审片结论。
2. **子代理轻量冷启动与原审保护**：独立分工显式禁用父历史继承（如 `fork_turns="none"`），使用 800 字以内的七项最小任务单启动。返修优先交原审复核以保持标准一致；原审接近 `100K` 时先整理结构化问题清单，仅传局部变动证据。
3. **工具回传 `<= 8 KiB`**：冗长渲染、编译与测试日志一律落盘至 `logs/`，stdout 只打印 `<= 20` 行结构化摘要（状态、关键指标、异常列表、日志路径）。
4. **批处理与反高频轮询**：同回合合并互不依赖的读/改/查操作；将“执行 → 等待 → 校验 → 摘要”封装在单次本地脚本内。禁止 1 秒高频轮询，无事件通知时采用 `60s–300s` 长等待并支持用户中断。
5. **双锚点覆盖交接与上下文评估点**：跨窗交接单保持单页覆盖写（`<= 40` 非空行），强绑正式文档最新生效决定编号与全文 SHA-256。约 `150K` 时提醒评估，`180K–200K` 或独立阶段结束时主动落盘交接并评估换窗。
6. **三轨防冲突与写前必读**：当前状态覆盖写、正式决定追加编号并显式标废、通用经验提纯进 Skill 或脚本断言；修改任何共享文档前必先读取磁盘最新全文再增量更新。
