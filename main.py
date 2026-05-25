import os
import sys
import logging
import argparse
import json
from pathlib import Path
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("subtitlepipeline_local")

from src.pipeline.translator import LocalMLXTranslator
from src.pipeline.srt import generate_srt

def process_json(json_path: Path, args, translator) -> bool:
    if not json_path.exists():
        logger.error(f"Error: JSON file not found at {json_path}")
        return False
        
    stem = json_path.name.replace(".segments.json", "").replace(".json", "")
    
    if args.bilingual:
        output_srt_path = json_path.parent / f"{stem}_bilingual.srt"
    else:
        output_srt_path = json_path.parent / f"{stem}—C.default.chs.srt"
        
    if output_srt_path.exists():
        logger.info(f"⏭️ Skipping {json_path.name}: Output subtitle {output_srt_path.name} already exists.")
        return True

    logger.info(f"========== Processing {json_path.name} ==========")
    
    try:
        logger.info("=== Loading pre-extracted segments ===")
        with open(json_path, "r", encoding="utf-8") as f:
            segments = json.load(f)
            
        logger.info(f"Loaded {len(segments)} segments. Starting translation...")
        segments = translator.translate_segments(segments, context_window=args.context)
        
        logger.info("=== Generating SRT ===")
        generate_srt(segments, output_srt_path, bilingual=args.bilingual)
        logger.info(f"✅ Success! Subtitles saved to: {output_srt_path.name}")
        return True
        
    except Exception as e:
        logger.exception(f"An error occurred while processing {json_path.name}:")
        return False


def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Subtitle Pipeline: Local MLX Translation")
    parser.add_argument("--bilingual", action="store_true", help="Output bilingual subtitles (Japanese & Chinese)")
    parser.add_argument("--model", type=str, default="mlx-community/Qwen2.5-32B-Instruct-4bit", help="The MLX model to use for translation")
    parser.add_argument("--context", type=int, default=5, help="Number of sentences to provide as context (Sliding Window)")
    args = parser.parse_args()
    
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    
    json_files = [f for f in data_dir.iterdir() if f.is_file() and f.suffix.lower() == ".json"]
    
    if not json_files:
        logger.info("No .json files found in 'data/' directory. Please copy the segments.json files from your NAS to 'data/'.")
        sys.exit(0)
        
    logger.info("Initializing Local MLX Translator...")
    try:
        translator = LocalMLXTranslator(model_name=args.model)
    except Exception as e:
        logger.error(f"Failed to initialize translator: {e}")
        sys.exit(1)
        
    logger.info(f"Found {len(json_files)} JSON file(s) in data/. Starting batch translation...")
    
    for i, file in enumerate(json_files, 1):
        logger.info(f"\n--- Batch Process {i}/{len(json_files)} ---")
        process_json(file, args, translator)
        
    logger.info("\n=== All translations completed! ===")

if __name__ == "__main__":
    main()
