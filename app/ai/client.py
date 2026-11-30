"""The one place the app talks to OpenAI (Responses API, structured outputs, web search)."""
import openai
from pydantic import BaseModel, ValidationError

from app import config


def without_em_dashes(value):
    """House style: the assistant never uses em dashes. Applied to every string the model returns."""
    if isinstance(value, str):
        return value.replace(" \u2014 ", ", ").replace("\u2014", ", ")
    if isinstance(value, list):
        return [without_em_dashes(v) for v in value]
    if isinstance(value, dict):
        return {k: without_em_dashes(v) for k, v in value.items()}
    return value


class AIError(Exception):
    """The AI could not produce a usable answer. The message is safe to show users."""


_client: openai.OpenAI | None = None
_reasoning_supported = True  # set to False the first time the model rejects the reasoning setting


def _get_client() -> openai.OpenAI:
    global _client
    if _client is None:
        # No automatic retries: a failed call surfaces quickly instead of stacking timeouts.
        _client = openai.OpenAI(api_key=config.OPENAI_API_KEY,
                                timeout=config.OPENAI_TIMEOUT_SECONDS, max_retries=0)
    return _client


def _extract_sources(response) -> list[dict]:
    """URL citations attached to the final answer. Model-written links are never used."""
    sources, seen = [], set()
    for item in getattr(response, "output", None) or []:
        if getattr(item, "type", None) != "message" or getattr(item, "phase", None) not in (None, "final_answer"):
            continue
        for part in getattr(item, "content", None) or []:
            for annotation in getattr(part, "annotations", None) or []:
                url = getattr(annotation, "url", "") or ""
                if (getattr(annotation, "type", None) == "url_citation"
                        and url.startswith(("https://", "http://")) and url not in seen):
                    seen.add(url)
                    sources.append({"title": (getattr(annotation, "title", "") or url)[:200], "url": url})
    return sources[:5]


def _parse(request: dict):
    """One API call, with the speed setting when the model accepts it."""
    global _reasoning_supported
    if config.REASONING_EFFORT and _reasoning_supported:
        try:
            return _get_client().responses.parse(**request, reasoning={"effort": config.REASONING_EFFORT})
        except openai.BadRequestError as exc:
            if "reasoning" not in str(exc).lower():
                raise
            _reasoning_supported = False  # this model doesn't take the setting: stop sending it
    return _get_client().responses.parse(**request)


def call_model(instructions: str, context: str, schema: type[BaseModel], *, allow_search: bool):
    """Send one structured request. Returns (parsed_result, sources, token_usage)."""
    request = dict(
        model=config.OPENAI_MODEL,
        instructions=instructions,
        input=[{"role": "user", "content": context}],
        text_format=schema,
        max_output_tokens=config.MAX_OUTPUT_TOKENS,
        store=False,
    )
    if allow_search and config.MAX_WEB_SEARCHES > 0:
        request["tools"] = [{"type": "web_search"}]
        request["max_tool_calls"] = config.MAX_WEB_SEARCHES
    try:
        response = _parse(request)
    except openai.AuthenticationError as exc:
        raise AIError("The AI assistant is unavailable: the server's API key was rejected.") from exc
    except openai.RateLimitError as exc:
        raise AIError("The AI assistant is unavailable: the AI service is at capacity or out of credits.") from exc
    except openai.APITimeoutError as exc:
        raise AIError("The AI assistant is unavailable: the AI service took too long to respond.") from exc
    except openai.APIConnectionError as exc:
        raise AIError("The AI assistant is unavailable: the server could not reach the AI service.") from exc
    except (openai.APIError, ValidationError) as exc:  # includes replies cut off by the token limit
        raise AIError("The AI assistant is unavailable: the AI service returned an unusable response.") from exc

    parsed = response.output_parsed
    if parsed is None:
        raise AIError("The AI assistant is unavailable: the AI service returned an unusable response.")
    parsed = schema.model_validate(without_em_dashes(parsed.model_dump()))
    usage = getattr(response, "usage", None)
    tokens = {"input": getattr(usage, "input_tokens", 0) or 0,
              "output": getattr(usage, "output_tokens", 0) or 0}
    return parsed, _extract_sources(response), tokens
