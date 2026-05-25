import os
import sys
import logging
import argparse
import threading
from pathlib import Path
import json

# Configure logging to go to stdout
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger("subtitlepipeline")

# Import pipeline components
from src.pipeline.audio import extract_audio
from src.pipeline.asr import transcribe_and_align

def process_video(video_path: Path, args) -> bool:
    if not video_path.exists():
        logger.error(f"Error: Video file not found at {video_path}")
        return False
        
    logger.info(f"========== Processing {video_path.name} ==========")
        
    temp_wav_path = video_path.with_suffix(".temp.wav")
    segments_json_path = video_path.with_suffix(".segments.json")
    
    if segments_json_path.exists():
        logger.info(f"⏭️ Skipping {video_path.name}: JSON already exists at {segments_json_path.name}")
        return True
    
    try:
        logger.info("=== Step 1: Audio Extraction ===")
        extract_audio(video_path, temp_wav_path)
        
        logger.info("=== Step 2: Speech Recognition & Timeline Alignment ===")
        segments = transcribe_and_align(
            audio_path=temp_wav_path,
            model_size=getattr(args, "asr_model", "large-v3"),
            language=getattr(args, "language", None),
            device="cpu",
            compute_type="int8"
        )
        
        if not segments:
            logger.warning("No speech detected in the video.")
            return False
            
        with open(segments_json_path, "w", encoding="utf-8") as f:
            json.dump(segments, f, ensure_ascii=False, indent=2)
            
        logger.info(f"=== Success: Extracted dialogue saved to {segments_json_path.name} ===")
        return True
        
    except Exception as e:
        logger.exception("An error occurred during the pipeline execution:")
        return False
    finally:
        if temp_wav_path.exists():
            try:
                os.remove(temp_wav_path)
            except OSError:
                pass


class OutputCapture:
    def __init__(self):
        self.logs = ""
    def write(self, s):
        self.logs += s
    def flush(self):
        pass

class DummyArgs:
    def __init__(self):
        self.asr_model = "large-v3"
        self.language = None

def run_batch_job(capture_obj):
    import sys
    
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
        
    video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".flv"}
    files_to_process = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() in video_extensions]
            
    if not files_to_process:
        logger.info("No video files found in 'data/' directory. Please place videos there.")
        return
        
    logger.info(f"Found {len(files_to_process)} video(s) in data/. Starting batch processing...")
    args = DummyArgs()
    
    for i, file in enumerate(files_to_process, 1):
        logger.info(f"\n--- Batch Process {i}/{len(files_to_process)} ---")
        process_video(file, args)
        
    logger.info("\n=== Batch processing completed! ===")

def launch_gradio_run():
    import sys
    capture = OutputCapture()
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sys.stdout = capture
    sys.stderr = capture
    
    t = threading.Thread(target=run_batch_job, args=(capture,))
    t.start()
    
    while t.is_alive():
        t.join(1.0) # Check every second
        yield capture.logs
        
    # Final yield
    yield capture.logs
    
    # Restore stdout
    sys.stdout = old_stdout
    sys.stderr = old_stderr

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-only", action="store_true", help="Download models and exit")
    args = parser.parse_args()
    
    if args.download_only:
        from faster_whisper import WhisperModel
        print("Downloading ASR model...")
        WhisperModel("large-v3", device="cpu", compute_type="int8")
        print("Done.")
        sys.exit(0)
    
    import gradio as gr
    
    with gr.Blocks(title="Subtitle Audio Extractor") as demo:
        gr.Markdown("# 🎬 Subtitle Audio Extractor (Docker)")
        gr.Markdown("将视频文件放入 `data` 文件夹后，点击下方按钮提取语音。完成后会在原视频同目录下生成 `.segments.json` 文件供本地翻译使用。")
        
        with gr.Row():
            run_btn = gr.Button("🚀 一键提取所有视频 (Extract All)", variant="primary")
            
        output_logs = gr.Textbox(label="运行日志 (Logs)", lines=25, max_lines=50, autoscroll=True)
        
        run_btn.click(fn=launch_gradio_run, inputs=[], outputs=[output_logs])
        
    print("Launching Web UI on port 1248...")
    demo.launch(server_name="0.0.0.0", server_port=1248)

if __name__ == "__main__":
    main()
