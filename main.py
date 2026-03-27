"""
AI 短剧 Copilot 引擎 — 第一阶段：Prompt Compiler 验证入口

运行方式：
    cd d:/ai短剧
    python main.py

预期输出：
    1. 控制台打印每个 Shot 的 ID、审核状态和台词
    2. 在当前目录生成 draft_storyboard.json
    3. 从 JSON 反序列化后再次验证数据完整性
"""

import json
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中，支持直接运行
sys.path.insert(0, str(Path(__file__).parent))

from checkpoint.checkpoint_manager import CheckpointManager
from compiler.llm_provider import MockLLMProvider
from compiler.script_compiler import ScriptCompiler
from models.enums import ApprovalStatus


# ── 测试剧本（约100字，含对话与动作） ─────────────────────────────────────────
TEST_SCRIPT = """
【场景一：咖啡馆·白天】
林晓走进咖啡馆，环顾四周，拨了拨头发。
她坐下来，掏出手机，发现了一条陌生消息。
林晓（皱眉）：这是谁发的？
角落里，陈明放下咖啡杯，缓缓站起来。
陈明（微笑）：是我，好久不见。
"""


def print_separator(title: str) -> None:
    width = 60
    print(f"\n{'─' * width}")
    print(f"  {title}")
    print(f"{'─' * width}")


def main() -> None:
    print_separator("Step 1 · 初始化编译器")
    provider = MockLLMProvider()
    compiler = ScriptCompiler(provider, title="陌生人咖啡馆")
    print(f"  LLM Provider : {type(provider).__name__}")
    print(f"  项目标题     : {compiler._title}")

    # ── 编译剧本 ──────────────────────────────────────────────────────────────
    print_separator("Step 2 · 编译剧本 → Project 对象")
    project = compiler.compile(TEST_SCRIPT)
    print(f"  project_id   : {project.project_id}")
    print(f"  场景数量     : {len(project.scenes)}")
    print(f"  分镜总数     : {project.total_shots}")

    # ── 验证所有 Shot 状态 ────────────────────────────────────────────────────
    print_separator("Step 3 · 验证 Human-in-the-loop 初始状态")
    all_pending = True
    for scene in project.scenes:
        print(f"\n  [场景] {scene.scene_id} · {scene.scene_title}")
        for shot in scene.shots:
            status_ok = shot.approval_status == ApprovalStatus.PENDING_REVIEW
            variants_ok = shot.asset_variants == []
            index_ok = shot.selected_asset_index is None
            all_pending = all_pending and status_ok and variants_ok and index_ok

            dialogue = f'"{shot.tts_dialogue}"' if shot.tts_dialogue else "[无台词]"
            status_icon = "[OK]" if status_ok else "[!!]"
            print(
                f"    {status_icon} [{shot.shot_id}] "
                f"status={shot.approval_status.value:<16} "
                f"camera={shot.camera_movement.value:<12} "
                f"| {dialogue}"
            )

    status_summary = "[PASS]" if all_pending else "[FAIL]"
    print(f"\n  状态机初始化验证: {status_summary}")

    # ── 导出 JSON 检查点 ──────────────────────────────────────────────────────
    print_separator("Step 4 · 导出 draft_storyboard.json")
    manager = CheckpointManager()
    output_path = manager.export(project, path="draft_storyboard.json")
    file_size = output_path.stat().st_size
    print(f"  文件路径 : {output_path}")
    print(f"  文件大小 : {file_size:,} bytes")

    # 预览 JSON 顶层结构
    with open(output_path, encoding="utf-8") as f:
        preview = json.load(f)
    top_keys = list(preview.keys())
    print(f"  顶层字段 : {top_keys}")

    # ── 反序列化验证 ──────────────────────────────────────────────────────────
    print_separator("Step 5 · 从 JSON 反序列化 → Project 对象")
    loaded = manager.load(path="draft_storyboard.json")
    assert loaded.project_id == project.project_id, "project_id 不匹配！"
    assert loaded.total_shots == project.total_shots, "分镜数量不匹配！"
    assert loaded.title == project.title, "标题不匹配！"

    # 验证第一个 Shot 的完整类型
    first_shot = loaded.scenes[0].shots[0]
    assert first_shot.approval_status == ApprovalStatus.PENDING_REVIEW
    assert isinstance(first_shot.asset_variants, list)
    assert first_shot.selected_asset_index is None

    print(f"  反序列化成功  [OK]")
    print(f"  project_id   : {loaded.project_id}")
    print(f"  分镜总数     : {loaded.total_shots}")
    print(f"  第一个分镜   : {first_shot.shot_id} → {first_shot.visual_prompt[:60]}...")

    print_separator("全流程验证完成 [OK]")
    print(f"  检查点文件已就绪，可供 Web UI 控制台读取：")
    print(f"  → {output_path}\n")


if __name__ == "__main__":
    main()
