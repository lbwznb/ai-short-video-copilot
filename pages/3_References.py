"""
pages/3_References.py — Step 3：角色 & 背景参考图管理

功能：
1. 从分镜数据自动提取角色名
2. 生成 Gemini 格式的角色多视角参考图提示词
3. 生成场景背景参考图提示词
4. 支持上传参考图并存入 assets/{project_id}/refs/
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from assets_mgr.folder_manager import FolderManager
from checkpoint.checkpoint_manager import CheckpointManager
from i18n import render_lang_toggle, t
from models.project import Project
from project_registry import ProjectRegistry
from reference.ref_prompt_builder import RefPromptBuilder

CHECKPOINT_PATH = ROOT / "draft_storyboard.json"
_MANAGER = CheckpointManager()
_BUILDER = RefPromptBuilder()
_FOLDER_MGR = FolderManager()
_REGISTRY = ProjectRegistry(ROOT)


def _load_project() -> Optional[Project]:
    try:
        return _MANAGER.load(_REGISTRY.get_active_path())
    except FileNotFoundError:
        return None


def _refs_dir(project: Project) -> Path:
    return _FOLDER_MGR.refs_dir(project.project_id, ROOT)


def _save_project(project: Project) -> None:
    _MANAGER.export(project, _REGISTRY.get_active_path())


# ══════════════════════════════════════════════════════════════════════════════
# 角色参考图区
# ══════════════════════════════════════════════════════════════════════════════

def render_character_section(project: Project) -> None:
    st.subheader(t("👤 角色参考图", "👤 Character Reference Images"))
    st.caption(t(
        "从分镜 original_text 中自动提取角色名，生成多视角参考图提示词。",
        "Auto-extract character names from shot scripts and generate multi-angle reference prompts.",
    ))

    characters = _BUILDER.extract_characters(project)

    if not characters:
        st.info(
            t(
                "未在分镜文本中检测到角色名（匹配规则：2-4 汉字 + 对话符号前缀）。",
                "No character names detected in shot scripts (rule: 2-4 Chinese chars before dialogue marker).",
            ),
            icon="👤",
        )
        return

    st.markdown(
        t(
            f"检测到 **{len(characters)}** 个角色：{', '.join(f'`{n}`' for n in characters)}",
            f"Detected **{len(characters)}** character(s): {', '.join(f'`{n}`' for n in characters)}",
        )
    )
    st.divider()

    refs_dir = _refs_dir(project)
    refs_dir.mkdir(parents=True, exist_ok=True)

    for char_name, descriptors in characters.items():
        with st.expander(f"👤 {char_name}", expanded=True):
            col_prompt, col_upload = st.columns([3, 2])

            with col_prompt:
                st.markdown(t("**Gemini 参考图提示词**", "**Gemini Reference Prompt**"))
                prompt = _BUILDER.build_character_ref_prompt(char_name, descriptors)
                st.code(prompt, language=None)
                st.caption(t(
                    "复制上方提示词 → 粘贴到 Gemini → 生成多视角角色图 → 上传到右侧",
                    "Copy prompt → paste into Gemini → generate multi-angle character image → upload on the right",
                ))

            with col_upload:
                st.markdown(t("**上传参考图**", "**Upload Reference**"))
                safe_name = char_name.replace("/", "_").replace("\\", "_")
                dest_path = refs_dir / f"char_{safe_name}.jpg"

                if dest_path.exists():
                    st.image(str(dest_path), caption=t(f"{char_name} 参考图", f"{char_name} reference"), use_container_width=True)
                    existing_label = t("🔄 重新上传", "🔄 Re-upload")
                else:
                    existing_label = t("📤 上传参考图", "📤 Upload Reference")
                    st.info(t("尚未上传参考图。", "No reference image uploaded yet."), icon="🖼️")

                upload_key = f"char_upload_{safe_name}"
                uploaded = st.file_uploader(
                    existing_label,
                    type=["jpg", "jpeg", "png", "webp"],
                    key=upload_key,
                    label_visibility="collapsed",
                )
                if uploaded is not None:
                    st.caption(f"{t('已选择', 'Selected')}：`{uploaded.name}`（{uploaded.size / 1024:.1f} KB）")
                    if st.button(
                        t(f"✅ 保存 {char_name} 参考图", f"✅ Save {char_name} reference"),
                        key=f"char_save_{safe_name}",
                        use_container_width=True,
                    ):
                        dest_path.write_bytes(uploaded.getvalue())
                        rel_path = dest_path.relative_to(ROOT).as_posix()
                        if rel_path not in project.character_refs:
                            project.character_refs.append(rel_path)
                        _save_project(project)
                        st.toast(t(f"✅ {char_name} 参考图已保存", f"✅ {char_name} reference saved"))
                        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 场景背景参考图区
# ══════════════════════════════════════════════════════════════════════════════

def render_background_section(project: Project) -> None:
    st.subheader(t("🏞️ 场景背景参考图", "🏞️ Scene Background References"))
    st.caption(t(
        "为每个场景生成背景概念图提示词，上传后作为生图一致性参考。",
        "Generate background concept prompts for each scene; uploaded images serve as consistency references.",
    ))

    refs_dir = _refs_dir(project)
    refs_dir.mkdir(parents=True, exist_ok=True)

    for scene in project.scenes:
        with st.expander(f"🎭 {scene.scene_id} · {scene.scene_title}", expanded=False):
            col_prompt, col_upload = st.columns([3, 2])

            with col_prompt:
                st.markdown(t("**Gemini 背景参考图提示词**", "**Gemini Background Prompt**"))
                prompt = _BUILDER.build_background_ref_prompt(scene)
                st.code(prompt, language=None)

            with col_upload:
                st.markdown(t("**上传背景参考图**", "**Upload Background**"))
                safe_sid = scene.scene_id.replace("/", "_")
                dest_path = refs_dir / f"bg_{safe_sid}.jpg"

                if dest_path.exists():
                    st.image(str(dest_path), caption=t(f"{scene.scene_id} 背景图", f"{scene.scene_id} background"), use_container_width=True)
                else:
                    st.info(t("尚未上传背景图。", "No background image uploaded yet."), icon="🏞️")

                uploaded = st.file_uploader(
                    t("上传背景图", "Upload Background"),
                    type=["jpg", "jpeg", "png", "webp"],
                    key=f"bg_upload_{safe_sid}",
                    label_visibility="collapsed",
                )
                if uploaded is not None:
                    st.caption(f"{t('已选择', 'Selected')}：`{uploaded.name}`（{uploaded.size / 1024:.1f} KB）")
                    if st.button(
                        t(f"✅ 保存 {scene.scene_id} 背景图", f"✅ Save {scene.scene_id} background"),
                        key=f"bg_save_{safe_sid}",
                        use_container_width=True,
                    ):
                        dest_path.write_bytes(uploaded.getvalue())
                        rel_path = dest_path.relative_to(ROOT).as_posix()
                        if rel_path not in project.background_refs:
                            project.background_refs.append(rel_path)
                        _save_project(project)
                        st.toast(t(f"✅ {scene.scene_id} 背景图已保存", f"✅ {scene.scene_id} background saved"))
                        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 已上传参考图汇总
# ══════════════════════════════════════════════════════════════════════════════

def render_refs_summary(project: Project) -> None:
    char_count = len(project.character_refs)
    bg_count = len(project.background_refs)

    if char_count == 0 and bg_count == 0:
        return

    with st.sidebar:
        st.divider()
        st.subheader(t("📁 已上传参考图", "📁 Uploaded References"))
        if char_count:
            st.markdown(f"**{t('角色图', 'Character')}**：{char_count} {t('张', '')}")
        if bg_count:
            st.markdown(f"**{t('背景图', 'Background')}**：{bg_count} {t('张', '')}")


# ══════════════════════════════════════════════════════════════════════════════
# 主入口
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    with st.sidebar:
        render_lang_toggle()
        st.title("🎬 AI 短剧 Copilot")
        st.caption(t("Step 3 · 参考图管理", "Step 3 · Reference Images"))
        st.divider()

    st.title(t("🖼️ Step 3：角色 & 背景参考图", "🖼️ Step 3: Character & Background References"))
    st.markdown(t(
        "从分镜数据提取角色名 → 生成 Gemini 参考图提示词 → 上传图片存档  \n"
        "参考图将用于后续步骤中保持角色/场景一致性。",
        "Extract character names from storyboard → generate Gemini reference prompts → upload images  \n"
        "Reference images maintain character/scene consistency in subsequent steps.",
    ))
    st.divider()

    project = _load_project()
    if project is None:
        st.error(
            t(
                "未找到 `draft_storyboard.json`，请先完成 Step 1 剧本导入。",
                "No `draft_storyboard.json` found. Please complete Step 1 Script Import first.",
            ),
            icon="⚠️",
        )
        return

    render_refs_summary(project)

    with st.sidebar:
        st.markdown(f"**{t('项目', 'Project')}**：{project.title}")
        st.markdown(f"**{t('场景数', 'Scenes')}**：{len(project.scenes)}")
        st.markdown(f"**{t('分镜数', 'Shots')}**：{project.total_shots}")

    render_character_section(project)
    st.divider()
    render_background_section(project)


if __name__ == "__main__":
    main()
