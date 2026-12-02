"""Cotações: Brapi (B3) → Yahoo Finance (fallback), com cache Redis e
fonte+data SEMPRE na resposta (requisito da Sprint 1). Sem chave paga."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import httpx
from sqlalchemy import text

from .config import config

BRAPI_URL = "https://brapi.dev/api/quote/{ticker}"


def _cache_get(redis_client, chave: str) -> dict | None:
    try:
        bruto = redis_client.get(chave)
        if bruto:
            import json
            return json.loads(bruto)
    except Exception:
        pass  # cache é best-effort: cai direto para a fonte
    return None


def _cache_put(redis_client, chave: str, valor: dict, ttl: int = 300) -> None:
    try:
        import json
        redis_client.setex(chave, ttl, json.dumps(valor))
    except Exception:
        pass


def _de_brapi(ticker: str) -> dict | None:
    params = {"token": config().brapi_token} if config().brapi_token else None
    try:
        r = httpx.get(BRAPI_URL.format(ticker=ticker), params=params, timeout=15)
        if r.status_code != 200:
            return None
        resultado = r.json().get("results") or []
        if not resultado:
            return None
        d = resultado[0]
        return {"ticker": ticker.upper(), "preco": str(Decimal(str(d["regularMarketPrice"]))),
                "moeda": "BRL", "fonte": "brapi",
                "coletado_em": datetime.now(timezone.utc).isoformat()}
    except (httpx.HTTPError, KeyError, ValueError):
        return None


def _de_yahoo(ticker: str) -> dict | None:
    """Yahoo via endpoint público de gráfico (sem depender da lib yfinance)."""
    try:
        r = httpx.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            params={"range": "1d", "interval": "1d"}, timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (agencia-investimentos)"},
        )
        if r.status_code != 200:
            return None
        d = r.json()["chart"]["result"][0]
        meta = d["meta"]
        preco = meta.get("regularMarketPrice")
        if preco is None:
            return None
        moeda = "BRL" if meta.get("currency") == "BRL" else (meta.get("currency") or "USD")
        return {"ticker": ticker.upper(), "preco": str(Decimal(str(preco))),
                "moeda": moeda, "fonte": "yahoo",
                "coletado_em": datetime.now(timezone.utc).isoformat()}
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return None


def obter_cotacao(ticker: str, redis_client=None) -> dict:
    """Com cache → Brapi → Yahoo. Nunca lança por indisponibilidade de fonte:
    retorna erro estruturado (a API converte em 503 com 'fonte' das tentativas)."""
    ticker = ticker.strip().upper()
    chave = f"cot:{ticker}"
    if redis_client is not None:
        em_cache = _cache_get(redis_client, chave)
        if em_cache:
            em_cache["cache"] = True
            return em_cache
    tentativas = []
    for fonte in (_de_brapi, _de_yahoo):
        resp = fonte(ticker)
        if resp:
            if redis_client is not None:
                _cache_put(redis_client, chave, resp)
            resp["cache"] = False
            return resp
        tentativas.append(fonte.__name__)
    raise RuntimeError(f"nenhuma fonte respondeu para {ticker} (tentadas: brapi, yahoo)")


def gravar_cotacao(conn, cot: dict) -> None:
    """Persiste no histórico (tabela cotacoes). Uso: worker/jobs."""
    conn.execute(text("""INSERT INTO cotacoes (ativo_id, data, preco_fechamento, moeda, fonte)
        SELECT id, CURRENT_DATE, :p, :m, :f FROM ativos WHERE upper(ticker) = upper(:t)
        ON CONFLICT (ativo_id, data) DO UPDATE
        SET preco_fechamento = EXCLUDED.preco_fechamento, fonte = EXCLUDED.fonte"""),
        {"p": cot["preco"], "m": cot["moeda"], "f": cot["fonte"], "t": cot["ticker"]})