# Markdown 渲染

代码块、表格、表达式、HTML、Mermaid 在聊天里直接变成图。渲染在本机完成，不用浏览器。

小、轻、快。先给图，图不够再给源码文件。

![效果](docs/demo/overview.png)

## 启用

在 AstrBot 插件市场搜索「Markdown 渲染」安装；或把仓库克隆到 AstrBot 的 `data/plugins/` 目录，重启 AstrBot。

装完再改两个 AstrBot 设置：

1. 关闭「配置文件 → 扩展功能 → 启用分段回复」。
2. 开启流式输出时，把「不支持流式回复的平台」设为「关闭流式回复」。

## 默认行为

不改配置时，块级内容按这张表处理：

| 内容 | 默认模式 | 收到什么 |
|------|----------|----------|
| 代码块 | 渲染且md文件 | 一张图，加一个 `.md` 源码文件 |
| 表格 | 渲染图像 | 一张图；格内的 `$...$` 也画成公式 |
| 表达式 | 渲染图像 | 一张图 |
| Mermaid | 渲染图像 | 一张图 |
| HTML 文档 | 渲染图像 | 一张图 |

定时任务等主动消息由 send_message_to_user 工具发出，不经常规回复管线。插件在工具执行前改写它的 `messages`，把其中的 markdown 同样渲染成图片或文件；一次工具调用仍是一条消息。渲染产物放在 AstrBot 的 `data/temp`，这是该工具允许发送的本地目录。

<table>
  <tr>
    <td valign="top">
      代码块、表格、块级表达式、HTML 文档、Mermaid 图表各自独立成条。<br><br>
      行内表达式与相邻文字合成一条，图片插在文字原位。<br><br>
      空行与 <code>---</code> 按分段配置切分，纯文本保持单条。
    </td>
    <td width="260"><img src="docs/demo/chat-strip.jpg" width="260"></td>
  </tr>
</table>

## 配置

面板最上层是「仅处理模型回复」，其余分三块。

### 根级

| 配置项 | 默认 | 说明 |
|--------|------|------|
| 仅处理模型回复 | 关 | 只渲染 LLM 与 Agent 的回复，其它插件与内置命令的消息原样发出 |

### 渲染

| 配置项 | 默认 | 可选值 |
|--------|------|--------|
| 代码块 | 渲染且md文件 | 不处理 / 渲染图像 / 渲染且保留原文 / 渲染且md文件 / 仅md文件 |
| 表格 | 渲染图像 | 不处理 / 渲染图像 / 渲染且保留原文 / 渲染且md文件 / 仅md文件 |
| 表达式 | 渲染图像 | 不处理 / 渲染图像 / 渲染且保留原文 |
| Mermaid | 渲染图像 | 不处理 / 渲染图像 / 渲染且保留原文 / 渲染且md文件 / 仅md文件 |
| HTML | 渲染图像 | 不处理 / 渲染图像 / 渲染且保留原文 |
| 临时文件存活 | 3 | 整数，单位为分钟 |


### 分段

| 配置项 | 默认 | 可选值 |
|--------|------|--------|
| 分隔线 | 切分 | 不处理 / 切分 |
| 连续换行 | 切分 | 不处理 / 切分 |
| 发送延时 | 开 | 开 / 关 |


### 清洗

| 默认开 | 默认关 |
|--------|--------|
| 加粗、斜体、删除线、行内代码、链接、标题、无序列表、有序列表、引用、图片、分隔线、连续换行 | 代码块、表格、表达式 |


| 格式 | 语法 | 清洗后 |
|------|------|--------|
| 加粗 | `**text**` | `text` |
| 斜体 | `*text*` | `text` |
| 删除线 | `~~text~~` | `text` |
| 行内代码 | `` `text` `` | `text` |
| 链接 | `[text](url)` | `text (url)` |
| 标题 | `# text` | `text` |
| 无序列表 | `- item` | `item` |
| 有序列表 | `1. item` | `item` |
| 引用 | `> text` | `text` |
| 图片 | `![alt](url)` | `alt (url)` |

| 元素 | 语法 | 清洗后 |
|------|------|--------|
| 代码块 | ` ```py\ncode\n``` ` | `code` |
| 表格 | 表格原文 | 竖线保留，去掉表头分隔行 |
| 表达式 | `$E=mc^2$` / `$$...$$` | `E=mc^2` |

清洗基于 markdown-it-py 的 CommonMark 解析，颜表情里的 `*` 不会被当作斜体。

## 字体

插件自动发现系统字体，AstrBot 官方镜像自带 Noto Sans CJK，通常不需要配置。想要更整齐的代码观感，可以装 Sarasa Mono SC，见 [docs/fonts.md](docs/fonts.md)。

## 架构

实线是数据流，虚线是依赖。

```mermaid
flowchart TB
  subgraph 入口
    main["main.py<br/>接线 · 拆链 · 留尾"]
  end
  subgraph 桥接与产物
    bridge["bridge.py<br/>组件 ↔ 产物<br/>唯一 import message_components 处"]
    art["artifacts.py<br/>Text / Picture / SourceFile / Message"]
  end
  subgraph 解析与清洗
    parser["parser.py<br/>围栏 · 公式 · 占位符"]
    tdom["table_domain.py<br/>表格 token → Table"]
    ifmt["inline_format.py<br/>格式状态机"]
    mdc["md_cleaner.py<br/>清洗"]
  end
  subgraph 登记
    reg["elements.py<br/>元素注册表"]
    cfg["config.py<br/>配置载入与校验"]
  end
  subgraph 流水线与送达
    chain["chain.py<br/>分组 · 并发 · 组装产物"]
    png["png.py<br/>量化 · 读尺寸"]
    ts["tempstore.py<br/>临时文件"]
    tool["tool_message.py<br/>工具消息改写"]
    deliv["deliver.py<br/>逐条发出 · 末条留尾"]
  end
  subgraph 渲染器
    code["code_render.py"]
    table["table_render.py"]
    html["html_render.py"]
    expr["expr_render.py"]
    mmd["mermaid_render.py"]
  end
  subgraph 出图口与版面
    rend["renderer.py<br/>takumi 单例"]
    cvs["canvas.py<br/>底色 · 字号 · 骨架"]
    font["font.py<br/>发现 · 族名 · 度量"]
  end

  main -->|"组件"| bridge
  main -->|"工具参数"| tool
  tool -->|文本| chain
  tool -.-> bridge
  bridge -->|文本| parser
  parser -->|片段| chain
  chain -->|"产物"| art
  art -.->|"bridge 读产物"| bridge
  bridge -->|组件| deliv
  chain --> png
  chain -.-> code & table & html & expr & mmd
  reg -.-> chain
  cfg -.-> reg
  ts -.-> reg
  parser -.-> tdom
  tdom -.-> ifmt
  mdc -.-> ifmt
  code -.-> cvs
  table -.-> cvs
  html -.-> rend
  expr -.-> cvs
  expr -.-> png
  cvs -.-> rend
  cvs -.-> font
  rend -.-> font
  table -.-> expr

  classDef deep fill:#0f172a,color:#e2e8f0,stroke:#0f172a;
  classDef mid fill:#e0e7ff,stroke:#6366f1,color:#312e81;
  classDef leaf fill:#f1f5f9,stroke:#94a3b8,color:#334155;
  class main,deliv deep;
  class bridge,art,parser,tdom,ifmt,mdc,reg,cfg,chain,png,ts,tool,code,table,html,expr,mmd mid;
  class rend,cvs,font leaf;
```

深色为入口与出口，中色为元素域与渲染器，浅色为出图口与版面。
