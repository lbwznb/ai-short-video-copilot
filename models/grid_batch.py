from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class GridBatch(BaseModel):
    """
    网格分镜批次。

    将若干 Shot 打包为一张 N×M 宫格图的生成单元。
    用户在外部工具（Gemini 等）生成整张格图后上传，
    GridSlicer 按像素坐标切割，将单格图与 shot_id 关联。
    """

    batch_index: int = Field(
        ...,
        ge=1,
        description="批次编号，1-based",
    )
    shot_ids: List[str] = Field(
        ...,
        min_length=1,
        description="按网格阅读顺序（左→右 上→下）排列的 shot_id 列表",
    )
    grid_cols: int = Field(
        ...,
        ge=1,
        description="网格列数",
    )
    grid_rows: int = Field(
        ...,
        ge=1,
        description="网格行数，ceil(len(shot_ids) / grid_cols)",
    )
    prompt_package: str = Field(
        ...,
        min_length=1,
        description="为外部工具生成的完整提示词（Gemini 自然语言格式）",
    )
    prompt_package_mj: str = Field(
        default="",
        description="备选：Midjourney 逗号 tag 风格提示词",
    )
    source_grid_image: Optional[str] = Field(
        default=None,
        description="用户上传的原始格图本地路径（相对于项目根目录）",
    )
    sliced: bool = Field(
        default=False,
        description="是否已完成切割",
    )
    sliced_at: Optional[datetime] = Field(
        default=None,
        description="切割完成时间，UTC",
    )
