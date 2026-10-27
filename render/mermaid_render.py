"""Mermaid 图表渲染（本地，mermaidx）。

mermaidx 把真 mermaid.js 跑在进程内的小 JS 引擎里，不装浏览器、不装 Node，
输出与 mermaid-cli 一致。代价是同步、CPU 密集：单张约 0.7 秒，引擎常驻占几十到
一百来兆。引擎内部本来就串行，这里再加一把锁把「一条消息里的多张图」也排成队，
免得同时占住几份内存。

中文字形来自本机字体，规则与 Typst 相同：系统字体只给族名，用户手动放进
``data_dir/fonts`` 的字体才显式注册。族名解析不到时 mermaidx 静默输出豆腐块
而不报错，所以这层解析不能省。
"""
from __future__ import annotations

import threading
from typing import Any

import mermaidx
from novasvg import fonts

from render.font import body_spec, font_family, font_search_dir

# 底盘必须给：默认输出透明底，QQ 客户端会把透明渲染成黑或白，和插件其他图片对不上。
_BACKGROUND = "#1E1E1E"
_THEME = "dark"

# 同一时刻只让一张图进入渲染。引擎自己也会排队，这把锁挡的是内存：
# 一张消息里十几张图时，不该让它们同时各占一份引擎状态。
_lock = threading.Lock()

# 已注册给 novasvg 的手动字体路径，避免每次渲染重复解析字体文件。
_registered: set[str] = set()


def _family() -> str | None:
    """取 mermaid 要用的中文字体族名，顺手注册手动放置的字体。

    Returns:
        可塞进 mermaid 配置的族名；本机没有可用字体时返回 None。
    """
    spec = body_spec()
    if spec is None:
        return None
    family = font_family(spec)
    if family is None:
        return None
    if font_search_dir(spec) and spec.path not in _registered:
        fonts.add_font_face_from_file(family, False, False, spec.path)
        _registered.add(spec.path)
    return family


def _render_png(code: str) -> bytes:
    """把 mermaid 源码渲染为 PNG。

    Args:
        code: mermaid 源码。

    Returns:
        PNG 图片字节。

    Raises:
        RuntimeError: 源码无法渲染（语法错、标签不受支持）。
    """
    family = _family()
    diagram = mermaidx.render(
        code,
        theme=_THEME,
        config={"themeVariables": {"fontFamily": family}} if family else None,
    )
    return diagram.png(background=_BACKGROUND)


def render_mermaid(seg: Any) -> bytes:
    """把 mermaid 代码块渲染为 PNG。

    Args:
        seg: MermaidBlock 实例，含 code 属性。

    Returns:
        PNG 图片字节。

    Raises:
        RuntimeError: 源码无法渲染，由上层降级为 .md 或原文。
    """
    code = getattr(seg, "code", "")
    with _lock:
        return _render_png(code)
