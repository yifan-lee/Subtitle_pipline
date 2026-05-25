import os
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class BaseTranslator:
    def translate(self, text: str) -> str:
        raise NotImplementedError
        
    def translate_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        from tqdm import tqdm
        logger.info(f"Translating {len(segments)} segments...")
        translated_segments = []
        for i, seg in enumerate(tqdm(segments, desc="Translating", unit="seg")):
            original_text = seg["text"]
            if not original_text.strip():
                translated_segments.append({**seg, "translated_text": ""})
                continue
                
            translated_text = self.translate(original_text)
            logger.debug(f"[{i+1}/{len(segments)}] Translated: {translated_text}")
            translated_segments.append({
                **seg,
                "translated_text": translated_text
            })
        return translated_segments


class APITranslator(BaseTranslator):
    def __init__(self, api_key: str = None, base_url: str = None, model: str = None):
        from openai import OpenAI
        
        self.api_key = api_key or os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("API_KEY")
        self.base_url = base_url or os.environ.get("LLM_API_BASE") or os.environ.get("OPENAI_API_BASE") or os.environ.get("API_BASE_URL")
        self.model = model or os.environ.get("LLM_MODEL") or "gpt-4o-mini"
        
        # Default behavior mapping
        if not self.base_url:
            if "deepseek" in self.model.lower():
                self.base_url = "https://api.deepseek.com/v1"
            else:
                self.base_url = "https://api.openai.com/v1"
        
        if not self.api_key:
            raise ValueError("API Key is required. Please set the LLM_API_KEY environment variable.")
            
        logger.info(f"Initializing APITranslator with model={self.model}, base_url={self.base_url or 'OpenAI Default'}")
        
        kwargs = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url
            
        self.client = OpenAI(**kwargs)
        self.system_prompt = "You are a professional subtitle translator. Translate the following text into natural, fluent Simplified Chinese. Output ONLY the translated text, without any explanations, quotes, or conversational filler."
        
    def translate(self, text: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": text}
                ],
                temperature=0.3,
                max_tokens=1024
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"API Translation failed for text '{text}': {e}")
            return text  # Fallback to original text on error



