"""Regras tributárias — fonte ÚNICA de parâmetros do motor financeiro.

REGRA DO PROJETO: alíquotas NUNCA em código espalhado; só aqui (fase-base),
depois carregadas da tabela `regras_tributarias` do banco (versionada).

Toda entrada tem: fonte oficial + data de conferência. Se a fonte mudar,
nova versão da regra, nunca editar in-place.
"""
from decimal import Decimal

D = Decimal

# Tabela regressiva IR renda fixa (Lei 11.033/2004).
# Fonte: Receita Federal — Tributação de 2025, conferida em 09/10/2026:
# https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2025
IR_RENDA_FIXA_BR = [
    {"dias_max": 180,   "aliquota_pct": D("22.5")},
    {"dias_max": 360,   "aliquota_pct": D("20.0")},
    {"dias_max": 720,   "aliquota_pct": D("17.5")},
    {"dias_max": None,  "aliquota_pct": D("15.0")},  # acima de 720 dias
]

# Ações — swing trade 15% (isenção p/ vendas mensais ≤ R$ 20 mil); day trade 20%.
# Fonte: Receita Federal (IRPF — rendimentos de aplicações financeiras/ações).
# TODO(sprint-4): conferir página específica da RF e registrar URL + data.
IR_ACOES_BR = {
    "swing_aliquota_pct": D("15"),
    "daytrade_aliquota_pct": D("20"),
    "isencao_vendas_mensal_brl": D("20000"),
}

# FII: rendimento mensal ao cotista isento para PF (Lei 8.668/93); ganho de
# capital na venda: 20%. TODO(sprint-4): conferir fonte RF + data.
IR_FII_BR = {"ganho_capital_pct": D("20"), "rendimento_mensal_isento_pf": True}

# Dividendos de ações BR para PF: isentos (Lei 12.973/2014). TODO: conferir.
IR_DIVIDENDOS_BR = {"isento_pf": True}