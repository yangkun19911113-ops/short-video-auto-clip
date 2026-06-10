# 同款口播短视频自动剪辑系统

这是一个面向中文口播/实拍素材的短视频自动剪辑工具。它可以把一条或一批视频转成统一的竖版短视频工程，并自动生成字幕、封面标题、章节提示、画中画卡片、发布文案和质检结果。

仓库只包含可运行代码、示例配置和说明，不包含本地生成视频、私人素材、浏览器登录状态、AI 生成响应文件或发布缓存。

## 功能

- 读取视频规格，检查分辨率、帧率、时长、音频轨道和色彩信息。
- 使用 `faster-whisper` 转录中文口播，输出结构化 JSON 字幕。
- 根据转录内容生成封面标题、章节标题、关键词、画中画卡片和发布文案。
- 使用 `ffmpeg` 转成 1080x1920、30fps、bt709；横屏素材会自动模糊铺底并居中主体。
- 生成 HyperFrames HTML 工程并尝试渲染成片。
- HyperFrames 渲染失败时，自动回退到 ffmpeg + ASS 字幕渲染。
- 抽取首帧和关键节点预览图，输出质检 JSON。
- 生成 `发布标题文案话题.docx`。

## 环境要求

- Python 3.10 或更新版本
- Node.js 和 `npx`，用于调用 HyperFrames
- `ffmpeg` 和 `ffprobe`

macOS 可以这样安装基础依赖：

```bash
brew install ffmpeg node
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

如果机器上没有单独安装 `ffmpeg`，代码会尝试使用 `imageio-ffmpeg` 提供的 ffmpeg；但 `ffprobe` 仍建议通过系统包安装。

## 快速开始

1. 克隆仓库并安装依赖：

```bash
git clone <your-repo-url>
cd <repo>
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. 复制配置文件：

```bash
cp config.example.json config.json
```

3. 修改 `config.json`：

```json
{
  "source_dir": "./examples/input_videos",
  "output_dir": "./outputs/demo_run"
}
```

把待处理视频放进 `source_dir`，或把它改成你自己的素材目录。

4. 做环境预检：

```bash
python3 -m auto_clip.cli doctor
```

5. 一键处理：

```bash
python3 run_auto_clip.py -c config.json
```

也可以分步执行：

```bash
python3 transcribe_auto.py -c config.json
python3 build_same_style.py -c config.json
python3 render_same_style.py -c config.json
python3 quality_check.py -c config.json
python3 generate_publish_doc.py -c config.json
```

如果已经有同名转录 JSON，可以放到输出目录的 `转录字幕/视频文件名.json`，然后跳过转录：

```bash
python3 run_auto_clip.py -c config.json --skip-transcribe
```

## 输出目录

```text
输出目录/
  剪好的/
  转录字幕/
  预览图/
  工程/
  核心素材/
  发布标题文案话题.docx
```

## 发布后台配置

如果你要接入自己的归档目录或发布后台，复制示例文件：

```bash
cp publish_backends.example.json publish_backends.json
```

然后按本机实际路径修改。也可以使用环境变量指定另一份配置：

```bash
export AUTO_CLIP_PUBLISH_BACKENDS=/absolute/path/to/publish_backends.json
```

`publish_backends.json` 属于本地配置，默认不会提交到 Git。

## 注意事项

- `config.json`、输出目录、视频、图片、浏览器 profile 和 AI 平台响应文件默认都被 `.gitignore` 排除。
- 首次运行转录时，`faster-whisper` 可能需要下载模型；如果 `local_files_only` 为 `true`，请先把模型缓存到本机。
- HyperFrames 通过 `npx hyperframes render` 调用，首次运行可能需要联网拉取依赖。
- 请只处理你有权使用的视频、音频、字体和图片素材。

## License

MIT
