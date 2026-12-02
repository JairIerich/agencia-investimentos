"""Testes do motor financeiro.

Referências INDEPENDENTES: aritmética exata com Fraction (racional) e Decimal
em precisão 50, calculadas separadamente da implementação de `calculos.py`.
Valores de IR conferidos contra a tabela da Receita Federal (ver motor/regras.py).
"""
from decimal import Decimal, getcontext
from fractions import Fraction as F

import pytest

from motor.calculos import (
    descontar_taxas,
    ir_acoes_swing,
    ir_renda_fixa,
    juros_compostos,
    projecao_dividendos,
    q2,
    rentabilidade_real_pct,
    taxa_mensal_de_anual,
    valor_futuro_aportes,
)

D = Decimal
getcontext().prec = 50  # referência em precisão bem maior que a do módulo


# --- Juros compostos ------------------------------------------------------
def test_juros_sem_aporte_referencia_exata():
    # 1000 a 1% a.m., 12 meses => 1000 * (101/100)^12 = exatamente...
    frac = 1000 * F(101) ** 12 / F(100) ** 12
    esperado = D(frac.numerator) / D(frac.denominator)
    saldos = juros_compostos(D("1000"), D("0"), D("1"), 12)
    assert saldos[-1] == q2(esperado) == D("1126.83")


def test_juros_com_aportes_referencia_fracao():
    # Referência exata por mês: saldo_t = 1000*1.01^t + 100*((1.01^t-1)/0.01)*1.01
    # (aporte no início de cada período); implementação arredonda só na saída.
    esperado = []
    for t in range(1, 13):
        fv_inicial = F(1000) * F(101, 100) ** t
        fv_aportes = F(100) * ((F(101, 100) ** t - 1) * 100) * F(101, 100)
        exato = fv_inicial + fv_aportes
        esperado.append(q2(D(exato.numerator) / D(exato.denominator)))
    obtido = juros_compostos(D("1000"), D("100"), D("1"), 12)
    assert obtido == esperado


def test_anuidade_antecipada():
    # FV dos aportes: 100 * ((1.01^12 - 1)/0.01) * 1.01 (exato via Fraction)
    fv = 100 * ((F(101, 100) ** 12 - 1) * 100) * F(101, 100)
    esperado = q2(D(fv.numerator) / D(fv.denominator))
    assert valor_futuro_aportes(D("100"), D("1"), 12) == esperado


def test_taxa_equivalente_mensal_de_anual():
    # (1.12)^(1/12) - 1 em precisão 50
    ia = D("12") / D(100)
    ref = ((D(1) + ia) ** (D(1) / D(12)) - D(1)) * D(100)
    assert taxa_mensal_de_anual(D("12")) == ref.quantize(D("0.0000000001"))
    assert D("0.9") < taxa_mensal_de_anual(D("12")) < D("1.0")  # não é 1%!


def test_rentabilidade_real_fisher():
    # (1.10/1.05 - 1) = 0.047619047619... exato: 1/21
    assert rentabilidade_real_pct(D("10"), D("5")) == D("4.7619047619")
    # inflação igual ao retorno => real 0
    assert rentabilidade_real_pct(D("8"), D("8")) == D("0.0000000000")


# --- IR (tabela Receita Federal, ver motor/regras.py) ---------------------
@pytest.mark.parametrize(
    "dias,esperado",
    [(100, "225.00"), (180, "225.00"), (200, "200.00"), (360, "200.00"),
     (400, "175.00"), (720, "175.00"), (721, "150.00"), (3650, "150.00")],
)
def test_ir_renda_fixa_tabela_regressiva(dias, esperado):
    assert ir_renda_fixa(D("1000"), dias) == D(esperado)


def test_ir_renda_fixa_sem_rendimento():
    assert ir_renda_fixa(D("0"), 100) == D("0.00")
    assert ir_renda_fixa(D("-5"), 100) == D("0.00")


def test_ir_acoes_isencao():
    assert ir_acoes_swing(D("15000")) == D("0.00")     # ≤ 20 mil: isento
    assert ir_acoes_swing(D("20000")) == D("0.00")
    assert ir_acoes_swing(D("25000")) == D("3750.00")  # 15%


# --- Dividendos e taxas ---------------------------------------------------
def test_projecao_dividendos_constante():
    assert projecao_dividendos(D("100"), D("0.50"), D("0"), 3) == [
        D("50.00"), D("50.00"), D("50.00")]


def test_projecao_dividendos_crescimento():
    saida = projecao_dividendos(D("100"), D("1.00"), D("10"), 2)
    assert saida[0] == D("100.00") and saida[1] == D("110.00")


def test_descontar_taxas():
    # 10000, taxa 1% a.a., 1 ano, +20 de corretagem => 10000 - 100 - 20
    assert descontar_taxas(D("10000"), D("1"), D("1"), D("20")) == D("9880.00")
    # meio ano: 50 de taxa
    assert descontar_taxas(D("10000"), D("1"), D("0.5")) == D("9950.00")


# --- Guardas de domínio ---------------------------------------------------
def test_sem_float_em_nenhuma_saida():
    saldos = juros_compostos(D("100"), D("10"), D("0.5"), 3)
    assert all(type(s) is Decimal for s in saldos)
    assert type(ir_renda_fixa(D("1000"), 100) is Decimal)


def test_arredondamento_half_up():
    # 0.005 deve ir para 0.01 (HALF_UP), não 0.00 (banker's)
    assert q2(D("0.005")) == D("0.01")
    assert q2(D("2.675")) == D("2.68")


def test_validacoes():
    with pytest.raises(ValueError):
        juros_compostos(D("100"), D("0"), D("1"), -1)
    with pytest.raises(ValueError):
        rentabilidade_real_pct(D("10"), D("-100"))
