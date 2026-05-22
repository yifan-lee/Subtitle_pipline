import logging
from pathlib import Path
from typing import List, Dict, Any
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)

def transcribe_and_align(
    audio_path: str | Path, 
    model_size: str = "large-v3", 
    language: str | None = None,
    device: str = "auto",
    compute_type: str = "default"
) -> List[Dict[str, Any]]:
    """
    Transcribe audio and align timeline using faster-whisper.
    """
    audio_path = str(audio_path)
    logger.info(f"Loading faster-whisper model '{model_size}' on device '{device}' with compute_type '{compute_type}'...")
    
    # Initialize the model. `faster-whisper` will automatically pick the best device if "auto".
    # For Mac, if it's CPU, it's very fast, or you can specify CPU with int8 if needed.
    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    
    logger.info(f"Starting transcription for {audio_path}...")
    
    # word_timestamps=True ensures precise VAD alignment for words.
    segments, info = model.transcribe(
        audio_path, 
        beam_size=5, 
        language=language, 
        word_timestamps=True,
        vad_filter=True, # Critical for long audios to prevent hallucination
        vad_parameters=dict(min_silence_duration_ms=500)
    )
    
    detected_language = info.language
    logger.info(f"Detected language: {detected_language} with probability {info.language_probability:.2f}")
    
    results = []
    from tqdm import tqdm
    with tqdm(total=info.duration, desc="Transcribing", unit="sec", unit_scale=True, bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]') as pbar:
        for segment in segments:
            results.append({
                "start": segment.start,
                "end": segment.end,
                "text": segment.text.strip(),
                "words": [{"word": w.word, "start": w.start, "end": w.end} for w in segment.words] if segment.words else []
            })
            pbar.update(segment.end - pbar.n)
        
    logger.info(f"Transcription completed. Extracted {len(results)} segments.")
    return results
