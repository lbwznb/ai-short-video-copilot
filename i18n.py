"""
i18n.py — 双语支持工具（中文 / English）

使用方式：
    from i18n import t, render_lang_toggle

    render_lang_toggle()          # 在 sidebar 顶部渲染语言切换控件
    st.title(t("标题", "Title"))  # 内联双语字符串
"""
from __future__ import annotations

import streamlit as st


def t(zh: str, en: str) -> str:
    """根据当前语言设置返回对应字符串。默认中文。"""
    return zh if st.session_state.get("lang", "zh") == "zh" else en


def render_lang_toggle() -> None:
    """在侧边栏顶部渲染语言切换 radio，切换后自动 rerun。"""
    lang = st.session_state.get("lang", "zh")
    choice = st.sidebar.radio(
        "🌐",
        ["中文", "English"],
        index=0 if lang == "zh" else 1,
        horizontal=True,
        key="_lang_radio",
        label_visibility="collapsed",
    )
    new_lang = "zh" if choice == "中文" else "en"
    if new_lang != lang:
        st.session_state["lang"] = new_lang
        st.rerun()
