"""Abstração multi-provedor de IA: Gemini (Google AI Studio), OpenRouter e
qualquer API OpenAI-compatible (OpenAI, Groq, DeepSeek etc.).

Chave pode vir de dois lugares (nesta ordem):
  1. override por requisição (usuário cola a própria chave no front — fica só
     em memória; NUNCA é logada nem persistida);
  2. variáveis de ambiente (IA_PROVIDER, IA_API_KEY, IA_MODEL, IA_BASE_URL).

Guardrails ficam FORA daqui (app/servico_ia.py) — valem para todos.
"""
from __future__ import annotations

import time

import httpx

from .config import config


class RespostaIA(dict):
    """{texto, tokens_entrada, tokens_saida, modelo, latencia_ms}"""


def _gemini(system: str, pergunta: str, cfg: dict) -> RespostaIA:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=cfg["api_key"])
    r = cliente.models.generate_content(
        model=cfg["modelo"],
        contents=pergunta,
        config=types.GenerateContentConfig(system_instruction=system),
    )
    uso = r.usage_metadata
    return RespostaIA(texto=r.text or "", tokens_entrada=uso.prompt_token_count,
                      tokens_saida=uso.candidates_token_count, modelo=cfg["modelo"])


def _openai_compat(system: str, pergunta: str, cfg: dict) -> RespostaIA:
    """Serve openrouter e qualquer endpoint /chat/completions."""
    base = (cfg.get("base_url") or "https://openrouter.ai/api/v1").rstrip("/")
    r = httpx.post(
        f"{base}/chat/completions",
        headers={"Authorization": f"Bearer {cfg['api_key']}"},
        json={"model": cfg["modelo"],
              "messages": [{"role": "system", "content": system},
                           {"role": "user", "content": pergunta}]},
        timeout=90,
    )
    r.raise_for_status()
    d = r.json()
    uso = d.get("usage", {})
    return RespostaIA(texto=d["choices"][0]["message"]["content"] or "",
                      tokens_entrada=uso.get("prompt_tokens"),
                      tokens_saida=uso.get("completion_tokens"),
                      modelo=d.get("model", cfg["modelo"]))


_PROVEDORES = {"gemini": _gemini, "openrouter": _openai_compat, "openai-compat": _openai_compat}


def resolver_cfg(override: dict | None = None) -> dict:
    c = config()
    o = override or {}
    cfg = {
        "provedor": o.get("provedor") or c.ia_provider,
        "modelo": o.get("modelo") or c.ia_model,
        "api_key": o.get("chave") or c.ia_api_key,
        "base_url": o.get("base_url") or c.ia_base_url,
    }
    if not cfg["api_key"]:
        raise RuntimeError("IA sem chave: configure IA_API_KEY no ambiente ou informe a sua na aba IA")
    if cfg["provedor"] not in _PROVEDORES:
        raise RuntimeError(f"provedor desconhecido: {cfg['provedor']}")
    return cfg


def chamar_ia(system: str, pergunta: str, override: dict | None = None) -> RespostaIA:
    cfg = resolver_cfg(override)
    inicio = time.monotonic()
    try:
        resp = _PROVEDORES[cfg["provedor"]](system, pergunta, cfg)
    except httpx.HTTPError as e:
        raise RuntimeError(f"provedor '{cfg['provedor']}' falhou: {e}") from e
    resp["latencia_ms"] = int((time.monotonic() - inicio) * 1000)
    return resp


def listar_modelos_openrouter() -> list[str]:
    """Catálogo público do OpenRouter (sem chave). Para Gemini, use
    listar_modelos_gemini() com a chave."""
    r = httpx.get("https://openrouter.ai/api/v1/models", timeout=30)
    r.raise_for_status()
    return [m["id"] for m in r.json()["data"]]


def listar_modelos_gemini() -> list[str]:
    c = config()
    if not c.ia_api_key:
        raise RuntimeError("IA_API_KEY não configurada para o provedor gemini")
    from google import genai

    cliente = genai.Client(api_key=c.ia_api_key)
    return [m.name for m in cliente.models.list()]


def listar_modelos() -> list[str]:
    """Gemini: modelos reais da chave (IDs mudam com frequência).
    OpenRouter/compat: catálogo público do OpenRouter."""
    return (listar_modelos_openrouter()
            if config().ia_provider != "gemini" else listar_modelos_gemini())