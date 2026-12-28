"""工具消息改写 —— 让 send_message_to_user 发出的文本也被渲染。

该工具直接走 ``Context.send_message``，不经 OnDecoratingResultEvent（定时任务的输出
全靠它）。这里在工具执行前把 ``messages`` 里的 plain 项解析渲染成 image/file 项，
一次工具调用仍是一条消息，顺序即项顺序。
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from render import bridge
from render.artifacts import Artifact, Text
from render.chain import plan_chain
from render.config import CleanConfig, RenderConfig, SegmentConfig

TOOL_NAME = "send_message_to_user"


async def rewrite_messages(
    messages: list[Any],
    cfg: RenderConfig,
    seg_cfg: SegmentConfig,
    clean_cfg: CleanConfig | None,
    temp_dir: str,
    renderers: dict[type, Callable] | None = None,
) -> list[Any]:
    """渲染 messages 中的 plain 项，其余项原样保留。

    工具只认路径，图片一律落盘：``temp_ttl=0`` 时按最短存活 1 分钟处理，由后台清扫回收。

    Args:
        messages: 工具参数 ``messages``。
        cfg: 渲染配置。
        seg_cfg: 分段配置；切分类开关在此一律视为关闭。
        clean_cfg: 清洗配置，为 None 时跳过清洗。
        temp_dir: 临时文件目录路径，须在工具的本地文件白名单内。
        renderers: 渲染器覆盖层，透传给 plan_chain。

    Returns:
        改写后的 messages；按原顺序，plain 项可能展开为多项。
    """
    if cfg.temp_ttl == 0:
        cfg = replace(cfg, temp_ttl=1)
    # 一次工具调用只发一条消息：切分无从谈起，切开的项还会被首尾相接而丢掉段间换行
    seg_cfg = replace(seg_cfg, divider_mode="不处理", blank_line_mode="不处理")
    rewritten: list[Any] = []
    for entry in messages:
        if not (isinstance(entry, dict) and str(entry.get("type", "")).lower() == "plain"):
            rewritten.append(entry)
            continue
        pipeline = await plan_chain(
            str(entry.get("text", "")), cfg, seg_cfg, clean_cfg, temp_dir, renderers
        )
        if pipeline is None:
            rewritten.append(entry)
            continue
        try:
            artifacts: list[Artifact] = [
                artifact
                async for message in pipeline
                for artifact in message.artifacts
                if not (isinstance(artifact, Text) and not artifact.text.strip())
            ]
        finally:
            pipeline.cancel()
        rewritten.extend(bridge.to_tool_items(artifacts))
    return rewritten
