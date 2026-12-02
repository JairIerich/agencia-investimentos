"""Motor financeiro — módulo isolado e testável.

REGRA ABSOLUTA: só `Decimal`, arredondamento explícito (HALF_UP, 2 casas para
dinheiro). Nenhuma função aqui usa float. Nenhuma função aqui recomenda
investimento (guardrail CVM): o motor calcula cenários que o USUÁRIO pede.
"""
from decimal import ROUND_HALF_UP, Decimal, getcontext

getcontext().prec = 28

D = Decimal
CENTAVO = D("0.01")


def q2(x: Decimal) -> Decimal:
    """Arredonda para centavos, HALF_UP (convenção bancária documentada)."""
    return x.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def q_pct(x: Decimal, casas: int = 10) -> Decimal:
    """Arredonda percentual com `casas` decimais, HALF_UP."""
    return x.quantize(D(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def juros_compostos(
    saldo_inicial: Decimal,
    aporte_periodico: Decimal,
    taxa_periodo_pct: Decimal,  # ex.: 1.5 = 1,5% ao período
    n_periodos: int,
) -> list[Decimal]:
    """Saldo ao fim de cada período, aporte depositado no INÍCIO do período.

    Fórmula: saldo_t = (saldo_{t-1} + aporte) * (1 + i)
    Exemplo de referência: 1000 inicial, 100/mês, 1% a.m., 12 meses.
    """
    if n_periodos < 0:
        raise ValueError("n_periodos deve ser >= 0")
    i = taxa_periodo_pct / D(100)
    # Composição com PRECISÃO TOTAL; arredondamento HALF_UP apenas na saída
    # (exibição). Arredondar dentro do laço acumularia desvio mês a mês.
    saldos: list[Decimal] = []
    saldo = saldo_inicial
    for _ in range(n_periodos):
        saldo = (saldo + aporte_periodico) * (D(1) + i)
        saldos.append(q2(saldo))
    return saldos


def taxa_mensal_de_anual(taxa_anual_pct: Decimal) -> Decimal:
    """Taxa mensal equivalente: (1+i_a)^(1/12) - 1. Exato via raiz Decimal.

    12% a.a. -> ~0,9489% a.m. (NOTA: não é 1% — juros equivalentes, não simples)
    """
    ia = taxa_anual_pct / D(100)
    fator = (D(1) + ia) ** (D(1) / D(12))
    return q_pct((fator - D(1)) * D(100))


def rentabilidade_real_pct(rentabilidade_nominal_pct: Decimal, inflacao_pct: Decimal) -> Decimal:
    """Fisher: (1+r)/(1+π) - 1. IPCA no Brasil, CPI nos EUA."""
    if inflacao_pct <= D("-100"):
        raise ValueError("inflação não pode ser <= -100%")
    r = rentabilidade_nominal_pct / D(100)
    pi = inflacao_pct / D(100)
    return q_pct(((D(1) + r) / (D(1) + pi) - D(1)) * D(100))


def projecao_dividendos(
    quantidade: Decimal,
    dividendo_por_acao: Decimal,   # por período (ex.: média mensal do último ano)
    taxa_crescimento_pct: Decimal, # crescimento por período; 0 = constante
    n_periodos: int,
) -> list[Decimal]:
    """Dividendos projetados por período. PROJEÇÃO EDUCACIONAL — não é
    promessa de retorno (guardrail: a UI exibe fonte e data do DY usado)."""
    if quantidade < 0 or n_periodos < 0:
        raise ValueError("quantidade e períodos devem ser >= 0")
    g = taxa_crescimento_pct / D(100)
    saida: list[Decimal] = []
    div = dividendo_por_acao
    for _ in range(n_periodos):
        saida.append(q2(quantidade * div))
        div = div * (D(1) + g)
    return saida


def descontar_taxas(
    valor_bruto: Decimal,
    taxa_adm_pct_anual: Decimal,   # ex.: 1.0 = 1% a.a.
    anos: Decimal,                 # fração de ano aceita (ex.: 0.5)
    outras_taxas: Decimal = D("0"),
) -> Decimal:
    """Valor líquido após taxa de administração (proporcional ao período) e
    taxas pontuais (corretagem/custódia)."""
    if anos < 0:
        raise ValueError("anos >= 0")
    taxa = valor_bruto * (taxa_adm_pct_anual / D(100)) * anos
    return q2(valor_bruto - taxa - outras_taxas)


def ir_renda_fixa(rendimento_bruto: Decimal, dias_aplicacao: int) -> Decimal:
    """IR sobre rendimento pela tabela regressiva (regras.IR_RENDA_FIXA_BR)."""
    from . import regras

    if rendimento_bruto <= 0:
        return D("0.00")
    for faixa in regras.IR_RENDA_FIXA_BR:
        dias_max = faixa["dias_max"]
        if dias_max is None or dias_aplicacao <= dias_max:
            return q2(rendimento_bruto * faixa["aliquota_pct"] / D(100))
    raise RuntimeError("tabela IR sem faixa catch-all")


def ir_acoes_swing(lucro_vendas_mes_brl: Decimal, lucro_acumulado_antigo: Decimal = D("0")) -> Decimal:
    """IR de swing trade no mês. Isenção de vendas ≤ R$ 20 mil/mês não se
    aplica se houver prejuízo... na verdade isenção vale mesmo com lucro
    acumulado a compensar; lucros compensam prejuízos anteriores.
    Retorna IR devido no mês (pode ser 0 por compensação)."""
    from . import regras

    if lucro_vendas_mes_brl <= 0:
        return D("0.00")
    if lucro_vendas_mes_brl <= regras.IR_ACOES_BR["isencao_vendas_mensal_brl"]:
        return D("0.00")
    return q2(lucro_vendas_mes_brl * regras.IR_ACOES_BR["swing_aliquota_pct"] / D(100))


def valor_futuro_aportes(
    aporte: Decimal, taxa_periodo_pct: Decimal, n_periodos: int, aporte_no_inicio: bool = True
) -> Decimal:
    """Valor futuro apenas dos aportes (anuidade). Referência clássica de
    anuidade antecipada: FV = a * ((1+i)^n - 1)/i * (1+i)"""
    i = taxa_periodo_pct / D(100)
    if i == 0:
        return q2(aporte * n_periodos)
    fator = ((D(1) + i) ** n_periodos - D(1)) / i
    if aporte_no_inicio:
        fator *= D(1) + i
    return q2(aporte * fator)