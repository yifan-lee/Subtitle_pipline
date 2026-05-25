import os
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class BaseTranslator:
    def translate(self, text: str, context_before: str = "", context_after: str = "") -> str:
        raise NotImplementedError
        
    def translate_segments(self, segments: List[Dict[str, Any]], context_window: int = 5) -> List[Dict[str, Any]]:
        from tqdm import tqdm
        logger.info(f"Translating {len(segments)} segments with context window {context_window}...")
        translated_segments = []
        for i, seg in enumerate(tqdm(segments, desc="Translating", unit="seg")):
            original_text = seg["text"]
            if not original_text.strip():
                translated_segments.append({**seg, "translated_text": ""})
                continue
                
            start_idx = max(0, i - context_window)
            end_idx = min(len(segments), i + context_window + 1)
            
            context_before = "\n".join([s["text"] for s in segments[start_idx:i] if s["text"].strip()])
            context_after = "\n".join([s["text"] for s in segments[i+1:end_idx] if s["text"].strip()])
            
            translated_text = self.translate(original_text, context_before, context_after)
            logger.debug(f"[{i+1}/{len(segments)}] Translated: {translated_text}")
            translated_segments.append({
                **seg,
                "translated_text": translated_text
            })
        return translated_segments



class LocalMLXTranslator(BaseTranslator):
    def __init__(self, model_name: str = "mlx-community/Qwen2.5-32B-Instruct-4bit"):
        try:
            from mlx_lm import load
        except ImportError:
            raise ImportError("mlx-lm is required for local translation. Install with: uv pip install mlx-lm")
            
        logger.info(f"Loading local MLX model: {model_name} (this may take a minute or two)...")
        self.model, self.tokenizer = load(model_name)
        
        self.system_prompt = "你是一个专业的字幕翻译专家。请将以下的日文台词翻译成地道、流畅的简体中文，并根据语境正确翻译角色人名。只输出翻译后的文本，禁止输出任何其他解释或注音。"
        logger.info("Local MLX model loaded successfully in unified memory.")

    def translate(self, text: str, context_before: str = "", context_after: str = "") -> str:
        from mlx_lm import generate
        try:
            prompt_content = "请结合上下文，翻译目标句子。只输出目标句子的最终翻译，绝不输出任何多余内容！\n\n"
            if context_before:
                prompt_content += f"【前文背景】：\n{context_before}\n\n"
            prompt_content += f"【需要翻译的目标句子】：\n{text}\n\n"
            if context_after:
                prompt_content += f"【后文背景】：\n{context_after}\n"

            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt_content}
            ]
            
            if hasattr(self.tokenizer, "apply_chat_template") and self.tokenizer.chat_template:
                prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            else:
                prompt = f"<|im_start|>system\n{self.system_prompt}<|im_end|>\n<|im_start|>user\n将下面的日文文本翻译成中文：{text}<|im_end|>\n<|im_start|>assistant\n"
                
            response = generate(
                self.model, 
                self.tokenizer, 
                prompt=prompt, 
                max_tokens=1024, 
                temp=0.1
            )
            return response.strip()
        except Exception as e:
            logger.error(f"Local Translation failed for text '{text}': {e}")
            return text
