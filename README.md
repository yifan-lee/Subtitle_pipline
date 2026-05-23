# SubtitlePipeline (Dockerized for NAS)

这是一个极简的、支持断点续传的自动化字幕生成与翻译流水线，专门针对群晖等 NAS 进行了 Docker 化改造。

### 核心特性
- **纯 API 驱动**: 移除所有繁重的本地大模型依赖，全面拥抱轻量化 API。
- **广泛兼容**: 利用 OpenAI 标准协议，原生支持 DeepSeek、ChatGPT、Grok 以及最新版 Gemini API。
- **全自动流水线**: 放视频进 `data/` -> 运行 Docker -> 自动在 `outputs/` 取出视频和对应字幕。
- **断点续传**:
  - 如果目标 `.srt` 文件已经存在于 `outputs/` 中，系统会直接跳过该视频。
  - 如果中间的 `.segments.json` 数据已存在，系统会跳过耗时的语音提取阶段，直接进行翻译。

---

## 快速开始指南

### 1. 准备目录
在您的 NAS (例如 `/volume1/docker/subtitle-pipeline`) 中准备好代码，并确保 `data` 和 `outputs` 文件夹存在。把需要处理的视频放进 `data/`。

### 2. 配置 API (docker-compose.yml)
编辑 `docker-compose.yml` 文件，取消您想使用的大模型 API 注释，并填入您的 `LLM_API_KEY`。

例如，使用 **Gemini**:
```yaml
    environment:
      - LLM_API_KEY=AIzaSyYourGeminiKeyHere
      - LLM_API_BASE=https://generativelanguage.googleapis.com/v1beta/openai/
      - LLM_MODEL=gemini-2.5-flash
```

### 3. 一键运行
在包含 `docker-compose.yml` 的目录下执行：
```bash
docker-compose up --build
```
系统将会自动：
1. 扫描 `data/` 目录下的所有视频。
2. 提取语音并使用 CPU 识别文字（针对 NAS 优化了配置）。
3. 调用您配置好的 API 进行翻译。
4. 将源视频、中间 JSON 数据和生成的 SRT 字幕统一移动到 `outputs/` 目录。
5. 任务结束后容器自动退出，不常驻后台占用资源。

### 可选：双语字幕
如果您希望输出双语字幕，只需修改 `docker-compose.yml` 中的 `command` 参数，加上 `--bilingual`：
```yaml
    command: ["python", "main.py", "--bilingual"]
```
