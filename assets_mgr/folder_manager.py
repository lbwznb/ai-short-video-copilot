from __future__ import annotations

from pathlib import Path

from models.project import Project


class FolderManager:
    """
    项目目录脚手架。

    负责按规范在 root/assets/{project_id}/ 下创建所有子目录。
    """

    def setup_project(self, project: Project, root: Path) -> None:
        """
        初始化项目的完整目录结构：
        - assets/{project_id}/refs/        角色/背景参考图
        - assets/{project_id}/grids/       格图原图 + 切割结果
        - assets/{project_id}/{shot_id}/   各分镜视频/音频资产
        """
        base = root / "assets" / project.project_id
        self.refs_dir(project.project_id, root).mkdir(parents=True, exist_ok=True)
        self.grids_dir(project.project_id, root).mkdir(parents=True, exist_ok=True)
        for scene in project.scenes:
            for shot in scene.shots:
                self.shot_dir(project.project_id, shot.shot_id, root).mkdir(
                    parents=True, exist_ok=True
                )

    def shot_dir(self, project_id: str, shot_id: str, root: Path) -> Path:
        return root / "assets" / project_id / shot_id

    def refs_dir(self, project_id: str, root: Path) -> Path:
        return root / "assets" / project_id / "refs"

    def grids_dir(self, project_id: str, root: Path) -> Path:
        return root / "assets" / project_id / "grids"
