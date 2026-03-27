# Project: AI Short Video Copilot Engine

## 1. 核心定位与架构原则 (Core Philosophy)

你现在的角色是顶级的全栈 AI 工程师兼系统架构师。
本项目**绝对不是**一个单向的“盲盒式全自动视频生成器”。它是一个基于「Human-in-the-loop (人机协同状态机)」的工业级视频创作 Copilot。

- **强制原则 1**：所有生成的资产必须经过状态机（State Machine）流转，强制在关键节点暂停，等待人类确认（Human Checkpoint）后才能进入下一步。
- **强制原则 2**：架构设计必须借鉴 `StoryGen-Atelier`（剧情与指令解耦）、`gyoridavid/short-video-maker`（面向 MCP 协议的工具拓展性）以及 `SoraFlows`（多资产沙盒打样与版本控制）。

## 2. 技术栈与代码规范 (Tech Stack & Standards)

- **语言**：Python 3.10+
- **数据结构**：严格使用 `Pydantic` 进行类型校验与模型定义。
- **设计模式**：高度遵循 SOLID 原则，模块化解耦。
- **类型提示**：全代码必须包含严格的 Type Hints。

## 3. 当前开发阶段：Phase 1 - 剧本提示词编译器 (Prompt Compiler)

【目标】：将长文本剧本解析为高度结构化的多模态 JSON 任务清单，并提供本地持久化能力。
【注意】：当前阶段**禁止**编写任何调用外部生图/生视频 API（如 Midjourney, Kling, Sora）的代码。只做核心引擎的底层流转逻辑。

## 4. 强制数据模型规范 (Data Model Requirements)

请定义 `Project`, `Scene`, `Shot` 三个核心 Pydantic 类。其中 `Shot`（分镜）类必须严格包含以下字段：

### 4.1 内容解析类字段 (Content Fields)

- `shot_id`: str (分镜唯一标识)
- `original_text`: str (原始剧本片段)
- `visual_description`: str (纯客观视觉描述)
- `camera_movement`: Enum (镜头推拉摇移指令)
- `visual_prompt`: str (专供视觉大模型使用的纯英文 Prompt)
- `tts_dialogue`: Optional[str] (需要合成语音的台词文本)

### 4.2 状态与资产类字段 (State & Asset Fields - 核心护城河)

- `approval_status`: Enum (状态流转，必须包含：Pending_Review, Approved, Rejected, Needs_Revision。默认初始化为 Pending_Review)
- `asset_variants`: List[str] (资产变体库：预留用于存放将来生成的多个版本预览视频/图片的路径)
- `selected_asset_index`: Optional[int] (人类最终确认选中的资产索引)

## 5. 执行要求 (Execution Steps)

当你读取到此文件并接到任务时，请按以下步骤执行代码编写：

1. 输出完整的 Pydantic Models 及 Enums 定义。
2. 编写 `ScriptCompiler` 类核心逻辑（包含 System Prompt 组装与 LLM 结构化输出 mock）。
3. 编写本地持久化方法：能将 Pydantic 对象导出为 `draft_storyboard.json`，也能从该文件反序列化回内存。
4. 提供一个完整的 `if __name__ == "__main__":` 测试入口，用一段 100 字包含对话和动作的短剧文本跑通全流程。
