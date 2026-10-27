# 字体

插件要两种中文字体：画代码要等宽的（每个字母一样宽），画表格要比例的（字宽跟着内容走）。
两者都在系统里自动发现，AstrBot 官方镜像自带 Noto Sans CJK，一个文件里两样都有，通常什么都不用做。

想换代码的观感可以装 Sarasa Mono SC：中英文严格 2:1 等宽，比系统等宽体更整齐。它只影响代码块与公式
——表格正文要比例体，Sarasa 是等宽的，不参与。

## 安装 Sarasa Mono SC

```bash
# 1) 下载压缩包，约 68MB。GitHub 直连不稳时走镜像，镜像失败换注释里的直连
wget https://gh-proxy.com/https://github.com/be5invis/Sarasa-Gothic/releases/download/v1.0.27/SarasaMonoSC-TTF-1.0.27.7z
# 直连：wget https://github.com/be5invis/Sarasa-Gothic/releases/download/v1.0.27/SarasaMonoSC-TTF-1.0.27.7z

# 2) 解压出 Regular 字重，约 25MB，只需要这一个文件。没有 7z 先装：apt-get install -y p7zip-full
7z e SarasaMonoSC-TTF-1.0.27.7z SarasaMonoSC-Regular.ttf

# 3) 放进插件字体目录。数据目录就是 AstrBot 面板里显示的那个路径
mkdir -p "<数据目录>/plugin_data/astrbot_plugin_md_render/fonts"
mv SarasaMonoSC-Regular.ttf "<数据目录>/plugin_data/astrbot_plugin_md_render/fonts/"
```

放好之后在 AstrBot 面板里重启 AstrBot 生效。

其它中文字体也可以：重命名为 `SarasaMonoSC-Regular.ttf` 放进同一目录。插件不会在运行时下载或解压字体。

## 确认命中了哪个

在插件目录下执行：

```bash
python3 -c "
from render import font
font.init_font('<数据目录>/plugin_data/astrbot_plugin_md_render')
print('代码:', font.find_font_spec(), font.font_family(font.find_font_spec()))
print('正文:', font.body_spec(), font.body_family())
"
```

三行结果怎么读：

- 「代码」指向 `fonts/SarasaMonoSC-Regular.ttf`：手动字体生效。
- 「代码」「正文」都指向系统 Noto：没放手动字体，或放的位置不对。
- 任何一行出现 `DejaVu`：系统里没有中文字体，那部分中文会变方块。

表格、正文与 Mermaid 图表都走「正文」这一行；代码块与公式走「代码」这一行。

## HTML 文档

HTML 文档的字体由文档自己的 CSS 决定，插件只负责把找到的字体都注册进去。所以文档里写 `font-family: "Noto Sans CJK SC"` 或 `"Sarasa Mono SC"` 都能命中；族名写错不会报错，会静默回退到默认字体。
