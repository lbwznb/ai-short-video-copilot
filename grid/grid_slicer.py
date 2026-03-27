from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from models.grid_batch import GridBatch


class GridDimensionError(ValueError):
    """
    网格图尺寸与目标行列数不兼容时抛出。

    Attributes:
        width:     图像宽度（像素）
        height:    图像高度（像素）
        cols:      期望列数
        rows:      期望行数
        remainder_w: 宽度余数（像素）
        remainder_h: 高度余数（像素）
    """

    def __init__(
        self,
        width: int,
        height: int,
        cols: int,
        rows: int,
        remainder_w: int,
        remainder_h: int,
    ) -> None:
        self.width = width
        self.height = height
        self.cols = cols
        self.rows = rows
        self.remainder_w = remainder_w
        self.remainder_h = remainder_h
        super().__init__(
            f"图像尺寸 {width}×{height} 无法整除 {cols}×{rows} 格："
            f" 宽余 {remainder_w}px，高余 {remainder_h}px。"
            f" 建议 resize 至 {cols * (width // cols)}×{rows * (height // rows)}。"
        )


# 允许的最大余数（像素），超过则必须 resize
_TOLERANCE_PX = 8


class GridSlicer:
    """
    PIL 像素切割器。

    将一张 N×M 宫格分镜图按行列数等分，
    输出每格图像文件，并将路径写回对应 Shot。

    对外暴露两个公开方法：
    - ``slice_grid``：主切割流程
    - ``validate_dimensions``：尺寸预检（供 UI 层提前给出提示）
    """

    # JPEG 保存质量
    _JPEG_QUALITY = 92

    def validate_dimensions(
        self,
        width: int,
        height: int,
        cols: int,
        rows: int,
        *,
        force_resize: bool = False,
    ) -> Tuple[int, int]:
        """
        检查图像尺寸是否可被行列数整除。

        Args:
            width, height: 图像像素尺寸。
            cols, rows:    目标列数与行数。
            force_resize:  若 True，宽余/高余超过容差也直接返回修正尺寸而非抛出异常。

        Returns:
            ``(target_width, target_height)``：切割时应使用的目标尺寸。
            若余数在容差内，返回已对齐的尺寸；否则当 force_resize=True 时
            同样返回对齐尺寸，force_resize=False 时抛出 GridDimensionError。

        Raises:
            GridDimensionError: 余数超过容差且 force_resize=False。
        """
        remainder_w = width % cols
        remainder_h = height % rows

        if remainder_w <= _TOLERANCE_PX and remainder_h <= _TOLERANCE_PX:
            # 在容差内，自动对齐到最近整除值
            return width - remainder_w, height - remainder_h

        if force_resize:
            return width - remainder_w, height - remainder_h

        raise GridDimensionError(width, height, cols, rows, remainder_w, remainder_h)

    def slice_grid(
        self,
        grid_image_path: Path,
        batch: GridBatch,
        output_dir: Path,
        *,
        force_resize: bool = False,
    ) -> List[Path]:
        """
        切割宫格分镜图，将每格保存为独立 JPEG。

        Args:
            grid_image_path: 原始格图路径（本地文件）。
            batch:           对应的 GridBatch 对象（提供行列数与 shot_ids）。
            output_dir:      切割结果输出目录（自动创建）。
            force_resize:    遇到尺寸不整除时，是否强制 resize 后继续。

        Returns:
            按槽位顺序（0-based）排列的输出文件路径列表。

        Raises:
            GridDimensionError: 尺寸不兼容且 force_resize=False。
            ImportError:        Pillow 未安装。
        """
        try:
            from PIL import Image  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ImportError(
                "GridSlicer 需要 Pillow 库。请执行：pip install Pillow>=10.0.0"
            ) from exc

        output_dir.mkdir(parents=True, exist_ok=True)

        with Image.open(grid_image_path) as img:
            img = img.convert("RGB")
            orig_w, orig_h = img.size

            target_w, target_h = self.validate_dimensions(
                orig_w, orig_h, batch.grid_cols, batch.grid_rows,
                force_resize=force_resize,
            )

            # 若尺寸需修正则 resize
            if (target_w, target_h) != (orig_w, orig_h):
                img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)

            panel_w = target_w // batch.grid_cols
            panel_h = target_h // batch.grid_rows

            n_panels = len(batch.shot_ids)
            output_paths: List[Path] = []

            for slot_idx in range(n_panels):
                row, col = divmod(slot_idx, batch.grid_cols)
                box = (
                    col * panel_w,
                    row * panel_h,
                    (col + 1) * panel_w,
                    (row + 1) * panel_h,
                )
                panel = img.crop(box)
                shot_id = batch.shot_ids[slot_idx]
                out_path = output_dir / f"{shot_id}_panel.jpg"
                panel.save(out_path, "JPEG", quality=self._JPEG_QUALITY)
                output_paths.append(out_path)

        return output_paths
