from typing import List, Dict, Any, Callable, Optional
import asyncio
from dataclasses import dataclass, field
import numpy as np

# ---------------------------------------------------------------------------
# Original single-shot mixer (kept unchanged; used by the multi-model mixer)
# ---------------------------------------------------------------------------
@dataclass
class ModelResponse:
    text: str
    confidence: float
    emotion: str
    context_relevance: float

class ConversationMixer:
    def __init__(self, model_weights: Dict[str, float] = None):
        self.model_weights = model_weights or {}
        self.context_history: List[Dict[str, Any]] = []
        
    async def mix_responses(self, responses: Dict[str, ModelResponse]) -> str:
        weighted_responses = []
        
        for model_name, response in responses.items():
            weight = self.model_weights.get(model_name, 1.0)
            score = self._calculate_response_score(response)
            weighted_responses.append((response.text, weight * score))
            
        # Select best response based on weighted scores
        best_response = max(weighted_responses, key=lambda x: x[1])[0]
        return best_response
        
    def _calculate_response_score(self, response: ModelResponse) -> float:
        return (
            response.confidence * 0.4 +
            response.context_relevance * 0.4 +
            (1.0 if response.emotion != "neutral" else 0.8) * 0.2
        )


# ===========================================================================
# Experimental: multi-model conversation mixing
# ===========================================================================
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore


@dataclass
class ModelSpec:
    """One participant in an ensemble: a model on a (possibly different) endpoint."""

    name: str
    provider: str = ""            # optional provider hint
    model: str = ""               # model name/id (OpenAI-compatible endpoints)
    endpoint: str = ""            # e.g. http://127.0.0.1:5000 (talks to /v1/chat/completions)
    weight: float = 1.0
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    system_prompt: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModelSpec":
        return cls(
            name=str(data["name"]),
            provider=str(data.get("provider", "")),
            model=str(data.get("model", "")),
            endpoint=str(data.get("endpoint", "")),
            weight=float(data.get("weight", 1.0)),
            temperature=(float(data["temperature"]) if data.get("temperature") is not None else None),
            max_tokens=(int(data["max_tokens"]) if data.get("max_tokens") is not None else None),
            system_prompt=data.get("system_prompt"),
        )


@dataclass
class Contribution:
    name: str
    text: str = ""
    score: float = 0.0
    emotion: str = "neutral"
    error: str = ""


@dataclass
class MixedResult:
    primary: str
    winner: str
    strategy: str
    contributions: List[Contribution] = field(default_factory=list)

    @property
    def alternates(self) -> List[Contribution]:
        """All contributions except the winning one (for companion personas)."""

        return [item for item in self.contributions if item.name != self.winner and not item.error]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "primary": self.primary,
            "winner": self.winner,
            "strategy": self.strategy,
            "contributions": [c.__dict__ for c in self.contributions],
        }


def _tokens(text: str) -> set:
    return {tok.strip(".,!?;:\"'()[]{}").lower() for tok in (text or "").split() if len(tok) > 2}


class MultiModelMixer:
    """Query several models in parallel and mix their replies.

    Strategies:
    * ``best``     - highest-scoring reply wins.
    * ``ensemble`` - best reply wins, the others are returned as alternates
      (useful for companion personas in Discord / chat).
    * ``blend``    - best reply wins, but if the runner-up is close and short
      the two are merged into one richer reply.
    """

    STRATEGIES = ("best", "ensemble", "blend")

    def __init__(
        self,
        specs: List[ModelSpec],
        strategy: str = "best",
        generate_fn: Optional[Callable[[ModelSpec, List[Dict[str, str]]], str]] = None,
        max_workers: int = 4,
        system_prompt: Optional[str] = None,
    ) -> None:
        self.specs = specs
        self.strategy = strategy if strategy in self.STRATEGIES else "best"
        self._generate_fn = generate_fn
        self.max_workers = max(1, int(max_workers))
        self.system_prompt = system_prompt

    # -- generation --------------------------------------------------------
    def _default_generate(self, spec: ModelSpec, messages: List[Dict[str, str]]) -> str:
        if spec.endpoint and requests is not None:
            url = spec.endpoint.rstrip("/")
            if not url.endswith("/v1/chat/completions"):
                url = url + "/v1/chat/completions"
            payload: Dict[str, Any] = {"messages": messages}
            if spec.model:
                payload["model"] = spec.model
            if spec.temperature is not None:
                payload["temperature"] = spec.temperature
            if spec.max_tokens is not None:
                payload["max_tokens"] = spec.max_tokens
            response = requests.post(url, json=payload, timeout=60, verify=False)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        # Fall back to the app's unified provider (Oobabooga + local GPU).
        from utils.llm_provider import generate

        return generate(messages)

    def _generate(self, spec: ModelSpec, messages: List[Dict[str, str]]) -> str:
        if self._generate_fn is not None:
            return self._generate_fn(spec, messages)
        return self._default_generate(spec, messages)

    # -- scoring -----------------------------------------------------------
    def _score(self, spec: ModelSpec, text: str, last_user: str) -> ModelResponse:
        try:
            from utils.emotion_analysis import analyze_emotion

            emotion = analyze_emotion(text).emotion
        except Exception:
            emotion = "neutral"

        answer_tokens = _tokens(text)
        user_tokens = _tokens(last_user)
        relevance = (len(answer_tokens & user_tokens) / len(user_tokens)) if user_tokens else 0.0
        confidence = min(1.0, 0.4 + spec.weight * 0.3 + min(len(text) / 300.0, 0.3))
        return ModelResponse(text=text, confidence=confidence, emotion=emotion, context_relevance=relevance)

    # -- mixing ------------------------------------------------------------
    def mix(self, messages: List[Dict[str, str]]) -> MixedResult:
        last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        contributions: List[Optional[Contribution]] = [None] * len(self.specs)
        responses: Dict[str, ModelResponse] = {}

        def _run(index: int, spec: ModelSpec) -> Contribution:
            try:
                text = self._generate(spec, messages)
                scored = self._score(spec, text, last_user)
                responses[spec.name] = scored
                return Contribution(name=spec.name, text=text, emotion=scored.emotion)
            except Exception as exc:
                return Contribution(name=spec.name, error=str(exc))

        workers = max(1, min(self.max_workers, len(self.specs))) if self.specs else 1
        if workers == 1:
            for index, spec in enumerate(self.specs):
                contributions[index] = _run(index, spec)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(_run, index, spec): index for index, spec in enumerate(self.specs)}
                for future in as_completed(futures):
                    item = future.result()
                    index = next(i for i, spec in enumerate(self.specs) if spec.name == item.name)
                    contributions[index] = item

        ordered = [c for c in contributions if c is not None]
        mixer = ConversationMixer({spec.name: spec.weight for spec in self.specs})

        # Score every successful contribution using the original mixer's formula.
        for contribution in ordered:
            response = responses.get(contribution.name)
            if response is not None:
                contribution.score = round(mixer._calculate_response_score(response), 4)

        successful = [c for c in ordered if not c.error]
        if not successful:
            return MixedResult(primary="", winner="", strategy=self.strategy, contributions=ordered)

        successful.sort(key=lambda c: (c.score, c.name), reverse=True)
        winner = successful[0]
        primary = winner.text

        if self.strategy == "blend" and len(successful) > 1:
            runner_up = successful[1]
            if abs(winner.score - runner_up.score) < 0.1 and (len(primary) + len(runner_up.text)) <= 400:
                primary = "{0} {1}".format(primary.strip(), runner_up.text.strip())

        return MixedResult(primary=primary, winner=winner.name, strategy=self.strategy, contributions=ordered)

    def respond(self, messages: List[Dict[str, str]]) -> Dict[str, Any]:
        result = self.mix(messages)
        return {
            "primary": result.primary,
            "winner": result.winner,
            "strategy": result.strategy,
            "alternates": [{"name": c.name, "text": c.text, "emotion": c.emotion} for c in result.alternates],
        }
