"""
pages/4_Grid_Storyboard.py — Step 4：网格分镜生成 & 自动切割

功能：
1. 批次配置：每批格数输入 → 生成 GridBatch 提示词
2. 每批卡片：
   - Gemini / MJ 提示词复制
   - 槽位预览表
   - 状态徽章
   - 格图上传 + 一键切割
   - 切割后缩略图展示
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from checkpoint.checkpoint_manager import CheckpointManager
from grid.batch_builder import BatchBuilder
from grid.grid_slicer import GridDimensionError, GridSlicer
from i18n import render_lang_toggle, t
from models.grid_batch import GridBatch
from models.project import Project
from project_registry import ProjectRegistry

CHECKPOINT_PATH = ROOT / "draft_storyboard.json"
_MANAGER = CheckpointManager()
_SLICER = GridSlicer()
_REGISTRY = ProjectRegistry(ROOT)


# ══════════════════════════════════════════════════════════════════════════════
# Session helpers
# ══════════════════════════════════════════════════════════════════════════════

def _load_project() -> Optional[Project]:
    try:
        return _MANAGER.load(_REGISTRY.get_active_path())
    except FileNotFoundError:
        return None


def _save_project(project: Project) -> None:
    _MANAGER.export(project, _REGISTRY.get_active_path())


def _init_session() -> Optional[Project]:
    if "project" not in st.session_state:
        p = _load_project()
        if p is None:
            return None
        st.session_state["project"] = p
    return st.session_state["project"]


# ══════════════════════════════════════════════════════════════════════════════
# 批次状态徽章
# ══════════════════════════════════════════════════════════════════════════════

def _batch_badge(batch: GridBatch) -> str:
    if batch.sliced:
        n = len(batch.shot_ids)
        return (
            f'<span style="background:#00B86B;color:#fff;padding:2px 10px;'
            f'border-radius:12px;font-size:0.75em">'
            f'✅ {n} {t("格已切割", "panels sliced")}</span>'
        )
    if batch.source_grid_image:
        return (
            f'<span style="background:#F0A500;color:#fff;padding:2px 10px;'
            f'border-radius:12px;font-size:0.75em">'
            f'⏳ {t("已上传·待切割", "Uploaded · Pending Slice")}</span>'
        )
    return (
        f'<span style="background:#888;color:#fff;padding:2px 10px;'
        f'border-radius:12px;font-size:0.75em">'
        f'📤 {t("待上传格图", "Upload Grid Image")}</span>'
    )


# ══════════════════════════════════════════════════════════════════════════════
# 批次卡片渲染
# ══════════════════════════════════════════════════════════════════════════════

def _render_batch_card(batch: GridBatch, project: Project) -> None:
    col_title, col_badge = st.columns([4, 2])
    with col_title:
        st.markdown(
            f"#### Batch {batch.batch_index} "
            f"（{batch.grid_cols}×{batch.grid_rows}，{len(batch.shot_ids)} {t('格', 'panels')}）"
        )
    with col_badge:
        st.markdown(_batch_badge(batch), unsafe_allow_html=True)

    # ── 提示词区 ──────────────────────────────────────────────────────────────
    tab_gemini, tab_mj, tab_slots = st.tabs([
        t("🌐 Gemini 提示词", "🌐 Gemini Prompt"),
        t("✨ Midjourney / SD 提示词", "✨ Midjourney / SD Prompt"),
        t("📋 槽位预览", "📋 Slot Preview"),
    ])

    with tab_gemini:
        st.caption(t(
            "直接粘贴到 Gemini 对话框，点击右上角图标复制全文：",
            "Paste directly into Gemini chat. Click the copy icon at top-right:",
        ))
        st.code(batch.prompt_package, language=None)

    with tab_mj:
        st.caption(t(
            "逗号 tag 风格，适用于 Midjourney / Stable Diffusion：",
            "Comma tag style, compatible with Midjourney / Stable Diffusion:",
        ))
        st.code(batch.prompt_package_mj, language=None)

    with tab_slots:
        st.caption(t(
            "每格对应的分镜编号（阅读顺序：左→右 上→下）",
            "Shot ID per panel (reading order: left→right, top→bottom)",
        ))
        cols_per_row = min(batch.grid_cols, 4)
        grid_cols = st.columns(cols_per_row)
        for slot_idx, shot_id in enumerate(batch.shot_ids):
            col_idx = slot_idx % cols_per_row
            with grid_cols[col_idx]:
                st.markdown(
                    f'<div style="border:1px solid #444;border-radius:4px;'
                    f'padding:4px 8px;text-align:center;margin:2px;">'
                    f'<b>{slot_idx + 1}</b><br/>'
                    f'<code style="font-size:0.75em">{shot_id}</code>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    st.divider()

    # ── 格图上传 & 切割区 ─────────────────────────────────────────────────────
    st.markdown(t("##### 上传格图并切割", "##### Upload Grid Image & Slice"))

    grids_dir = ROOT / "assets" / project.project_id / "grids"

    # 已切割：展示缩略图
    if batch.sliced:
        _render_sliced_thumbnails(batch, project)
        if st.button(
            t("🔄 重新上传并切割", "🔄 Re-upload & Re-slice"),
            key=f"rebatch_{batch.batch_index}",
        ):
            batch.sliced = False
            batch.source_grid_image = None
            batch.sliced_at = None
            _save_project(project)
            st.rerun()
        return

    # 未切割：上传格图
    uploaded = st.file_uploader(
        t(
            f"上传 Batch {batch.batch_index} 格图（JPG/PNG）",
            f"Upload Batch {batch.batch_index} grid image (JPG/PNG)",
        ),
        type=["jpg", "jpeg", "png"],
        key=f"grid_upload_{batch.batch_index}",
    )

    force_resize = st.checkbox(
        t(
            "强制 resize（图像边缘有余白时自动裁剪对齐）",
            "Force resize (auto-crop edge padding for alignment)",
        ),
        key=f"force_resize_{batch.batch_index}",
    )

    if uploaded is not None:
        st.caption(f"{t('已选择', 'Selected')}：`{uploaded.name}`（{uploaded.size / 1024:.1f} KB）")

        if st.button(
            t(f"✂️ 切割 Batch {batch.batch_index} 格图", f"✂️ Slice Batch {batch.batch_index}"),
            key=f"slice_btn_{batch.batch_index}",
            type="primary",
            use_container_width=True,
        ):
            grids_dir.mkdir(parents=True, exist_ok=True)
            grid_path = grids_dir / f"batch_{batch.batch_index:02d}_grid.jpg"
            grid_path.write_bytes(uploaded.getvalue())

            out_dir = grids_dir / f"batch_{batch.batch_index:02d}"
            try:
                paths = _SLICER.slice_grid(
                    grid_path, batch, out_dir, force_resize=force_resize
                )
                shot_map = {
                    shot.shot_id: shot
                    for scene in project.scenes
                    for shot in scene.shots
                }
                for slot_idx, (path, shot_id) in enumerate(zip(paths, batch.shot_ids)):
                    if shot_id in shot_map:
                        rel = path.relative_to(ROOT).as_posix()
                        shot_map[shot_id].storyboard_panel_path = rel

                batch.source_grid_image = grid_path.relative_to(ROOT).as_posix()
                batch.sliced = True
                batch.sliced_at = datetime.now(timezone.utc)
                _save_project(project)
                st.toast(t(
                    f"Batch {batch.batch_index} 切割完成：{len(paths)} 格",
                    f"Batch {batch.batch_index} sliced: {len(paths)} panels",
                ))
                st.rerun()

            except GridDimensionError as e:
                st.error(
                    t(
                        f"**图像尺寸不兼容**\n\n{e}\n\n请勾选「强制 resize」后重试。",
                        f"**Incompatible image dimensions**\n\n{e}\n\nCheck 'Force resize' and retry.",
                    ),
                    icon="❌",
                )


def _render_sliced_thumbnails(batch: GridBatch, project: Project) -> None:
    ts = batch.sliced_at.strftime('%Y-%m-%d %H:%M') if batch.sliced_at else ""
    st.success(
        t(
            f"Batch {batch.batch_index} 已切割（{ts}）",
            f"Batch {batch.batch_index} sliced ({ts})",
        ),
        icon="✅",
    )
    shot_map = {
        shot.shot_id: shot
        for scene in project.scenes
        for shot in scene.shots
    }
    cols_per_row = min(batch.grid_cols, 4)
    col_widgets = st.columns(cols_per_row)
    for slot_idx, shot_id in enumerate(batch.shot_ids):
        col_idx = slot_idx % cols_per_row
        with col_widgets[col_idx]:
            shot = shot_map.get(shot_id)
            if shot and shot.storyboard_panel_path:
                panel_path = ROOT / shot.storyboard_panel_path
                if panel_path.exists():
                    st.image(str(panel_path), use_container_width=True)
                else:
                    st.caption(t("（图片未找到）", "(image not found)"))
            else:
                st.caption(t("（未关联）", "(not linked)"))
            st.caption(f"`{shot_id}`")


# ══════════════════════════════════════════════════════════════════════════════
# 主渲染
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    with st.sidebar:
        render_lang_toggle()

    st.title(t("🎞️ Step 4：网格分镜生成 & 自动切割", "🎞️ Step 4: Grid Storyboard & Auto-Slice"))
    st.markdown(t(
        "平台生成分批提示词 → 你在 Gemini 生成格图 → 上传后一键切割为单格分镜图",
        "Platform generates batch prompts → you generate grid images in Gemini → upload & auto-slice into individual panels",
    ))
    st.divider()

    project = _init_session()
    if project is None:
        st.error(
            t(
                "未找到 `draft_storyboard.json`，请先完成 Step 1 剧本导入。",
                "No `draft_storyboard.json` found. Please complete Step 1 Script Import first.",
            ),
            icon="⚠️",
        )
        return

    # ── 批次配置区 ────────────────────────────────────────────────────────────
    with st.container(border=True):
        st.markdown(t("#### ⚙️ 批次配置", "#### ⚙️ Batch Configuration"))
        col_size, col_btn = st.columns([2, 3])
        with col_size:
            batch_size = st.number_input(
                t("每批格数", "Panels per batch"),
                min_value=1,
                max_value=16,
                value=4,
                step=1,
                help=t(
                    "推荐 4（2×2 或 1×4），Gemini 单次最多稳定生成 6-8 格。",
                    "Recommended: 4 (2×2 or 1×4). Gemini reliably generates 6-8 panels per request.",
                ),
            )
        with col_btn:
            if st.button(
                t("🔄 重新生成批次提示词", "🔄 Regenerate Batch Prompts"),
                type="primary",
                use_container_width=True,
                help=t(
                    "将按当前「每批格数」重新分组所有分镜。",
                    "Regroup all shots according to current panels-per-batch setting.",
                ),
            ):
                bb = BatchBuilder(batch_size=int(batch_size))
                bb.build_batches(project)
                _save_project(project)
                del st.session_state["project"]
                st.rerun()

    # 若尚无批次，自动生成一次
    if not project.grid_batches:
        with st.spinner(t("正在生成批次提示词…", "Generating batch prompts…")):
            bb = BatchBuilder(batch_size=int(batch_size))
            bb.build_batches(project)
            _save_project(project)
        st.rerun()

    st.markdown(
        t(
            f"共 **{len(project.grid_batches)}** 个批次，**{project.total_shots}** 个分镜",
            f"**{len(project.grid_batches)}** batches, **{project.total_shots}** shots total",
        )
    )
    st.divider()

    # ── 批次卡片 ──────────────────────────────────────────────────────────────
    for batch in project.grid_batches:
        with st.container(border=True):
            _render_batch_card(batch, project)


if __name__ == "__main__":
    main()
