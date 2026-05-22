import os
import sys
import logging
import argparse
import shutil
from pathlib import Path
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger("subtitlepipeline")

# Import pipeline components
from src.pipeline.audio import extract_audio
from src.pipeline.asr import transcribe_and_align
from src.pipeline.translator import APITranslator, LocalMLXTranslator
from src.pipeline.srt import generate_srt


def process_video(video_path: Path, args, translator=None) -> bool:
    if not video_path.exists():
        logger.error(f"Error: Video file not found at {video_path}")
        return False
        
    logger.info(f"========== Processing {video_path.name} ==========")
    
    # 1. Prepare Output Paths
    output_srt_path = args.output
    if output_srt_path:
        output_srt_path = Path(output_srt_path)
    else:
        stem = video_path.stem
        if stem.endswith(".segments"):
            stem = stem[:-9]
        output_srt_path = video_path.with_name(f"{stem}-C.default.chs.srt")
        
    temp_wav_path = video_path.with_suffix(".temp.wav")
    
    # 2. Priority JSON Check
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
        # Step 1, 2 & 3: Audio & ASR (or JSON loading)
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
                model_size=args.asr_model,
                language=args.language,
                device="auto",
                compute_type="default"
            )
            
            if not segments:
                logger.warning("No speech detected in the video.")
                return False
                
            import json
            with open(segments_json_path, "w", encoding="utf-8") as f:
                json.dump(segments, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved extracted dialogue to: {segments_json_path.name}")
            
        # Step 4: Translation
        if args.translate:
            logger.info(f"=== Step 4: Translation ({args.translator_type.upper()} Mode) ===")
            if not translator:
                if args.translator_type == "api":
                    translator = APITranslator(model=args.translator_model)
                else:
                    translator = LocalMLXTranslator(model_path=args.translator_model)
            segments = translator.translate_segments(segments)
        else:
            logger.info("=== Step 4: Translation (Skipped) ===")
            
        # Step 5: Generate SRT
        logger.info("=== Step 5: Subtitle Generation ===")
        bilingual = args.bilingual
        generate_srt(segments, output_srt_path, bilingual=bilingual)
        logger.info(f"Subtitles successfully saved to: {output_srt_path.name}")
        
        # Step 6: Move Files to outputs/
        outputs_dir = Path("outputs")
        outputs_dir.mkdir(exist_ok=True)
        
        # Move Original Video (only if the user passed a video file, not a standalone JSON)
        if video_path.suffix != ".json" and video_path.exists() and str(video_path.parent) != str(outputs_dir):
            shutil.move(str(video_path), str(outputs_dir / video_path.name))
            
        # Move JSON
        if segments_json_path.exists() and str(segments_json_path.parent) != str(outputs_dir):
            shutil.move(str(segments_json_path), str(outputs_dir / segments_json_path.name))
            
        # Move SRT
        if output_srt_path.exists() and str(output_srt_path.parent) != str(outputs_dir):
            shutil.move(str(output_srt_path), str(outputs_dir / output_srt_path.name))
            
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


def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="SubtitlePipeline: A fast, local subtitle generator.")
    parser.add_argument("video_path", type=str, nargs='?', help="Path to input video file. If omitted, processes all videos in 'data/' folder.")
    parser.add_argument("--download-only", action="store_true", help="Download the models and exit without processing any video.")
    parser.add_argument("--output", "-o", type=str, help="Path to the output SRT file. Default is alongside the video.")
    
    # ASR options
    parser.add_argument("--asr-model", type=str, default="large-v3", help="faster-whisper model size")
    parser.add_argument("--language", type=str, default=None, help="Language code of the video. If not provided, auto-detected.")
    
    # Translation options
    parser.add_argument("--translate", action="store_true", help="Enable translation to Chinese")
    parser.add_argument("--translator-type", type=str, choices=["api", "mlx"], default="api", help="Which translator to use: 'api' or 'mlx'")
    parser.add_argument("--translator-model", type=str, default="deepseek-chat", help="API model name or local MLX model path")
    parser.add_argument("--bilingual", action="store_true", help="Output bilingual subtitles. Default is monolingual (Chinese only).")
    
    args = parser.parse_args()
    
    if args.download_only:
        logger.info("=== Downloading Models ===")
        from faster_whisper import WhisperModel
        logger.info(f"Downloading ASR model: {args.asr_model}...")
        WhisperModel(args.asr_model, device="cpu", compute_type="default")
        
        if args.translate and args.translator_type == "mlx":
            logger.info(f"Downloading Translator model: {args.translator_model}...")
            from mlx_lm import load
            load(args.translator_model)
            
        logger.info("Models downloaded successfully!")
        sys.exit(0)
        
    # Pre-initialize translator so we don't load the model multiple times during batch processing
    translator = None
    if args.translate:
        if args.translator_type == "api":
            translator = APITranslator(model=args.translator_model)
        else:
            translator = LocalMLXTranslator(model_path=args.translator_model)
            
    if args.video_path:
        # Single File Mode
        process_video(Path(args.video_path), args, translator)
    else:
        # Batch Mode (data/ folder)
        data_dir = Path("data")
        if not data_dir.exists() or not data_dir.is_dir():
            logger.error("No video_path provided and 'data' directory not found.")
            sys.exit(1)
            
        video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".flv"}
        files_to_process = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() in video_extensions]
                
        if not files_to_process:
            logger.info("No video files found in 'data/' directory.")
            sys.exit(0)
            
        logger.info(f"Found {len(files_to_process)} video(s) in data/. Starting batch processing...")
        for i, file in enumerate(files_to_process, 1):
            logger.info(f"\n--- Batch Process {i}/{len(files_to_process)} ---")
            process_video(file, args, translator)
            
        logger.info("Batch processing completed!")

if __name__ == "__main__":
    main()
