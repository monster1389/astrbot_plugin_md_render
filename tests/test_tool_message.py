"""render/tool_message.py 测试：send_message_to_user 的 messages 改写。"""
import asyncio

from factories import clean_cfg, render_cfg, segment_cfg

from render.parser import CodeBlock
from render.tool_message import rewrite_messages

_PNG = b"\x89PNG-fake"


async def _fake(seg):
    return _PNG


def _rewrite(messages, tmp_path, **modes):
    cfg = render_cfg(**modes)
    return asyncio.run(
        rewrite_messages(
            messages, cfg, segment_cfg(), None, str(tmp_path), {CodeBlock: _fake}
        )
    )


def test_plain_code_block_becomes_image_item(tmp_path, no_quantize):
    out = _rewrite(
        [{"type": "plain", "text": "前文\n```py\nx=1\n```\n后文"}],
        tmp_path,
        code="渲染图像",
    )
    assert [m["type"] for m in out] == ["plain", "image", "plain"]
    assert out[1]["path"].startswith(str(tmp_path))
    with open(out[1]["path"], "rb") as f:
        assert f.read() == _PNG


def test_non_plain_items_pass_through_in_order(tmp_path, no_quantize):
    img = {"type": "image", "path": "/a.png"}
    out = _rewrite(
        [img, {"type": "plain", "text": "```py\nx\n```"}, {"type": "file", "path": "/b"}],
        tmp_path,
        code="渲染图像",
    )
    assert [m["type"] for m in out] == ["image", "image", "file"]
    assert out[0] is img


def test_split_config_does_not_split_text_items(tmp_path):
    text = "标题\n\n1. 甲\n2. 乙\n\n---\n\n总结"
    out = asyncio.run(
        rewrite_messages(
            [{"type": "plain", "text": text}],
            render_cfg(),
            segment_cfg(divider_mode="切分", blank_line_mode="切分"),
            clean_cfg(),
            str(tmp_path),
        )
    )
    joined = "".join(m["text"] for m in out)
    assert "标题\n甲" in joined
    assert joined.endswith("\n总结")


def test_untouched_plain_kept_as_is(tmp_path):
    plain_msg = {"type": "plain", "text": "普通文本"}
    assert _rewrite([plain_msg], tmp_path)[0] is plain_msg
