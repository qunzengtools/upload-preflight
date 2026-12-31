![upload-preflight — YouTube 创作者的发布前 30 秒检查](docs/social-preview-zh.png)

# upload-preflight ✈️

**YouTube 创作者的 30 秒发布前检查工具。**
在发布前发现失效的章节、读不完的字幕和元数据错误——完全离线、免费、
无需账号、无需 API Key。

[▶ 在线试用](https://qunzengtools.github.io/upload-preflight/)（浏览器本地运行，无需安装） · [English](README.md) · [合规说明](docs/COMPLIANCE.md) · MIT 许可证

## 为什么做这个工具

创作者社区里反复出现同样的求助：

- *「我的章节不显示！」*——通常因为第一个时间戳是 `00:01` 而不是
  `00:00`、章节少于 3 个，或某个章节短于 10 秒。
- *「自动字幕一团糟。」*——字幕一闪而过、互相重叠，或一行太长，
  在手机上根本读不完。
- *「每次上传都要忙半天。」*——标题、简介、章节、标签、置顶评论，
  每个视频都要手工重打一遍。

upload-preflight 把这三件麻烦事变成一条本地命令。

## 功能

| 命令 | 作用 |
|---|---|
| `check` | 检查标题、简介、章节、字幕、标签、封面，输出 Markdown/JSON 报告，每条问题都附具体修复方法；有错误时退出码为 `1`，可用于 CI。 |
| `chapters` | 根据**你自己的**字幕停顿生成章节草稿，或校验并自动修复已有章节列表。 |
| `fix-subtitles` | 修复字幕重叠、一闪而过、单行过长；SRT ⇄ VTT 互转。 |
| `pack` | 一键生成上传包：`description.txt`、`chapters.txt`、置顶评论、修复后的字幕、检查报告和发布清单。 |
| `init` | 生成可编辑的示例文件，一分钟上手。 |

检查内容包括 YouTube 的硬性规则（标题 ≤100 字、简介 ≤5000 字、章节须以
`00:00` 开头且至少 3 个、每个 ≥10 秒、超过 60 个话题标签会被全部忽略、
封面尺寸与比例），以及「人性化」问题：字幕阅读速度（字/秒）、单行长度、
全大写标题、连续 `!!!`、夸大承诺、联盟/付费推广未披露等。

## 快速开始

需要 Python 3.10+，**零依赖**。

```bash
git clone https://github.com/qunzengtools/upload-preflight.git
cd upload-preflight
pip install -e .

# 用自带示例试一试
upload-preflight check \
  --title "How I Plan a Week of Videos in 30 Minutes" \
  --description examples/description.txt \
  --subtitles examples/subtitles.srt \
  --tags examples/tags.txt

# 从字幕生成章节草稿（记得人工修改章节标题！）
upload-preflight chapters --from-subtitles examples/subtitles.srt

# 修复字幕并转换格式
upload-preflight fix-subtitles captions.srt -o captions.vtt

# 一键生成上传包
upload-preflight pack \
  --title "How I Plan a Week of Videos" \
  --summary examples/summary.txt \
  --subtitles examples/subtitles.srt \
  --links examples/links.txt \
  --hashtags "CreatorTips, VideoPlanning" \
  --outdir upload-pack
```

不想安装也可以：`PYTHONPATH=src python3 -m upload_preflight --help`

## 合规设计

upload-preflight 只读取**你自己创作**的文件，在**你的电脑**上运行：

- ❌ 不抓取、不下载他人视频或字幕
- ❌ 不刷量、不刷赞、不自动互动
- ❌ 不生成关键词堆砌或误导性元数据——反而会警告夸大承诺、
  话题标签滥用和未披露的推广
- ✅ 无网络访问、无账号、无 API Key、无遥测

根据字幕生成的章节标题只是供人工修改的草稿，最终元数据始终应真实
描述视频内容。规则来源见 [docs/COMPLIANCE.md](docs/COMPLIANCE.md)。

> upload-preflight 是独立开源项目，与 YouTube / Google 无关。平台规则可能
> 变化，请以官方帮助页面为准。

## 相关工具

- [SubClean](https://github.com/qunzengtools/subclean) 专注字幕清理本身：
  修重叠、合并重复、去标签、SRT/VTT/TXT 转换。只处理字幕文件时用
  SubClean；要把标题、简介、章节、标签、封面和字幕整包检查时用
  upload-preflight。
- 更多创作者工具与教程：[qunzeng.com](https://qunzeng.com)

## 开发

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## 许可证

[MIT](LICENSE)
