from __future__ import annotations

import re
from typing import Dict, List

from models.project import Project
from models.scene import Scene


class RefPromptBuilder:
    """
    从分镜数据中提取角色名，并生成 Gemini 格式的参考图提示词。
    """

    # 匹配中文人名：出现在「对话标记」前（冒号、括号、顿号等）
    _NAME_RE = re.compile(
        r"([\u4e00-\u9fa5]{2,4})"   # 2-4 汉字
        r"(?=[（(【「\s：:])"        # 后跟对话前缀符号或冒号
    )

    def extract_characters(self, project: Project) -> Dict[str, List[str]]:
        """
        从所有 Shot.original_text 中提取角色名。

        Returns:
            ``{角色名: [出现的描述片段列表]}``
        """
        chars: Dict[str, List[str]] = {}
        for scene in project.scenes:
            for shot in scene.shots:
                for match in self._NAME_RE.finditer(shot.original_text):
                    name = match.group(1)
                    if name not in chars:
                        chars[name] = []
                    # 将该分镜的视觉描述作为辅助信息
                    if shot.visual_description not in chars[name]:
                        chars[name].append(shot.visual_description)
        return chars

    def build_character_ref_prompt(
        self,
        name: str,
        descriptors: List[str],
    ) -> str:
        """
        生成 Gemini 格式的角色多视角参考图提示词。
        """
        desc_text = " ".join(descriptors[:3]) if descriptors else ""
        return (
            f"Create a character reference sheet for '{name}'. "
            f"Show the character from 4 angles: front, side (left), back, and three-quarter view. "
            f"All views should be on a clean white background. "
            f"Character context: {desc_text} "
            f"Style: clean flat illustration, consistent proportions across all views, "
            f"professional character design sheet, no shadows, no background."
        )

    def build_background_ref_prompt(self, scene: Scene) -> str:
        """
        生成 Gemini 格式的场景背景参考图提示词。
        """
        return (
            f"Create a background environment reference image for scene: "
            f"'{scene.scene_title}'. "
            f"Description: {scene.scene_description} "
            f"Style: clean cinematic environment concept art, wide establishing shot, "
            f"no characters, no text, high detail, consistent lighting."
        )
