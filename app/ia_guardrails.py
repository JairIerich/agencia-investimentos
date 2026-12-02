"""Guardrails da IA — CAMADA CRÍTICA (risco regulatório R1).

Duas camadas, conforme decidido na Sprint 1:
  1. System prompt proíbe recomendação personalizada (ver PROMPT_SISTEMA).
  2. Filtro de SAÍDA: regex/expressões que bloqueiam conselho direto antes de
     devolver ao usuário. Toda resposta gerada passa por `revisar_saida`.

Anonimização: PII básica (e-mail, CPF) é removida ANTES do envio ao modelo.
Nenhuma senha, chave ou dado completo de carteira sai do app.
"""
import re

from fastapi import HTTPException

# Frases que caracterizam recomendação personalizada (saída do modelo):
_PADROES_RECOMENDACAO = [
    r"\bvoc[êe] (?:deveria|deve) (?:comprar|vender|investir em)",
    r"\bminha recomendação é\b",
    r"\brecomendo (?:comprar|vender|que voc[êe])",
    r"\bcompre \w+ agora\b",
    r"\bvenda \w+ agora\b",
    r"\bapost[eo] no[t]? \w+\b",
    r"\bmelhor a[çc][��a]o para voc[êe]\b",
    r"\bgarantid[oa] de rentabilidade\b",
    r"\brentabilidade garantida\b",
]
_RECOMENDACAO = re.compile("|".join(_PADROES_RECOMENDACAO), re.IGNORECASE)

_RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_RE_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}[-.]?\d{2}\b")

AVISO_OBRIGATORIO = (
    "⚠️ Conteúdo educacional e informativo. Não é recomendação de investimento. "
    "A CVM não fiscaliza este conteúdo. Decisões e riscos são seus."
)

PROMPT_SISTEMA = (
    "Você é a IA companheira de um app de investimentos. REGRA INVIOLÁVEL: "
    "você NÃO emite recomendação personalizada de investimento (Resolução CVM 178/2023 e "
    "regime de consultoria da CVM). Você pode: explicar conceitos, organizar e ler a "
    "carteira que o usuário informar, calcular cenários que o usuário pedir, resumir "
    "balanços, apontar fatos estatísticos (ex.: concentração). Você NÃO pode: dizer qual "
    "ativo o usuário deve comprar/vender, sugerir timing de mercado, prometer rentabilidade. "
    "Sempre se comporte como educador, nunca como conselheiro. Responda em português do Brasil."
)


def anonimizar(texto: str) -> str:
    """Remove PII simples antes do texto ir ao modelo."""
    texto = _RE_EMAIL.sub("[email-removido]", texto)
    texto = _RE_CPF.sub("[cpf-removido]", texto)
    return texto


def revisar_saida(texto_modelo: str) -> str:
    """Camada 2: bloqueia recomendação personalizada que a IA tenha gerado.
    Levanta 422 — a rota substitui por mensagem segura e registra o bloqueio."""
    if _RECOMENDACAO.search(texto_modelo):
        raise HTTPException(
            422,
            "A resposta da IA foi bloqueada pelo filtro de conformidade "
            "(continha possível recomendação personalizada). Reformule sua pergunta "
            "como dúvida educacional.",
        )
    return texto_modelo