"""Mermaid 渲染测试（本地 mermaidx：打桩为主，一条真渲染冒烟）。"""
from unittest.mock import MagicMock

import pytest

from render import mermaid_render
from render.font import FontSpec
from render.parser import MermaidBlock

_PNG = b"\x89PNG\r\n\x1a\nfake"
_SYSTEM_FONT = FontSpec("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2)
_MANUAL_FONT = FontSpec("/data/plugin/fonts/SarasaMonoSC-Regular.ttf")


def _diagram(png: bytes = _PNG) -> MagicMock:
    """打桩 mermaidx 的 Diagram：只关心 png() 的入参与返回值。"""
    diagram = MagicMock()
    diagram.png.return_value = png
    return diagram


@pytest.fixture
def stub(monkeypatch):
    """把 mermaidx 换成打桩对象，返回 (render 桩, Diagram 桩)。"""
    diagram = _diagram()
    render = MagicMock(return_value=diagram)
    monkeypatch.setattr(mermaid_render.mermaidx, "render", render)
    monkeypatch.setattr(mermaid_render, "_registered", set())
    return render, diagram


def _use_font(monkeypatch, spec, family, search_dir=None):
    """假装字体发现的结果是给定的字体。"""
    monkeypatch.setattr(mermaid_render, "body_spec", lambda: spec)
    monkeypatch.setattr(mermaid_render, "font_family", lambda _spec: family)
    monkeypatch.setattr(mermaid_render, "font_search_dir", lambda _spec: search_dir)


class TestRender:
    def test_returns_png_bytes(self, stub, monkeypatch):
        render, _diagram_stub = stub
        _use_font(monkeypatch, _SYSTEM_FONT, "Noto Sans CJK SC")
        assert mermaid_render.render_mermaid(MermaidBlock(code="graph LR")) == _PNG
        assert render.call_count == 1

    def test_passes_source_and_theme(self, stub, monkeypatch):
        render, diagram = stub
        _use_font(monkeypatch, _SYSTEM_FONT, "Noto Sans CJK SC")
        mermaid_render.render_mermaid(MermaidBlock(code="graph LR\n  A-->B"))
        assert render.call_args.args[0] == "graph LR\n  A-->B"
        assert render.call_args.kwargs["theme"] == "dark"
        assert diagram.png.call_args.kwargs["background"] == "#1E1E1E"

    def test_system_font_goes_in_by_name_only(self, stub, monkeypatch):
        """系统字体只传族名，不注册——注册 .ttc 只能拿到第 0 个 face，字形反而不对。"""
        render, _diagram_stub = stub
        fonts = MagicMock()
        monkeypatch.setattr(mermaid_render, "fonts", fonts)
        _use_font(monkeypatch, _SYSTEM_FONT, "Noto Sans CJK SC")
        mermaid_render.render_mermaid(MermaidBlock(code="graph LR"))
        assert render.call_args.kwargs["config"] == {
            "themeVariables": {"fontFamily": "Noto Sans CJK SC"}
        }
        assert fonts.add_font_face_from_file.call_count == 0

    def test_manual_font_is_registered_once(self, stub, monkeypatch):
        """手动放进 data_dir 的字体 novasvg 找不到，必须显式注册；同一路径只注册一次。"""
        render, _diagram_stub = stub
        fonts = MagicMock()
        monkeypatch.setattr(mermaid_render, "fonts", fonts)
        _use_font(monkeypatch, _MANUAL_FONT, "Sarasa Mono SC", search_dir="/data/plugin/fonts")
        for _ in range(2):
            mermaid_render.render_mermaid(MermaidBlock(code="graph LR"))
        fonts.add_font_face_from_file.assert_called_once_with(
            "Sarasa Mono SC", False, False, _MANUAL_FONT.path
        )
        assert render.call_args.kwargs["config"] == {
            "themeVariables": {"fontFamily": "Sarasa Mono SC"}
        }

    def test_no_font_leaves_mermaid_default(self, stub, monkeypatch):
        """一个中文字体都没有时不塞 fontFamily，交给 mermaid 自己的字体栈。"""
        render, _diagram_stub = stub
        _use_font(monkeypatch, None, None)
        mermaid_render.render_mermaid(MermaidBlock(code="graph LR"))
        assert render.call_args.kwargs["config"] is None

    def test_render_error_propagates(self, stub):
        """渲染失败不吞，交给上层降级。"""
        stub[0].side_effect = RuntimeError("Parse error on line 1")
        with pytest.raises(RuntimeError, match="Parse error"):
            mermaid_render.render_mermaid(MermaidBlock(code="graph LR\n  A[ ((("))


class TestRealRender:
    def test_chinese_diagram_renders_png(self):
        """真跑 mermaidx：中文标签出一张真 PNG。字形对不对靠人眼，这里只兜住能出图。"""
        png = mermaid_render.render_mermaid(
            MermaidBlock(code="graph LR\n  请求[请求] --> 渲染[渲染] --> 发送[发送]")
        )
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(png) > 1000
