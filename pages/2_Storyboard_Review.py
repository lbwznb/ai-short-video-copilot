"""
pages/2_Storyboard_Review.py — Phase 2 Human-in-the-loop 分镜审核控制台

从 app.py 迁移，功能完全保留。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from checkpoint.checkpoint_manager import CheckpointManager
from i18n import render_lang_toggle, t
from models.enums import ApprovalStatus
from models.project import Project
from models.scene import Scene
from models.shot import Shot
from project_registry import ProjectRegistry

CHECKPOINT_PATH: Path = ROOT / "draft_storyboard.json"
_MANAGER = CheckpointManager()
_REGISTRY = ProjectRegistry(ROOT)

_STATUS_COLOR: dict[ApprovalStatus, str] = {
    ApprovalStatus.PENDING_REVIEW: "#F0A500",
    ApprovalStatus.APPROVED:       "#00B86B",
    ApprovalStatus.REJECTED:       "#E03E3E",
    ApprovalStatus.NEEDS_REVISION: "#2E86C1",
}


def _status_label(status: ApprovalStatus) -> str:
    return {
        ApprovalStatus.PENDING_REVIEW: t("⏳ 待审核", "⏳ Pending Review"),
        ApprovalStatus.APPROVED:       t("✅ 已通过", "✅ Approved"),
        ApprovalStatus.REJECTED:       t("❌ 已拒绝", "❌ Rejected"),
        ApprovalStatus.NEEDS_REVISION: t("🔁 需修改", "🔁 Needs Revision"),
    }[status]


def _widget_key(shot_id: str, field: str) -> str:
    return f"__shot__{shot_id}__{field}__"


def _try_load_project() -> Optional[Project]:
    try:
        return _MANAGER.load(_REGISTRY.get_active_path())
    except FileNotFoundError:
        return None


def init_session() -> bool:
    if "project" not in st.session_state:
        project = _try_load_project()
        if project is None:
            return False
        st.session_state["project"] = project
        _seed_widget_state(project)
    return True


def _seed_widget_state(project: Project) -> None:
    for scene in project.scenes:
        for shot in scene.shots:
            sid = shot.shot_id
            _set_default(_widget_key(sid, "visual_prompt"),   shot.visual_prompt)
            _set_default(_widget_key(sid, "tts_dialogue"),    shot.tts_dialogue or "")
            _set_default(_widget_key(sid, "approval_status"), shot.approval_status.value)


def _set_default(key: str, value: object) -> None:
    if key not in st.session_state:
        st.session_state[key] = value


def sync_and_save() -> None:
    project: Project = st.session_state["project"]
    for scene in project.scenes:
        for shot in scene.shots:
            sid = shot.shot_id
            shot.visual_prompt = st.session_state.get(
                _widget_key(sid, "visual_prompt"), shot.visual_prompt
            )
            raw_tts: str = st.session_state.get(_widget_key(sid, "tts_dialogue"), "")
            shot.tts_dialogue = raw_tts.strip() or None
            status_val: str = st.session_state.get(
                _widget_key(sid, "approval_status"), shot.approval_status.value
            )
            shot.approval_status = ApprovalStatus(status_val)
    _MANAGER.export(project, _REGISTRY.get_active_path())


def force_reload() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()


def _status_badge_html(status_val: str) -> str:
    try:
        status = ApprovalStatus(status_val)
        color = _STATUS_COLOR[status]
        label = _status_label(status)
    except ValueError:
        color, label = "#888", status_val
    return (
        f'<span style="background:{color};color:#fff;padding:3px 12px;'
        f'border-radius:20px;font-size:0.78em;font-weight:700;'
        f'letter-spacing:0.03em">{label}</span>'
    )


def _live_status(shot_id: str, fallback: ApprovalStatus) -> ApprovalStatus:
    val = st.session_state.get(_widget_key(shot_id, "approval_status"), fallback.value)
    return ApprovalStatus(val)


def render_no_checkpoint_warning() -> None:
    st.error(
        t(
            "### ⚠️ 未找到 `draft_storyboard.json`\n\n"
            "请先完成 **Step 1** 剧本导入，或运行 `python main.py` 生成。",
            "### ⚠️ `draft_storyboard.json` not found\n\n"
            "Please complete **Step 1** Script Import first, or run `python main.py`.",
        ),
        icon="🎬",
    )


def render_sidebar(project: Project) -> None:
    with st.sidebar:
        render_lang_toggle()
        st.title("🎬 AI 短剧 Copilot")
        st.caption(t("Phase 2 · Human-in-the-loop 控制台", "Phase 2 · Human-in-the-loop Console"))
        st.divider()

        st.subheader(t("📋 项目信息", "📋 Project Info"))
        st.markdown(f"**{t('标题', 'Title')}**　　{project.title}")
        st.markdown(f"**ID**　　　`{project.project_id[:12]}…`")
        st.markdown(f"**{t('场景数', 'Scenes')}**　{len(project.scenes)}")
        st.markdown(f"**{t('分镜数', 'Shots')}**　{project.total_shots}")
        st.markdown(
            f"**{t('创建时间', 'Created')}**　{project.created_at.strftime('%Y-%m-%d %H:%M')} UTC"
        )

        st.divider()

        st.subheader(t("📊 审核进度", "📊 Review Progress"))
        counts: dict[ApprovalStatus, int] = {s: 0 for s in ApprovalStatus}
        for scene in project.scenes:
            for shot in scene.shots:
                counts[_live_status(shot.shot_id, shot.approval_status)] += 1

        total = project.total_shots
        approved_n = counts[ApprovalStatus.APPROVED]
        st.progress(
            approved_n / total if total else 0,
            text=t(f"已通过 {approved_n}/{total}", f"Approved {approved_n}/{total}"),
        )

        for status in ApprovalStatus:
            badge_html = _status_badge_html(status.value)
            st.markdown(
                f"{badge_html}&nbsp;&nbsp;**{counts[status]}** {t('个', '')}",
                unsafe_allow_html=True,
            )

        st.divider()

        if st.button(
            t("💾 保存更改到本地", "💾 Save Changes"),
            use_container_width=True,
            type="primary",
        ):
            sync_and_save()
            st.success(
                t("已写入 draft_storyboard.json", "Saved to draft_storyboard.json"),
                icon="✅",
            )

        if st.button(t("🔄 从磁盘重新加载", "🔄 Reload from Disk"), use_container_width=True):
            force_reload()


def render_readonly_anchor(shot: Shot) -> None:
    st.markdown(t("##### 🔒 只读锚点", "##### 🔒 Read-only Anchor"))
    col_label, col_value = st.columns([1, 4])
    with col_label:
        st.markdown(f"**Shot ID**")
        st.markdown(f"**{t('原始剧本', 'Script')}**")
        st.markdown(f"**{t('视觉描述', 'Visual Desc.')}**")
        st.markdown(f"**{t('镜头运动', 'Camera')}**")
    with col_value:
        st.code(shot.shot_id, language=None)
        st.markdown(
            f'<div style="background:#FFF8E7;color:#333;border-left:3px solid #F0A500;'
            f'padding:6px 12px;border-radius:4px;font-size:0.9em">'
            f'{shot.original_text}</div>',
            unsafe_allow_html=True,
        )
        st.caption(shot.visual_description)
        st.markdown(
            f'<code style="background:#2d2d2d;padding:2px 8px;border-radius:4px">'
            f'{shot.camera_movement.value}</code>',
            unsafe_allow_html=True,
        )


def render_prompt_router(shot: Shot) -> None:
    st.markdown(t(
        "##### 📋 多路分发 · 提示词复制控制台",
        "##### 📋 Multi-Route Prompt Copy Console",
    ))
    visual: str = st.session_state.get(
        _widget_key(shot.shot_id, "visual_prompt"), shot.visual_prompt
    )
    tts: str = st.session_state.get(
        _widget_key(shot.shot_id, "tts_dialogue"), shot.tts_dialogue or ""
    )
    seedance_combined = (
        f"[画面] {visual}\n[语音] {tts}" if tts.strip() else f"[画面] {visual}"
    )
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.caption(t(
            "**a. 复制画面提示词** → Kling / Sora / SD",
            "**a. Copy Visual Prompt** → Kling / Sora / SD",
        ))
        st.code(visual, language=None)
    with col_b:
        st.caption(t("**b. 复制 TTS 台词** → 语音合成引擎", "**b. Copy TTS Dialogue** → TTS Engine"))
        st.code(tts if tts.strip() else t("（无台词）", "(no dialogue)"), language=None)
    with col_c:
        st.caption(t(
            "**c. 🌟 复制 Seedance 混合指令** → 音画一体",
            "**c. 🌟 Copy Seedance Combined** → Audio+Video",
        ))
        st.code(seedance_combined, language=None)


def render_human_intervention(shot: Shot) -> None:
    st.markdown(t("##### ✍️ 人类干预", "##### ✍️ Human Intervention"))
    st.text_area(
        label=t(
            "Visual Prompt（视觉大模型输入，请保持纯英文）",
            "Visual Prompt (keep in English for visual models)",
        ),
        key=_widget_key(shot.shot_id, "visual_prompt"),
        height=110,
        help=t(
            "此 Prompt 将直接传入 Kling / Sora / Stable Diffusion 等模型。\n"
            "请保持纯英文，使用逗号分隔 tag 风格。",
            "This prompt is fed directly into Kling / Sora / Stable Diffusion.\n"
            "Keep it in English, comma-separated tag style.",
        ),
    )
    st.text_area(
        label=t(
            "TTS 台词（留空 = 纯动作镜头，不生成语音）",
            "TTS Dialogue (leave empty = action-only shot, no voice)",
        ),
        key=_widget_key(shot.shot_id, "tts_dialogue"),
        height=60,
        help=t(
            "该文本将传入 TTS 引擎合成语音。无台词镜头请留空。",
            "This text will be fed to TTS engine. Leave empty for silent shots.",
        ),
    )
    render_prompt_router(shot)


def render_status_gate(shot: Shot) -> None:
    st.markdown(t("##### 🚦 状态阀门", "##### 🚦 Status Gate"))
    live_val = st.session_state.get(
        _widget_key(shot.shot_id, "approval_status"), shot.approval_status.value
    )
    st.markdown(
        t(
            f"当前状态：{_status_badge_html(live_val)}&emsp;"
            f'<span style="font-size:0.8em;color:#888">'
            f"（只有 <b>Approved</b> 的分镜才会进入 Phase 3 生成队列）</span>",
            f"Current status: {_status_badge_html(live_val)}&emsp;"
            f'<span style="font-size:0.8em;color:#888">'
            f"(Only <b>Approved</b> shots enter the Phase 3 generation queue)</span>",
        ),
        unsafe_allow_html=True,
    )
    st.selectbox(
        label=t("更改审核状态", "Change Review Status"),
        options=[s.value for s in ApprovalStatus],
        key=_widget_key(shot.shot_id, "approval_status"),
        format_func=lambda v: _status_label(ApprovalStatus(v)),
        label_visibility="collapsed",
    )


def _asset_dir(shot_id: str) -> Path:
    d = ROOT / "assets" / shot_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def render_asset_placeholder(shot: Shot) -> None:
    st.markdown(t(
        "##### 📺 双轨收容区（Dual-Track Asset Landing Zone）",
        "##### 📺 Dual-Track Asset Landing Zone",
    ))
    track_mode: str | None = shot.asset_track_mode
    if track_mode == "split":
        st.markdown(
            f'<span style="background:#2E86C1;color:#fff;padding:2px 10px;'
            f'border-radius:12px;font-size:0.75em">'
            f'📂 {t("当前轨道：分离（视频 + 音频）", "Track: Split (video + audio)")}</span>',
            unsafe_allow_html=True,
        )
    elif track_mode == "unified":
        st.markdown(
            f'<span style="background:#8E44AD;color:#fff;padding:2px 10px;'
            f'border-radius:12px;font-size:0.75em">'
            f'🌟 {t("当前轨道：Seedance 混合", "Track: Seedance Unified")}</span>',
            unsafe_allow_html=True,
        )
    tab_split, tab_unified = st.tabs([
        t("📂 分离轨道（视频 + 音频）", "📂 Split Track (video + audio)"),
        t("🌟 混合轨道（Seedance 音画一体）", "🌟 Unified Track (Seedance)"),
    ])
    with tab_split:
        _render_split_track(shot)
    with tab_unified:
        _render_unified_track(shot)


def _render_split_track(shot: Shot) -> None:
    sid = shot.shot_id
    adir = ROOT / "assets" / sid
    vid_path = adir / f"{sid}_video.mp4"
    aud_path = adir / f"{sid}_audio.mp3"
    has_vid, has_aud = vid_path.exists(), aud_path.exists()
    if has_vid or has_aud:
        parts = (
            (["🎥 `" + f"{sid}_video.mp4`"] if has_vid else [])
            + (["🔊 `" + f"{sid}_audio.mp3`"] if has_aud else [])
        )
        st.success(t("当前分离资产：", "Current split assets: ") + "　".join(parts))
    else:
        st.info(t("尚未上传任何分离资产。", "No split assets uploaded yet."), icon="📂")

    c_vid, c_aud = st.columns(2)
    with c_vid:
        st.caption(t("🎥 视频文件（覆盖上传）", "🎥 Video file (overwrite)"))
        vid_file = st.file_uploader(
            t("视频文件", "Video file"),
            type=["mp4", "mov", "avi"],
            key=_widget_key(sid, "upload_video"),
            label_visibility="collapsed",
        )
        if vid_file is not None:
            st.caption(f"{t('已选择', 'Selected')}：`{vid_file.name}`（{vid_file.size / 1024:.1f} KB）")
            if st.button(
                t("✅ 确认保存视频", "✅ Save Video"),
                key=_widget_key(sid, "btn_save_video"),
                use_container_width=True,
            ):
                dest_dir = _asset_dir(sid)
                (dest_dir / f"{sid}_video.mp4").write_bytes(vid_file.getvalue())
                unified = dest_dir / f"{sid}_unified.mp4"
                if unified.exists():
                    unified.unlink()
                variants: list[str] = [f"assets/{sid}/{sid}_video.mp4"]
                if (dest_dir / f"{sid}_audio.mp3").exists():
                    variants.append(f"assets/{sid}/{sid}_audio.mp3")
                shot.asset_variants = variants
                shot.asset_track_mode = "split"
                sync_and_save()
                st.toast(f"✅ {t('视频已保存', 'Video saved')}：`{sid}_video.mp4`")
                st.rerun()

    with c_aud:
        st.caption(t("🔊 音频文件（覆盖上传）", "🔊 Audio file (overwrite)"))
        aud_file = st.file_uploader(
            t("音频文件", "Audio file"),
            type=["mp3", "wav", "m4a"],
            key=_widget_key(sid, "upload_audio"),
            label_visibility="collapsed",
        )
        if aud_file is not None:
            st.caption(f"{t('已选择', 'Selected')}：`{aud_file.name}`（{aud_file.size / 1024:.1f} KB）")
            if st.button(
                t("✅ 确认保存音频", "✅ Save Audio"),
                key=_widget_key(sid, "btn_save_audio"),
                use_container_width=True,
            ):
                dest_dir = _asset_dir(sid)
                (dest_dir / f"{sid}_audio.mp3").write_bytes(aud_file.getvalue())
                variants = []
                if (dest_dir / f"{sid}_video.mp4").exists():
                    variants.append(f"assets/{sid}/{sid}_video.mp4")
                variants.append(f"assets/{sid}/{sid}_audio.mp3")
                shot.asset_variants = variants
                shot.asset_track_mode = "split"
                sync_and_save()
                st.toast(f"✅ {t('音频已保存', 'Audio saved')}：`{sid}_audio.mp3`")
                st.rerun()


def _render_unified_track(shot: Shot) -> None:
    sid = shot.shot_id
    adir = ROOT / "assets" / sid
    if (adir / f"{sid}_unified.mp4").exists():
        st.success(f"🌟 {t('当前混合资产', 'Current unified asset')}：`{sid}_unified.mp4`")
    else:
        st.info(t("尚未上传 Seedance 混合资产。", "No Seedance unified asset uploaded yet."), icon="🌟")

    unified_file = st.file_uploader(
        t("上传 Seedance 音画一体视频", "Upload Seedance unified video"),
        type=["mp4", "mov"],
        key=_widget_key(sid, "upload_unified"),
    )
    if unified_file is not None:
        st.caption(f"{t('已选择', 'Selected')}：`{unified_file.name}`（{unified_file.size / 1024:.1f} KB）")
        st.warning(
            t(
                f"⚠️ 确认后，该分镜下的 `_video.mp4` 与 `_audio.mp3` 将被**物理删除**。",
                f"⚠️ Confirming will **permanently delete** `_video.mp4` and `_audio.mp3` for this shot.",
            ),
            icon="⚠️",
        )
        if st.button(
            t(
                "🌟 确认保存混合资产（将废弃分离轨道）",
                "🌟 Confirm Save Unified Asset (discards split tracks)",
            ),
            key=_widget_key(sid, "btn_save_unified"),
            type="primary",
            use_container_width=True,
        ):
            dest_dir = _asset_dir(sid)
            (dest_dir / f"{sid}_unified.mp4").write_bytes(unified_file.getvalue())
            for fname in (f"{sid}_video.mp4", f"{sid}_audio.mp3"):
                p = dest_dir / fname
                if p.exists():
                    p.unlink()
            shot.asset_variants = [f"assets/{sid}/{sid}_unified.mp4"]
            shot.asset_track_mode = "unified"
            sync_and_save()
            st.toast(t("🌟 混合资产已保存，分离资产已清理！", "🌟 Unified asset saved, split assets removed!"))
            st.rerun()


def render_shot_card(shot: Shot) -> None:
    live_status = _live_status(shot.shot_id, shot.approval_status)
    badge_html = _status_badge_html(live_status.value)
    preview = shot.original_text[:38] + ("…" if len(shot.original_text) > 38 else "")
    header = f"**[{shot.shot_id}]** {preview}"
    default_open = live_status == ApprovalStatus.PENDING_REVIEW

    with st.expander(header, expanded=default_open):
        st.markdown(badge_html, unsafe_allow_html=True)
        st.divider()
        render_readonly_anchor(shot)
        st.divider()
        render_human_intervention(shot)
        st.divider()
        render_status_gate(shot)
        st.divider()
        render_asset_placeholder(shot)


def render_scene_block(scene: Scene, scene_idx: int) -> None:
    approved_n = sum(
        1 for shot in scene.shots
        if _live_status(shot.shot_id, shot.approval_status) == ApprovalStatus.APPROVED
    )
    total_n = len(scene.shots)
    st.markdown(f"## 🎭 {scene.scene_id} · {scene.scene_title}")
    st.caption(scene.scene_description)
    progress_pct = approved_n / total_n if total_n else 0
    st.progress(
        progress_pct,
        text=t(f"已通过 {approved_n}/{total_n} 个分镜", f"Approved {approved_n}/{total_n} shots"),
    )
    for shot in scene.shots:
        render_shot_card(shot)
    st.markdown("---")


def main() -> None:
    st.markdown(
        """
        <style>
        .stExpander { margin-bottom: 8px; }
        .stCode { font-size: 0.85em; }
        section[data-testid="stSidebar"] .stTitle { font-size: 1.2em; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    loaded = init_session()
    if not loaded:
        render_no_checkpoint_warning()
        return

    project: Project = st.session_state["project"]
    render_sidebar(project)

    st.title(t("🎬 AI 短剧 Copilot · 人机协同控制台", "🎬 AI Short Video Copilot · Review Console"))
    st.markdown(
        t(
            f"项目：**{project.title}** ｜ "
            f"分镜总数：**{project.total_shots}** ｜ "
            "审查 AI 生成的 Prompt，修改后在侧边栏点击「保存」。",
            f"Project: **{project.title}** ｜ "
            f"Total shots: **{project.total_shots}** ｜ "
            "Review AI-generated prompts, then click Save in the sidebar.",
        )
    )
    st.divider()

    for scene_idx, scene in enumerate(project.scenes):
        render_scene_block(scene, scene_idx)


if __name__ == "__main__":
    main()
