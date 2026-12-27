"""on_decorating_result 事件处理测试：管线接入的薄接线测试。"""
import asyncio
import sys
import types
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# conftest.py 已 mock astrbot / astrbot.api / astrbot.api.message_components
# 补上 main.py 额外需要的 astrbot.api.star 和 astrbot.api.event mock

_star = types.ModuleType("astrbot.api.star")


class _MockContext:
    pass


class _MockStar:
    def __init__(self, context=None):
        self.context = context


class _MockStarTools:
    @staticmethod
    def get_data_dir(name: str) -> str:
        return "/tmp/test_md_render"


def _register(*args, **kwargs):
    def decorator(cls):
        return cls
    return decorator


_star.Context = _MockContext
_star.Star = _MockStar
_star.StarTools = _MockStarTools
_star.register = _register
sys.modules["astrbot.api.star"] = _star

_event = types.ModuleType("astrbot.api.event")


class _MockFilter:
    @staticmethod
    def on_decorating_result(priority=1000):
        def decorator(fn):
            return fn
        return decorator


    @staticmethod
    def on_using_llm_tool():
        def decorator(fn):
            return fn
        return decorator


class _MockAstrMessageEvent:
    pass


class _MockResultContentType:
    """与 AstrBot ResultContentType 成员齐平的字符串桩。"""

    LLM_RESULT = "llm_result"
    AGENT_RUNNER_ERROR = "agent_runner_error"
    GENERAL_RESULT = "general_result"
    STREAMING_RESULT = "streaming_result"
    STREAMING_FINISH = "streaming_finish"


class _MockMessageChain:
    def __init__(self):
        self.chain = []


_event.filter = _MockFilter()
_event.AstrMessageEvent = _MockAstrMessageEvent
_event.ResultContentType = _MockResultContentType
_event.MessageChain = _MockMessageChain
sys.modules["astrbot.api.event"] = _event

# AstrBotConfig — main.py 用其做类型标注
import astrbot.api  # noqa: E402

astrbot.api.AstrBotConfig = dict

from astrbot.api.message_components import Image, Plain  # noqa: E402
from astrbot.core.utils.astrbot_path import get_astrbot_temp_path  # noqa: E402

from render.artifacts import Text  # noqa: E402


def _make_event(
    chain: list,
    content_type: str = _MockResultContentType.GENERAL_RESULT,
    model: bool = True,
):
    """构造 mock AstrMessageEvent，携带指定 chain 与结果类型。"""
    result = MagicMock()
    result.chain = chain
    result.result_content_type = content_type
    result.is_model_result.return_value = model
    event = MagicMock()
    event.get_result.return_value = result
    return event


def _make_plugin(context: MagicMock):
    """构造插件实例，cfg 用 MagicMock、clean_cfg 置 None。"""
    from main import MdRenderPlugin

    plugin = MdRenderPlugin(context=context, config={})
    plugin.cfg = MagicMock()
    plugin.seg_cfg = MagicMock()
    plugin.clean_cfg = None
    plugin._log_render_summary = MagicMock()
    return plugin


class TestPipelineWiring:
    """on_decorating_result 只负责接线：plan_chain 与 deliver 两处 seam。"""

    def test_returns_early_when_plan_chain_none(self):
        """plan_chain 返回 None → 原样保留，不交付、不发送。"""
        chain = [Plain("**加粗**")]
        event = _make_event(chain)
        event.unified_msg_origin = "napcat:FriendMessage:1"
        context = MagicMock()
        context.send_message = AsyncMock()

        with patch("main.plan_chain", AsyncMock(return_value=None)) as mock_plan, \
                patch("main.deliver", AsyncMock()) as mock_deliver, \
                patch("main.StarTools") as mock_tools:
            mock_tools.get_data_dir.return_value = "/tmp/test_md_render"
            plugin = _make_plugin(context)
            asyncio.run(plugin.on_decorating_result(event))

        assert mock_plan.await_count == 1
        mock_deliver.assert_not_awaited()
        context.send_message.assert_not_awaited()
        assert event.get_result.return_value.chain is chain

    def test_delivers_with_pipeline(self):
        """plan_chain 返回流水线 → deliver 消费，result.chain 取其返回。"""
        pipeline = MagicMock()
        pipeline.cancel = MagicMock()
        tail = [Text(text="尾条")]
        original_chain = [Plain("原文")]
        event = _make_event(original_chain)
        event.unified_msg_origin = "napcat:FriendMessage:1"
        context = MagicMock()
        context.send_message = AsyncMock()

        cfg = MagicMock()
        seg_cfg = MagicMock()

        with patch("main.plan_chain", AsyncMock(return_value=pipeline)) as mock_plan, \
                patch("main.deliver", AsyncMock(return_value=tail)) as mock_deliver, \
                patch("main.StarTools") as mock_tools:
            mock_tools.get_data_dir.return_value = "/tmp/test_md_render"
            plugin = _make_plugin(context)
            plugin.cfg = cfg
            plugin.seg_cfg = seg_cfg
            asyncio.run(plugin.on_decorating_result(event))

        mock_plan.assert_awaited_once_with(
            "原文", cfg, seg_cfg, None, get_astrbot_temp_path()
        )
        assert mock_deliver.await_count == 1
        assert mock_deliver.await_args[0][1] is pipeline
        assert mock_deliver.await_args[0][2] is seg_cfg
        assert [c.text for c in event.get_result.return_value.chain] == ["尾条"]
        pipeline.cancel.assert_called_once()
        plugin._log_render_summary.assert_called_once_with(pipeline)

    def test_original_components_prepend_first_message_once(self):
        """原链非 Plain 组件只随首条发出的消息走，不重复进入末条。"""
        foreign = Image.fromFileSystem("/tmp/user.png")
        event = _make_event([foreign, Plain("第一段")])
        event.unified_msg_origin = "napcat:FriendMessage:1"
        context = MagicMock()
        context.send_message = AsyncMock()
        tail = [Text(text="尾条")]

        async def fake_deliver(send, pipeline, seg_cfg):
            await send([Text(text="第二条")])
            return tail

        with patch("main.plan_chain", AsyncMock(return_value=MagicMock())), \
                patch("main.deliver", fake_deliver), \
                patch("main.StarTools") as mock_tools:
            mock_tools.get_data_dir.return_value = "/tmp/test_md_render"
            plugin = _make_plugin(context)
            asyncio.run(plugin.on_decorating_result(event))

        sent = context.send_message.await_args.args[1].chain
        assert sent[0] is foreign
        assert [c.text for c in sent[1:]] == ["第二条"]
        assert [c.text for c in event.get_result.return_value.chain] == ["尾条"]

    def test_send_callback_routes_to_context(self):
        """deliver 收到的 send 回调经 context.send_message 发送。"""
        event = _make_event([Plain("原文")])
        event.unified_msg_origin = "napcat:FriendMessage:1"
        context = MagicMock()
        context.send_message = AsyncMock()

        with patch("main.plan_chain", AsyncMock(return_value=MagicMock())), \
                patch("main.deliver", AsyncMock(return_value=[Text(text="a")])) as mock_deliver, \
                patch("main.StarTools") as mock_tools:
            mock_tools.get_data_dir.return_value = "/tmp/test_md_render"
            plugin = _make_plugin(context)
            asyncio.run(plugin.on_decorating_result(event))

            send_fn = mock_deliver.await_args[0][0]
            asyncio.run(send_fn([Text(text="发送")]))

        origin, mc = context.send_message.await_args.args
        assert origin == "napcat:FriendMessage:1"
        assert mc.chain[0].text == "发送"


class TestMessageScope:
    """流式结束与非模型回复的跳过规则。"""

    def _run(
        self,
        content_type: str,
        model: bool,
        model_only: bool,
        chain: list | None = None,
    ):
        """执行一次事件处理，返回 plan_chain 的 mock 与事件本身。"""
        chain = chain if chain is not None else [Plain("hi")]
        event = _make_event(chain, content_type=content_type, model=model)
        event.unified_msg_origin = "napcat:FriendMessage:1"
        context = MagicMock()
        context.send_message = AsyncMock()

        with patch("main.plan_chain", AsyncMock(return_value=MagicMock())) as mock_plan, \
                patch("main.deliver", AsyncMock(return_value=[Text(text="x")])) as mock_deliver, \
                patch("main.StarTools") as mock_tools:
            mock_tools.get_data_dir.return_value = "/tmp/test_md_render"
            plugin = _make_plugin(context)
            plugin.cfg.model_only = model_only
            asyncio.run(plugin.on_decorating_result(event))

        return mock_plan, mock_deliver, event, chain

    def test_streaming_finish_skipped(self):
        """流式结束通知不渲染：内容已在流式阶段发出。"""
        mock_plan, mock_deliver, event, chain = self._run(
            _MockResultContentType.STREAMING_FINISH, model=True, model_only=False
        )
        mock_plan.assert_not_awaited()
        mock_deliver.assert_not_awaited()
        assert event.get_result.return_value.chain is chain

    def test_model_only_skips_non_model_result(self):
        """开启「仅处理模型回复」时，普通消息结果原样放过。"""
        mock_plan, mock_deliver, event, chain = self._run(
            _MockResultContentType.GENERAL_RESULT, model=False, model_only=True
        )
        mock_plan.assert_not_awaited()
        mock_deliver.assert_not_awaited()
        assert event.get_result.return_value.chain is chain

    def test_model_only_processes_model_result(self):
        """开启「仅处理模型回复」时，LLM 回复照常渲染。"""
        mock_plan, _, _, _ = self._run(
            _MockResultContentType.LLM_RESULT, model=True, model_only=True
        )
        assert mock_plan.await_count == 1

    def test_model_only_off_processes_non_model_result(self):
        """关闭时与旧行为一致：普通消息结果也处理。"""
        mock_plan, _, _, _ = self._run(
            _MockResultContentType.GENERAL_RESULT, model=False, model_only=False
        )
        assert mock_plan.await_count == 1


class TestToolHook:
    """on_using_llm_tool 只认 send_message_to_user，参数原地改写。"""

    def _run(self, tool_name: str, tool_args):
        tool = MagicMock()
        tool.name = tool_name
        plugin = _make_plugin(MagicMock())
        rewritten = [{"type": "image", "path": "/x.png"}]
        with patch("main.rewrite_messages", AsyncMock(return_value=rewritten)) as mock_rw:
            asyncio.run(plugin.on_using_llm_tool(MagicMock(), tool, tool_args))
        return mock_rw, rewritten

    def test_rewrites_messages_in_place(self):
        args = {"messages": [{"type": "plain", "text": "```py\nx\n```"}]}
        mock_rw, rewritten = self._run("send_message_to_user", args)
        assert mock_rw.await_count == 1
        assert args["messages"] is rewritten

    def test_ignores_other_tools(self):
        args = {"messages": [{"type": "plain", "text": "x"}]}
        mock_rw, _ = self._run("other_tool", args)
        mock_rw.assert_not_awaited()
