"""
pages/1_Import.py — Step 1：剧本导入 & 分镜切割

两路导入：
- Tab A（自动切割）：API Key + 服务商选择 → 调用 ScriptCompiler
- Tab B（粘贴导入）：自动检测格式 → 调用 ImportNormalizer
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from assets_mgr.folder_manager import FolderManager
from checkpoint.checkpoint_manager import CheckpointManager
from project_registry import ProjectRegistry
from compiler.llm_provider import (
    AnthropicProvider,
    DeepSeekProvider,
    KimiProvider,
    MockLLMProvider,
    OpenAIProvider,
    QwenProvider,
    ZhipuProvider,
)
from compiler.script_compiler import ScriptCompiler
from i18n import render_lang_toggle, t
from importer.import_normalizer import ImportFormat, ImportNormalizer
from models.project import Project

CHECKPOINT_PATH = ROOT / "draft_storyboard.json"
_API_KEY_STORE  = ROOT / ".api_keys.json"
_MANAGER = CheckpointManager()
_NORMALIZER = ImportNormalizer()
_FOLDER_MGR = FolderManager()
_REGISTRY = ProjectRegistry(ROOT)

# ── API Key 持久化 ─────────────────────────────────────────────────────────────

def _load_api_keys() -> dict[str, str]:
    """读取保存的 API Key 字典。"""
    try:
        return json.loads(_API_KEY_STORE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_api_key(provider_name: str, key: str) -> None:
    """保存某服务商的 API Key 到本地文件（明文存储，请勿提交至版本库）。"""
    keys = _load_api_keys()
    keys[provider_name] = key
    _API_KEY_STORE.write_text(json.dumps(keys, indent=2, ensure_ascii=False), encoding="utf-8")


def _clear_api_key(provider_name: str) -> None:
    keys = _load_api_keys()
    keys.pop(provider_name, None)
    _API_KEY_STORE.write_text(json.dumps(keys, indent=2, ensure_ascii=False), encoding="utf-8")
# (label, models, needs_key)
_PROVIDERS: list[tuple[str, list[str], bool]] = [
    ("Anthropic (Claude)",            ["claude-sonnet-4-6", "claude-opus-4-6", "claude-haiku-4-5-20251001"], True),
    ("OpenAI (GPT-4o)",               ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],    True),
    ("DeepSeek",                      ["deepseek-chat", "deepseek-reasoner"],       True),
    ("Kimi (Moonshot)",               ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"], True),
    ("智谱 GLM",                      ["glm-4", "glm-4-flash", "glm-4-plus"],       True),
    ("通义千问 (Qwen)",                ["qwen-max", "qwen-plus", "qwen-turbo"],      True),
    ("Mock（无需 API Key，用于测试）", [],                                           False),
]
_PROVIDER_NAMES = [p[0] for p in _PROVIDERS]
_PROVIDER_MAP   = {p[0]: p for p in _PROVIDERS}


_OPENAI_SDK_PROVIDERS = {"OpenAI (GPT-4o)", "DeepSeek", "Kimi (Moonshot)", "智谱 GLM", "通义千问 (Qwen)"}
_ANTHROPIC_SDK_PROVIDERS = {"Anthropic (Claude)"}


def _sdk_check(provider_name: str) -> bool:
    """检查所需 SDK 是否可用，不可用时显示安装提示。返回 True 表示可以继续。"""
    if provider_name in _OPENAI_SDK_PROVIDERS:
        try:
            import openai  # noqa: F401
        except ImportError:
            st.warning(
                t(
                    f"**{provider_name}** 需要 `openai` SDK，请在终端执行以下命令安装后重启应用：",
                    f"**{provider_name}** requires the `openai` SDK. Run the command below in your terminal, then restart the app:",
                ),
                icon="📦",
            )
            st.code("pip install openai", language="bash")
            return False
    elif provider_name in _ANTHROPIC_SDK_PROVIDERS:
        try:
            import anthropic  # noqa: F401
        except ImportError:
            st.warning(
                t(
                    "**Anthropic (Claude)** 需要 `anthropic` SDK，请在终端执行以下命令安装后重启应用：",
                    "**Anthropic (Claude)** requires the `anthropic` SDK. Run the command below in your terminal, then restart the app:",
                ),
                icon="📦",
            )
            st.code("pip install anthropic", language="bash")
            return False
    return True


# ══════════════════════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _save_and_init_dirs(project: Project) -> None:
    _FOLDER_MGR.setup_project(project, ROOT)
    _REGISTRY.save_project(project)
    # Also keep legacy path in sync for backwards compatibility
    _MANAGER.export(project, CHECKPOINT_PATH)


def _provider_from_selection(provider_name: str, model: str, api_key: str):
    """根据用户选择构建 LLMProvider 实例。"""
    if provider_name == "Mock（无需 API Key，用于测试）":
        return MockLLMProvider()

    if not api_key.strip():
        raise ValueError(t("请填写 API Key。", "Please enter your API Key."))

    key = api_key.strip()
    if provider_name == "OpenAI (GPT-4o)":
        return OpenAIProvider(model=model, api_key=key)
    if provider_name == "Anthropic (Claude)":
        return AnthropicProvider(model=model, api_key=key)
    if provider_name == "DeepSeek":
        return DeepSeekProvider(model=model, api_key=key)
    if provider_name == "Kimi (Moonshot)":
        return KimiProvider(model=model, api_key=key)
    if provider_name == "智谱 GLM":
        return ZhipuProvider(model=model, api_key=key)
    if provider_name == "通义千问 (Qwen)":
        return QwenProvider(model=model, api_key=key)

    raise ValueError(t(f"未知服务商：{provider_name}", f"Unknown provider: {provider_name}"))


def _render_provider_selector(key_prefix: str) -> tuple[str, str, str]:
    """渲染服务商 + 模型 + API Key 选择控件，返回 (provider_name, model, api_key)。"""
    col_provider, col_model = st.columns([2, 2])
    with col_provider:
        provider_name = st.selectbox(
            t("LLM 服务商", "LLM Provider"),
            options=_PROVIDER_NAMES,
            key=f"{key_prefix}_provider",
        )
    _, models, needs_key = _PROVIDER_MAP[provider_name]
    with col_model:
        if models:
            model = st.selectbox(
                t("模型", "Model"),
                options=models,
                key=f"{key_prefix}_model",
            )
        else:
            model = ""
            st.markdown("")  # placeholder

    api_key = ""
    if needs_key:
        # 检测服务商切换，自动填入对应已保存的 Key
        last_provider_key = f"{key_prefix}_last_provider"
        apikey_session_key = f"{key_prefix}_apikey"
        last_provider = st.session_state.get(last_provider_key)
        if last_provider != provider_name:
            # 服务商变了，把 session state 更新为该服务商的已保存 Key
            saved = _load_api_keys().get(provider_name, "")
            st.session_state[apikey_session_key] = saved
            st.session_state[last_provider_key] = provider_name
        elif apikey_session_key not in st.session_state:
            # 首次渲染，从磁盘预填
            saved = _load_api_keys().get(provider_name, "")
            if saved:
                st.session_state[apikey_session_key] = saved

        api_key = st.text_input(
            "API Key",
            type="password",
            placeholder="sk-… / sk-ant-… / …",
            key=apikey_session_key,
        )

        # 已保存状态指示 + 清除按钮
        saved_keys = _load_api_keys()
        if provider_name in saved_keys and saved_keys[provider_name]:
            col_ind, col_clr = st.columns([3, 1])
            with col_ind:
                st.caption(t("✅ 本机已保存此服务商的 Key，下次启动自动填入。", "✅ Key saved locally, auto-filled on next launch."))
            with col_clr:
                if st.button(t("🗑️ 清除", "🗑️ Clear"), key=f"{key_prefix}_clear_key", use_container_width=True):
                    _clear_api_key(provider_name)
                    st.session_state.pop(apikey_session_key, None)
                    st.session_state.pop(last_provider_key, None)
                    st.rerun()
        else:
            st.caption(t("💡 编译成功后将自动保存 Key 到本机。", "💡 Key will be saved locally after a successful compile."))

    return provider_name, model, api_key


# ══════════════════════════════════════════════════════════════════════════════
# Tab A — 自动切割（ScriptCompiler）
# ══════════════════════════════════════════════════════════════════════════════

def render_tab_auto() -> None:
    st.markdown(t("#### 🤖 自动切割 — AI 分镜编译器", "#### 🤖 Auto Split — AI Storyboard Compiler"))
    st.caption(t(
        "将原始剧本文本传入 LLM，自动解析为结构化分镜 JSON。\n"
        "使用 Mock 模式可在无 API Key 的情况下测试完整流程。",
        "Feed raw script text to LLM and auto-parse into structured storyboard JSON.\n"
        "Use Mock mode to test the full pipeline without an API Key.",
    ))

    title = st.text_input(
        t("项目标题", "Project Title"),
        value=t("我的短剧项目", "My Short Video Project"),
        placeholder=t("为项目取一个名称", "Give this project a name"),
        key="auto_title",
    )

    provider_name, model, api_key = _render_provider_selector("auto")
    sdk_ok = _sdk_check(provider_name)

    script_text = st.text_area(
        t("剧本内容（粘贴原始中文剧本）", "Script Content (paste raw script)"),
        height=240,
        key="auto_script",
        placeholder=(
            "林晓走进咖啡馆，环顾四周，拨了拨头发。\n"
            "她坐下来，掏出手机，发现了一条陌生消息。\n"
            "林晓（皱眉）：这是谁发的？\n"
            "角落里，陈明放下咖啡杯，缓缓站起来。\n"
            "陈明（微笑）：是我，好久不见。"
        ),
    )

    if st.button(
        t("🚀 开始编译", "🚀 Start Compiling"),
        type="primary",
        use_container_width=True,
        key="auto_compile_btn",
        disabled=not sdk_ok,
    ):
        if not script_text.strip():
            st.error(t("请先输入剧本内容。", "Please enter script content first."), icon="⚠️")
            return
        if not title.strip():
            st.error(t("请填写项目标题。", "Please fill in the project title."), icon="⚠️")
            return

        with st.spinner(t("正在调用 LLM 编译分镜…", "Calling LLM to compile storyboard…")):
            try:
                provider = _provider_from_selection(provider_name, model, api_key)
                compiler = ScriptCompiler(llm_provider=provider, title=title.strip())
                project = compiler.compile(script_text)
                _save_and_init_dirs(project)
                # 编译成功后自动保存 API Key
                if api_key.strip() and provider_name not in {"Mock（无需 API Key，用于测试）"}:
                    _save_api_key(provider_name, api_key.strip())
                for key in list(st.session_state.keys()):
                    del st.session_state[key]
            except (ValueError, ImportError, Exception) as exc:
                st.error(t(f"编译失败：{exc}", f"Compilation failed: {exc}"), icon="❌")
                return

        st.success(
            t(
                f"✅ 项目已创建：**{project.title}**  \n"
                f"共 {len(project.scenes)} 个场景，{project.total_shots} 个分镜  \n"
                f"已写入 `draft_storyboard.json`",
                f"✅ Project created: **{project.title}**  \n"
                f"{len(project.scenes)} scenes, {project.total_shots} shots  \n"
                f"Written to `draft_storyboard.json`",
            ),
            icon="🎬",
        )
        st.balloons()
        _render_project_preview(project)


# ══════════════════════════════════════════════════════════════════════════════
# Tab B — 粘贴导入（ImportNormalizer）
# ══════════════════════════════════════════════════════════════════════════════

_FORMAT_LABELS = {
    ImportFormat.JSON_DICT:     t("📋 JSON 格式（含 scenes/shots 键）", "📋 JSON (scenes/shots keys)"),
    ImportFormat.NUMBERED_LIST: t("🔢 编号列表（1. 原文 | prompt | 台词）", "🔢 Numbered list (1. text | prompt | dialogue)"),
    ImportFormat.PLAIN_TEXT:    t("📝 纯文本 / 剧本", "📝 Plain text / script"),
}

_FORMAT_EXAMPLES = {
    ImportFormat.JSON_DICT: '''\
{
  "scenes": [{
    "scene_id": "S01",
    "scene_title": "咖啡馆·白天",
    "scene_description": "现代咖啡馆，暖调光线。",
    "shots": [{
      "shot_id": "S01_SH001",
      "original_text": "林晓走进咖啡馆。",
      "visual_prompt": "A young woman enters a modern cafe...",
      "camera_movement": "push_in"
    }]
  }]
}''',
    ImportFormat.NUMBERED_LIST: '''\
1. 林晓走进咖啡馆，环顾四周 | A young woman enters a modern cafe, looking around | （无台词）
2. 林晓（皱眉）：这是谁发的？ | Close-up of woman frowning at phone | 这是谁发的？
3. 陈明缓缓站起来 | A man slowly stands up from cafe corner | （无台词）''',
    ImportFormat.PLAIN_TEXT: '''\
林晓走进咖啡馆，环顾四周，拨了拨头发。
她坐下来，掏出手机，发现了一条陌生消息。
林晓（皱眉）：这是谁发的？
角落里，陈明放下咖啡杯，缓缓站起来。''',
}


def render_tab_paste() -> None:
    st.markdown(t("#### 📋 粘贴导入 — 格式自动识别", "#### 📋 Paste Import — Auto Format Detection"))
    st.caption(t(
        "支持三种格式：标准 JSON、编号列表、纯文本剧本。  \n"
        "平台自动检测格式后标准化为 Project 对象。",
        "Supports three formats: standard JSON, numbered list, plain text.  \n"
        "Platform auto-detects format and normalizes to a Project object.",
    ))

    title = st.text_input(
        t("项目标题", "Project Title"),
        value=t("导入项目", "Imported Project"),
        key="paste_title",
        placeholder=t("为项目取一个名称", "Give this project a name"),
    )

    raw_text = st.text_area(
        t("粘贴内容（JSON / 编号列表 / 纯文本）", "Paste Content (JSON / Numbered List / Plain Text)"),
        height=280,
        key="paste_raw",
    )

    # 实时格式检测
    if raw_text.strip():
        detected = _NORMALIZER.detect_format(raw_text)
        label = _FORMAT_LABELS.get(detected, detected.value)
        st.markdown(
            f'<span style="background:#2E86C1;color:#fff;padding:2px 10px;'
            f'border-radius:12px;font-size:0.8em">'
            f'{t("自动检测：", "Auto-detected: ")}{label}</span>',
            unsafe_allow_html=True,
        )

        if detected == ImportFormat.PLAIN_TEXT:
            st.warning(
                t(
                    "纯文本模式下，平台将按换行分割每一行为独立分镜（无 LLM 解析）。  \n"
                    "如需 AI 解析，请切换到 **Tab A 自动切割**。",
                    "In plain text mode, each line becomes a separate shot (no LLM parsing).  \n"
                    "For AI parsing, switch to **Tab A Auto Split**.",
                ),
                icon="⚠️",
            )
    else:
        with st.expander(t("查看各格式示例", "View format examples"), expanded=False):
            for fmt, example in _FORMAT_EXAMPLES.items():
                st.markdown(f"**{_FORMAT_LABELS[fmt]}**")
                st.code(example, language="json" if fmt == ImportFormat.JSON_DICT else "text")
                st.markdown("")

    if st.button(
        t("📥 标准化导入", "📥 Normalize & Import"),
        type="primary",
        use_container_width=True,
        key="paste_import_btn",
    ):
        if not raw_text.strip():
            st.error(t("请先粘贴内容。", "Please paste content first."), icon="⚠️")
            return
        if not title.strip():
            st.error(t("请填写项目标题。", "Please fill in the project title."), icon="⚠️")
            return

        with st.spinner(t("正在解析导入数据…", "Parsing import data…")):
            try:
                project = _NORMALIZER.normalize(raw_text, title=title.strip())
                _save_and_init_dirs(project)
                for key in list(st.session_state.keys()):
                    del st.session_state[key]
            except Exception as exc:
                st.error(t(f"导入失败：{exc}", f"Import failed: {exc}"), icon="❌")
                return

        st.success(
            t(
                f"✅ 导入成功：**{project.title}**  \n"
                f"共 {len(project.scenes)} 个场景，{project.total_shots} 个分镜  \n"
                f"已写入 `draft_storyboard.json`",
                f"✅ Import successful: **{project.title}**  \n"
                f"{len(project.scenes)} scenes, {project.total_shots} shots  \n"
                f"Written to `draft_storyboard.json`",
            ),
            icon="📋",
        )
        _render_project_preview(project)


# ══════════════════════════════════════════════════════════════════════════════
# 通用：导入后预览
# ══════════════════════════════════════════════════════════════════════════════

def _render_project_preview(project: Project) -> None:
    st.divider()
    st.markdown(t("#### 📊 导入预览", "#### 📊 Import Preview"))

    col_info, col_shots = st.columns([1, 2])
    with col_info:
        st.markdown(f"**{t('标题', 'Title')}**：{project.title}")
        st.markdown(f"**{t('场景数', 'Scenes')}**：{len(project.scenes)}")
        st.markdown(f"**{t('分镜数', 'Shots')}**：{project.total_shots}")
        st.markdown(f"**{t('项目 ID', 'Project ID')}**：`{project.project_id[:16]}…`")

    with col_shots:
        for scene in project.scenes:
            st.markdown(
                f"**{scene.scene_id}** · {scene.scene_title} "
                f"（{len(scene.shots)} {t('个分镜', 'shots')}）"
            )
            for shot in scene.shots[:3]:
                text = shot.original_text
                preview = f"{text[:50]}…" if len(text) > 50 else text
                st.caption(f"  [{shot.shot_id}] {preview}")
            if len(scene.shots) > 3:
                st.caption(f"  … {t('共', 'total')} {len(scene.shots)} {t('个分镜', 'shots')}")

    st.info(
        t(
            "项目已就绪，请前往 **Step 2 分镜审核** 审查生成的 Prompt。",
            "Project ready. Go to **Step 2 Shot Review** to review generated prompts.",
        ),
        icon="👉",
    )


# ══════════════════════════════════════════════════════════════════════════════
# 现有项目面板
# ══════════════════════════════════════════════════════════════════════════════

def render_existing_project_panel() -> None:
    try:
        project = _MANAGER.load(_REGISTRY.get_active_path())
    except FileNotFoundError:
        return

    with st.sidebar:
        st.markdown("---")
        st.subheader(t("📁 当前项目", "📁 Current Project"))
        st.markdown(f"**{project.title}**")
        st.markdown(
            f"{len(project.scenes)} {t('场景', 'scenes')} · "
            f"{project.total_shots} {t('分镜', 'shots')}"
        )
        st.caption(
            f"{t('更新于', 'Updated')} {project.updated_at.strftime('%Y-%m-%d %H:%M')} UTC"
        )
        if st.button(
            t("🗑️ 清除当前项目（重新导入）", "🗑️ Clear Project (re-import)"),
            use_container_width=True,
        ):
            active_path = _REGISTRY.get_active_path()
            if active_path.exists():
                active_path.unlink()
            if CHECKPOINT_PATH.exists():
                CHECKPOINT_PATH.unlink()
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 主入口
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    with st.sidebar:
        render_lang_toggle()

    st.title(t("📥 Step 1：剧本导入 & 分镜切割", "📥 Step 1: Script Import & Shot Splitting"))
    st.markdown(t(
        "将剧本编译为结构化分镜 JSON，作为后续所有步骤的数据基础。  \n"
        "支持 **AI 自动切割**（需 LLM API）和 **手动格式粘贴**（无需 API）两种模式。",
        "Compile your script into structured storyboard JSON as the data foundation for all subsequent steps.  \n"
        "Supports **AI auto-splitting** (requires LLM API) and **manual paste import** (no API needed).",
    ))
    st.divider()

    render_existing_project_panel()

    tab_auto, tab_paste = st.tabs([
        t("🤖 Tab A — AI 自动切割", "🤖 Tab A — AI Auto Split"),
        t("📋 Tab B — 粘贴导入", "📋 Tab B — Paste Import"),
    ])
    with tab_auto:
        render_tab_auto()
    with tab_paste:
        render_tab_paste()


if __name__ == "__main__":
    main()
