"""Testes de integração E2E + LGPD (marcados `integracao`; rodam contra o
Postgres do docker-compose ou do CI). Requer DATABASE_URL de teste."""
import os
import uuid

import pytest

# URLs padrão vêm de tests/conftest.py (roda antes da importação do app)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

pytestmark = pytest.mark.integracao
cliente = TestClient(app)


def _cadastro(nome: str):
    email = f"{nome.lower()}@exemplo.com"
    r = cliente.post("/v1/auth/cadastro",
                     json={"email": email, "senha": "segredo123", "nome": nome})
    if r.status_code == 409:  # já existe de teste anterior
        r = cliente.post("/v1/auth/login",
                         json={"email": email, "senha": "segredo123"})
    assert r.status_code == 201 or r.status_code == 200, r.text
    return r.json()["access_token"], email


def test_e2e_carteira_transacao_posicao():
    token, _ = _cadastro("E2E1")
    ha = {"Authorization": f"Bearer {token}"}
    nome_carteira = f"E2E Carteira {uuid.uuid4()}"  # nome único: roda repetido sem colisão
    cid = cliente.post("/v1/carteiras", headers=ha, json={"nome": nome_carteira}).json()["id"]

    # compra 100 a 10.00
    r = cliente.post(f"/v1/carteiras/{cid}/transacoes",
                     headers={"Authorization": f"Bearer {token}"},
                     json={"ativo_ticker": "TESTE4", "tipo": "compra", "quantidade": 100,
                           "preco_unit": 10.0, "valor_total": 1000.0, "taxas": 5.0,
                           "data_liquidacao": "2026-01-15"})
    assert r.status_code == 201, r.text
    # idempotência: mesma chave de conteúdo → 409
    r2 = cliente.post(f"/v1/carteiras/{cid}/transacoes",
                      headers={"Authorization": f"Bearer {token}"},
                      json={"ativo_ticker": "TESTE4", "tipo": "compra", "quantidade": 100,
                            "preco_unit": 10.0, "valor_total": 1000.0, "taxas": 5.0,
                            "data_liquidacao": "2026-01-15"})
    assert r2.status_code == 409

    # venda 40 → posição 60 com preço médio ponderado: (100*10+5)/100 = 10.05
    r = cliente.post(f"/v1/carteiras/{cid}/transacoes",
                     headers={"Authorization": f"Bearer {token}"},
                     json={"ativo_ticker": "TESTE4", "tipo": "venda", "quantidade": 40,
                           "preco_unit": 12.0, "valor_total": 480.0,
                           "data_liquidacao": "2026-02-15"})
    assert r.status_code == 201

    # posição visível SOMENTE para o dono (RLS via API)
    # e o relatório CSV contém a linha
    csv = cliente.get(f"/v1/carteiras/{cid}/relatorio.csv",
                      headers={"Authorization": f"Bearer {token}"})
    assert csv.status_code == 200 and "TESTE4" in csv.text and "10.05" in csv.text

    # PDF responde (content-type application/pdf)
    pdf = cliente.get(f"/v1/carteiras/{cid}/relatorio.pdf",
                      headers={"Authorization": f"Bearer {token}"})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_rls_via_api_dois_usuarios():
    ta, _ = _cadastro("E2E2")
    tb, _ = _cadastro("E2E3")
    ha = {"Authorization": f"Bearer {ta}"}
    hb = {"Authorization": f"Bearer {tb}"}
    cid = cliente.post("/v1/carteiras", headers=ha,
                       json={"nome": f"So Minha {uuid.uuid4()}"}).json()["id"]
    cliente.post(f"/v1/carteiras/{cid}/transacoes", headers=ha,
                 json={"ativo_ticker": "VINC3", "tipo": "compra", "quantidade": 1,
                       "preco_unit": 100, "valor_total": 100,
                       "data_liquidacao": "2026-01-01"})
    # B não vê a carteira de A em nenhum endpoint
    lista_b = {c["id"] for c in cliente.get("/v1/carteiras", headers=hb).json()}
    assert cid not in lista_b
    # transações de B na carteira de A → 404 (RLS)
    r = cliente.get(f"/v1/carteiras/{cid}/transacoes", headers=hb)
    assert r.status_code == 404


def test_lgpd_export_contem_dados_e_auditoria():
    token, email = _cadastro("E2E4")
    r = cliente.get("/v1/lgpd/export", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    d = r.json()
    assert d["usuario"][0]["email"] == email
    assert "carteiras" in d and "transacoes" in d and "consentimentos" in d


def test_lgpd_exclusao_anonimiza():
    token, email = _cadastro("E2E5")
    r = cliente.delete("/v1/conta", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 202
    # e-mail real sumiu: anonimizado para domínio invalid
    exp = cliente.get("/v1/lgpd/export", headers={"Authorization": f"Bearer {token}"})
    # token antigo ainda resolve o id, mas e-mail está anonimizado
    assert exp.status_code == 200
    assert exp.json()["usuario"][0]["email"].endswith("@deleted.invalid")
    assert exp.json()["usuario"][0]["nome"] == "[excluído]"


def test_webhook_billing_idempotente():
    corpo = {"gateway": "teste", "event_id": f"evt-{uuid.uuid4()}", "tipo": "assinatura_ativa",
             "email": "e2e6@exemplo.com"}
    r1 = cliente.post("/v1/billing/webhook", json=corpo)
    r2 = cliente.post("/v1/billing/webhook", json=corpo)
    assert r1.json()["status"] == "processado"
    assert r2.json()["status"] == "duplicado_ignorado"


def test_rate_limit_429():
    from app.config import config
    from app.main import _redis

    config().rate_limit_por_minuto = 5  # abaixa a janela só neste teste
    _redis().delete(*_redis().keys("rl:*"))  # janela zerada: contagem parte de 0
    try:
        tk, _ = _cadastro("E2E7")
        codigos = []
        for i in range(30):
            r = cliente.get("/v1/health", headers={"Authorization": f"Bearer {tk}"})
            codigos.append(r.status_code)
            if r.status_code == 429:
                break
        assert 429 in codigos, "rate limit não ativou"
    finally:
        config().rate_limit_por_minuto = 100000  # não contamina os outros testes


def test_admin_custos_exige_admin():
    tk, _ = _cadastro("E2E8")
    r = cliente.get("/v1/admin/ia/custos", headers={"Authorization": f"Bearer {tk}"})
    assert r.status_code == 403
