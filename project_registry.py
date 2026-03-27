"""
project_registry.py — 多项目注册表

职责：
- 枚举 projects/ 目录下所有项目 JSON
- 读写 .active 文件（记录当前激活项目 ID）
- 提供统一的 get_active_path() / set_active() API 供各 page 调用
- 自动迁移遗留的 draft_storyboard.json
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from checkpoint.checkpoint_manager import CheckpointManager
from models.project import Project

_MANAGER = CheckpointManager()


class ProjectRegistry:
    """多项目管理注册表。所有页面通过此类访问当前激活项目路径。"""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.projects_dir = root / "projects"
        self.active_file = self.projects_dir / ".active"
        self.legacy_path = root / "draft_storyboard.json"

    # ── 目录初始化 ────────────────────────────────────────────────────────────

    def _ensure_dir(self) -> None:
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    # ── 项目枚举 ──────────────────────────────────────────────────────────────

    def list_project_paths(self) -> list[Path]:
        """返回 projects/ 目录下所有 JSON 文件，按修改时间降序（最新在前）。"""
        if not self.projects_dir.exists():
            return []
        return sorted(
            self.projects_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )

    def load_all_projects(self) -> list[Project]:
        """加载所有项目，跳过格式损坏的文件。"""
        projects: list[Project] = []
        for path in self.list_project_paths():
            try:
                projects.append(_MANAGER.load(path))
            except Exception:
                pass
        return projects

    # ── 激活项目 ──────────────────────────────────────────────────────────────

    def get_active_id(self) -> Optional[str]:
        """读取当前激活项目 ID，不存在时返回 None。"""
        if self.active_file.exists():
            return self.active_file.read_text(encoding="utf-8").strip() or None
        return None

    def set_active(self, project_id: str) -> None:
        """将指定项目设为激活。"""
        self._ensure_dir()
        self.active_file.write_text(project_id, encoding="utf-8")

    def get_active_path(self) -> Path:
        """返回激活项目 JSON 路径。

        优先级：
        1. projects/{active_id}.json（存在时）
        2. 回退到遗留 draft_storyboard.json
        """
        active_id = self.get_active_id()
        if active_id:
            candidate = self.projects_dir / f"{active_id}.json"
            if candidate.exists():
                return candidate
        return self.legacy_path

    def project_path(self, project_id: str) -> Path:
        return self.projects_dir / f"{project_id}.json"

    # ── 保存 / 删除 ───────────────────────────────────────────────────────────

    def save_project(self, project: Project) -> Path:
        """将 Project 保存到 projects/{project_id}.json 并设为激活项目。"""
        self._ensure_dir()
        path = self.project_path(project.project_id)
        _MANAGER.export(project, path)
        self.set_active(project.project_id)
        return path

    def delete_project(self, project_id: str) -> None:
        """删除指定项目的 JSON 文件；若被删除的是激活项目，则清除激活状态。"""
        p = self.project_path(project_id)
        if p.exists():
            p.unlink()
        if self.get_active_id() == project_id:
            if self.active_file.exists():
                self.active_file.unlink()

    # ── 遗留迁移 ──────────────────────────────────────────────────────────────

    def migrate_legacy(self) -> Optional[str]:
        """若 draft_storyboard.json 存在且尚未被迁移，则复制到 projects/。

        Returns:
            被迁移项目的 project_id，若无需迁移则返回 None。
        """
        if not self.legacy_path.exists():
            return None
        try:
            project = _MANAGER.load(self.legacy_path)
        except Exception:
            return None

        target = self.project_path(project.project_id)
        if not target.exists():
            self._ensure_dir()
            shutil.copy2(self.legacy_path, target)
            if self.get_active_id() is None:
                self.set_active(project.project_id)
            return project.project_id
        return None
