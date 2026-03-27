from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from .shot import Shot


class Scene(BaseModel):
    """
    场景（Scene）聚合一组连续的分镜，对应剧本中的一个时空单元。
    例如「咖啡馆」「车站月台」等。
    """

    scene_id: str = Field(
        ...,
        description="场景编号，格式 S{num:02d}，例如 S01",
        pattern=r"^S\d{2}$",
    )
    scene_title: str = Field(
        ...,
        min_length=1,
        description="场景标题，简短描述时空背景，例如「咖啡馆·白天」",
    )
    scene_description: str = Field(
        ...,
        min_length=1,
        description="场景整体氛围与背景的文字描述，供上下文理解使用",
    )
    shots: List[Shot] = Field(
        ...,
        min_length=1,
        description="该场景下的有序分镜列表，至少包含1个分镜",
    )
