# context-diet（AI 代理长记忆分层与上下文瘦身技能包）

**一套跨平台、零侵入、开箱即用的长周期记忆管理与省额度工程方案，适配 Antigravity、Codex、Claude Code、OpenCode 等支持 `SKILL.md` 的 AI 编程与多模态代理。**

[English README](./README.md)

---

## 为什么需要 `context-diet`？

在长时间、多代理、多模态（代码大工程、Blender/3D 视频制作、UI 批量验收）任务中，额度飞速流失往往**不是**因为“读了旧记忆”，而是 **「上下文膨胀 × 高频推理轮次」的乘法黑洞**：

1. **主对话反复塞入原图**：批量高清截图/渲染帧直接进入主上下文且长期滞留，后续每一轮微操作都要重放全部图片。
2. **高频短轮询与碎步调用**：在 20 万+ Token 满载上下文中反复调用 `wait(1000ms)` 或把 10 条命令拆成 10 轮执行——即使缓存命中率高达 `98%+`，乘以上千轮依然会打穿周额度。
3. **子代理默认继承父对话巨型历史**：创建子代理时未显式关闭历史继承，导致每个子代理首轮就背着十几万 Token 和几十张旧图起跑。
4. **追加式交接单滚雪球与漂移**：交接文档不断往顶部叠加旧历史，越滚越厚，且容易与最新正式决定脱节、误用过期授权。

`context-diet` 的核心目标：**不降模型档位、不删重要历史、不取消独立审核**，通过严格的记忆分层、双锚点防漂移与本地脚本收口，把无效上下文消耗降下来。

---

## 核心架构

```text
L0  全局铁律层 (AGENTS.md / GEMINI.md)      ~3 KB     只放跨项目永久规则与入口指针
L1  全局总目录 (memory/INDEX.md)            ~3 KB     一项目一行路由表，开场只看目录
L2  单项目档案袋 (memory/projects/*.md)     按需读取   只打开当前话题对应的那 1 份
L3  一页纸交接单 (memory/HANDOFF.md)        <= 40 行   覆盖写 + 双锚点防漂移强制校验
L4  冷归档与黑匣子索引                       永不自动载入  查历史时由本地脚本秒搜摘录
```

### 五大核心机制

| 模块 | 落地做法 |
| --- | --- |
| **1. 五层记忆倒金字塔** | 将永久规则（L0）、全局路由（L1）、单项目档案（L2）、覆盖写单页交接（L3）与零额度冷索引（L4）物理隔离。 |
| **2. 双锚点防漂移校验** | 交接单强绑正式文档的 **最新生效决定编号** 与 **全文 SHA-256 指纹**；正式文档只要改了一个字，开工校验立即中止并提醒核对。 |
| **3. 子代理轻量冷启动** | 独立分工显式禁用历史继承（如 `fork_turns="none"`），统一使用 **800 字以内的七项最小任务单** 启动。 |
| **4. 视觉审核 L1/L2/L3 分级** | 脚本查技术指标（L1）→ 拼图缩略页快速定位疑点（L2）→ 疑点原幅裁切与原速视频复查细节和运动（L3），主对话严禁批量塞原图。 |
| **5. 批处理与摘要回传** | 机械步骤全部合并进单次本地脚本；常规 stdout 严控 `<= 20 行 / 8 KiB`，详尽日志落盘；长耗时任务拉长等待周期（60s–300s），杜绝 1 秒轮询。 |

---

## 目录结构

```text
context-diet/
├── skills/context-diet/               # 标准 Agent Skill 包（可直接复制安装）
│   ├── SKILL.md                       # 精简核心技能说明（严格控长，省启动 Token）
│   ├── references/
│   │   ├── five-layer-memory.md       # 五层记忆与三轨防冲突规范
│   │   ├── templates.md               # 开箱即用模板（L1/L3/七项任务单/规则补丁）
│   │   └── visual-review-sop.md       # 多模态与视频项目 L1/L2/L3 审片与防漏审指南
│   └── scripts/
│       ├── context_brief.py           # 四合一离线工具：双锚点 start / 限量 find / 跨平台中文拼图 sheet / 流式大日志 audit
│       ├── memory_search.mjs          # Node.js 零依赖四级本地记忆检索脚本
│       └── memory_guard_hook.mjs      # Node.js 零依赖通用钩子范例（开场注目录 + 零额度黑匣子 + 防漏记门禁）
├── examples/
│   ├── AGENTS.snippet.md              # 可直接粘贴到 AGENTS.md / GEMINI.md 的 6 条硬红线
│   ├── hooks.example.json             # 支持 Hooks 客户端的配置示例
│   └── demo-workspace/                # 虚构演示工作区（10 秒跑通全部命令）
└── tests/
    ├── test_context_brief.py          # Python 全量自动化测试
    ├── test_node_scripts.mjs          # Node.js 脚本与钩子自动化测试
    └── privacy_audit.py               # 开源发布前去敏扫雷自检脚本
```

---

## 快速上手

### 1. 安装 Skill

将 `skills/context-diet` 文件夹复制到对应客户端的技能目录：

- **Antigravity / Codex 共享目录**：`~/.agents/skills/context-diet`（或放进单个项目根目录 `.agents/skills/context-diet`）
- **Claude Code**：`~/.claude/skills/context-diet`

如需全局生效，可将 [`examples/AGENTS.snippet.md`](./examples/AGENTS.snippet.md) 中的 6 条精简红线加入你的全局或项目 `AGENTS.md` / `GEMINI.md`。

### 2. 用演示工作区 10 秒体验本地工具

环境要求：Python 3.10+（仅 `sheet` 拼图需要 `Pillow`）；Node.js 18+（`.mjs` 脚本零第三方依赖）。

```bash
# 1) 双锚点校验一页交接单（核对 6 项必填栏 + 生效决定 + 正式文档全文 SHA-256）
python -B -X utf8 skills/context-diet/scripts/context_brief.py start \
  --source examples/demo-workspace/memory/projects/demo-project.md \
  examples/demo-workspace/memory/HANDOFF.md

# 2) 不区分大小写的多词同行限量检索（最多返回 8 条，自动拒扫大日志）
python -B -X utf8 skills/context-diet/scripts/context_brief.py find \
  "freeze batch" examples/demo-workspace/memory/projects/demo-project.md

# 3) 生成带序号与文件名的审片网格图（支持 480/640/960 宽，自动适配中文字体，绝不覆盖原帧）
python -B -X utf8 skills/context-diet/scripts/context_brief.py sheet \
  --width 640 preview_sheet.jpg 镜头01_001.png 镜头01_002.png

# 4) 流式审计任意大小 JSONL 会话日志（统计图片/去重、1秒等待、fork_turns 与 Token）
python -B -X utf8 skills/context-diet/scripts/context_brief.py audit \
  --results accepted.json session_a.jsonl session_b.jsonl

# 5) 四级本地记忆秒搜（只回传文件名、行号与 80 字上下文摘录）
node skills/context-diet/scripts/memory_search.mjs --root examples/demo-workspace/memory D03
```

### 3. 运行全套离线验收测试与去敏扫雷

```bash
python -B -X utf8 tests/test_context_brief.py
node tests/test_node_scripts.mjs
python -B -X utf8 tests/privacy_audit.py
```

---

## 实测边界声明

- **已长期生产实测有效**：五层记忆分层、开场仅注总目录、零额度黑匣子与四级本地检索、`<= 8 KiB` 摘要回传约束、以及主对话与批量看图隔离机制。
- **离线验证与受控试行建议**：双锚点 `start` 防漂移工具、流式大 JSONL 审计器、跨平台中文拼图工具、`fork_turns="none"` 冷启动及长等待策略已通过离线单元测试；实际额度节省幅度受具体模型、缓存命中与工作流影响，建议先在 2 项同类正常任务中用本地隔离指标做小范围 A/B 验证。

---

## 致谢与协议

本方案由 Antigravity 与 Codex 在大型工程实战排查中共同设计并交叉复核定稿。遵循 [MIT License](./LICENSE) 开源，欢迎自由使用与改进。
