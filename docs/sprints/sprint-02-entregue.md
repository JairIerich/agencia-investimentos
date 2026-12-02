# Sprint 2 — Dados e Segurança (status: entregue, aguardando aprovação) — 09/10/2026

## Resumo das decisões (≤10 linhas)
1. PostgreSQL 16 com 23 tabelas cobrindo: usuários/auth (incl. MFA cifrado, refresh tokens revogáveis), planos/assinaturas/billing idempotente, assessores (credenciamento CVM 178), carteiras/ativos/posições/transações/proventos/cotações, índices macro (IPCA/CPI/SELIC/câmbio), regras tributárias versionadas, IA (conversas/mensagens com custo e guardrail), LGPD (consentimentos, pedidos do titular), auditoria e fila de jobs.
2. Todo valor monetário em NUMERIC; câmbio NUMERIC(20,10); proibido float (verificado: 0 colunas float).
3. Isolamento por usuário com Row-Level Security + `SET LOCAL app.current_user_id`; role admin BYPASSRLS separada.
4. Regras tributárias versionadas em tabela com fonte obrigatória — alíquotas de exemplo marcadas "PREENCHER fonte oficial", conferidas na Sprint 3 (motor financeiro).
5. Exclusão LGPD via função `anonimizar_usuario(uuid)` (cascade + desvinculação de auditoria).
6. Stack custo zero registrada em `docs/decisoes-custo-zero.md` (Neon, Upstash, Render free, Gemini AI Studio free).
7. Segurança: STRIDE + OWASP Top10/ASVS-nível-1 mapeados em `docs/seguranca-threat-model.md`; runbook de incidentes LGPD em `docs/lgpd-resposta-incidentes.md`; backup/restore em `docs/backup-dr.md`.

## Artefatos
- `db/schema.sql` (baseline canônico), `db/seed.sql` (dev), `db/alembic.ini` + `db/migrations/` (env.py + 0001), `db/alembic.ini` lê `DATABASE_URL` do ambiente (segredo nunca no arquivo).
- `docs/arquitetura-banco.md` (diagrama Mermaid + notas de RLS).

## Verificação
- Parse PostgreSQL: ✅ 61 statements em schema.sql, ✅ seed.sql (sqlglot, dialeto postgres).
- Python das migrations compila: ✅ py_compile.
- ⚠️ **Execução em Postgres real PENDENTE**: Docker Desktop não subiu nesta máquina (WSL parado; provavelmente precisa de interação sua). Assim que o Docker rodar, `docker run postgres:16-alpine` + `psql -f schema.sql` valida constraints/RLS de verdade — planejado para a Sprint 3 (docker-compose do dev já fará isso no primeiro `up`).

## Rastreabilidade das 13 áreas
| # | Área | Status |
|---|---|---|
| 1 | Produto e Negócio | ✅ (Sprint 1) |
| 2 | Regulatório/Jurídico | 🟡 runbook de incidentes ✅; documentos legais ainda pendentes de advogado |
| 3 | Motor financeiro | ⏳ Sprint 3 (estrutura de regras versionadas pronta) |
| 4 | Banco de dados | ✅ DDL completo, migrations, seeds, backup, RLS, anonimização (pendente execução real) |
| 5 | Dados e integrações | ⏳ Sprint 3 (tabelas de cotações/índices prontas) |
| 6 | Back-end | ⏳ Sprint 3 (schema de auth/billing/jobs pronto) |
| 7 | Front-end | ⏳ Sprint 3/4 |
| 8 | Segurança | 🟡 threat model STRIDE + OWASP ✅; implementação (rate limit, headers, CI scan) na Sprint 3 |
| 9 | Infra/DevOps | ⏳ Sprint 3 (docker-compose + CI) |
| 10 | Observabilidade | ⏳ Sprint 3 (campos de custo de IA já no schema) |
| 11 | QA | ⏳ (casos de guardrail especificados; testes na Sprint 3/4) |
| 12 | Documentação | 🟡 docs de arquitetura/segurança/backup criados |
| 13 | Crescimento e suporte | 🟡 (Sprint 1) |

## Riscos e pendências
- R1: schema ainda não executado em Postgres real (Docker fora) — risco baixo, parse OK, mas constraints/RLS só se provam em runtime.
- R2: alíquotas de exemplo no seed NÃO conferidas ainda (marcadas) — obrigatório conferir em fonte oficial antes do motor financeiro.
- R3: limites reais dos free tiers (Neon/Upstash/Render) a confirmar na Sprint 3.

## Perguntas em aberto
1. Confirmar que você abre o Docker Desktop quando chegar a Sprint 3 (precisa do WSL ativo).

## Próxima sprint (3)
Motor financeiro com Decimal + testes de referência; integrações Brapi/yfinance com cache; API FastAPI (auth, carteiras, chat IA com guardrails); docker-compose; CI GitHub Actions.
