# AI 短剧 Copilot

**Human-in-the-loop 短视频全流程编排平台** | A Human-in-the-loop Short Video Production Copilot

> 本平台**不是**盲盒式全自动生成器。它是一个调度中间层——生成结构化提示词，由人类操控外部工具（Gemini、Kling 等）完成生成，再将结果导回平台完成切割、审批、组装。
>
> This platform is **not** a black-box auto-generator. It acts as an orchestration layer — generating structured prompts, letting humans drive external tools (Gemini, Kling, etc.), then ingesting results back for slicing, review, and assembly.

---

## 功能概览 / Features

```
剧本文本
   │
   ▼
Step 1 · 剧本导入 & 分镜切割
   ├─ Tab A：填入 API Key → LLM 自动解析为结构化分镜 JSON
   └─ Tab B：在外部工具切割好后粘贴导入（支持 JSON / 编号列表 / 纯文本）
   │
   ▼
Step 2 · 分镜审核（Human Checkpoint）
   └─ 逐条审核 AI 生成的视觉 Prompt，修改 / 批准 / 拒绝
   │
   ▼
Step 3 · 角色 & 背景参考图
   └─ 自动提取角色名 → 生成 Gemini 参考图提示词 → 上传图片存档
   │
   ▼
Step 4 · 网格分镜生成 & 自动切割  ← 核心特色
   └─ 生成「N×M 格分镜提示词包」→ Gemini 生成格图 → 上传后 PIL 自动切割
   │
   ▼
Step 5 · 视频素材整理 & 组装清单
   └─ 上传视频片段 → 生成 assembly_manifest.json
```

---

## 界面截图 / Screenshots

| 仪表盘 Dashboard | 分镜审核 Shot Review |
|:---:|:---:|
| 多项目管理，切换/删除/打开文件夹 | 逐镜审批，进度追踪 |

| 网格分镜 Grid Storyboard | 参考图管理 References |
|:---:|:---:|
| 批次提示词生成 + 一键切割 | 角色多视角参考图 |

---

## 快速开始 / Quick Start

### 1. 克隆仓库

```bash
git clone https://github.com/YOUR_USERNAME/ai-short-video-copilot.git
cd ai-short-video-copilot
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

如需使用 LLM 自动切割，按需安装对应 SDK：

```bash
pip install openai      # OpenAI / DeepSeek / Kimi / 智谱 / 通义千问
pip install anthropic   # Anthropic Claude
```

### 3. 启动应用

```bash
streamlit run Home.py
```

浏览器打开 `http://localhost:8501` 即可使用。

---

## 支持的 LLM 服务商 / Supported LLM Providers

| 服务商 | 模型 | SDK |
|--------|------|-----|
| Anthropic (Claude) | claude-sonnet-4-6, claude-opus-4-6, claude-haiku-4-5 | `pip install anthropic` |
| OpenAI (GPT-4o) | gpt-4o, gpt-4o-mini, gpt-4-turbo | `pip install openai` |
| DeepSeek | deepseek-chat, deepseek-reasoner | `pip install openai` |
| Kimi (Moonshot) | moonshot-v1-8k/32k/128k | `pip install openai` |
| 智谱 GLM | glm-4, glm-4-flash, glm-4-plus | `pip install openai` |
| 通义千问 (Qwen) | qwen-max, qwen-plus, qwen-turbo | `pip install openai` |
| Mock（测试用） | — | 无需 SDK |

API Key 在首次编译成功后自动保存到本地 `.api_keys.json`，下次启动自动填入。

---

## 技术架构 / Architecture

### 数据模型（Pydantic）

```
Project
├── project_id: str          # UUID
├── title: str
├── scenes: List[Scene]
│   └── shots: List[Shot]
│       ├── shot_id / original_text / visual_prompt / tts_dialogue
│       ├── camera_movement: CameraMovement  (13种镜头运动)
│       ├── approval_status: ApprovalStatus  (Pending / Approved / Rejected / Needs_Revision)
│       ├── asset_variants: List[str]        (多版本资产路径)
│       ├── storyboard_panel_path: str       (切割后的格图路径)
│       └── asset_track_mode: str            (unified / split)
├── grid_batches: List[GridBatch]
├── character_refs: List[str]
└── background_refs: List[str]
```

### 目录结构

```
ai-short-video-copilot/
├── Home.py                    # 入口 & 仪表盘
├── project_registry.py        # 多项目注册表
├── i18n.py                    # 中英文切换
├── requirements.txt
│
├── models/                    # Pydantic 数据模型
├── compiler/                  # LLM 分镜编译器
├── importer/                  # 格式标准化导入
├── grid/                      # 网格生成 & PIL 切割
├── reference/                 # 参考图提示词生成
├── assembly/                  # 组装清单生成
├── checkpoint/                # 持久化读写
├── assets_mgr/                # 项目文件夹管理
│
├── pages/                     # Streamlit 多页面
│   ├── 1_Import.py
│   ├── 2_Storyboard_Review.py
│   ├── 3_References.py
│   ├── 4_Grid_Storyboard.py
│   └── 5_Video_Export.py
│
└── projects/                  # 项目数据（运行时生成）
    └── {project_id}.json
```

### 核心设计原则

- **Human-in-the-loop**：所有生成资产必须经人工审批后才流入下一步
- **平台中立**：不调用生图/生视频 API，生成提示词后由用户操作外部工具
- **向后兼容**：新字段全部 `Optional` + 默认值，旧 JSON 无需迁移
- **多项目管理**：`ProjectRegistry` 支持同时维护多个项目，随时切换

---

## 使用流程示例 / Workflow Example

1. **导入剧本** → Step 1 Tab A，选择 LLM 服务商，粘贴剧本文本，点击「开始编译」
2. **审核分镜** → Step 2，逐条检查视觉 Prompt，修改后点击「批准」
3. **生成参考图** → Step 3，复制角色提示词到 Gemini，生成后上传
4. **切割格图** → Step 4，复制网格提示词到 Gemini，下载格图后上传，点击「切割」
5. **导出清单** → Step 5，点击「生成组装清单」，下载 `assembly_manifest.json`

---

## 本地数据安全 / Data & Security

- API Key 仅保存在本地 `.api_keys.json`，已加入 `.gitignore`，**不会上传至版本库**
- 所有项目数据存储在本地 `projects/` 和 `assets/` 目录
- 平台不向任何第三方发送数据（LLM 调用除外，由用户主动触发）

---

## 依赖 / Dependencies

```
pydantic>=2.0.0      # 数据验证与序列化
streamlit>=1.36.0    # Web UI（需 st.navigation 支持）
Pillow>=10.0.0       # 网格图像切割
```

---

## 路线图 / Roadmap

- [x] 剧本 → 分镜 JSON 编译（LLM + Mock 模式）
- [x] 人工审核状态机（Pending / Approved / Rejected / Needs_Revision）
- [x] 多项目管理与切换
- [x] API Key 本地持久化
- [x] 角色 & 背景参考图提示词生成
- [x] 网格分镜提示词生成 + PIL 自动切割
- [x] 组装清单（assembly_manifest.json）生成
- [ ] 视频素材自动剪辑（FFmpeg 集成）
- [ ] MCP 协议工具扩展
- [ ] 项目导出为 ZIP 归档

---

## License

MIT License — see [LICENSE](LICENSE) for details.
