<p align="center">
  <img src="./assets/readme/hero-portfolio.webp" width="100%" alt="Obsidian Home 笔记工作台。三张实机截图展示同一个脚本生成的项目、学习和书影首页。">
</p>

<p align="center">
  <strong>昨天写到哪儿了？打开首页，点回那篇笔记。</strong><br>
  Obsidian Home 从已有的 Markdown 笔记里提取常用入口和待办，用内置 Bases 展示最近编辑。<br>
  <sub>支持 macOS 与 Windows · 本地运行 · 无需社区插件 · 以下均为 Obsidian 实机截图，内容来自三个示例库</sub>
</p>

<p align="center">
  <a href="#读书观影">读书观影</a> ·
  <a href="#备考复习">备考复习</a> ·
  <a href="#项目跟进">项目跟进</a> ·
  <a href="#试跑一次">试跑一次</a> ·
  <a href="#换颜色和调项目">换颜色和调项目</a>
</p>

## 读书观影

**想找那部有冰岛滑板镜头的电影，还记得海报，却忘了片名。** 从画廊认出《白日梦想家》，点开卡片就能接着写影评。首页优先取用笔记里的封面，没配图的散步随笔也有一张自动排版的文字卡。

[![书影工作台实机截图，底部并排展示四张书影封面和两张自动生成的随笔卡片。](./assets/readme/reading.webp)](./assets/readme/reading.webp)

[打开书影样例](./examples/01_读书爱好者) · [看看《白日梦想家》的原笔记](./examples/01_读书爱好者/看过的电影/白日梦想家.md)

## 备考复习

**离考试还有一周，今天该刷哪套卷？** 左边看复习清单，右边找上次整理的错题，下面直接点开试卷。这份学生库只有 9 篇文字笔记，所有卡片封面都由脚本在本地生成。

[![学习工作台实机截图，高数、英语、专业课和论文分列顶部，下方是复习清单、最近更新和六张试卷笔记卡。](./assets/readme/study.webp)](./assets/readme/study.webp)

[打开学生样例](./examples/02_学生党) · [看看复习冲刺计划](./examples/02_学生党/复习冲刺计划.md) · [换成按科目找笔记](#换个布局)

## 项目跟进

**下午五点要确认上线预案，当时记在哪儿了？** 点待办标题就能回到《上线前核对清单》。上方四张卡片分别进入正在推进的项目，下方按项目、会议纪要、周报和产品复盘分组。

[![项目工作台实机截图，上方有官网改版、智能客服、年度复盘和供应链四个项目，底部为全部板块快览。](./assets/readme/work.webp)](./assets/readme/work.webp)

[打开工作样例](./examples/03_工作狂) · [看看上线前核对清单](./examples/03_工作狂/项目推进/Q4官网改版/上线前核对清单.md)

## 试跑一次

> **预览版请使用样例副本。** 当前脚本可能覆盖同名首页和样式、删除封面目录中的 SVG，遇到损坏的配置也会重写文件。请勿直接指向日常使用的库。详见[审查记录](./docs/REVIEW.md)。

### 在 Mac / Windows 上打开第一张首页

1. **选一个样例。** 下载并解压本仓库，在 `examples` 里挑一个文件夹，复制到桌面。把副本改名为「我的试用库」。
2. **生成首页。**
   - **macOS**：双击仓库里的 [一键生成首页.command](./一键生成首页.command)，把桌面上的副本拖进窗口，按回车（使用系统自带 `/usr/bin/python3` 或已安装的 `python3`）。
   - **Windows**：先确认已安装 Python 3（安装时勾选 `Add python.exe to PATH`），然后双击 [一键生成首页.bat](./一键生成首页.bat)，把桌面上的副本拖进窗口按回车（也可以直接把文件夹拖到 `.bat` 图标上）。
3. **自动打开试用库。** 生成完成后会自动为你拉起 Obsidian，并以阅读视图打开「我的工作台首页」（已固定标签）。如果本机未自动拉起，请手动打开 Obsidian 选择「打开本地仓库」指向刚才的副本文件夹——**不要在访达/资源管理器里直接双击 `.md` 单文件**，否则样式表不会加载。
4. **切到阅读视图与固定标签（仅旧库需要）。** 如果是你自己已经在用的老库，打开首页后若看见蓝色引用块，点右上角书本图标（或按 `⌘E` / Windows `Ctrl+E`）切换阅读视图，再右键标签选「固定」即可。

[图 1 · 切换阅读视图](./docs/上手图解/指引01_切到阅读视图.png)　[图 2 · 找到固定选项](./docs/上手图解/指引02_固定首页标签.png)　[图 3 · 回到首页](./docs/上手图解/指引03_固定后随时一键回首页.png)

**哪些内容会自己更新？** 「最近编辑」由 Bases 动态刷新。项目卡、画廊和待办保留生成时的内容。完成任务时，点标题回原笔记勾选，再重跑脚本刷新首页。

## 换颜色和调项目

首页生成后，先在 Obsidian 看一眼。满意就回到终端按回车。想改的话，只有两个选项。

- **1 换颜色**　选暖纸绿、书房青黛或冷灰蓝。自动生成的封面会跟着换色，笔记里原有的图片保留原样。
- **2 调项目**　按想要的顺序输入编号，最多选 6 个。比如列表里 1 是高数、2 是英语、3 是专业课，输入 `3 1`，首页顶部就只留专业课和高数。没选的笔记仍在原处。

[![学生样例实机截图，选择冷灰蓝并输入 3 1 后，顶部只显示专业课笔记和高数试卷与错题。](./assets/readme/study-personalized.webp)](./assets/readme/study-personalized.webp)

每次选完都会更新首页，可以接着改。进入任一选项后，输入 `0` 恢复这一项的自动选择。每个库单独记住偏好，重跑时沿用。手动改过首页正文的话，重跑前请另存一份。

<details>
<summary><strong>命令行试跑和更多布局选项</strong></summary>

### 用命令行试跑

在仓库根目录打开终端。下面的命令会新建临时副本，并在最后打印试用库的位置。

```sh
demo="$(mktemp -d)/我的试用库"
cp -R examples/02_学生党 "$demo"
python3 generate_obsidian_home.py "$demo" --no-menu
printf '%s\n' "$demo"
```

### 换个布局

**同一份学生笔记，考前想按科目找资料怎么办？** 在刚才的终端里继续运行下面这行，页面底部的六张试卷卡就会换成四个科目入口。例如，点「高数试卷与错题」就能打开这组的代表笔记。

```sh
python3 generate_obsidian_home.py "$demo" --bottom folders --no-menu
```

[![同一学生库切换为板块快览后的实机局部截图，四个入口为高数、英语、专业课和期末课程论文。](./assets/readme/study-folders.webp)](./assets/readme/study-folders.webp)

`--no-menu` 跳过交互菜单。命令行里的 `--theme` 和 `--rail` 只对本次生成生效，不覆盖已保存的选择。

| 想改的地方 | 可用选项 |
| --- | --- |
| 改标题 | `--title "我的复习桌"` |
| 换顶部卡片数量 | `--rail 5`，可选 2 至 6，实际数量取决于可用分组 |
| 换底部内容 | `--bottom` 后接 `gallery` 画廊、`folders` 板块、`tags` 标签、`none` 隐藏或 `auto` 自动 |
| 换配色 | `--theme` 后接 `ink` 青黛、`editorial` 暖纸绿或 `studio` 冷灰蓝 |
| 调整用途 | `--archetype` 后接 `reading` 书影、`study` 学习、`work` 工作或 `general` 通用 |

</details>

<details>
<summary><strong>运行环境、文件变动与验证方法</strong></summary>

核心生成器仅依赖 Python 3.8+ 标准库，支持 macOS（[一键生成首页.command](./一键生成首页.command)）与 Windows（[一键生成首页.bat](./一键生成首页.bat)）。已在 macOS、Python 3.9.6 和 Obsidian 1.15.1 实机验证；Windows 启动器已按 UTF-8 / CRLF 编写并兼容路径拖拽，暂未在 Windows 真机实测。

- 生成内容包括 `我的工作台首页.md`、`附件/工作台封面/` 和 `.obsidian/snippets/lazy-home.css`。
- 在菜单中确认调整后，脚本把颜色和项目标识保存在当前库的 `.obsidian/lazy-home.json`。
- 脚本会修改 `.obsidian/core-plugins.json` 与 `.obsidian/appearance.json`，启用 Bases 和样式。删除首页无法撤销这些变动。
- 交互模式生成首页后，若该目录已在 Obsidian 中登记过会通过 `obsidian://` 直接跳转；未登记的新文件夹会在独立预览目录中拉起 Obsidian（不改动你的主库列表），并在缺少 `.obsidian/workspace.json` 时写入默认阅读视图配置。加上 `--no-open` 可跳过自动打开。
- 外链图片可能在阅读视图中发起网络请求。分享首页截图前请检查封面、待办和笔记标题。

在仓库根目录运行测试。第一条检查常规生成，第二条复现[尚未解决的问题](./docs/REVIEW.md)，目前预期会有失败项。测试只操作临时库。

```sh
python3 -m unittest discover -v
python3 -m unittest tests.audit
```

</details>
