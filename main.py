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
from src.pipeline.translator import APITranslator
from src.pipeline.srt import generate_srt


def process_video(video_path: Path, args, translator=None) -> bool:
    if not video_path.exists():
        logger.error(f"Error: Video file not found at {video_path}")
        return False
        
    # Output Directory Setup
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)

    # Output file paths
    stem = video_path.stem
    if stem.endswith(".segments"):
        stem = stem[:-9]
    output_srt_path = outputs_dir / f"{stem}.srt"
    if args.bilingual:
        output_srt_path = outputs_dir / f"{stem}_bilingual.srt"

    # Resume Check: if target SRT already exists in outputs, skip
    if output_srt_path.exists():
        logger.info(f"⏭️ Skipping {video_path.name}: Output subtitle {output_srt_path.name} already exists.")
        
        # Move original video if it hasn't been moved
        if str(video_path.parent) != str(outputs_dir):
            shutil.move(str(video_path), str(outputs_dir / video_path.name))
        return True

    logger.info(f"========== Processing {video_path.name} ==========")
        
    temp_wav_path = video_path.with_suffix(".temp.wav")
    
    # Priority JSON Check (Resume ASR)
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
            # Use optimal settings for CPU (Synology)
            segments = transcribe_and_align(
                audio_path=temp_wav_path,
                model_size=args.asr_model,
                language=args.language,
                device="cpu", # Forced to CPU for Synology
                compute_type="int8" # Reduce memory footprint
            )
            
            if not segments:
                logger.warning("No speech detected in the video.")
                return False
                
            import json
            with open(segments_json_path, "w", encoding="utf-8") as f:
                json.dump(segments, f, ensure_ascii=False, indent=2)
            logger.info(f"Saved extracted dialogue to: {segments_json_path.name}")
            
        # Step 4: Translation via API
        logger.info(f"=== Step 4: Translation (API Mode) ===")
        if not translator:
            translator = APITranslator()
        segments = translator.translate_segments(segments)
            
        # Step 5: Generate SRT
        logger.info("=== Step 5: Subtitle Generation ===")
        generate_srt(segments, output_srt_path, bilingual=args.bilingual)
        logger.info(f"Subtitles successfully saved to: {output_srt_path.name}")
        
        # Step 6: Move Files to outputs/
        # Move Original Video
        if video_path.suffix != ".json" and video_path.exists() and str(video_path.parent) != str(outputs_dir):
            shutil.move(str(video_path), str(outputs_dir / video_path.name))
            
        # Move JSON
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


def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="SubtitlePipeline Docker Auto-Runner")
    parser.add_argument("--download-only", action="store_true", help="Download the ASR models and exit.")
    
    # ASR options
    parser.add_argument("--asr-model", type=str, default="large-v3", help="faster-whisper model size")
    parser.add_argument("--language", type=str, default=None, help="Language code of the video. If not provided, auto-detected.")
    
    # Translation options
    parser.add_argument("--bilingual", action="store_true", help="Output bilingual subtitles. Default is monolingual (Chinese only).")
    
    args = parser.parse_args()
    
    if args.download_only:
        logger.info("=== Downloading Models ===")
        from faster_whisper import WhisperModel
        logger.info(f"Downloading ASR model: {args.asr_model}...")
        WhisperModel(args.asr_model, device="cpu", compute_type="int8")
        logger.info("Models downloaded successfully!")
        sys.exit(0)
        
    # Pre-initialize API translator
    logger.info("Initializing API Translator...")
    try:
        translator = APITranslator()
    except Exception as e:
        logger.error(f"Failed to initialize translator: {e}")
        sys.exit(1)
            
    # Batch Mode (data/ folder)
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)
        
    video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".flv"}
    files_to_process = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() in video_extensions]
            
    if not files_to_process:
        logger.info("No video files found in 'data/' directory. Waiting for files...")
        sys.exit(0)
        
    logger.info(f"Found {len(files_to_process)} video(s) in data/. Starting batch processing...")
    for i, file in enumerate(files_to_process, 1):
        logger.info(f"\n--- Batch Process {i}/{len(files_to_process)} ---")
        process_video(file, args, translator)
        
    logger.info("Batch processing completed! All files moved to outputs/")

if __name__ == "__main__":
    main()
