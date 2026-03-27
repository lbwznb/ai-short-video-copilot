"""
Home.py — AI 短剧 Copilot · 导航入口 & 仪表盘

Streamlit 多页面应用入口（使用 st.navigation 自定义页面标签）。
运行方式：
    cd d:/ai短剧
    streamlit run Home.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from i18n import render_lang_toggle, t
from models.enums import ApprovalStatus
from models.project import Project
from project_registry import ProjectRegistry

_REGISTRY = ProjectRegistry(ROOT)


# ══════════════════════════════════════════════════════════════════════════════
# Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _status_color(status: ApprovalStatus) -> str:
    return {
        ApprovalStatus.PENDING_REVIEW: "#F0A500",
        ApprovalStatus.APPROVED:       "#00B86B",
        ApprovalStatus.REJECTED:       "#E03E3E",
        ApprovalStatus.NEEDS_REVISION: "#2E86C1",
    }[status]


def _approval_counts(project: Project) -> dict[ApprovalStatus, int]:
    counts: dict[ApprovalStatus, int] = {s: 0 for s in ApprovalStatus}
    for scene in project.scenes:
        for shot in scene.shots:
            counts[shot.approval_status] += 1
    return counts


# ══════════════════════════════════════════════════════════════════════════════
# 单个项目卡片
# ══════════════════════════════════════════════════════════════════════════════

def _render_project_card(project: Project, is_active: bool) -> None:
    import subprocess

    counts = _approval_counts(project)
    total = project.total_shots
    approved_n = counts[ApprovalStatus.APPROVED]
    pct = approved_n / total if total else 0

    grid_sliced = sum(1 for b in project.grid_batches if b.sliced) if project.grid_batches else 0
    grid_total = len(project.grid_batches) if project.grid_batches else 0

    with st.container(border=True):
        # 激活徽章（仅激活项目显示）
        if is_active:
            st.markdown(
                f'<span style="background:#00B86B;color:#fff;padding:1px 8px;'
                f'border-radius:10px;font-size:0.72em;font-weight:700">'
                f'{t("● 激活中", "● Active")}</span>',
                unsafe_allow_html=True,
            )

        # 标题行
        st.markdown(f'<b style="font-size:1.05em">{project.title}</b>', unsafe_allow_html=True)
        st.caption(
            f"ID: `{project.project_id[:12]}…`　"
            f"{t('更新', 'Updated')}: {project.updated_at.strftime('%Y-%m-%d %H:%M')} UTC"
        )

        # 进度条
        st.progress(
            pct,
            text=(
                t(f"分镜审核 {approved_n}/{total}", f"Review {approved_n}/{total}")
                if total else t("无分镜", "No shots")
            ),
        )

        # 统计标签行
        col_s, col_b, col_a = st.columns(3)
        with col_s:
            st.markdown(
                f'<div style="text-align:center;background:#1e1e2e;border-radius:6px;padding:6px">'
                f'<div style="font-size:1.4em;font-weight:700">{total}</div>'
                f'<div style="font-size:0.75em;color:#aaa">{t("分镜", "Shots")}</div></div>',
                unsafe_allow_html=True,
            )
        with col_b:
            st.markdown(
                f'<div style="text-align:center;background:#1e1e2e;border-radius:6px;padding:6px">'
                f'<div style="font-size:1.4em;font-weight:700">{len(project.scenes)}</div>'
                f'<div style="font-size:0.75em;color:#aaa">{t("场景", "Scenes")}</div></div>',
                unsafe_allow_html=True,
            )
        with col_a:
            grid_txt = f"{grid_sliced}/{grid_total}" if grid_total else "—"
            st.markdown(
                f'<div style="text-align:center;background:#1e1e2e;border-radius:6px;padding:6px">'
                f'<div style="font-size:1.4em;font-weight:700">{grid_txt}</div>'
                f'<div style="font-size:0.75em;color:#aaa">{t("批次已切", "Batches Sliced")}</div></div>',
                unsafe_allow_html=True,
            )

        # 操作按钮行
        btn_cols = st.columns([2, 1, 1])
        with btn_cols[0]:
            if not is_active:
                if st.button(
                    t("🔀 切换到此项目", "🔀 Switch"),
                    key=f"switch_{project.project_id}",
                    use_container_width=True,
                    type="primary",
                ):
                    _REGISTRY.set_active(project.project_id)
                    st.toast(t(f"✅ 已切换到：{project.title}", f"✅ Switched to: {project.title}"))
                    st.rerun()
            else:
                st.markdown(
                    f'<div style="padding:6px 0;color:#00B86B;font-size:0.88em;text-align:center">'
                    f'{t("当前工作项目", "Current active project")}</div>',
                    unsafe_allow_html=True,
                )

        with btn_cols[1]:
            assets_dir = ROOT / "assets" / project.project_id
            folder = assets_dir if assets_dir.exists() else ROOT / "projects"
            if st.button(
                t("📂 文件夹", "📂 Folder"),
                key=f"folder_{project.project_id}",
                use_container_width=True,
                help=t("在资源管理器中打开项目文件夹", "Open project folder in Explorer"),
            ):
                subprocess.Popen(["explorer", str(folder)])

        with btn_cols[2]:
            if st.button(
                t("🗑️ 删除", "🗑️ Delete"),
                key=f"del_{project.project_id}",
                use_container_width=True,
            ):
                st.session_state[f"confirm_delete_{project.project_id}"] = True
                st.rerun()

        # 删除确认
        if st.session_state.get(f"confirm_delete_{project.project_id}"):
            st.warning(
                t(
                    f"⚠️ 确认删除「{project.title}」？此操作不可撤销。",
                    f"⚠️ Delete '{project.title}'? This cannot be undone.",
                )
            )
            c1, c2 = st.columns(2)
            with c1:
                if st.button(
                    t("✅ 确认删除", "✅ Confirm Delete"),
                    key=f"confirm_del_yes_{project.project_id}",
                    type="primary",
                    use_container_width=True,
                ):
                    _REGISTRY.delete_project(project.project_id)
                    del st.session_state[f"confirm_delete_{project.project_id}"]
                    st.toast(t(f"🗑️ 已删除：{project.title}", f"🗑️ Deleted: {project.title}"))
                    st.rerun()
            with c2:
                if st.button(
                    t("取消", "Cancel"),
                    key=f"confirm_del_no_{project.project_id}",
                    use_container_width=True,
                ):
                    del st.session_state[f"confirm_delete_{project.project_id}"]
                    st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# 仪表盘主体
# ══════════════════════════════════════════════════════════════════════════════

def _home_dashboard() -> None:
    """仪表盘页面内容（由 st.navigation 调用）。"""
    with st.sidebar:
        render_lang_toggle()

    st.title("🎬 AI 短剧 Copilot")
    st.markdown(t(
        "**Human-in-the-loop 短视频全流程编排平台**",
        "**Human-in-the-loop Short Video Production Platform**",
    ))
    st.divider()

    # 自动迁移遗留检查点
    migrated_id = _REGISTRY.migrate_legacy()
    if migrated_id:
        st.toast(t("📂 已将遗留 draft_storyboard.json 迁移到项目库。", "📂 Migrated legacy draft_storyboard.json to project library."))

    # ── 工作流步骤卡片 ────────────────────────────────────────────────────────
    st.subheader(t("📍 制作流程", "📍 Workflow"))

    steps = [
        ("1", t("剧本导入", "Script Import"),
         t("将剧本/章节切割为分镜表", "Split script into storyboard shots"), "📥"),
        ("2", t("分镜审核", "Shot Review"),
         t("审查 AI 生成的 Prompt，修改并审批", "Review AI prompts, edit & approve"), "✍️"),
        ("3", t("参考图管理", "Reference Images"),
         t("提取角色名，生成参考图提示词", "Extract characters, generate ref prompts"), "🖼️"),
        ("4", t("网格分镜", "Grid Storyboard"),
         t("生成格图提示词，上传后自动切割", "Generate grid prompts, auto-slice on upload"), "🎞️"),
        ("5", t("视频素材整理", "Video Assembly"),
         t("上传视频片段，生成组装清单", "Upload clips, generate assembly manifest"), "🎬"),
    ]

    cols = st.columns(len(steps))
    for col, (num, title, desc, icon) in zip(cols, steps):
        with col:
            st.markdown(
                f'<div style="border:1px solid #333;border-radius:8px;'
                f'padding:16px;text-align:center;">'
                f'<div style="font-size:2em">{icon}</div>'
                f'<div style="font-weight:700;margin:4px 0">Step {num}</div>'
                f'<div style="font-weight:600;margin-bottom:4px">{title}</div>'
                f'<div style="font-size:0.82em;color:#aaa">{desc}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.divider()

    # ── 多项目管理区 ──────────────────────────────────────────────────────────
    col_title, col_refresh = st.columns([4, 1])
    with col_title:
        st.subheader(t("📁 项目库", "📁 Project Library"))
    with col_refresh:
        if st.button(t("🔄 刷新", "🔄 Refresh"), use_container_width=True):
            st.rerun()

    projects = _REGISTRY.load_all_projects()
    active_id = _REGISTRY.get_active_id()

    if not projects:
        st.info(
            t(
                "项目库为空。  \n"
                "请前往 **Step 1 · 剧本导入** 创建第一个项目。",
                "No projects yet.  \n"
                "Go to **Step 1 · Script Import** to create your first project.",
            ),
            icon="💡",
        )
    else:
        # 激活项目置顶
        active_projects = [p for p in projects if p.project_id == active_id]
        other_projects = [p for p in projects if p.project_id != active_id]
        ordered = active_projects + other_projects

        # 两列布局：每行两个项目卡片
        n = len(ordered)
        for i in range(0, n, 2):
            row_cols = st.columns(2)
            for j, col in enumerate(row_cols):
                idx = i + j
                if idx < n:
                    proj = ordered[idx]
                    with col:
                        _render_project_card(proj, proj.project_id == active_id)

    st.divider()
    st.caption(
        t(
            "💡 切换项目后，**Step 2–5** 的所有操作将自动指向新激活的项目。",
            "💡 After switching projects, all **Step 2–5** operations will use the newly activated project.",
        )
    )

    # ── 激活项目详情面板 ──────────────────────────────────────────────────────
    if projects and active_id:
        active_proj = next((p for p in projects if p.project_id == active_id), None)
        if active_proj:
            st.divider()
            st.subheader(t("📊 激活项目详情", "📊 Active Project Details"))
            _render_active_project_detail(active_proj)


def _render_active_project_detail(project: Project) -> None:
    counts = _approval_counts(project)
    total = project.total_shots
    approved_n = counts[ApprovalStatus.APPROVED]

    col_info, col_progress = st.columns([2, 3])

    with col_info:
        st.markdown(f"**{t('项目标题', 'Title')}**：{project.title}")
        st.markdown(f"**{t('项目 ID', 'Project ID')}**：`{project.project_id[:16]}…`")
        st.markdown(f"**{t('创建时间', 'Created')}**：{project.created_at.strftime('%Y-%m-%d %H:%M')} UTC")
        st.markdown(f"**{t('最后更新', 'Updated')}**：{project.updated_at.strftime('%Y-%m-%d %H:%M')} UTC")
        st.markdown(f"**{t('场景数', 'Scenes')}**：{len(project.scenes)}")
        st.markdown(f"**{t('分镜数', 'Shots')}**：{total}")
        if project.grid_batches:
            sliced_n = sum(1 for b in project.grid_batches if b.sliced)
            st.markdown(
                f"**{t('网格批次', 'Grid Batches')}**："
                f"{sliced_n}/{len(project.grid_batches)} {t('已切割', 'sliced')}"
            )

    with col_progress:
        st.progress(
            approved_n / total if total else 0,
            text=t(
                f"审核进度：{approved_n}/{total} 个分镜已通过",
                f"Review progress: {approved_n}/{total} shots approved",
            ),
        )

        status_labels: dict[ApprovalStatus, str] = {
            ApprovalStatus.PENDING_REVIEW: t("待审核", "Pending Review"),
            ApprovalStatus.APPROVED:       t("已通过", "Approved"),
            ApprovalStatus.REJECTED:       t("已拒绝", "Rejected"),
            ApprovalStatus.NEEDS_REVISION: t("需修改", "Needs Revision"),
        }
        for status in ApprovalStatus:
            c = counts[status]
            pct = c / total * 100 if total else 0
            color = _status_color(status)
            label = status_labels[status]
            st.markdown(
                f'<span style="background:{color};color:#fff;padding:2px 8px;'
                f'border-radius:10px;font-size:0.75em">{label}</span>'
                f"　**{c}** {t('个', '')}（{pct:.0f}%）",
                unsafe_allow_html=True,
            )

    st.divider()
    st.subheader(t("🗺️ 场景概览", "🗺️ Scene Overview"))
    for scene in project.scenes:
        scene_approved = sum(
            1 for shot in scene.shots
            if shot.approval_status == ApprovalStatus.APPROVED
        )
        pct = scene_approved / len(scene.shots) if scene.shots else 0
        st.markdown(
            f"**{scene.scene_id}** · {scene.scene_title} "
            f"— {scene_approved}/{len(scene.shots)} {t('通过', 'approved')}"
        )
        st.progress(pct)


# ══════════════════════════════════════════════════════════════════════════════
# 主入口
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    st.set_page_config(
        page_title="AI 短剧 Copilot",
        page_icon="🎬",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    zh = st.session_state.get("lang", "zh") == "zh"

    pages = {
        "": [
            st.Page(
                _home_dashboard,
                title="🏠 仪表盘" if zh else "🏠 Dashboard",
            ),
        ],
        ("工作流" if zh else "Workflow"): [
            st.Page(
                "pages/1_Import.py",
                title="Step 1 · 剧本导入" if zh else "Step 1 · Script Import",
                icon="📥",
            ),
            st.Page(
                "pages/2_Storyboard_Review.py",
                title="Step 2 · 分镜审核" if zh else "Step 2 · Shot Review",
                icon="✍️",
            ),
            st.Page(
                "pages/3_References.py",
                title="Step 3 · 参考图" if zh else "Step 3 · References",
                icon="🖼️",
            ),
            st.Page(
                "pages/4_Grid_Storyboard.py",
                title="Step 4 · 网格分镜" if zh else "Step 4 · Grid Storyboard",
                icon="🎞️",
            ),
            st.Page(
                "pages/5_Video_Export.py",
                title="Step 5 · 视频组装" if zh else "Step 5 · Video Export",
                icon="🎬",
            ),
        ],
    }

    pg = st.navigation(pages)
    pg.run()


if __name__ == "__main__":
    main()
