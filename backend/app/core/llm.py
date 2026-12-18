from functools import lru_cache

from google import genai
from google.genai import types

from app.core.config import settings


@lru_cache(maxsize=1)
def get_gemini_client() -> genai.Client:
    """Return a cached Google GenAI client for ForgeAI."""
    if not settings.gemini_api_key:
        raise RuntimeError(
            "Gemini API key is missing. Add 'gemini_api_key' to backend/secrets.json."
        )
    return genai.Client(api_key=settings.gemini_api_key)


def generate_text(
    prompt: str,
    *,
    temperature: float = 0.2,
    response_mime_type: str | None = None,
) -> str:
    """Generate text with Gemini using the official google-genai SDK."""
    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    config_kwargs = {"temperature": temperature}
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type

    response = get_gemini_client().models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(**config_kwargs),
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    return response.text.strip()
