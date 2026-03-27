from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from models.enums import ApprovalStatus
from models.project import Project
from models.scene import Scene
from models.shot import Shot

from .llm_provider import LLMProvider
from .prompt_templates import SCRIPT_TO_STORYBOARD_PROMPT


class ScriptCompiler:
    """
    剧本到多模态任务单的核心编译器。

    职责（单一职责原则）：
    - 组装 System Prompt
    - 调用 LLMProvider 获取原始结构化数据
    - 将原始 dict 映射为严格的 Pydantic Project 对象
    - 确保所有 Shot 初始状态为 PENDING_REVIEW

    扩展点（开闭原则）：
    - LLMProvider 通过依赖注入替换，无需修改本类
    - 未来可在 _map_to_project 中加入后处理管道（Post-processors）
    """

    def __init__(self, llm_provider: LLMProvider, title: str = "Untitled") -> None:
        """
        Args:
            llm_provider: 符合 LLMProvider 接口的任意实现（Mock / OpenAI / Anthropic）。
            title:        项目标题，将写入 Project.title。
        """
        self._llm = llm_provider
        self._title = title

    def compile(self, script: str) -> Project:
        """
        将原始剧本字符串编译为带完整状态字段的 Project 对象。

        Args:
            script: 原始中文剧本文本。

        Returns:
            Project 对象，所有 Shot 的 approval_status 均为 PENDING_REVIEW。
        """
        raw: dict[str, Any] = self._llm.generate_structured(
            system_prompt=SCRIPT_TO_STORYBOARD_PROMPT,
            user_content=script,
        )
        return self._map_to_project(raw, script)

    # ── 私有映射方法 ──────────────────────────────────────────────────────────

    def _map_to_project(self, raw: dict[str, Any], original_script: str) -> Project:
        """
        将 LLM 返回的原始 dict 映射为 Project Pydantic 模型。

        Human Checkpoint 语义：强制将所有 Shot.approval_status 设为
        PENDING_REVIEW，确保编译结果必须经过人工审核才能流转到下一阶段。
        """
        now = datetime.now(timezone.utc)

        scenes: list[Scene] = [
            self._map_scene(scene_data)
            for scene_data in raw.get("scenes", [])
        ]

        return Project(
            title=self._title,
            original_script=original_script,
            created_at=now,
            updated_at=now,
            scenes=scenes,
            metadata={"compiler_version": "1.0.0"},
        )

    @staticmethod
    def _map_scene(scene_data: dict[str, Any]) -> Scene:
        shots: list[Shot] = [
            ScriptCompiler._map_shot(shot_data)
            for shot_data in scene_data.get("shots", [])
        ]
        return Scene(
            scene_id=scene_data["scene_id"],
            scene_title=scene_data["scene_title"],
            scene_description=scene_data["scene_description"],
            shots=shots,
        )

    @staticmethod
    def _map_shot(shot_data: dict[str, Any]) -> Shot:
        """
        映射单个分镜数据，并强制重置状态字段为初始值。
        不信任 LLM 返回的状态字段，始终以代码逻辑为准。
        """
        return Shot(
            shot_id=shot_data["shot_id"],
            original_text=shot_data["original_text"],
            visual_description=shot_data["visual_description"],
            camera_movement=shot_data["camera_movement"],
            visual_prompt=shot_data["visual_prompt"],
            tts_dialogue=shot_data.get("tts_dialogue"),
            # ── Human-in-the-loop 强制初始化 ──
            approval_status=ApprovalStatus.PENDING_REVIEW,
            asset_variants=[],
            selected_asset_index=None,
        )
