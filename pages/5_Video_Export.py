"""
pages/5_Video_Export.py — Step 5-6：视频素材整理 & 组装清单

功能：
1. 展示所有 APPROVED 分镜及其分镜图 + 视频 Prompt
2. 批量查看当前上传的资产状态（轨道模式 / 文件大小）
3. 一键生成 assembly_manifest.json
4. 预览 / 下载生成的清单 JSON
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from assembly.assembler import Assembler
from checkpoint.checkpoint_manager import CheckpointManager
from i18n import render_lang_toggle, t
from models.enums import ApprovalStatus
from models.project import Project
from models.shot import Shot
from project_registry import ProjectRegistry

CHECKPOINT_PATH = ROOT / "draft_storyboard.json"
MANIFEST_PATH = ROOT / "assembly_manifest.json"
_MANAGER = CheckpointManager()
_ASSEMBLER = Assembler()
_REGISTRY = ProjectRegistry(ROOT)


def _load_project() -> Optional[Project]:
    try:
        return _MANAGER.load(_REGISTRY.get_active_path())
    except FileNotFoundError:
        return None


# ══════════════════════════════════════════════════════════════════════════════
# 资产状态徽章
# ══════════════════════════════════════════════════════════════════════════════

def _asset_badge(shot: Shot) -> str:
    if shot.asset_track_mode == "unified":
        return (
            f'<span style="background:#8E44AD;color:#fff;padding:2px 8px;'
            f'border-radius:10px;font-size:0.75em">'
            f'🌟 {t("混合轨道", "Unified Track")}</span>'
        )
    if shot.asset_track_mode == "split":
        has_vid = any("_video" in v or v.endswith(".mp4") for v in shot.asset_variants if "_unified" not in v)
        has_aud = any("_audio" in v or v.endswith(".mp3") for v in shot.asset_variants)
        parts = (["🎥"] if has_vid else []) + (["🔊"] if has_aud else [])
        label = " + ".join(parts) if parts else t("分离（空）", "Split (empty)")
        return (
            f'<span style="background:#2E86C1;color:#fff;padding:2px 8px;'
            f'border-radius:10px;font-size:0.75em">📂 {label}</span>'
        )
    return (
        f'<span style="background:#888;color:#fff;padding:2px 8px;'
        f'border-radius:10px;font-size:0.75em">'
        f'📭 {t("无资产", "No Assets")}</span>'
    )


# ══════════════════════════════════════════════════════════════════════════════
# APPROVED 分镜概览
# ══════════════════════════════════════════════════════════════════════════════

def render_approved_shots(project: Project) -> None:
    approved_shots = [
        (scene, shot)
        for scene in project.scenes
        for shot in scene.shots
        if shot.approval_status == ApprovalStatus.APPROVED
    ]

    if not approved_shots:
        st.warning(
            t(
                "当前没有状态为 **Approved** 的分镜。  \n"
                "请前往 **Step 2 分镜审核** 审批分镜后再生成组装清单。",
                "No shots with **Approved** status found.  \n"
                "Go to **Step 2 Shot Review** to approve shots before generating the manifest.",
            ),
            icon="⚠️",
        )
        return

    st.markdown(
        t(
            f"共 **{len(approved_shots)}** 个 Approved 分镜将进入组装清单：",
            f"**{len(approved_shots)}** approved shot(s) will be included in the manifest:",
        )
    )

    for scene, shot in approved_shots:
        col_panel, col_info, col_badge = st.columns([1, 4, 2])

        with col_panel:
            if shot.storyboard_panel_path:
                panel_path = ROOT / shot.storyboard_panel_path
                if panel_path.exists():
                    st.image(str(panel_path), use_container_width=True)
                else:
                    st.caption(t("（图片未找到）", "(image not found)"))
            else:
                st.caption(t("（无分镜图）", "(no panel image)"))

        with col_info:
            st.markdown(f"**[{shot.shot_id}]** · `{scene.scene_id}`")
            st.caption(shot.original_text[:80] + ("…" if len(shot.original_text) > 80 else ""))
            if shot.tts_dialogue:
                st.caption(f"🔊 TTS：{shot.tts_dialogue[:60]}")

        with col_badge:
            st.markdown(_asset_badge(shot), unsafe_allow_html=True)
            for v in shot.asset_variants:
                p = ROOT / v
                if p.exists():
                    size_kb = p.stat().st_size / 1024
                    st.caption(f"`{p.name}` {size_kb:.0f} KB")

        st.divider()


# ══════════════════════════════════════════════════════════════════════════════
# 清单生成区
# ══════════════════════════════════════════════════════════════════════════════

def render_manifest_panel(project: Project) -> None:
    st.subheader(t("📋 组装清单生成", "📋 Generate Assembly Manifest"))

    approved_n = sum(
        1 for scene in project.scenes
        for shot in scene.shots
        if shot.approval_status == ApprovalStatus.APPROVED
    )
    total_n = project.total_shots

    col_stat, col_btn = st.columns([3, 2])
    with col_stat:
        st.markdown(
            t(
                f"**{approved_n}** / {total_n} 个分镜已通过审核  \n"
                f"输出路径：`assembly_manifest.json`",
                f"**{approved_n}** / {total_n} shots approved  \n"
                f"Output: `assembly_manifest.json`",
            )
        )
        if MANIFEST_PATH.exists():
            mtime = MANIFEST_PATH.stat().st_mtime
            from datetime import datetime
            mtime_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            st.caption(t(f"上次生成：{mtime_str}", f"Last generated: {mtime_str}"))

    with col_btn:
        if st.button(
            t("🚀 生成组装清单", "🚀 Generate Manifest"),
            type="primary",
            use_container_width=True,
            disabled=(approved_n == 0),
        ):
            manifest = _ASSEMBLER.export(project, MANIFEST_PATH)
            st.success(
                t(
                    f"✅ 清单已生成：**{manifest['approved_shots']}** 个分镜  \n"
                    f"已写入 `assembly_manifest.json`",
                    f"✅ Manifest generated: **{manifest['approved_shots']}** shots  \n"
                    f"Written to `assembly_manifest.json`",
                ),
                icon="📋",
            )
            st.rerun()

    # 预览已有清单
    if MANIFEST_PATH.exists():
        st.divider()
        with st.expander(t("📄 查看 assembly_manifest.json", "📄 View assembly_manifest.json"), expanded=False):
            manifest_text = MANIFEST_PATH.read_text(encoding="utf-8")
            st.code(manifest_text, language="json")
            st.download_button(
                label=t("⬇️ 下载 assembly_manifest.json", "⬇️ Download assembly_manifest.json"),
                data=manifest_text,
                file_name="assembly_manifest.json",
                mime="application/json",
                use_container_width=True,
            )


# ══════════════════════════════════════════════════════════════════════════════
# 侧边栏
# ══════════════════════════════════════════════════════════════════════════════

def render_sidebar(project: Project) -> None:
    with st.sidebar:
        render_lang_toggle()
        st.title("🎬 AI 短剧 Copilot")
        st.caption(t("Step 5-6 · 视频素材 & 组装清单", "Step 5-6 · Video Assets & Manifest"))
        st.divider()

        st.markdown(f"**{t('项目', 'Project')}**：{project.title}")
        st.markdown(f"**{t('总分镜数', 'Total Shots')}**：{project.total_shots}")

        counts = {s: 0 for s in ApprovalStatus}
        for scene in project.scenes:
            for shot in scene.shots:
                counts[shot.approval_status] += 1

        total = project.total_shots
        approved_n = counts[ApprovalStatus.APPROVED]

        st.progress(
            approved_n / total if total else 0,
            text=t(f"已通过 {approved_n}/{total}", f"Approved {approved_n}/{total}"),
        )

        st.divider()
        st.subheader(t("📦 资产完整度", "📦 Asset Completeness"))
        has_asset_n = sum(
            1 for scene in project.scenes
            for shot in scene.shots
            if shot.approval_status == ApprovalStatus.APPROVED
            and shot.asset_variants
        )
        st.markdown(
            t(
                f"已上传资产：**{has_asset_n}** / **{approved_n}** 个 Approved 分镜",
                f"Assets uploaded: **{has_asset_n}** / **{approved_n}** approved shots",
            )
        )
        if approved_n > 0:
            st.progress(has_asset_n / approved_n)

        st.divider()
        if st.button(t("🔄 刷新数据", "🔄 Refresh"), use_container_width=True):
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 主入口
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    st.title(t("🎬 Step 5-6：视频素材整理 & 组装清单", "🎬 Step 5-6: Video Assets & Assembly Manifest"))
    st.markdown(t(
        "查看所有通过审核的分镜及其资产状态，一键生成组装清单 JSON。  \n"
        "上传视频素材请前往 **Step 2 分镜审核** 中各分镜卡片的「资产收容区」。",
        "View all approved shots and their asset status, generate assembly manifest JSON with one click.  \n"
        "To upload video assets, go to **Step 2 Shot Review** → each shot card's asset zone.",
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

    render_sidebar(project)
    render_manifest_panel(project)
    st.divider()
    st.subheader(t("✅ Approved 分镜清单", "✅ Approved Shot List"))
    render_approved_shots(project)


if __name__ == "__main__":
    main()
