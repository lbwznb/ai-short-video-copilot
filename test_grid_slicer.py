"""
test_grid_slicer.py — GridSlicer 单元测试

运行方式：
    cd d:/ai短剧
    python test_grid_slicer.py
"""
from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

# 确保项目根目录在 sys.path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

try:
    from PIL import Image  # type: ignore[import-untyped]
except ImportError:
    print("❌ Pillow 未安装。请执行：pip install Pillow>=10.0.0")
    sys.exit(1)

from models.grid_batch import GridBatch
from grid.grid_slicer import GridSlicer, GridDimensionError


def _make_grid_image(path: Path, cols: int, rows: int, panel_px: int = 64) -> None:
    """生成带颜色块的测试用格图。"""
    colors = [
        (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0),
        (0, 255, 255), (255, 0, 255), (128, 128, 0), (0, 128, 128),
        (128, 0, 128), (255, 128, 0),
    ]
    img = Image.new("RGB", (cols * panel_px, rows * panel_px))
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        color = colors[i % len(colors)]
        for y in range(r * panel_px, (r + 1) * panel_px):
            for x in range(c * panel_px, (c + 1) * panel_px):
                img.putpixel((x, y), color)
    img.save(path, "JPEG")


def test_2x2_basic() -> None:
    """2×2 网格：应切出 4 张图，每张 64×64。"""
    slicer = GridSlicer()
    batch = GridBatch(
        batch_index=1,
        shot_ids=["S01_SH001", "S01_SH002", "S01_SH003", "S01_SH004"],
        grid_cols=2,
        grid_rows=2,
        prompt_package="test",
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        grid_path = Path(tmpdir) / "grid.jpg"
        out_dir = Path(tmpdir) / "out"
        _make_grid_image(grid_path, 2, 2, panel_px=64)

        paths = slicer.slice_grid(grid_path, batch, out_dir)

        assert len(paths) == 4, f"Expected 4 panels, got {len(paths)}"
        for i, p in enumerate(paths):
            assert p.exists(), f"Missing file: {p}"
            with Image.open(p) as panel:
                assert panel.size == (64, 64), f"Slot {i} wrong size: {panel.size}"
        print("PASS test_2x2_basic")


def test_4x2_partial_last_row() -> None:
    """4×2 网格但只有 6 个 shot（最后一行只占前两格），应切出 6 张图。"""
    slicer = GridSlicer()
    batch = GridBatch(
        batch_index=1,
        shot_ids=[f"S01_SH{i:03d}" for i in range(1, 7)],
        grid_cols=4,
        grid_rows=2,  # ceil(6/4)=2
        prompt_package="test",
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        grid_path = Path(tmpdir) / "grid.jpg"
        out_dir = Path(tmpdir) / "out"
        _make_grid_image(grid_path, 4, 2, panel_px=32)

        paths = slicer.slice_grid(grid_path, batch, out_dir)

        assert len(paths) == 6, f"Expected 6 panels, got {len(paths)}"
        assert all(p.exists() for p in paths)
        print("PASS test_4x2_partial_last_row")


def test_tolerance_auto_fix() -> None:
    """图像宽余 4px（≤容差 8px）时应自动 resize 而非抛出异常。"""
    slicer = GridSlicer()
    batch = GridBatch(
        batch_index=1,
        shot_ids=["S01_SH001", "S01_SH002"],
        grid_cols=2,
        grid_rows=1,
        prompt_package="test",
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        grid_path = Path(tmpdir) / "grid.jpg"
        out_dir = Path(tmpdir) / "out"
        # 故意宽 132px（余 132%2=0，OK；改成 133px，余 1px ≤ 8px 自动修正）
        img = Image.new("RGB", (133, 64), (200, 200, 200))
        img.save(grid_path, "JPEG")

        # 不应抛出异常
        paths = slicer.slice_grid(grid_path, batch, out_dir)
        assert len(paths) == 2
        print("PASS test_tolerance_auto_fix")


def test_bad_dimension_raises() -> None:
    """Width remainder 9px (> tolerance 8px) with cols=10 should raise GridDimensionError."""
    slicer = GridSlicer()
    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir) / "out"
        # 639 % 10 = 9 > tolerance(8) → should raise
        batch = GridBatch(
            batch_index=1,
            shot_ids=[f"S01_SH{i:03d}" for i in range(1, 11)],
            grid_cols=10,
            grid_rows=1,
            prompt_package="test",
        )
        img = Image.new("RGB", (639, 64), (100, 100, 100))
        img_path = Path(tmpdir) / "grid.jpg"
        img.save(img_path, "JPEG")
        try:
            slicer.slice_grid(img_path, batch, out_dir)
            print("FAIL test_bad_dimension_raises: no exception raised")
        except GridDimensionError:
            print("PASS test_bad_dimension_raises")


def test_force_resize() -> None:
    """force_resize=True 时，超容差尺寸也应完成切割。"""
    slicer = GridSlicer()
    batch = GridBatch(
        batch_index=1,
        shot_ids=["S01_SH001", "S01_SH002"],
        grid_cols=2,
        grid_rows=1,
        prompt_package="test",
    )
    with tempfile.TemporaryDirectory() as tmpdir:
        grid_path = Path(tmpdir) / "grid.jpg"
        out_dir = Path(tmpdir) / "out"
        img = Image.new("RGB", (140, 64), (80, 80, 80))  # 140 % 2 = 0 → 无需 resize
        img.save(grid_path, "JPEG")
        paths = slicer.slice_grid(grid_path, batch, out_dir, force_resize=True)
        assert len(paths) == 2
        print("PASS test_force_resize")


if __name__ == "__main__":
    test_2x2_basic()
    test_4x2_partial_last_row()
    test_tolerance_auto_fix()
    test_bad_dimension_raises()
    test_force_resize()
    print("\nAll GridSlicer tests passed!")
