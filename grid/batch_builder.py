from __future__ import annotations

import math
from typing import List

from models.grid_batch import GridBatch
from models.project import Project
from models.shot import Shot


class BatchBuilder:
    """
    将 Project 中的 Shot 列表按固定批次大小分组，
    为每批生成：
    - Gemini 自然语言格式的网格分镜提示词（主格式）
    - Midjourney 逗号 tag 格式（备选格式）

    生成的 GridBatch 对象写回 project.grid_batches，
    同时在每个 Shot 上标记 storyboard_panel_batch / storyboard_panel_slot。
    """

    def __init__(self, batch_size: int = 4) -> None:
        """
        Args:
            batch_size: 每批包含的分镜数量（网格格数），默认 4。
        """
        if batch_size < 1:
            raise ValueError("batch_size 必须 >= 1")
        self.batch_size = batch_size

    # ── 公开接口 ──────────────────────────────────────────────────────────────

    def build_batches(self, project: Project) -> List[GridBatch]:
        """
        遍历 project 所有 Shot，分批构建 GridBatch 列表，
        并原位更新 project.grid_batches 与各 Shot 的面板字段。

        Returns:
            新建的 GridBatch 列表（同时已写入 project.grid_batches）。
        """
        all_shots: List[Shot] = [
            shot for scene in project.scenes for shot in scene.shots
        ]

        batches: List[GridBatch] = []
        n = len(all_shots)

        for batch_idx, start in enumerate(range(0, n, self.batch_size), start=1):
            chunk: List[Shot] = all_shots[start : start + self.batch_size]
            cols = min(len(chunk), self.batch_size)  # 单行时列数 = 实际格数
            rows = math.ceil(len(chunk) / cols)

            # 标记每个 Shot 的批次位置
            for slot_idx, shot in enumerate(chunk):
                shot.storyboard_panel_batch = batch_idx
                shot.storyboard_panel_slot = slot_idx

            gemini_prompt = self._build_gemini_prompt(chunk, cols, rows, batch_idx)
            mj_prompt = self._build_midjourney_prompt(chunk, cols, rows)

            batch = GridBatch(
                batch_index=batch_idx,
                shot_ids=[s.shot_id for s in chunk],
                grid_cols=cols,
                grid_rows=rows,
                prompt_package=gemini_prompt,
                prompt_package_mj=mj_prompt,
            )
            batches.append(batch)

        project.grid_batches = batches
        return batches

    # ── 私有：提示词构建 ──────────────────────────────────────────────────────

    def _build_gemini_prompt(
        self,
        shots: List[Shot],
        cols: int,
        rows: int,
        batch_index: int,
    ) -> str:
        """
        Gemini 自然语言格式。

        生成一段适合直接粘贴进 Gemini 对话框的段落式提示词，
        描述宫格图的整体规格和每格画面内容。
        """
        n = len(shots)
        lines: List[str] = [
            f"Create a {rows}x{cols} storyboard grid image with {n} panels.",
            "Each panel should be equal size with thin black borders separating them.",
            "Read order: left-to-right, top-to-bottom.",
            "",
        ]

        for slot_idx, shot in enumerate(shots):
            row_num, col_num = divmod(slot_idx, cols)
            lines.append(
                f"Panel {slot_idx + 1} (Shot {shot.shot_id},"
                f" row {row_num + 1} col {col_num + 1}): {shot.visual_prompt}"
            )
            if shot.tts_dialogue:
                lines.append(f"  [Dialogue] \"{shot.tts_dialogue}\"")

        lines += [
            "",
            "Style: manga storyboard sketch, clean line art, consistent character"
            " designs across all panels, black and white with grey tones,"
            " professional cinematic framing.",
            f"Output: single flat image, {cols * 512}x{rows * 512} pixels,"
            " no extra margins outside the grid.",
        ]

        return "\n".join(lines)

    def _build_midjourney_prompt(
        self,
        shots: List[Shot],
        cols: int,
        rows: int,
    ) -> str:
        """
        Midjourney / Stable Diffusion tag 格式（备选）。

        将各格 visual_prompt 以分隔线拼接，附加全局风格 tag。
        """
        panels = " | ".join(
            f"[{shot.shot_id}] {shot.visual_prompt}" for shot in shots
        )
        style = (
            "manga storyboard, clean line art, consistent characters,"
            " black and white, cinematic, professional"
        )
        grid_tag = f"{cols}x{rows} grid layout"
        return f"{panels} -- {style}, {grid_tag} --ar {cols}:{rows}"
