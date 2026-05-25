# 🎬 Subtitle Pipeline

本项目现已拆分为两大独立的微服务架构模块，以完美匹配“NAS音频提取”与“Mac大模型翻译”的分布式工作流。

## 架构说明

1. **Docker 端 (音频提取)**:
   - **用途**：部署在 NAS（如群晖）或云服务器上，专门利用 CPU 进行音频提取和语音识别（Whisper）。
   - **输入**：`data/` 文件夹下的视频文件。
   - **输出**：在 `data/` 文件夹下生成同名的 `.segments.json` 文件。
   - **特点**：带有 Web 交互界面，一键处理，无需任何 API Key，极低内存消耗。

2. **Mac 本地端 (大模型翻译)**:
   - **用途**：运行在拥有强大统一内存的 Mac (M系列芯片) 上，利用 MLX 运行 Qwen2.5-32B 满血大模型。
   - **输入**：将 NAS 生成的 `.segments.json` 文件放入 Mac 的 `data/` 文件夹。
   - **输出**：在 `data/` 文件夹下生成翻译好的 `.srt` 字幕文件。
   - **特点**：全离线运行，结合前后5句话的“滑动窗口”上下文感知翻译，画质极高，完全免费。

---

## 使用指南：步骤 1 - NAS 端音频提取

本功能在 `feature/docker` 分支上维护。

1. **准备与配置**
   在您的 NAS 中克隆本项目，并确保存在 `data` 文件夹。
   把需要处理的视频放进 `data/` 目录。
   在生成 Container 时，**只需要设置一个 Volume 映射**：
   - 将本地的 `data` 文件夹映射到容器的 `/app/data`。

2. **一键运行**
   ```bash
   docker-compose up --build -d
   ```
   启动后，容器将在后台常驻并监听 **1248 端口**。

3. **网页操作**
   - 访问 `http://您的NAS_IP:1248` 打开 Web 界面。
   - 点击 **"🚀 一键提取所有视频"**。
   - 处理完成后，您会在 `data/` 文件夹中看到生成的 `.segments.json`。

---

## 使用指南：步骤 2 - Mac 本地翻译

本功能在 `feature/docker_local` 分支上维护。

1. **获取 JSON 数据**
   将 NAS 端生成的 `.segments.json` 文件复制到您 Mac 本地项目的 `data/` 文件夹中。

2. **安装本地依赖**
   在 Mac 终端运行：
   ```bash
   uv pip install mlx-lm
   ```

3. **运行翻译脚本**
   执行以下命令：
   ```bash
   uv run python main_local.py
   ```
   
   **可选参数说明**：
   - `--bilingual`：输出双语字幕（日中对照）。如果不加此参数，默认输出纯中文字幕。
   - `--model`：指定 MLX 模型。默认加载 `mlx-community/Qwen2.5-32B-Instruct-4bit`。

   *示例：生成双语字幕*
   ```bash
   uv run python main_local.py --bilingual
   ```

4. **完成**
   脚本会读取 JSON 并利用本地 Qwen 大模型极速翻译，完成后，最终的 `.srt` 字幕将直接生成在 `data/` 文件夹中！
