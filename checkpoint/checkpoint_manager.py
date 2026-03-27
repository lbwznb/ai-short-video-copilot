from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from models.project import Project


class CheckpointManager:
    """
    Human Checkpoint 序列化管理器。

    职责（单一职责原则）：
    - 将 Project 对象序列化为标准 JSON 文件（export）
    - 从 JSON 文件反序列化回 Project 对象（load）

    设计考量：
    - 使用 Pydantic 原生的 model_dump_json / model_validate_json，
      保证枚举、datetime、Optional 等类型的完整往返（round-trip）正确性。
    - export 时自动刷新 updated_at 字段，记录最后写入时间。
    - 文件路径支持 str 或 pathlib.Path，对调用方透明。
    """

    DEFAULT_PATH = "draft_storyboard.json"

    def export(
        self,
        project: Project,
        path: str | Path = DEFAULT_PATH,
    ) -> Path:
        """
        将 Project 序列化为格式化 JSON 文件并写入磁盘。

        Args:
            project: 要导出的 Project 对象。
            path:    目标文件路径，默认为当前目录的 draft_storyboard.json。

        Returns:
            实际写入的文件绝对路径（pathlib.Path）。
        """
        output_path = Path(path).resolve()

        # 刷新更新时间戳后再序列化
        project = project.model_copy(
            update={"updated_at": datetime.now(timezone.utc)}
        )

        output_path.write_text(
            project.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return output_path

    def load(self, path: str | Path = DEFAULT_PATH) -> Project:
        """
        从 JSON 文件反序列化为 Project 对象。

        Args:
            path: JSON 文件路径，默认为当前目录的 draft_storyboard.json。

        Returns:
            完整的 Project Pydantic 对象。

        Raises:
            FileNotFoundError: 文件不存在时抛出，包含明确路径信息。
            pydantic.ValidationError: JSON 结构不符合 Schema 时抛出。
        """
        input_path = Path(path).resolve()

        if not input_path.exists():
            raise FileNotFoundError(
                f"检查点文件不存在: {input_path}\n"
                "请先调用 export() 生成检查点文件。"
            )

        raw_json = input_path.read_text(encoding="utf-8")
        return Project.model_validate_json(raw_json)
