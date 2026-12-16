# Obsidian Home

把现有 Markdown 笔记整理成一个可点击的 Obsidian 首页。脚本按目录、标签和近期修改记录选择项目卡、待办来源和底栏，使用内置 Bases 显示最近编辑的笔记。无需安装社区插件。

> **审查版，仅在一次性副本试用。** 当前脚本可能覆盖同名首页、样式和封面，配置读取失败时还会重写配置。不要直接指向日常笔记库，也不要直接分发给用户。详见[审查记录](docs/REVIEW.md)。

## 先用样例试一次

本机验证环境为 macOS、Python 3.9.6 和 Obsidian 1.15.1。仅用 Python 标准库。Windows 启动流程尚未实测。

在仓库根目录打开终端，复制下面三行。每次使用新的临时目录，不会修改仓库内的样例。

```sh
demo="$(mktemp -d)/我的试用库"
cp -R examples/02_学生党 "$demo"
python3 generate_obsidian_home.py "$demo"
```

终端会打印输出位置。也可以先复制一个样例文件夹，再在 Mac 上双击「一键生成首页.command」，把副本拖进窗口并回车。启动器使用 /usr/bin/python3。

1. 打开 Obsidian，选择「打开本地仓库」，选中刚生成的试用库文件夹。
2. 从左侧文件列表打开「我的工作台首页」。如果看到蓝色引用块，点右上角书本图标，或按 ⌘E 切到阅读视图。[查看图解](docs/上手图解/指引01_切到阅读视图.png)
3. 右键顶部「我的工作台首页」标签，选「固定」。点一张项目卡，再确认原首页标签还在。[固定位置](docs/上手图解/指引02_固定首页标签.png) · [固定后的效果](docs/上手图解/指引03_固定后随时一键回首页.png)

当前版本请手动固定。首页上的任务是快照，**点任务标题进入原笔记勾选**。只有「最近编辑」由 Bases 动态刷新。

## 样例与可选项

| 示例目录 | 笔记 | 预期主题 | 默认底栏 |
|---|---:|---|---|
| [书影与日常](examples/01_读书爱好者) | 11 | ink | 画廊 |
| [学生党](examples/02_学生党) | 9 | editorial | 画廊 |
| [工作项目](examples/03_工作狂) | 9 | studio | 板块快览 |

先看第一版，再按需要在命令末尾加参数，例如 `--rail 5 --bottom tags --theme ink`。重跑会重新生成首页，请先保留自己的修改。

- `--title "我的首页"` 设置标题。
- `--archetype reading|study|work|general` 手动选择内容类型。
- `--theme editorial|ink|studio` 选择主题。
- `--rail 2` 至 `--rail 6` 限制顶部卡片数量，实际张数取决于分组。
- `--bottom auto|folders|gallery|tags|none` 选择自动、目录代表笔记、画廊、标签或隐藏。
- `--pin-home` 在本次实测中没有真正固定标签，请勿依赖。

## 文件与网络

脚本会写入首页、附件/工作台封面、.obsidian/snippets/lazy-home.css、.obsidian/core-plugins.json 和 .obsidian/appearance.json。使用固定参数时还会写入 .obsidian/workspace.json。删除首页不能撤销这些变动。外链图片可能在阅读视图中发起网络请求。

## 验证

```sh
python3 -m unittest discover -v
python3 -m unittest tests.audit
```

第一条检查常规生成。第二条独立核对发布条件，当前应当失败。两个命令均只操作临时库。仓库包含通用生成器、三个合成样例和图文指引。录屏用的创作者定制展厅单独保留在本地。
