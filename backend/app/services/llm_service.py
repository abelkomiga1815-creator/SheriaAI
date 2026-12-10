"""Provider-agnostic LLM layer (spec section 22). Providers: anthropic, openai-compatible, mock."""
import re
import time

import httpx

from app.core.config import settings


class LLMError(Exception):
    pass


class LLMService:
    def __init__(self) -> None:
        self.provider = settings.llm_provider.lower()

    def generate(self, system: str, user: str, max_tokens: int | None = None) -> str:
        max_tokens = max_tokens or settings.llm_max_tokens
        if self.provider == "anthropic":
            return self._anthropic(system, user, max_tokens)
        if self.provider == "openai":
            return self._openai(system, user, max_tokens)
        if self.provider == "mock":
            return MockLLM.generate(system, user)
        raise LLMError(f"Unknown LLM provider: {self.provider}")

    # -------------------------------------------------------------
    def _post(self, url: str, headers: dict, payload: dict) -> dict:
        last: Exception | None = None
        for attempt in range(3):
            try:
                r = httpx.post(url, headers=headers, json=payload, timeout=settings.llm_timeout_seconds)
                if r.status_code in (429, 500, 502, 503, 529):
                    raise LLMError(f"LLM provider returned {r.status_code}")
                r.raise_for_status()
                return r.json()
            except (httpx.HTTPError, LLMError) as exc:
                last = exc
                time.sleep(1.5 * (attempt + 1))
        raise LLMError(f"LLM request failed: {last}")

    def _anthropic(self, system: str, user: str, max_tokens: int) -> str:
        if not settings.llm_api_key:
            raise LLMError("LLM_API_KEY is not set")
        base = (settings.llm_base_url or "https://api.anthropic.com").rstrip("/")
        data = self._post(
            f"{base}/v1/messages",
            {"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            {
                "model": settings.llm_model,
                "max_tokens": max_tokens,
                "temperature": settings.llm_temperature,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
        )
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()

    def _openai(self, system: str, user: str, max_tokens: int) -> str:
        base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
        headers = {"content-type": "application/json"}
        if settings.llm_api_key:
            headers["Authorization"] = f"Bearer {settings.llm_api_key}"
        data = self._post(
            f"{base}/chat/completions",
            headers,
            {
                "model": settings.llm_model,
                "max_tokens": max_tokens,
                "temperature": settings.llm_temperature,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
        )
        return (data["choices"][0]["message"]["content"] or "").strip()


class MockLLM:
    """Offline extractive 'LLM' so the whole pipeline can be exercised without an API key.

    It only quotes the retrieved sources; it does not understand the question.
    """

    _BLOCK = re.compile(r"^\[S(\d+)\] (.*?)\nTEXT: (.*?)(?=^\[S\d+\] |\Z)", re.S | re.M)

    @classmethod
    def generate(cls, system: str, user: str) -> str:
        lang = "sw" if re.search(r"^LANGUAGE: sw", user, re.M) else "en"
        blocks = [(int(i), head, text.strip()) for i, head, text in cls._BLOCK.findall(user)]
        if not blocks:
            return "INSUFFICIENT_EVIDENCE"
        sw = lang == "sw"
        first = blocks[:3]

        def ref(head: str) -> str:
            m = re.search(r"REFERENCE: ([^|]+)", head)
            return m.group(1).strip() if m else ""

        def title(head: str) -> str:
            m = re.search(r"DOCUMENT: ([^|]+)", head)
            return m.group(1).strip() if m else ""

        excerpts = " ".join(f"{t[:350].strip()}... [S{i}]" for i, _, t in first)
        basis = "\n".join(f"- {title(h)} - {ref(h)} [S{i}]" for i, h, _ in first)
        comparison = ""
        if re.search(r"^MODE: comparison", user, re.M):
            rows = []
            for i, h, t in blocks[:6]:
                side = re.search(r"SIDE: (\w)", h)
                rows.append(f"| {side.group(1) if side else '-'} | {title(h)} | {ref(h)} | {t[:120].strip()}... [S{i}] |")
            comparison = (
                ("## LINGANISHO\n| Upande | Hati | Kifungu | Maandishi |\n" if sw else "## COMPARISON\n| Side | Document | Reference | Text |\n")
                + "|---|---|---|---|\n"
                + "\n".join(rows)
                + "\n\n"
            )
        note = (
            "Jibu hili limetolewa na modeli ya majaribio (mock) inayonukuu vyanzo tu."
            if sw
            else "This answer comes from the offline mock model, which only quotes the sources."
        )
        if sw:
            return (
                f"## JIBU\nVifungu vilivyopatikana vinasema: {excerpts}\n\n{comparison}"
                f"## KWA LUGHA RAHISI\nSoma maandishi ya vifungu vilivyotajwa hapa chini; ni msingi wa jibu hili. [S{first[0][0]}]\n\n"
                f"## MSINGI WA KISHERIA\n{basis}\n\n## MUHIMU\n{note}"
            )
        return (
            f"## ANSWER\nThe retrieved provisions state: {excerpts}\n\n{comparison}"
            f"## IN SIMPLE TERMS\nRead the provisions listed below; they are the basis of this answer. [S{first[0][0]}]\n\n"
            f"## LEGAL BASIS\n{basis}\n\n## IMPORTANT\n{note}"
        )


_llm: LLMService | None = None


def get_llm_service() -> LLMService:
    global _llm
    if _llm is None:
        _llm = LLMService()
    return _llm
