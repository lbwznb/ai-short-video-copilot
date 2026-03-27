from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import uuid4

from pydantic import BaseModel, Field

from .grid_batch import GridBatch
from .scene import Scene


class Project(BaseModel):
    """
    项目（Project）是整个 AI 短剧工程的根节点数据对象。
    包含元信息、原始剧本以及全部场景树。

    这是 CheckpointManager 序列化/反序列化的直接操作对象。
    """

    project_id: str = Field(
        default_factory=lambda: uuid4().hex,
        description="项目唯一标识符，自动生成的 UUID hex",
    )
    title: str = Field(
        ...,
        min_length=1,
        description="项目/剧集标题",
    )
    original_script: str = Field(
        ...,
        min_length=1,
        description="用户输入的完整原始剧本文本，UTF-8，保留原文",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="项目创建时间，UTC",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="最近更新时间，UTC；每次写入检查点时应刷新",
    )
    scenes: List[Scene] = Field(
        ...,
        min_length=1,
        description="按剧本顺序排列的场景列表",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="预留扩展字段，可存放导演风格、目标平台、帧率等额外配置",
    )

    # ── 全流程扩展字段（向后兼容，全部有默认值） ─────────────────
    character_refs: List[str] = Field(
        default_factory=list,
        description="角色参考图路径列表，格式：assets/{project_id}/refs/char_*.jpg",
    )
    background_refs: List[str] = Field(
        default_factory=list,
        description="背景参考图路径列表，格式：assets/{project_id}/refs/bg_*.jpg",
    )
    grid_batches: List[GridBatch] = Field(
        default_factory=list,
        description="网格分镜批次列表，由 BatchBuilder 生成，GridSlicer 更新 sliced 状态",
    )

    @property
    def total_shots(self) -> int:
        """返回项目中所有分镜的总数。"""
        return sum(len(scene.shots) for scene in self.scenes)
