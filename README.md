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

### 方式一：群晖 Docker（API 模式）
由于群晖 NAS 通常没有强劲的显卡，我们建议使用基于 OpenAI 接口（如 GPT-4o-mini 或 DeepSeek 等 API）的方式运行：

1. **准备目录**
   在您的 NAS 中准备好代码，并确保存在 `data` 和 `outputs` 文件夹。把视频放进 `data/`。
2. **配置 API (docker-compose.yml)**
   填入您的 API Key：
   ```yaml
       environment:
         - LLM_API_KEY=sk-your_openai_api_key_here
   ```
3. **一键运行与访问**
   ```bash
   docker-compose up --build -d
   ```
   然后访问 `http://群晖IP:1248` 打开网页控制台进行处理。

---

### 方式二：Mac 本地原生运行（脱机 MLX 模式）
如果您想利用 Mac Studio 或 M 系列芯片强大的**统一内存**在本地直接脱机运行（无需充值 API，推荐使用 Qwen2.5）：

1. **安装本地依赖**
   在您的 Mac 终端运行：
   ```bash
   uv pip install mlx-lm
   ```
2. **直接运行本地脚本**
   把视频放入 `data/` 文件夹后，直接使用 uv 执行：
   ```bash
   uv run python main_local.py
   ```
   *(该脚本会自动下载并加载 Qwen2.5-32B 满血模型进行高质量日剧/动漫翻译。若需要双语字幕，请运行 `uv run python main_local.py --bilingual`)*
