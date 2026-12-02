# Runbook LGPD — resposta a incidentes (art. 48 LGPD; Resolução CD/ANPD 15/2024)

**Prazo legal: 3 dias úteis** do conhecimento do incidente que afete dados pessoais (ANPD e titular). Com dado financeiro ou de autenticação afetado, o incidente **presume-se de risco relevante** (critérios III e IV do art. 5º da Resolução 15/2024). Prazos em dobro para agentes de pequeno porte — não confiar nisso: operar pelo prazo normal.

## Fluxo
1. **Detectar** (0–4h): alerta de anomalia/WAF/erro crítico → plantonista (fase-base: o próprio dev) confirma se houve acesso/exposição a dados pessoais.
2. **Conter e preservar**: revogar sessões/tokens afetados (tabela `refresh_tokens`), bloquear conta/rota, snapshot de logs de auditoria.
3. **Avaliar risco** (checklist): dados sensíveis? financeiros? autenticação? escala? → se sim, comunicação é obrigatória.
4. **Comunicar ANPD** (até 3 dias úteis): formulário eletrônico SEI!ANPD, via encarregado. Conteúdo mínimo: natureza/categoria dos dados, nº de titulares afetados, medidas de segurança antes/depois, descrição do incidente, riscos, medidas de reversão.
5. **Comunicar titulares** (até 3 dias úteis): e-mail transacional com riscos + recomendações (trocar senha, etc.). Juntar declaração da comunicação ao processo.
6. **Complementar** (até 20 dias úteis): informações faltantes, fundamentadas.
7. **Retrospectiva**: relatório de tratamento arquivado + ação corretiva no backlog.

## Encarregado (DPO)
Nomear antes do go-live; e-mail público `dpo@<dominio>` nos Termos de Uso. Fase-base: o próprio responsável pelo projeto.

## Fontes
- Resolução CD/ANPD 15/2024 — https://www.in.gov.br/en/web/dou/-/resolucao-cd/anpd-n-15-de-24-de-abril-de-2024-556243024
- Guia ANPD CIS — https://www.gov.br/anpd/pt-br/assuntos/comunicacao-de-incidentes-de-seguranca-cis
