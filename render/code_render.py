"""代码块渲染。

高亮仍由 pygments 负责：``HtmlFormatter(nowrap=True)`` 产出带 CSS 类的 span，
配色由同一 formatter 的 ``get_style_defs`` 生成，样式只有一处来源；图片交给
``render.renderer`` 的唯一出图口（pytakumi，无浏览器）。

宽度由 ``canvas.pick_width`` 按内容选，超长行在 CSS 里折行，不做二次渲染。
"""
from __future__ import annotations

import math

from astrbot.api import logger
from PIL import ImageFont
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

from render import canvas
from render.font import find_font_spec, mono_measure_font

_STYLE = "material"
_PAD = 27
_LINE_HEIGHT = 53  # 与 pillow 版一致：字号 38 的字高 + 8px 行间距
_TAB_SIZE = 4

# 空代码块要占一行，否则图片只剩内边距
_BLANK = "&#8203;"


def _css(stack: str) -> str:
    """拼出代码块样式表。

    Args:
        stack: CSS 字体栈，来自版面层。

    Returns:
        CSS 文本。
    """
    return f"""
html,body{{margin:0;padding:0;background:{canvas.BG};}}
pre.hl{{margin:0;padding:{_PAD}px;font-family:{stack};
  font-size:{canvas.CODE_SIZE}px;line-height:{_LINE_HEIGHT}px;tab-size:{_TAB_SIZE};
  white-space:pre-wrap;overflow-wrap:anywhere;
  background:{canvas.BG};}}
pre.hl span[class]{{font-style:normal;font-weight:normal;}}
"""


def _lexer(lang: str):
    """按语言标注取 lexer。

    Args:
        lang: 代码块语言标注，空串表示未标注。

    Returns:
        pygments lexer；没有对应 lexer 时为纯文本 lexer。
    """
    try:
        return get_lexer_by_name(lang)
    except ClassNotFound:
        # 不猜：guess_lexer 会把 mermaid 认成 ECLLexer、调用树认成 ScdocLexer，
        # 出来的颜色与内容无关，不如按纯文本渲染。
        logger.warning("代码块语言 '%s' 无对应 lexer，按纯文本渲染", lang)
        return TextLexer()


def build_page(code: str, lang: str) -> tuple[str, str]:
    """把代码块转成待渲染的 HTML 与样式表。

    pygments 的 ``nowrap`` 输出恒带一个尾部换行，在 ``<pre>`` 里会多渲染出
    一行空白；代码首尾的空行 pillow 版也是吞掉的，这里同样剥掉。

    Args:
        code: 代码原文。
        lang: 代码块语言标注，空串表示未标注。

    Returns:
        (HTML 片段, CSS 文本)。

    Raises:
        RuntimeError: 系统与插件目录都没有可用字体。
    """
    spec = find_font_spec()
    if spec is None:
        raise RuntimeError("未找到可用字体，无法渲染代码块")
    formatter = HtmlFormatter(style=_STYLE, nowrap=True, cssclass="hl")
    body = highlight(code.rstrip("\n"), _lexer(lang), formatter).rstrip("\n")
    fragment = f'<pre class="hl">{body or _BLANK}</pre>'
    return fragment, formatter.get_style_defs(".hl") + _css(canvas.font_stack("mono"))


def _height(lines: list[str], mono: ImageFont.FreeTypeFont, width: int) -> int:
    """估算代码块在给定画布宽度下的高度（不渲染）。

    Args:
        lines: 展开制表符后的代码行。
        mono: 等宽字体度量对象。
        width: 画布宽度（像素）。

    Returns:
        估算的图高（像素）。
    """
    inner = max(1, width - 2 * _PAD)
    rows = sum(max(1, math.ceil(mono.getlength(line) / inner)) for line in lines)
    return rows * _LINE_HEIGHT + 2 * _PAD


def render_code(seg: object) -> bytes:
    """渲染代码块为 PNG 图片。

    Args:
        seg: CodeBlock 实例，含 lang 和 code 属性。

    Returns:
        PNG 图片字节。

    Raises:
        RuntimeError: 系统与插件目录都没有可用字体。
    """
    lang: str = getattr(seg, "lang", "") or ""
    code: str = getattr(seg, "code", "")
    fragment, css = build_page(code, lang)
    lines = code.rstrip("\n").expandtabs(_TAB_SIZE).split("\n")
    mono = mono_measure_font(canvas.CODE_SIZE)
    natural = math.ceil(max(mono.getlength(line) for line in lines)) + 2 * _PAD
    width = canvas.pick_width(natural, lambda w: _height(lines, mono, w))
    return canvas.fragment(fragment, css, width=width)
