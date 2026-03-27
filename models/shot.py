from __future__ import annotations

from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .enums import ApprovalStatus, CameraMovement


class Shot(BaseModel):
    """
    分镜（Shot）是 Copilot 引擎的最小执行单元。

    分为两类字段：
    - 内容解析类：由 LLM 编译器从剧本中解析得出。
    - 状态与资产类：驱动 Human-in-the-loop 审核与选妃流程。
    """

    # ── 内容解析类字段 ────────────────────────────────────────
    shot_id: str = Field(
        ...,
        description="分镜编号，格式 S{scene_num:02d}_SH{shot_num:03d}，例如 S01_SH001",
        pattern=r"^S\d{2}_SH\d{3}$",
    )
    original_text: str = Field(
        ...,
        min_length=1,
        description="该分镜对应的原始剧本文字片段，保持原始语言不做修改",
    )
    visual_description: str = Field(
        ...,
        min_length=1,
        description="纯客观第三人称视觉场景描述，不含台词、不含主观评价",
    )
    camera_movement: CameraMovement = Field(
        ...,
        description="镜头运动指令，从 CameraMovement 枚举中选取",
    )
    visual_prompt: str = Field(
        ...,
        min_length=1,
        description="专供视觉大模型（Stable Diffusion / Sora / Kling 等）直接使用的纯英文 Prompt",
    )
    tts_dialogue: Optional[str] = Field(
        default=None,
        description="该分镜的 TTS 语音台词原文；纯动作分镜无台词时留 null",
    )

    # ── 状态与资产类字段（Human-in-the-loop 驱动） ────────────
    approval_status: ApprovalStatus = Field(
        default=ApprovalStatus.PENDING_REVIEW,
        description="当前人工审核状态；编译器生成后默认为 Pending_Review",
    )
    asset_variants: Annotated[List[str], Field(max_length=3)] = Field(
        default_factory=list,
        description="最多3个生成资产的 URL 或本地路径，供人类'选妃'挑选；初始为空列表",
    )
    selected_asset_index: Optional[int] = Field(
        default=None,
        description="人类最终选中的资产索引（0-2）；未选时为 null",
    )
    asset_track_mode: Optional[Literal["split", "unified"]] = Field(
        default=None,
        description=(
            "资产轨道模式：'split'（分离轨道：_video.mp4 + _audio.mp3）"
            " 或 'unified'（混合轨道：Seedance _unified.mp4）。"
            "供 Phase 3 拼接引擎读取，区分最终使用的资产布局。"
        ),
    )

    # ── 网格分镜类字段（Step 4 切割后填入） ──────────────────────
    storyboard_panel_path: Optional[str] = Field(
        default=None,
        description="GridSlicer 切割后单格图的本地路径（相对于项目根目录）",
    )
    storyboard_panel_batch: Optional[int] = Field(
        default=None,
        ge=1,
        description="所属 GridBatch 批次编号，1-based",
    )
    storyboard_panel_slot: Optional[int] = Field(
        default=None,
        ge=0,
        description="批次内槽位索引，0-based，按左→右 上→下阅读顺序",
    )

    @field_validator("selected_asset_index")
    @classmethod
    def validate_selected_index(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v not in (0, 1, 2):
            raise ValueError("selected_asset_index 必须在 0-2 范围内")
        return v

    @model_validator(mode="after")
    def validate_selected_within_variants(self) -> "Shot":
        if (
            self.selected_asset_index is not None
            and self.selected_asset_index >= len(self.asset_variants)
        ):
            raise ValueError(
                f"selected_asset_index={self.selected_asset_index} 超出 "
                f"asset_variants 长度 {len(self.asset_variants)}"
            )
        return self

    model_config = {"use_enum_values": False}
