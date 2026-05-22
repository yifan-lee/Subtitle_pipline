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
    def __init__(self, api_key: str = None, base_url: str = None, model: str = "deepseek-chat"):
        from openai import OpenAI
        
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("API_KEY")
        self.base_url = base_url or os.environ.get("OPENAI_API_BASE") or os.environ.get("API_BASE_URL")
        self.model = model
        
        # If no base_url is set but the model looks like deepseek, default to deepseek API.
        # Otherwise, the openai client will automatically use OpenAI's default API url.
        if not self.base_url and "deepseek" in self.model.lower():
            self.base_url = "https://api.deepseek.com"
        
        if not self.api_key:
            raise ValueError("API Key is required for APITranslator. Set OPENAI_API_KEY or API_KEY environment variable.")
            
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


class LocalMLXTranslator(BaseTranslator):
    def __init__(self, model_path: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B"):
        """
        Initialize the local MLX model for translation.
        model_path can be a HuggingFace repo ID (e.g., 'mlx-community/Qwen2.5-7B-Instruct-4bit') 
        or a local path.
        """
        try:
            from mlx_lm import load, generate
            self.generate = generate
        except ImportError:
            raise ImportError("mlx-lm is not installed. Run `pip install mlx-lm`")
            
        logger.info(f"Loading local MLX model: {model_path}. This may take a moment if downloading for the first time...")
        self.model, self.tokenizer = load(model_path)
        logger.info("Local MLX model loaded successfully.")
        
    def translate(self, text: str) -> str:
        prompt = f"Translate the following text to Simplified Chinese. Output only the translation without any conversational filler or quotes.\n\nOriginal text: {text}\nChinese translation:"
        
        # Depending on the model, you might want to use apply_chat_template if it's an instruct model
        # For simplicity, we use a raw prompt, but instruct templates are highly recommended.
        
        # Let's format as a standard instruct prompt if tokenizer supports chat template
        if hasattr(self.tokenizer, "apply_chat_template") and self.tokenizer.chat_template:
            messages = [
                {"role": "system", "content": "You are a professional subtitle translator. Translate the following text into natural, fluent Simplified Chinese. Output ONLY the translated text, without any explanations or conversational filler."},
                {"role": "user", "content": text}
            ]
            prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            
        try:
            response = self.generate(
                self.model, 
                self.tokenizer, 
                prompt=prompt, 
                max_tokens=512, 
                verbose=False
            )
            
            # Clean up the response if it contains thinking tags (like DeepSeek-R1)
            import re
            cleaned_response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL).strip()
            return cleaned_response
        except Exception as e:
            logger.error(f"Local MLX Translation failed for text '{text}': {e}")
            return text
