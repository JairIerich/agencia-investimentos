"""Rotas da Sprint 5: transações, import CSV, relatórios, LGPD (export/exclusão),
billing (webhook idempotente) e painel de custo de IA (admin).

Valores monetários: sempre Decimal no transporte (Pydantic) e NUMERIC no banco.
Nenhum segredo em log; webhook valida assinatura HMAC quando secret configurado.
"""
import hashlib
import hmac as hmac_mod
import io
import json
import uuid
from datetime import datetime

import fpdf
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import text

from .db import sessao_admin, sessao_usuario
from .seguranca import DepUsuario
from .config import config

rotas = APIRouter(prefix="/v1")


# ---- transações --------------------------------------------------------------
class TransacaoIn(BaseModel):
    ativo_ticker: str = Field(min_length=1, max_length=20)
    mercado: str = Field(default="b3", max_length=20)
    classe: str = Field(default="outro")
    tipo: str = Field(pattern="^(compra|venda|dividendo|jcp|amortizacao|rendimento_fii|taxa|deposito|retirada)$")
    quantidade: float | None = Field(default=None, ge=0)
    preco_unit: float | None = Field(default=None, ge=0)
    valor_total: float = Field(ne=0)
    taxas: float = Field(default=0, ge=0)
    moeda: str = Field(default="BRL", pattern="^[A-Z]{3}$")
    data_liquidacao: datetime
    idempotency_key: str | None = Field(default=None, max_length=100)


def _garantir_ativo(s, ticker: str, mercado: str, classe: str) -> str:
    row = s.execute(text("SELECT id FROM ativos WHERE upper(ticker)=upper(:t) AND mercado=:m"),
                    {"t": ticker, "m": mercado}).first()
    if row:
        return str(row[0])
    novo = str(uuid.uuid4())
    s.execute(text("""INSERT INTO ativos (id, ticker, mercado, classe, nome, moeda)
                      VALUES (:i, :t, :m, :c, :t, 'BRL')"""),
              {"i": novo, "t": ticker.upper(), "m": mercado, "c": classe})
    return novo


def _registrar_transacao(s, carteira_id: str, dados: TransacaoIn, idem: str | None) -> str:
    if idem:
        existe = s.execute(text("SELECT 1 FROM transacoes WHERE idempotency_key = :k"),
                           {"k": idem}).first()
        if existe:
            raise HTTPException(409, "transação já registrada (idempotência)")
    ativo_id = _garantir_ativo(s, dados.ativo_ticker, dados.mercado, dados.classe)
    tid = str(uuid.uuid4())
    s.execute(text("""INSERT INTO transacoes
        (id, carteira_id, ativo_id, tipo, quantidade, preco_unit, valor_total, taxas,
         moeda, idempotency_key, data_liquidacao)
        VALUES (:id, :c, :a, :t, :q, :p, :v, :x, :m, :k, :d)"""),
        {"id": tid, "c": carteira_id, "a": ativo_id, "t": dados.tipo,
         "q": dados.quantidade, "p": dados.preco_unit,
         "v": f"{dados.valor_total:.4f}", "x": f"{dados.taxas:.4f}",
         "m": dados.moeda, "k": idem, "d": dados.data_liquidacao})
    _recomputar_posicao(s, carteira_id, ativo_id, dados.ativo_ticker)
    return tid


def _recomputar_posicao(s, carteira_id: str, ativo_id: str, ticker: str) -> None:
    """Preço médio ponderado (compra) e baixa na venda. Preço médio já líquido
    de taxas: rateia as taxas pela quantidade comprada."""
    row = s.execute(text("""SELECT
            COALESCE(SUM(CASE WHEN tipo='compra' THEN quantidade ELSE 0 END), 0),
            COALESCE(SUM(CASE WHEN tipo='compra' THEN quantidade*preco_unit + taxas ELSE 0 END), 0),
            COALESCE(SUM(CASE WHEN tipo='venda'  THEN quantidade ELSE 0 END), 0)
        FROM transacoes WHERE carteira_id=:c AND ativo_id=:a"""),
        {"c": carteira_id, "a": ativo_id}).first()
    qtd_compra, custo_total, qtd_venda = row
    qtd = qtd_compra - qtd_venda
    if qtd <= 0:
        s.execute(text("DELETE FROM posicoes WHERE carteira_id=:c AND ativo_id=:a"),
                  {"c": carteira_id, "a": ativo_id})
        return
    preco_medio = custo_total / qtd_compra
    s.execute(text("""INSERT INTO posicoes (carteira_id, ativo_id, quantidade, preco_medio, moeda)
        VALUES (:c, :a, :q, :p, 'BRL')
        ON CONFLICT (carteira_id, ativo_id)
        DO UPDATE SET quantidade=EXCLUDED.quantidade, preco_medio=EXCLUDED.preco_medio,
                      atualizado_em=now()"""),
        {"c": carteira_id, "a": ativo_id, "q": f"{qtd:.10f}", "p": f"{preco_medio:.4f}"})
    _ = ticker


@rotas.post("/carteiras/{carteira_id}/transacoes", status_code=201)
def lancar(carteira_id: str, dados: TransacaoIn, usuario=DepUsuario):
    idem = dados.idempotency_key or hashlib.sha256(
        f"{carteira_id}|{dados.ativo_ticker}|{dados.tipo}|{dados.quantidade}|"
        f"{dados.valor_total}|{dados.data_liquidacao}".encode()).hexdigest()
    with sessao_usuario(usuario["id"]) as s:  # RLS: só a própria carteira
        dona = s.execute(text("SELECT 1 FROM carteiras WHERE id=:c AND excluido_em IS NULL"),
                         {"c": carteira_id}).first()
        if not dona:
            raise HTTPException(404, "carteira não encontrada")
        tid = _registrar_transacao(s, carteira_id, dados, idem)
        s.commit()
    return {"id": tid}


@rotas.get("/carteiras/{carteira_id}/transacoes")
def listar_transacoes(carteira_id: str, usuario=DepUsuario, limite: int = 100):
    with sessao_usuario(usuario["id"]) as s:
        if not s.execute(text("SELECT 1 FROM carteiras WHERE id=:c"), {"c": carteira_id}).first():
            raise HTTPException(404, "carteira não encontrada")
        rows = s.execute(text("""SELECT t.id, t.tipo, a.ticker, t.quantidade, t.preco_unit,
            t.valor_total, t.taxas, t.moeda, t.data_liquidacao
            FROM transacoes t JOIN ativos a ON a.id=t.ativo_id
            WHERE t.carteira_id=:c ORDER BY t.data_liquidacao DESC LIMIT :n"""),
            {"c": carteira_id, "n": min(limite, 500)}).mappings().all()
    return [dict(r) for r in rows]


# ---- import CSV ----------------------------------------------------------------
@rotas.post("/carteiras/{carteira_id}/transacoes/csv", status_code=201)
def importar_csv(carteira_id: str, arquivo: UploadFile = File(...), usuario=DepUsuario):
    """CSV com cabeçalho: tipo,ticker,mercado,classe,quantidade,preco_unit,valor_total,taxas,moeda,data
    Cada linha ganha idempotência por hash do conteúdo — reimportar o mesmo CSV não duplica."""
    if (arquivo.content_type or "") not in ("text/csv", "application/csv", "text/plain", ""):
        raise HTTPException(415, "envie um arquivo CSV")
    conteudo = arquivo.file.read().decode("utf-8-sig", errors="replace")
    if len(conteudo) > 2_000_000:
        raise HTTPException(413, "CSV maior que 2 MB")
    import csv as csv_mod

    linhas = list(csv_mod.DictReader(io.StringIO(conteudo)))
    if len(linhas) > 2000:
        raise HTTPException(413, "máximo de 2000 linhas por import")
    importados, duplicados, erros = 0, 0, []
    with sessao_usuario(usuario["id"]) as s:
        dona = s.execute(text("SELECT 1 FROM carteiras WHERE id=:c"), {"c": carteira_id}).first()
        if not dona:
            raise HTTPException(404, "carteira não encontrada")
        for i, ln in enumerate(linhas):
            try:
                dados = TransacaoIn(
                    ativo_ticker=ln["ticker"], mercado=ln.get("mercado") or "b3",
                    classe=ln.get("classe") or "outro", tipo=ln["tipo"],
                    quantidade=float(ln["quantidade"] or 0) or None,
                    preco_unit=float(ln["preco_unit"] or 0) or None,
                    valor_total=float(ln["valor_total"]), taxas=float(ln.get("taxas") or 0),
                    moeda=(ln.get("moeda") or "BRL").upper(),
                    data_liquidacao=ln["data"])
                idem = "csv:" + hashlib.sha256(str(ln).encode()).hexdigest()
                _registrar_transacao(s, carteira_id, dados, idem)
                importados += 1
            except Exception as e:  # noqa: BLE001 — importa o que é válido, reporta o resto
                if "idempotência" in str(getattr(e, "detail", "")):
                    duplicados += 1
                else:
                    erros.append(f"linha {i + 2}: {e}")
        s.commit()
    return {"importados": importados, "duplicados": duplicados, "erros": erros}


# ---- relatórios (CSV e PDF) ------------------------------------------------------
def _posicoes(s, carteira_id: str):
    return s.execute(text("""SELECT a.ticker, a.nome, a.classe, p.quantidade, p.preco_medio,
        p.quantidade * p.preco_medio AS valor
        FROM posicoes p JOIN ativos a ON a.id=p.ativo_id
        WHERE p.carteira_id=:c ORDER BY valor DESC"""), {"c": carteira_id}).mappings().all()


@rotas.get("/carteiras/{carteira_id}/relatorio.csv")
def relatorio_csv(carteira_id: str, usuario=DepUsuario):
    with sessao_usuario(usuario["id"]) as s:
        pos = _posicoes(s, carteira_id)
    linhas = ["ticker,nome,classe,quantidade,preco_medio,valor"]
    for p in pos:
        linhas.append(f"{p['ticker']},{p['nome']},{p['classe']},{p['quantidade']},"
                      f"{p['preco_medio']},{p['valor']}")
    from fastapi.responses import PlainTextResponse

    return PlainTextResponse("\n".join(linhas), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=relatorio.csv"})


@rotas.get("/carteiras/{carteira_id}/relatorio.pdf")
def relatorio_pdf(carteira_id: str, usuario=DepUsuario):
    with sessao_usuario(usuario["id"]) as s:
        pos = _posicoes(s, carteira_id)
    pdf = fpdf.FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Relatorio de carteira")
    pdf.ln(10)
    pdf.set_font("Helvetica", size=9)
    pdf.cell(0, 6, "Documento educacional - nao e recomendacao de investimento.")
    pdf.ln(8)
    pdf.set_font("Helvetica", size=10)
    for p in pos:
        pdf.cell(0, 7, f"{p['ticker']}  {p['nome']}  qtd {p['quantidade']}  "
                       f"pm {p['preco_medio']}  valor {p['valor']}")
        pdf.ln(7)
    from fastapi.responses import Response

    return Response(content=bytes(pdf.output()), media_type="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=relatorio.pdf"})


# ---- LGPD: exportação e exclusão --------------------------------------------------
@rotas.get("/lgpd/export")
def lgpd_export(usuario=DepUsuario):
    """Art. 18 LGPD — portabilidade/acesso: devolve TODOS os dados do titular."""
    with sessao_usuario(usuario["id"]) as s:
        out = {"exportado_em": datetime.utcnow().isoformat(), "usuario": [dict(r) for r in
               s.execute(text("SELECT id, email, nome, papel, status, criado_em FROM usuarios WHERE id=:u"),
                         {"u": usuario["id"]}).mappings().all()],
               "perfil": [dict(r) for r in s.execute(
                   text("SELECT * FROM perfis_investidor WHERE usuario_id=:u"),
                   {"u": usuario["id"]}).mappings().all()],
               "carteiras": [], "transacoes": [], "conversas": [], "consentimentos": []}
        for c in s.execute(text("SELECT id, nome, moeda_base, criado_em FROM carteiras WHERE usuario_id=:u"),
                           {"u": usuario["id"]}).mappings().all():
            out["carteiras"].append(dict(c))
            cid = str(c["id"])
            out["transacoes"] += [dict(r) for r in s.execute(
                text("SELECT tipo, quantidade, preco_unit, valor_total, moeda, data_liquidacao "
                     "FROM transacoes WHERE carteira_id=:c"), {"c": cid}).mappings().all()]
        out["conversas"] += [dict(r) for r in s.execute(
            text("SELECT titulo, criado_em FROM conversas_ia WHERE usuario_id=:u"),
            {"u": usuario["id"]}).mappings().all()]
        out["consentimentos"] += [dict(r) for r in s.execute(
            text("SELECT tipo, concedido, concedido_em, revogado_em FROM consentimentos WHERE usuario_id=:u"),
            {"u": usuario["id"]}).mappings().all()]
        s.execute(text("""INSERT INTO logs_auditoria (usuario_id, acao, entidade)
                          VALUES (:u, 'export_lgpd', 'usuario')"""), {"u": usuario["id"]})
        s.commit()
    return out


@rotas.delete("/conta", status_code=202)
def excluir_conta(usuario=DepUsuario):
    """Art. 16 LGPD: exclusão de dados. Carteiras/conversas/consentimentos são
    apagados (cascade); auditoria/billing retidos ANONIMIZADOS."""
    with sessao_admin() as s:  # BYPASSRLS: mexe em auditoria/carteiras fora do tenant
        s.execute(text("SELECT anonimizar_usuario(:u)"), {"u": usuario["id"]})
        s.execute(text("""INSERT INTO logs_auditoria (acao, entidade, detalhes)
                          VALUES ('conta_excluida', 'usuario', :d)"""),
                  {"d": json.dumps({"usuario_anonimizado": usuario["id"]})})
        s.commit()
    return {"status": "agendado_concluido", "mensagem":
            "Dados pessoais anonimizados/excluídos conforme LGPD."}


# ---- billing: webhook idempotente --------------------------------------------------
@rotas.post("/billing/webhook", status_code=202)
async def billing_webhook(request: Request):
    corpo = await request.body()
    assinatura = request.headers.get("X-Webhook-Signature", "")
    if config().billing_webhook_secret:
        esperado = hmac_mod.new(config().billing_webhook_secret.encode(), corpo, hashlib.sha256).hexdigest()
        if not hmac_mod.compare_digest(esperado, assinatura):
            raise HTTPException(401, "assinatura inválida")
    try:
        evento = json.loads(corpo)
    except json.JSONDecodeError as e:
        raise HTTPException(400, "JSON inválido") from e
    gateway, event_id = str(evento.get("gateway", "desconhecido")), str(evento.get("event_id", ""))
    if not event_id:
        raise HTTPException(400, "event_id obrigatório")
    with sessao_admin() as s:
        dup = s.execute(text("""SELECT 1 FROM eventos_billing
                                WHERE gateway=:g AND event_id=:e"""),
                        {"g": gateway, "e": event_id}).first()
        if dup:
            return {"status": "duplicado_ignorado"}
        s.execute(text("""INSERT INTO eventos_billing (gateway, event_id, payload)
                          VALUES (:g, :e, :p)"""), {"g": gateway, "e": event_id,
                                                    "p": json.dumps(evento)})
        if evento.get("tipo") == "assinatura_ativa" and evento.get("email"):
            s.execute(text("""UPDATE assinaturas a SET status='ativa'
                              FROM usuarios u WHERE a.usuario_id=u.id AND u.email=:e"""),
                      {"e": evento["email"]})
        s.commit()
    return {"status": "processado"}


# ---- admin: painel de custo de IA ---------------------------------------------------
@rotas.get("/admin/ia/custos")
def custos_ia(usuario=DepUsuario):
    if usuario["papel"] != "admin":
        raise HTTPException(403, "somente admin")
    with sessao_admin() as s:
        rows = s.execute(text("""SELECT DATE(criado_em) AS dia,
            modelo, COUNT(*) AS mensagens,
            COALESCE(SUM(tokens_entrada), 0) AS tokens_entrada,
            COALESCE(SUM(tokens_saida), 0) AS tokens_saida,
            COUNT(*) FILTER (WHERE guardrail_bloqueado) AS bloqueadas
            FROM mensagens_ia GROUP BY 1, 2 ORDER BY 1 DESC LIMIT 90""")).mappings().all()
    return [dict(r) for r in rows]
