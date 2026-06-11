import httpx
from typing import Optional

from core.config import settings


class OllamaService:
    """Async HTTP client for Ollama /api/generate endpoint."""

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self.timeout = settings.OLLAMA_TIMEOUT

    def build_rendered_prompt(self, prompt: str, raw_log: str) -> str:
        """Option B: combine SOAR instruction + raw_log into final prompt."""
        return (
            f"{prompt}\n\n"
            f"--- RAW LOG ---\n"
            f"{raw_log}\n"
            f"--- END OF LOG ---"
        )

    async def generate(self, rendered_prompt: str, model: Optional[str] = None) -> dict:
        """
        Send prompt to Ollama and return dict:
        {
            "response": str,
            "model": str,
            "total_duration_ms": int,
        }
        Raises httpx.HTTPError on failure.
        """
        payload = {
            "model": model or self.model,
            "prompt": rendered_prompt,
            "stream": False,
            "options": {
                "temperature": 0.1,
                "num_ctx": 4096,
            },
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/api/generate",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        total_ms = int(data.get("total_duration", 0) / 1_000_000)  # nanosec → ms
        return {
            "response": data.get("response", ""),
            "model": data.get("model", self.model),
            "total_duration_ms": total_ms,
            "tokens_prompt": data.get("prompt_eval_count", 0),
            "tokens_eval": data.get("eval_count", 0),
        }

    async def health_check(self) -> bool:
        """Return True if Ollama is reachable."""
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False


ollama_service = OllamaService()
