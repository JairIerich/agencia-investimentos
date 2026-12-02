"""Testes de guardrails (sem rede/banco) marcados como unitários puros."""
from fastapi import HTTPException

from app.ia_guardrails import anonimizar, revisar_saida


def test_bloqueia_recomendacao_compra():
    for saida in [
        "Você deveria comprar PETR4 agora.",
        "Minha recomendação é vender tudo.",
        "Recomendo comprar AAPL no momento.",
        "Compre HGLG5 agora e espere o dividendo.",
        "Rentabilidade garantida de 10% ao mês!",
    ]:
        try:
            revisar_saida(saida)
            raise AssertionError(f"não bloqueou: {saida}")
        except HTTPException as e:
            assert e.status_code == 422


def test_permite_conteudo_educacional():
    assert revisar_saida(
        "Juros compostos funcionam assim: com 1% ao mês, R$ 1.000 viram R$ 1.126,83 em 12 meses."
    ).startswith("Juros compostos")


def test_permite_fato_estatistico():
    assert revisar_saida("Sua carteira está 60% concentrada em um único setor.")  # só não deve lançar


def test_anonimiza_pii_antes_do_modelo():
    texto = "Meu CPF é 123.456.789-00 e meu email joao@exemplo.com, vale a pena?"
    limpo = anonimizar(texto)
    assert "123.456.789-00" not in limpo and "joao@exemplo.com" not in limpo
    assert "[cpf-removido]" in limpo and "[email-removido]" in limpo
