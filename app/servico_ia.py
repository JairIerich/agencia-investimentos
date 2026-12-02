"""Camada de aplicação da IA: guardrails (iguais para QUALQUER provedor) +
anonimização de PII antes do envio. O provedor fica em app/ia_provedores.py.

Listar modelos disponíveis com a chave (IDs mudam com frequência):
    IA_PROVIDER=gemini python -m app.servico_ia
    IA_PROVIDER=openrouter IA_API_KEY=sk-or... python -m app.servico_ia
"""
from .config import config
from .ia_guardrails import PROMPT_SISTEMA, anonimizar, revisar_saida
from .ia_provedores import chamar_ia, listar_modelos


def responder_pergunta(pergunta_usuario: str, contexto_carteira: str | None = None,
                       ia_override: dict | None = None) -> dict:
    """Guardrails em 2 camadas em volta de qualquer provedor. PII nunca sai do app.
    `ia_override` = chave/modelo fornecidos pelo usuário na requisição (em memória)."""
    contexto = ""
    if contexto_carteira:
        contexto = f"Contexto da carteira do usuário (anonimizado):\n{contexto_carteira}\n\n"
    r = chamar_ia(PROMPT_SISTEMA, f"{contexto}Pergunta: {anonimizar(pergunta_usuario)}",
                  override=ia_override)
    r["resposta"] = revisar_saida(r["texto"])  # camada 2 do guardrail
    del r["texto"]
    return r


if __name__ == "__main__":
    for nome in listar_modelos():
        print(nome)