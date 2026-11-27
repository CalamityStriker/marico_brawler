"""Optional local model adapter for language realisation.

The model is a wording/translation layer only. Business decisions and tool calls
remain in AgentEngine and are never delegated to generated text.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error

class LanguageRealizer:
    def __init__(self):
        self.base_url = os.getenv("MARICO_LLM_BASE_URL", "").rstrip("/")
        self.model = os.getenv("MARICO_LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
        self.api_key = os.getenv("MARICO_LLM_API_KEY", "")
        self.timeout = float(os.getenv("MARICO_LLM_TIMEOUT_SECONDS", "8"))

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.model)

    def translate(self, text: str, language: str) -> str:
        if not self.enabled or not text:
            return text
        prompt = (
            f"Translate the following retailer-sales agent sentence into {language}. "
            "Preserve the exact meaning, politeness and concise spoken style. "
            "Do not change or translate brand names, product names, SKU identifiers, "
            "pack sizes, unit names, quantities, dates, times, currency symbols or numeric values. "
            "Do not add facts, promises, discounts or recommendations. Return only the translation.\n\n"
            f"TEXT: {text}"
        )
        body = json.dumps({
            "model": self.model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": "You are a precise multilingual translation layer for a retail ordering assistant. Preserve all business facts exactly."},
                {"role": "user", "content": prompt},
            ],
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(f"{self.base_url}/chat/completions", data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
            translated = str(result["choices"][0]["message"]["content"]).strip()
            if not translated:
                return text
            # Fail closed if the model drops a numeric or SKU token.
            protected = re.findall(r"(?:P\d{3}|\b\d+(?:,\d{3})*(?:\.\d+)?\b|₹)", text)
            if any(token not in translated for token in protected):
                return text
            return translated
        except Exception:
            # Translation is optional; deterministic English fallback remains available.
            return text
