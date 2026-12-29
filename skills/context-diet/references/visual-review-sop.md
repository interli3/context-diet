# 3-Tier Visual & Multimodal Review Protocol (L1 / L2 / L3)

Designed for Blender/3D rendering, video pipelines, and UI/design QA where injecting raw frames directly into a long thread rapidly exhausts context and quota.

## 1. Strict Tier Boundaries

| Tier | Method | What It Catches | What It Must NEVER Replace |
| --- | --- | --- | --- |
| **L1 — Local Automated Script** (`0` vision tokens) | Python / FFprobe / OpenCV / Pillow scripts | Missing frames, pure black/frozen frames, wrong resolution/FPS/color space, corrupt files, hash drift, sudden exposure spikes. | Aesthetic or semantic review. |
| **L2 — Contact Sheet Screening** (low vision tokens) | `context_brief.py sheet --width 640` (or `960` for 2x2) | Overall composition, camera staging, lighting consistency, major asset clipping/missing props, subtitle presence, locating suspect frame numbers. | Final quality sign-off or fine detail inspection. |
| **L3 — Native-Res Crops & Native-Speed Playback** | 100% crops of suspect/anchor frames + real-speed clip playback | **Native-res**: facial expressions, eyes, hand/finger clipping, hair/cloth artifacts, small-text typos/aliasing, texture stretching, dark-area noise. **Native-speed**: camera jitter, micro-stutter, foot sliding, fluid/cloth continuity, A/V sync, transition pacing. | — |

## 2. Keeping Main Threads Free of Image Bloat

1. **Main orchestrator stays text-first**: Do not load dozens of raw PNGs into the main planning/coding thread.
2. **Delegate screening to a clean reviewer**: Pass the L1 metric JSON, L2 contact sheet(s), and exact paths to L3 source frames/videos to an independent reviewer started cleanly (`fork_turns="none"`).
3. **Structured text return**: The reviewer writes a concise review note (`Frame/Timecode | Issue | Severity | Evidence Path | Pass/Fail`) and returns only text to the main thread.
4. **Original reviewer continuity without bloat**: Prefer routing revisions back to the original reviewer to preserve consistent criteria. If the reviewer's context approaches `~100K` tokens, consolidate a structured issue checklist and feed only targeted revised crops/segments—never re-attach the entire historical image set.

## 3. Verifying Contact Sheets Do Not Cause Missed Defects

- **Offline Blind Calibration (Zero-Cost)**: Pick 2–3 historical rejected clips with known defects (composition, clipping, fine detail, stutter). Have a clean reviewer inspect via L1+L2 first, then L3. Any defect class missed by L2 becomes a permanent mandatory L3 check item.
- **Mandatory Anchor Frames**: Even when L2 contact sheets look clean, always inspect L3 native-res for fixed anchors (first frame, last frame, peak close-up frame, 2 frames before/after every cut) plus a native-speed playback check.

## 4. Controlled A/B Validation (Avoiding Parallel Quota Noise)

Official account percentage meters are coarse and easily skewed by parallel sessions:

- **Primary Metric (Isolated Session Logs)**: Run `context_brief.py audit --results accepted.json <session_files...>` strictly on the explicit session files belonging to one deliverable. Track per-accepted-deliverable: `input`, `uncached`, `output`, `increments` (turns), `images_raw/unique`, `image_bytes`, `short_wait_le_5s`, and `high_start_sessions_ge_100k`.
- **Secondary Metric (Account Meter Calibration)**: Record official quota percentage deltas **only** during naturally isolated windows with zero parallel tasks and no quota reset. Mark noisy or `< 2%` intervals as inconclusive and rely on the isolated session metrics.
