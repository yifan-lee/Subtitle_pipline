import logging
from typing import List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)

def format_timestamp(seconds: float) -> str:
    """Convert seconds to SRT timestamp format (HH:MM:SS,mmm)"""
    if seconds < 0:
        seconds = 0
        
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    
    # Handle rounding edge cases where millis == 1000
    if millis == 1000:
        millis = 0
        secs += 1
        if secs == 60:
            secs = 0
            minutes += 1
            if minutes == 60:
                minutes = 0
                hours += 1
                
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def generate_srt(segments: List[Dict[str, Any]], output_path: str | Path, bilingual: bool = True) -> str:
    """
    Generate an SRT file from the provided segments.
    Each segment is expected to have 'start', 'end', 'text', and optionally 'translated_text'.
    """
    output_path = Path(output_path)
    logger.info(f"Generating SRT file at {output_path}...")
    
    lines = []
    for i, seg in enumerate(segments, 1):
        start_ts = format_timestamp(seg["start"])
        end_ts = format_timestamp(seg["end"])
        
        lines.append(str(i))
        lines.append(f"{start_ts} --> {end_ts}")
        
        if bilingual and "translated_text" in seg and seg["translated_text"]:
            # Typically Translated text goes on top, original on bottom
            lines.append(seg["translated_text"])
            lines.append(seg["text"])
        else:
            # Monolingual
            text = seg.get("translated_text", "") or seg["text"]
            lines.append(text)
            
        lines.append("") # Empty line between subtitles
        
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
        
    logger.info("SRT file generated successfully.")
    return str(output_path)
