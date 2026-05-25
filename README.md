# SubtitlePipeline (Web UI Docker版)

这是一个极简的、自带 Web 界面的自动化字幕生成与翻译工具，专门针对群晖等 NAS 的 Docker 环境进行了优化。

### 核心特性
- **一键式 Web 界面**: 启动容器后，通过浏览器访问 `IP:1248`，点击按钮即可开始全自动处理。
- **纯 API 驱动**: 移除繁重的本地大模型，默认使用 OpenAI (`gpt-4o-mini`) 进行极速、高质量的翻译。
- **全自动流水线**: 把视频放进 `data/` -> 点击网页上的运行 -> 自动在 `outputs/` 取出视频和对应字幕。
- **断点续传**:
  - 如果目标 `.srt` 文件已经存在于 `outputs/` 中，系统会自动跳过该视频。
  - 如果中间的 `.segments.json` 数据已存在，系统会跳过耗时的语音提取阶段，直接进入大模型翻译。

---

## 快速开始指南

### 1. 准备目录
在您的 NAS (例如 `/volume1/docker/subtitle-pipeline`) 中准备好代码，并确保存在 `data` 和 `outputs` 文件夹。
把需要处理的视频放进 `data/` 目录。

### 2. 配置 API (docker-compose.yml)
编辑 `docker-compose.yml` 文件，填入您的 OpenAI API Key：
```yaml
    environment:
      - LLM_API_KEY=sk-your_openai_api_key_here
```
*(系统已经默认配置好了 OpenAI 的官方接口和 `gpt-4o-mini` 模型，生成中文字幕。您无需再做其他设置)*

### 3. 一键运行与访问
在包含 `docker-compose.yml` 的目录下执行：
```bash
docker-compose up --build -d
```
启动后，容器将在后台常驻并监听 **1248 端口**。

### 4. 使用 Web UI 处理视频
1. 打开浏览器，访问您 NAS 的 IP 地址加上 1248 端口（例如 `http://192.168.1.100:1248`）。
2. 在网页上，您会看到一个直观的操作界面。
3. 如果需要双语字幕，可以勾选相应的选项（默认是单语中文字幕）。
4. 点击 **"🚀 一键开始处理 (Start Processing)"**。
5. 网页下方的日志框会实时输出当前的处理进度（如音频提取、API翻译等）。
6. 处理完毕后，您就可以去 `outputs/` 文件夹拿取最终的视频和 `.srt` 字幕了！
