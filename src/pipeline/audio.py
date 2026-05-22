import ffmpeg
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def extract_audio(video_path: str | Path, output_path: str | Path) -> str:
    """
    Extract audio from a video file and save it as a 16kHz mono WAV file.
    """
    video_path = Path(video_path)
    output_path = Path(output_path)
    
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")
        
    logger.info(f"Extracting audio from {video_path} to {output_path}...")
    
    try:
        (
            ffmpeg
            .input(str(video_path))
            .output(
                str(output_path),
                acodec="pcm_s16le",
                ac=1,
                ar="16k",
                loglevel="error"
            )
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
        logger.info("Audio extraction completed.")
        return str(output_path)
    except ffmpeg.Error as e:
        logger.error(f"FFmpeg extraction failed: {e.stderr.decode()}")
        raise RuntimeError(f"FFmpeg extraction failed: {e.stderr.decode()}") from e
