from __future__ import annotations

import json
import math
import re
from enum import Enum
from typing import Any, Dict, List, Optional

from models.enums import ApprovalStatus, CameraMovement
from models.project import Project
from models.scene import Scene
from models.shot import Shot


class ImportFormat(str, Enum):
    """检测到的输入格式。"""
    JSON_DICT   = "json_dict"       # 标准 JSON 对象（含 scenes / shots 键）
    NUMBERED_LIST = "numbered_list" # 编号列表：「1. 内容 | prompt | 台词」
    PLAIN_TEXT  = "plain_text"      # 纯文本/剧本，需要 LLM 二次切割


# ── 字段别名映射（容错导入） ───────────────────────────────────────────────────
_FIELD_ALIASES: Dict[str, List[str]] = {
    "original_text":    ["content", "text", "script", "原文", "original_text"],
    "visual_prompt":    ["prompt", "en_prompt", "image_prompt", "visual_prompt"],
    "tts_dialogue":     ["dialogue", "speech", "voice", "台词", "tts_dialogue"],
    "visual_description": ["description", "visual_description", "desc"],
    "camera_movement":  ["camera", "camera_movement", "movement"],
}


def _resolve(data: Dict[str, Any], canonical: str, default: Any = None) -> Any:
    """从 data 字典中按别名列表查找值，返回第一个命中项。"""
    for alias in _FIELD_ALIASES.get(canonical, [canonical]):
        if alias in data:
            return data[alias]
    return default


class ImportNormalizer:
    """
    将外部导入的分镜数据标准化为 Project 对象。

    支持三种输入格式：
    1. JSON（含 scenes/shots 的标准格式，或扁平化 shots 数组）
    2. 编号列表（「1. 文本 | 英文 prompt | 台词」，管道符分隔）
    3. 纯文本/剧本（复用 ScriptCompiler 通过 LLM 解析）
    """

    def detect_format(self, raw: str) -> ImportFormat:
        """
        自动检测输入格式。

        规则（按优先级）：
        - 以 ``{`` 或 ``[`` 开头 → JSON_DICT
        - 以数字+点/圆括号开头的行占多数 → NUMBERED_LIST
        - 其余 → PLAIN_TEXT
        """
        stripped = raw.strip()
        if stripped.startswith(("{", "[")):
            return ImportFormat.JSON_DICT

        lines = [l.strip() for l in stripped.splitlines() if l.strip()]
        numbered = sum(
            1 for l in lines if re.match(r"^\d+[.、。\)）]\s+", l)
        )
        if numbered >= max(1, len(lines) // 2):
            return ImportFormat.NUMBERED_LIST

        return ImportFormat.PLAIN_TEXT

    def normalize(
        self,
        raw: str,
        title: str = "Imported Project",
        llm_provider: Any = None,
    ) -> Project:
        """
        将原始字符串标准化为 Project 对象。

        Args:
            raw:          用户粘贴的原始文本。
            title:        项目标题。
            llm_provider: 仅在 PLAIN_TEXT 格式时使用，需符合 LLMProvider 接口。
                          若为 None 且格式为纯文本，则抛出 ValueError。

        Returns:
            Project 对象，所有 Shot.approval_status 均为 PENDING_REVIEW。
        """
        fmt = self.detect_format(raw)

        if fmt == ImportFormat.JSON_DICT:
            return self._from_json_dict(raw, title)
        if fmt == ImportFormat.NUMBERED_LIST:
            return self._from_numbered_list(raw, title)

        # PLAIN_TEXT
        if llm_provider is None:
            raise ValueError(
                "纯文本格式需要 LLM 解析。请提供 llm_provider 参数，"
                "或改用 JSON / 编号列表格式粘贴。"
            )
        from compiler.script_compiler import ScriptCompiler
        compiler = ScriptCompiler(llm_provider=llm_provider, title=title)
        return compiler.compile(raw)

    # ── JSON 格式 ─────────────────────────────────────────────────────────────

    def _from_json_dict(self, raw: str, title: str) -> Project:
        """
        解析 JSON 格式。

        支持两种结构：
        - ``{"scenes": [...]}``：标准多场景格式
        - ``{"shots": [...]}`` 或 ``[{shot}, ...]``：扁平 shots 数组（归入单场景）
        """
        data: Any = json.loads(raw)

        # 标准格式：含 scenes 键
        if isinstance(data, dict) and "scenes" in data:
            scenes = [self._map_scene(s, scene_idx + 1) for scene_idx, s in enumerate(data["scenes"])]
            return self._build_project(title, raw, scenes)

        # 扁平格式：顶层是 shots 数组，或 dict 含 shots 键
        shots_raw: List[Dict[str, Any]] = []
        if isinstance(data, list):
            shots_raw = data
        elif isinstance(data, dict) and "shots" in data:
            shots_raw = data["shots"]
        else:
            raise ValueError(
                "JSON 格式不合法：期望 {scenes:[...]}, {shots:[...]}, 或 [{shot},...]"
            )

        shots = [self._map_shot(s, f"S01_SH{i+1:03d}") for i, s in enumerate(shots_raw)]
        scene = Scene(
            scene_id="S01",
            scene_title=title,
            scene_description="Imported via JSON",
            shots=shots,
        )
        return self._build_project(title, raw, [scene])

    def _map_scene(self, data: Dict[str, Any], scene_idx: int) -> Scene:
        scene_id = data.get("scene_id") or f"S{scene_idx:02d}"
        shots_raw = data.get("shots", [])
        shots = [
            self._map_shot(s, f"{scene_id}_SH{i+1:03d}")
            for i, s in enumerate(shots_raw)
        ]
        return Scene(
            scene_id=scene_id,
            scene_title=data.get("scene_title", f"Scene {scene_idx}"),
            scene_description=data.get("scene_description") or "Imported",
            shots=shots,
        )

    def _map_shot(self, data: Dict[str, Any], fallback_id: str) -> Shot:
        """将任意字段命名的 dict 映射为 Shot，应用别名容错。"""
        shot_id = data.get("shot_id") or fallback_id

        # camera_movement：尝试直接 match Enum，失败则用 STATIC
        cam_raw = _resolve(data, "camera_movement", "static")
        try:
            cam = CameraMovement(cam_raw)
        except ValueError:
            cam = CameraMovement.STATIC

        return Shot(
            shot_id=shot_id,
            original_text=_resolve(data, "original_text") or "(imported)",
            visual_description=_resolve(data, "visual_description") or "(imported)",
            camera_movement=cam,
            visual_prompt=_resolve(data, "visual_prompt") or "(imported)",
            tts_dialogue=_resolve(data, "tts_dialogue") or None,
            approval_status=ApprovalStatus.PENDING_REVIEW,
            asset_variants=[],
            selected_asset_index=None,
        )

    # ── 编号列表格式 ──────────────────────────────────────────────────────────

    def _from_numbered_list(self, raw: str, title: str) -> Project:
        """
        解析编号列表格式。

        每行格式（管道符分隔，字段顺序灵活）：
            ``{序号}. {原文} | {英文prompt} | {台词（可选）}``

        若整行只有一个管道分隔的字段，则将全行视为 original_text，
        visual_prompt 留为空字符串（用户可在 UI 后续填写）。
        """
        shots: List[Shot] = []
        lines = [l.strip() for l in raw.splitlines() if l.strip()]

        for line in lines:
            # 去掉行首序号
            line_content = re.sub(r"^\d+[.、。\)）]\s*", "", line)
            parts = [p.strip() for p in line_content.split("|")]

            original_text = parts[0] if len(parts) >= 1 else line_content
            visual_prompt = parts[1] if len(parts) >= 2 else ""
            tts_dialogue: Optional[str] = parts[2] if len(parts) >= 3 else None

            shot_id = f"S01_SH{len(shots)+1:03d}"
            shots.append(Shot(
                shot_id=shot_id,
                original_text=original_text or "(imported)",
                visual_description=original_text or "(imported)",
                camera_movement=CameraMovement.STATIC,
                visual_prompt=visual_prompt or original_text or "(imported)",
                tts_dialogue=tts_dialogue if tts_dialogue and tts_dialogue.strip() else None,
                approval_status=ApprovalStatus.PENDING_REVIEW,
                asset_variants=[],
                selected_asset_index=None,
            ))

        if not shots:
            raise ValueError("编号列表为空，未解析到任何分镜。")

        # 按 batch_size=10 自动分场景
        _SCENE_SIZE = 10
        scenes: List[Scene] = []
        n_scenes = math.ceil(len(shots) / _SCENE_SIZE)
        for si in range(n_scenes):
            chunk = shots[si * _SCENE_SIZE : (si + 1) * _SCENE_SIZE]
            # 重新编号 shot_id 以反映场景
            scene_id = f"S{si+1:02d}"
            for j, shot in enumerate(chunk):
                shot.shot_id = f"{scene_id}_SH{j+1:03d}"
            scenes.append(Scene(
                scene_id=scene_id,
                scene_title=f"Scene {si+1}",
                scene_description="Imported",
                shots=chunk,
            ))

        return self._build_project(title, raw, scenes)

    # ── 通用构建 ──────────────────────────────────────────────────────────────

    @staticmethod
    def _build_project(title: str, raw: str, scenes: List[Scene]) -> Project:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        return Project(
            title=title,
            original_script=raw,
            created_at=now,
            updated_at=now,
            scenes=scenes,
            metadata={"imported": True},
        )
