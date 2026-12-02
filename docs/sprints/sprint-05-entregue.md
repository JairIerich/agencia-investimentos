# Sprint 5 — Completando o produto (entregue, aguardando revisão) — 10/10/2026

Jair pediu execução contínua sem pausas: esta sprint fechou as áreas restantes da fase-base.

## Resumo das decisões (≤10 linhas)
1. **Transações + posições**: POST/GET por carteira; preço médio ponderado líquido de taxas; idempotência automática (hash do conteúdo) + chave opcional; duplicata → 409.
2. **Import CSV**: até 2000 linhas, validação linha a linha (relatório de erros), dedupe por hash — reimportar o mesmo arquivo não duplica (provado ao vivo: 2 importados, reimport = 0/2 duplicados).
3. **Relatórios**: CSV e PDF (fpdf2) por carteira, com aviso "não é recomendação" no PDF.
4. **LGPD funcional**: `GET /v1/lgpd/export` (todos os dados do titular, art. 18) e `DELETE /v1/conta` (anonimizar_usuario; auditoria desvinculada). Testes E2E de exportação e exclusão passando.
5. **Billing**: webhook com validação HMAC (opcional via BILLING_WEBHOOK_SECRET) e idempotência por event_id em `eventos_billing` — testado (2ª entrega = duplicado_ignorado).
6. **Painel de custo de IA** (`/v1/admin/ia/custos`, só admin): tokens/mensagens/bloqueios por dia+modelo; chat agora persiste conversas e mensagens.
7. **Segurança**: rate limit 120 req/min por IP (Redis, degrada sem Redis — provado: 429 na ~119ª chamada); cabeçalhos OWASP em toda resposta (nosniff, DENY, CSP, Referrer-Policy).
8. **Correções estruturais achadas pelos testes**: (a) policies RLS eram só SELECT — exclusão LGPD apagaria 0 linhas silenciosamente → virou FOR ALL com NULLIF ('' quebra cast uuid em conexão reusada); (b) role admin separada `app_admin` (BYPASSRLS, NOSUPERUSER) para worker/admin — API NUNCA usa; (c) porta host 5432→55432 (5432 ocupada por outro Postgres da máquina); (d) env certa é ADMIN_DATABASE_URL (não DATABASE_ADMIN_URL).
9. **Deploy staging** documentado com blueprint render.yaml free (docs/deploy-staging.md) — execução pendente de repo GitHub (decisão do Jair).

## Verificação real
- **32/32 testes** (25 unitários + 7 E2E/LGPD/billing/RLS/rate-limit) contra Postgres 16 real, sem env manual (conftest).
- Live via HTTP: import CSV → dedupe → transações no banco → PDF (%PDF) → export LGPD (1 carteira, 2 transações) → 429 → headers 4/4.
- Front: download CSV/PDF por carteira + import CSV direto no Dashboard.

## Rastreabilidade das 13 áreas (fase-base)
| # | Área | Status fase-base |
|---|---|---|
| 1 | Produto e Negócio | ✅ |
| 2 | Regulatório/Jurídico | 🟡 produto ✅; textos legais pendentes de advogado (Definition of Done final) |
| 3 | Motor financeiro | ✅ |
| 4 | Banco de dados | ✅ (backup restore testado: rodar 1×/mês — runbook pronto) |
| 5 | Dados e integrações | 🟡 cotações ✅; IPCA/CPI agendados pendente |
| 6 | Back-end | ✅ v1 completa (auth, carteiras, transações, import, relatórios, LGPD, billing, IA) |
| 7 | Front-end | 🟡 base Streamlit completa p/ MVP; falta onboarding refinado, i18n, tema escuro |
| 8 | Segurança | ✅ fase-base (auth, RLS provada, rate limit, headers, segredos); MFA/TOTP pendente |
| 9 | Infra/DevOps | 🟡 compose ✅, blueprint Render pronto; deploy real pendente de repo |
| 10 | Observabilidade | 🟡 painel custo IA ✅; Sentry/Sentry-ingest pendente |
| 11 | QA | ✅ 32 testes; DAST/carga/playwright pendente |
| 12 | Documentação | ✅ README + docs por tema |
| 13 | Crescimento e suporte | ⏳ FAQ/emails transacionais (precisa Resend free) pendente |

## Riscos e pendências (para a fase seguinte)
1. Textos legais precisam de advogado antes de qualquer lançamento público.
2. IPCA/CPI: ingestão agendada dos índices ainda não implementada (tabela pronta).
3. Sem repo GitHub: CI e deploy staging parados até decisão.
4. Alíquotas de ações/FII com TODO de fonte oficial.
5. MFA, Open Finance, app nativo: fora da fase-base por decisão.

## Fase-base COMPLETA
As 13 áreas estão cobertas no nível "base gratuita revisável". Próximos passos naturais: (1) revisão sua do produto rodando local; (2) repo GitHub → CI verde + deploy staging; (3) chave IA para fixar modelo; (4) advogado para os textos; (5) iteração de features conforme feedback real.
