import os
import sys
import logging
import argparse
import shutil
import threading
from pathlib import Path
from dotenv import load_dotenv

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
from src.pipeline.translator import APITranslator
from src.pipeline.srt import generate_srt


def process_video(video_path: Path, args, translator=None) -> bool:
    if not video_path.exists():
        logger.error(f"Error: Video file not found at {video_path}")
        return False
        
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)

    stem = video_path.stem
    if stem.endswith(".segments"):
        stem = stem[:-9]
    output_srt_path = outputs_dir / f"{stem}—C.default.chs.srt"
    if getattr(args, "bilingual", False):
        output_srt_path = outputs_dir / f"{stem}_bilingual.srt"

    if output_srt_path.exists():
        logger.info(f"⏭️ Skipping {video_path.name}: Output subtitle {output_srt_path.name} already exists.")
        if str(video_path.parent) != str(outputs_dir):
            shutil.move(str(video_path), str(outputs_dir / video_path.name))
        return True

    logger.info(f"========== Processing {video_path.name} ==========")
        
    temp_wav_path = video_path.with_suffix(".temp.wav")
    
    segments_json_path = video_path.with_suffix(".segments.json")
    if video_path.suffix == ".json":
        segments_json_path = video_path
    else:
        alt_json_path = video_path.with_suffix(".segments.json")
        if alt_json_path.exists():
            logger.info(f"Found existing JSON: {alt_json_path.name}. Skipping audio extraction & ASR.")
            segments_json_path = alt_json_path
            
    is_json_input = segments_json_path.exists()
    
    try:
        if is_json_input:
            logger.info(f"=== Loading pre-extracted segments from {segments_json_path.name} ===")
            import json
            with open(segments_json_path, "r", encoding="utf-8") as f:
                segments = json.load(f)
        else:
            logger.info("=== Step 1: Audio Extraction ===")
            extract_audio(video_path, temp_wav_path)
            
            logger.info("=== Step 2 & 3: Speech Recognition & Timeline Alignment ===")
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
                
            import json
            with open(segments_json_path, "w", encoding="utf-8") as f:
                json.dump(segments, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved extracted dialogue to: {segments_json_path.name}")
            
        logger.info(f"=== Step 4: Translation (API Mode) ===")
        if not translator:
            translator = APITranslator()
        segments = translator.translate_segments(segments)
            
        logger.info("=== Step 5: Subtitle Generation ===")
        generate_srt(segments, output_srt_path, bilingual=getattr(args, "bilingual", False))
        logger.info(f"Subtitles successfully saved to: {output_srt_path.name}")
        
        if video_path.suffix != ".json" and video_path.exists() and str(video_path.parent) != str(outputs_dir):
            shutil.move(str(video_path), str(outputs_dir / video_path.name))
            
        if segments_json_path.exists() and str(segments_json_path.parent) != str(outputs_dir):
            shutil.move(str(segments_json_path), str(outputs_dir / segments_json_path.name))
            
        logger.info(f"Moved files to {outputs_dir}/")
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
    def __init__(self, bilingual):
        self.asr_model = "large-v3"
        self.language = None
        self.bilingual = bilingual

def run_batch_job(bilingual, capture_obj):
    import sys
    
    logger.info("Initializing API Translator...")
    try:
        translator = APITranslator()
    except Exception as e:
        logger.error(f"Failed to initialize translator: {e}")
        return
        
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)
        
    video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".flv"}
    files_to_process = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() in video_extensions]
            
    if not files_to_process:
        logger.info("No video files found in 'data/' directory. Please place videos there.")
        return
        
    logger.info(f"Found {len(files_to_process)} video(s) in data/. Starting batch processing...")
    args = DummyArgs(bilingual=bilingual)
    
    for i, file in enumerate(files_to_process, 1):
        logger.info(f"\n--- Batch Process {i}/{len(files_to_process)} ---")
        process_video(file, args, translator)
        
    logger.info("\n=== Batch processing completed! ===")

def launch_gradio_run(bilingual):
    import sys
    capture = OutputCapture()
    old_stdout = sys.stdout
    old_stderr = sys.stderr
    sys.stdout = capture
    sys.stderr = capture
    
    t = threading.Thread(target=run_batch_job, args=(bilingual, capture))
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
    
    # If a CLI arg is passed, we might want to just download or run normally
    # But for this Docker image, we will launch Gradio by default.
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
    
    with gr.Blocks(title="Subtitle Pipeline") as demo:
        gr.Markdown("# 🎬 Subtitle Pipeline (Auto Batch Processor)")
        gr.Markdown("将视频文件放入 `data` 文件夹后，点击下方按钮开始全自动提取并翻译字幕。完成后文件会转移到 `outputs`。")
        
        with gr.Row():
            bilingual_checkbox = gr.Checkbox(label="输出双语字幕 (Bilingual Subtitles)", value=False)
            run_btn = gr.Button("🚀 一键开始处理 (Start Processing)", variant="primary")
            
        output_logs = gr.Textbox(label="运行日志 (Logs)", lines=25, max_lines=50, autoscroll=True)
        
        run_btn.click(fn=launch_gradio_run, inputs=[bilingual_checkbox], outputs=[output_logs])
        
    # Launch on port 1248 as requested
    print("Launching Web UI on port 1248...")
    demo.launch(server_name="0.0.0.0", server_port=1248)

if __name__ == "__main__":
    main()
