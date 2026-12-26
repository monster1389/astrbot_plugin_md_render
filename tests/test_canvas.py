"""版面测试：底色、页面骨架、字体栈与出图。"""
import pytest

from render import canvas, renderer


@pytest.fixture(scope="module", autouse=True)
def _init() -> None:
    """fragment 走共享渲染器，测试前先初始化。"""
    renderer.init(None)


class TestPalette:
    def test_background_is_unified_dark(self):
        """所有自绘图片共用一个底色。"""
        assert canvas.BG == "#1E1E1E"

    def test_page_wraps_body_with_background(self):
        html = canvas.page("<p>正文</p>")
        assert html.startswith("<html><body")
        assert f"background:{canvas.BG}" in html
        assert "<p>正文</p>" in html


class TestFontStack:
    def test_mono_has_fallback_family(self):
        """等宽栈带 monospace 兜底，字体缺失时仍能排。"""
        stack = canvas.font_stack("mono")
        assert stack.endswith("monospace")

    def test_body_stack_is_a_single_family(self):
        """正文栈只给一个族名，兜底由 CSS 的通用族负责。"""
        assert canvas.font_stack("body") == f'"{canvas.font.body_family()}"'


class TestPickWidth:
    def test_keeps_natural_width_when_ratio_holds(self):
        """自然宽已满足比例：不压缩、不拉宽。"""
        assert canvas.pick_width(400, lambda w: 300) == 400

    def test_widens_to_narrowest_width_meeting_ratio(self):
        """高度不随宽度变化时，拉到高宽比刚好不超 MAX_ASPECT 的最窄宽度。"""
        width = canvas.pick_width(400, lambda w: 1000)
        assert 1000 <= canvas.MAX_ASPECT * width
        assert 1000 > canvas.MAX_ASPECT * (width - 1)

    def test_caps_at_max_width_when_unreachable(self):
        assert canvas.pick_width(400, lambda w: 10_000) == canvas.MAX_WIDTH


class TestFragment:
    def test_renders_png(self):
        """片段装成页面后能出图。"""
        png = canvas.fragment("<p>正文</p>", "body{margin:0;font-size:20px}")
        assert png.startswith(b"\x89PNG")
