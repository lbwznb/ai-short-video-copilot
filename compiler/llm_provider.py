from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """
    大语言模型提供者的抽象接口。

    遵循依赖倒置原则（DIP）：ScriptCompiler 依赖此抽象，
    而非任何具体实现。未来可无缝替换为 OpenAI、Anthropic、
    本地模型或 MCP Tool 调用，无需修改 Compiler 逻辑。
    """

    @abstractmethod
    def generate_structured(self, system_prompt: str, user_content: str) -> dict:
        """
        调用 LLM，返回符合分镜 JSON Schema 的 Python dict。

        Args:
            system_prompt: 包含角色定义和输出格式约束的系统提示词。
            user_content:  用户输入的原始剧本文本。

        Returns:
            dict，结构为 {"scenes": [{ scene_id, scene_title,
            scene_description, shots: [...] }]}
        """
        ...


class MockLLMProvider(LLMProvider):
    """
    用于本地开发和单元测试的 Mock 实现。
    返回固定的合法结构化数据，无需任何 API Key 或网络请求。
    """

    def generate_structured(self, system_prompt: str, user_content: str) -> dict:
        """返回与输入剧本匹配的固定 mock 分镜结构。"""
        # Mock 数据对应 main.py 中「咖啡馆」测试剧本的合理拆解
        return {
            "scenes": [
                {
                    "scene_id": "S01",
                    "scene_title": "咖啡馆·白天",
                    "scene_description": (
                        "现代都市咖啡馆内景，暖调光线，背景有轻柔爵士乐，"
                        "空间略显安静。氛围带有一丝久别重逢的张力。"
                    ),
                    "shots": [
                        {
                            "shot_id": "S01_SH001",
                            "original_text": "林晓走进咖啡馆，环顾四周，拨了拨头发。",
                            "visual_description": (
                                "一位年轻女性推开咖啡馆玻璃门走入，目光扫视四周，"
                                "右手轻抚额前刘海，神情略显迷茫。"
                            ),
                            "camera_movement": "push_in",
                            "visual_prompt": (
                                "A young woman enters a modern cafe through a glass door, "
                                "looking around the interior, gently tucking her hair aside, "
                                "warm ambient lighting, shallow depth of field, "
                                "cinematic 16:9, photorealistic"
                            ),
                            "tts_dialogue": None,
                        },
                        {
                            "shot_id": "S01_SH002",
                            "original_text": "她坐下来，掏出手机，发现了一条陌生消息。",
                            "visual_description": (
                                "女性坐在靠窗位置，将手机从包中取出置于桌面，"
                                "屏幕亮起，她低头注视手机屏幕，眉头微蹙。"
                            ),
                            "camera_movement": "zoom_in",
                            "visual_prompt": (
                                "A young woman sits by a cafe window, takes out her smartphone, "
                                "screen lights up showing an unknown message notification, "
                                "close-up on face with slight frown, warm bokeh background, "
                                "cinematic 16:9, photorealistic"
                            ),
                            "tts_dialogue": None,
                        },
                        {
                            "shot_id": "S01_SH003",
                            "original_text": "林晓（皱眉）：这是谁发的？",
                            "visual_description": (
                                "女性面部特写，眉头微蹙，嘴唇轻启，"
                                "视线固定在手机屏幕方向。"
                            ),
                            "camera_movement": "static",
                            "visual_prompt": (
                                "Close-up portrait of a young woman with furrowed brows, "
                                "looking at her phone with a puzzled expression, "
                                "soft cafe lighting, shallow focus, cinematic 16:9"
                            ),
                            "tts_dialogue": "这是谁发的？",
                        },
                        {
                            "shot_id": "S01_SH004",
                            "original_text": "角落里，陈明放下咖啡杯，缓缓站起来。",
                            "visual_description": (
                                "咖啡馆角落，一位男性缓慢放下白色咖啡杯，"
                                "椅子轻响，男性身形从座位上站立起来，动作沉稳。"
                            ),
                            "camera_movement": "pull_out",
                            "visual_prompt": (
                                "A man in a cafe corner slowly sets down a white coffee cup, "
                                "stands up from his chair with calm deliberate movement, "
                                "medium shot, warm ambient light, cinematic 16:9, photorealistic"
                            ),
                            "tts_dialogue": None,
                        },
                        {
                            "shot_id": "S01_SH005",
                            "original_text": "陈明（微笑）：是我，好久不见。",
                            "visual_description": (
                                "男性面部中景，嘴角上扬呈现温和笑容，"
                                "目光直视前方（朝向林晓方向）。"
                            ),
                            "camera_movement": "static",
                            "visual_prompt": (
                                "Medium shot of a man with a gentle warm smile, "
                                "looking forward with soft eyes, cafe background blurred, "
                                "warm golden hour lighting, cinematic 16:9, photorealistic"
                            ),
                            "tts_dialogue": "是我，好久不见。",
                        },
                    ],
                }
            ]
        }


class OpenAIProvider(LLMProvider):
    """
    使用 OpenAI JSON mode 返回结构化分镜输出。
    需要：pip install openai
    """

    def __init__(self, model: str = "gpt-4o", api_key: str | None = None) -> None:
        try:
            import openai as _openai
        except ImportError as exc:
            raise ImportError("请先安装：pip install openai") from exc
        self._client = _openai.OpenAI(api_key=api_key)
        self._model = model

    def generate_structured(self, system_prompt: str, user_content: str) -> dict:
        import json
        resp = self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        )
        return json.loads(resp.choices[0].message.content)


class AnthropicProvider(LLMProvider):
    """
    使用 claude-sonnet-4-6 通过 Anthropic SDK 生成结构化分镜。
    需要：pip install anthropic
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        api_key: str | None = None,
    ) -> None:
        try:
            import anthropic as _anthropic
        except ImportError as exc:
            raise ImportError("请先安装：pip install anthropic") from exc
        self._client = _anthropic.Anthropic(api_key=api_key)
        self._model = model

    def generate_structured(self, system_prompt: str, user_content: str) -> dict:
        import json
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=4096,
            system=system_prompt,
            messages=[{"role": "user", "content": user_content}],
        )
        return json.loads(msg.content[0].text)


class OpenAICompatibleProvider(LLMProvider):
    """
    通用 OpenAI 兼容接口提供者基类。
    DeepSeek、Kimi、智谱、通义千问等均可通过此类接入，
    只需传入对应的 base_url 和默认模型名即可。
    需要：pip install openai
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
    ) -> None:
        try:
            import openai as _openai
        except ImportError as exc:
            raise ImportError("请先安装：pip install openai") from exc
        self._client = _openai.OpenAI(api_key=api_key, base_url=base_url)
        self._model = model

    def generate_structured(self, system_prompt: str, user_content: str) -> dict:
        import json
        resp = self._client.chat.completions.create(
            model=self._model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        )
        return json.loads(resp.choices[0].message.content)


class DeepSeekProvider(OpenAICompatibleProvider):
    """
    DeepSeek API（deepseek-chat / deepseek-reasoner）。
    需要：pip install openai
    """

    def __init__(self, model: str = "deepseek-chat", api_key: str = "") -> None:
        super().__init__(
            base_url="https://api.deepseek.com",
            model=model,
            api_key=api_key,
        )


class KimiProvider(OpenAICompatibleProvider):
    """
    Moonshot Kimi API（moonshot-v1-8k / moonshot-v1-32k / moonshot-v1-128k）。
    需要：pip install openai
    """

    def __init__(self, model: str = "moonshot-v1-8k", api_key: str = "") -> None:
        super().__init__(
            base_url="https://api.moonshot.cn/v1",
            model=model,
            api_key=api_key,
        )


class ZhipuProvider(OpenAICompatibleProvider):
    """
    智谱 GLM API（glm-4 / glm-4-flash / glm-4-plus）。
    需要：pip install openai
    """

    def __init__(self, model: str = "glm-4", api_key: str = "") -> None:
        super().__init__(
            base_url="https://open.bigmodel.cn/api/paas/v4",
            model=model,
            api_key=api_key,
        )


class QwenProvider(OpenAICompatibleProvider):
    """
    阿里云通义千问 API（qwen-max / qwen-plus / qwen-turbo）。
    需要：pip install openai
    """

    def __init__(self, model: str = "qwen-max", api_key: str = "") -> None:
        super().__init__(
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            model=model,
            api_key=api_key,
        )
