"""Worker: consome jobs_fila com FOR UPDATE SKIP LOCKED (fila no Postgres —
fase-base, sem RabbitMQ/SQS; migrar depois se throughput exigir)."""
import json
import time

from sqlalchemy import text

from .db import engine_admin as engine


def _atualizar_cotacoes(payload: dict) -> None:
    """Job: busca cotação e grava no histórico. payload = {"ticker": "PETR4"}"""
    from .cotacoes import gravar_cotacao, obter_cotacao

    cot = obter_cotacao(payload["ticker"])  # sem cache no worker: fonte fresca
    with engine.connect() as conn, conn.begin():
        gravar_cotacao(conn, cot)


# Renomear a função p/ processar_<tipo> conforme novos jobs
PROCESSADORES = {
    "atualizar_cotacoes": _atualizar_cotacoes,
}


def processar_um() -> bool:
    """Pega 1 job pendente; True se processou algo."""
    with engine.connect() as conn, conn.begin():
        row = conn.execute(text("""SELECT id, tipo, payload FROM jobs_fila
            WHERE status='pendente' AND (proxima_tentativa_em IS NULL OR proxima_tentativa_em <= now())
            ORDER BY criado_em
            FOR UPDATE SKIP LOCKED LIMIT 1""")).first()
        if not row:
            return False
        conn.execute(text("UPDATE jobs_fila SET status='executando', locked_em=now() WHERE id=:i"),
                     {"i": row.id})
    job_id, tipo, payload = str(row.id), row.tipo, row.payload
    try:
        fn = PROCESSADORES.get(tipo)
        if fn:
            fn(json.loads(payload) if isinstance(payload, str) else payload)
        with engine.connect() as conn, conn.begin():
            conn.execute(text("UPDATE jobs_fila SET status='concluido', resultado='{}' WHERE id=:i"),
                         {"i": job_id})
    except Exception as e:  # noqa: BLE001 — worker não pode morrer
        with engine.connect() as conn, conn.begin():
            conn.execute(text("""UPDATE jobs_fila SET status='falhou',
                tentativas=tentativas+1, erro=:e,
                proxima_tentativa_em = now() + (interval '1 minute' * (tentativas+1)^2)
                WHERE id=:i"""), {"e": str(e)[:500], "i": job_id})
    return True


if __name__ == "__main__":
    print("worker no ar (polling 2s)...")
    while True:
        if not processar_um():
            time.sleep(2)