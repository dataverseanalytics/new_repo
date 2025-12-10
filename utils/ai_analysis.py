import json
import os
import time
from typing import List, Optional
from config.logger_config import ai_logger, log_api_error, log_api_success

try:
    from mistralai import Mistral
except ImportError as exc:
    Mistral = None
    _import_error = exc
else:
    _import_error = None


class AnalyzerUnavailable(RuntimeError):
    """Raised when the AI analyzer cannot be initialised."""


class CompanyNameAnalyzer:
    """Wrapper around the Mistral chat API for company extraction."""

    def __init__(self, model: str = "mistral-medium-latest", max_chars: int = 4000):
        if Mistral is None:
            error_msg = "mistralai package not installed; run 'pip install mistralai' to enable AI analysis"
            ai_logger.error(error_msg)
            raise AnalyzerUnavailable(error_msg) from _import_error

        api_key = os.getenv("MISTRAL_API_KEY")
        if not api_key:
            error_msg = "missing MISTRAL_API_KEY environment variable"
            ai_logger.error(error_msg)
            raise AnalyzerUnavailable(error_msg)

        self._model = model
        self._max_chars = max_chars
        self._client = Mistral(api_key=api_key)
        ai_logger.info(f"CompanyNameAnalyzer initialized with model: {model}")

    def close(self):
        """Close the client connection if supported."""
        pass

    def extract_companies(self, content: str) -> List[str]:
        snippet = (content or "").strip()
        if not snippet:
            ai_logger.debug("Empty content provided for extraction")
            return []

        if len(snippet) > self._max_chars:
            snippet = snippet[: self._max_chars]
            ai_logger.debug(f"Content truncated to {self._max_chars} chars")

        prompt = (
            "You are a precise data extraction AI. Analyze the following press release or news article "
            "and identify ONLY the main company or organization that is being promoted or is the primary subject. "
            "This is typically the company that issued the press release or is most prominently featured. "
            "Return ONLY a valid JSON object with this exact structure: {'companies': ['Main Company Name']}. "
            "Include only ONE company name - the most prominent one. "
            "Do not include explanations, notes, or any text outside the JSON object."
        )

        ai_logger.debug(f"Calling Mistral API with model: {self._model}")
        start_time = time.time()
        
        try:
            response = self._client.chat.complete(
                model=self._model,
                messages=[
                    {"role": "system", "content": "You only output valid JSON."},
                    {"role": "user", "content": f"{prompt}\n\nArticle:\n{snippet}"},
                ],
                stream=False,
            )
            duration = time.time() - start_time
            log_api_success(ai_logger, "Mistral AI", "Company extraction completed", duration)
            
        except Exception as e:
            duration = time.time() - start_time
            log_api_error(ai_logger, "Mistral AI", e, extra_context={'duration': duration, 'content_length': len(snippet)})
            return []

        message = response.choices[0].message
        payload = None
        if isinstance(message, dict):
            content_field = message.get("content")
            if isinstance(content_field, list):
                payload = "".join(part.get("text", "") for part in content_field if isinstance(part, dict))
            else:
                payload = content_field
        else:
            payload = getattr(message, "content", None)

        if isinstance(payload, list):
            fragments = []
            for chunk in payload:
                if isinstance(chunk, str):
                    candidate = chunk
                elif isinstance(chunk, dict):
                    candidate = chunk.get("text")
                else:
                    candidate = getattr(chunk, "text", None)
                if candidate:
                    fragments.append(str(candidate))
            payload = "\n".join(fragments)

        if not payload or not isinstance(payload, str):
            return []

        payload = payload.strip()
        
        if payload.startswith("```json"):
            payload = payload[7:]
        elif payload.startswith("```"):
            payload = payload[3:]
        if payload.endswith("```"):
            payload = payload[:-3]
        payload = payload.strip()
        
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError as e:
            ai_logger.warning(f"Failed to parse JSON response: {payload[:200]}")
            log_api_error(ai_logger, "Mistral AI", e, extra_context={'raw_response': payload[:500]})
            return []

        companies = parsed.get("companies")
        if not isinstance(companies, list):
            ai_logger.warning(f"Invalid response format - 'companies' is not a list: {parsed}")
            return []

        cleaned = []
        seen = set()
        for item in companies:
            if not isinstance(item, str):
                continue
            normalised = item.strip()
            if not normalised:
                continue
            key = normalised.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(normalised)
        
        if cleaned:
            ai_logger.info(f"Extracted {len(cleaned)} company name(s): {cleaned}")
        else:
            ai_logger.debug("No companies extracted from response")
        
        return cleaned

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
