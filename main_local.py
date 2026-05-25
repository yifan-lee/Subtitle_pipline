import os
import sys
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

logger = logging.getLogger("subtitlepipeline_local")

# Import pipeline components
from src.pipeline.translator import LocalMLXTranslator
# Assuming process_video can be reused from main.py if we import it, 
# but main.py has some global dependencies. Let's just import process_video from main.
from main import process_video, DummyArgs

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Local SubtitlePipeline with Qwen2.5 (MLX)")
    parser.add_argument("--bilingual", action="store_true", help="Output bilingual subtitles")
    parser.add_argument("--model", type=str, default="mlx-community/Qwen2.5-32B-Instruct-4bit", help="The MLX model to use for translation")
    args = parser.parse_args()
    
    logger.info("Initializing Local MLX Translator...")
    try:
        translator = LocalMLXTranslator(model_name=args.model)
    except Exception as e:
        logger.error(f"Failed to initialize translator: {e}")
        sys.exit(1)
        
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    outputs_dir = Path("outputs")
    outputs_dir.mkdir(exist_ok=True)
        
    video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".flv"}
    files_to_process = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() in video_extensions]
            
    if not files_to_process:
        logger.info("No video files found in 'data/' directory. Please place videos there.")
        sys.exit(0)
        
    logger.info(f"Found {len(files_to_process)} video(s) in data/. Starting local MLX processing...")
    
    # We use DummyArgs from main.py to mock the args expected by process_video
    process_args = DummyArgs(bilingual=args.bilingual)
    
    for i, file in enumerate(files_to_process, 1):
        logger.info(f"\n--- Batch Process {i}/{len(files_to_process)} ---")
        process_video(file, process_args, translator)
        
    logger.info("\n=== All videos processed successfully! ===")

if __name__ == "__main__":
    main()
