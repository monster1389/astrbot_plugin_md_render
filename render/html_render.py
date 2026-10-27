"""HTML 文档渲染（pytakumi，无浏览器）。

pytakumi 不解析 HTML 里的 ``<style>`` 标签，样式必须抽出来经 ``stylesheets``
参数传入才会生效；字体由 ``render.renderer.init()`` 统一注册，否则中文是豆腐块。

文档的底色与字体由文档自身的样式决定，插件不覆盖——这是「渲染别人的文档」
该有的语义。

静态渲染不执行 ``<script>``、不推进 CSS 动画；这类页面画出来会缺内容，
所以渲染前先把命中项记进日志，出图行为不变。
"""
from __future__ import annotations

import re
from typing import Any

from astrbot.api import logger

from render import renderer

_STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.DOTALL | re.IGNORECASE)

# 只在浏览器里生效、静态出图会丢内容的两类写法。
_HAZARDS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"<script\b", re.IGNORECASE), "JavaScript"),
    (re.compile(r"@keyframes\b|animation\s*:", re.IGNORECASE), "CSS 动画"),
)


def extract_styles(html: str) -> str:
    """抽取 HTML 中所有 ``<style>`` 块的内容。

    Args:
        html: 完整 HTML 文本。

    Returns:
        拼接后的 CSS 文本；没有 style 块时返回空串。
    """
    return "\n".join(match.group(1) for match in _STYLE_RE.finditer(html))


def static_hazards(html: str) -> list[str]:
    """列出静态渲染不会执行、可能导致图上缺内容的部分。

    Args:
        html: 完整 HTML 文本。

    Returns:
        命中的类别标签，按定义顺序去重；没有命中返回空列表。
    """
    return [label for pattern, label in _HAZARDS if pattern.search(html)]


def render_html(seg: Any) -> bytes:
    """把 HTML 文档渲染为 PNG。

    含脚本或 CSS 动画时打一条 WARN：静态渲染不会执行它们，图上可能缺内容。

    Args:
        seg: HtmlDoc 实例，含 code 属性。

    Returns:
        PNG 图片字节。
    """
    html: str = getattr(seg, "code", "")
    hazards = static_hazards(html)
    if hazards:
        logger.warning(
            "HTML 含 %s，静态渲染不会执行，图上可能缺内容", "、".join(hazards)
        )
    return renderer.render_page(
        html, extract_styles(html), width=renderer.HTML_WIDTH
    )
