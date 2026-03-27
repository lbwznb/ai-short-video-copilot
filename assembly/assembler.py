"""
assembly/assembler.py — Step 6：素材整理 & 组装清单生成器

职责：
- 遍历 Project 中所有 APPROVED 分镜
- 收集每个分镜的资产路径（split/unified 双轨兼容）
- 输出 assembly_manifest.json，供剪辑软件或后续自动化流程使用
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from models.enums import ApprovalStatus
from models.project import Project
from models.shot import Shot


class AssemblyEntry:
    """单个分镜的组装条目（非 Pydantic，轻量 dataclass 风格）。"""

    def __init__(
        self,
        shot_id: str,
        scene_id: str,
        order: int,
        track_mode: Optional[str],
        video_path: Optional[str],
        audio_path: Optional[str],
        unified_path: Optional[str],
        storyboard_panel: Optional[str],
        visual_prompt: str,
        tts_dialogue: Optional[str],
    ) -> None:
        self.shot_id = shot_id
        self.scene_id = scene_id
        self.order = order
        self.track_mode = track_mode
        self.video_path = video_path
        self.audio_path = audio_path
        self.unified_path = unified_path
        self.storyboard_panel = storyboard_panel
        self.visual_prompt = visual_prompt
        self.tts_dialogue = tts_dialogue

    def to_dict(self) -> Dict[str, Any]:
        return {
            "order": self.order,
            "shot_id": self.shot_id,
            "scene_id": self.scene_id,
            "track_mode": self.track_mode,
            "video_path": self.video_path,
            "audio_path": self.audio_path,
            "unified_path": self.unified_path,
            "storyboard_panel": self.storyboard_panel,
            "visual_prompt": self.visual_prompt,
            "tts_dialogue": self.tts_dialogue,
        }


class Assembler:
    """
    从 Project 对象中收集所有 APPROVED 分镜，
    生成结构化组装清单（assembly_manifest.json）。

    清单格式：
    {
        "project_id":    str,
        "project_title": str,
        "generated_at":  ISO datetime str,
        "total_shots":   int,
        "approved_shots": int,
        "shots": [ AssemblyEntry.to_dict(), ... ]   # 按 scene_idx + shot_idx 顺序
    }
    """

    def build_manifest(self, project: Project) -> Dict[str, Any]:
        """
        构建组装清单字典（不写文件，方便测试与预览）。

        Returns:
            manifest dict，可直接 json.dumps 序列化。
        """
        entries: List[AssemblyEntry] = []
        order = 1

        for scene in project.scenes:
            for shot in scene.shots:
                if shot.approval_status != ApprovalStatus.APPROVED:
                    continue
                entry = self._build_entry(shot, scene.scene_id, order)
                entries.append(entry)
                order += 1

        return {
            "project_id":    project.project_id,
            "project_title": project.title,
            "generated_at":  datetime.now(timezone.utc).isoformat(),
            "total_shots":   project.total_shots,
            "approved_shots": len(entries),
            "shots": [e.to_dict() for e in entries],
        }

    def export(self, project: Project, output_path: Path) -> Dict[str, Any]:
        """
        构建清单并写入 JSON 文件。

        Args:
            project:     Project 对象。
            output_path: 输出文件路径（通常为 assembly_manifest.json）。

        Returns:
            写入的 manifest dict（供调用方直接使用）。
        """
        manifest = self.build_manifest(project)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return manifest

    # ── 私有方法 ──────────────────────────────────────────────────────────────

    def _build_entry(self, shot: Shot, scene_id: str, order: int) -> AssemblyEntry:
        """从 Shot 提取资产路径，兼容 split / unified 双轨模式。"""
        video_path: Optional[str] = None
        audio_path: Optional[str] = None
        unified_path: Optional[str] = None

        if shot.asset_track_mode == "unified":
            # 混合轨道：优先从 asset_variants 中找 _unified.mp4
            for v in shot.asset_variants:
                if "_unified" in v:
                    unified_path = v
                    break
            # 回退：按命名约定猜测
            if unified_path is None and shot.asset_variants:
                unified_path = shot.asset_variants[0]

        elif shot.asset_track_mode == "split":
            for v in shot.asset_variants:
                if "_video" in v or v.endswith(".mp4"):
                    video_path = v
                elif "_audio" in v or v.endswith(".mp3"):
                    audio_path = v

        else:
            # track_mode 未设置，尝试从 asset_variants 推断
            for v in shot.asset_variants:
                if "_unified" in v:
                    unified_path = v
                elif "_video" in v or v.endswith(".mp4"):
                    video_path = v
                elif "_audio" in v or v.endswith(".mp3"):
                    audio_path = v

        return AssemblyEntry(
            shot_id=shot.shot_id,
            scene_id=scene_id,
            order=order,
            track_mode=shot.asset_track_mode,
            video_path=video_path,
            audio_path=audio_path,
            unified_path=unified_path,
            storyboard_panel=shot.storyboard_panel_path,
            visual_prompt=shot.visual_prompt,
            tts_dialogue=shot.tts_dialogue,
        )
