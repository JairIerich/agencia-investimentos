# Sprint 3 — Dev e DevOps (entregue, aguardando aprovação) — 09/10/2026

## Resumo das decisões (≤10 linhas)
1. Motor financeiro (`motor/`) isolado e puro: só `Decimal`, arredondamento HALF_UP explícito e documentado (composição com precisão total; arredonda só na saída).
2. **25/25 testes passando**, incluindo referências independentes EXATAS via `Fraction` (aritmética racional) e Decimal precisão-50.
3. Regras tributárias em `motor/regras.py` com fonte oficial: tabela regressiva IR renda fixa conferida na Receita Federal (22,5/20/17,5/15% — Lei 11.033/2004) em 09/10/2026. Alíquotas de ações/FII marcadas TODO conferir antes de produção.
4. API FastAPI `/v1`: cadastro/login/refresh (Argon2id + JWT curto + refresh rotativo com revogação), carteiras CRUD, simulador de juros compostos com IPCA, chat IA com guardrails em 2 camadas.
5. Guardrails da IA: system prompt CVM + filtro de SAÍDA por regex (testes de bypass cobrem "você deveria comprar", "recomendo vender", "rentabilidade garantida" etc.) + anonimização de PII (e-mail/CPF) antes do envio ao modelo. Sem GEMINI_API_KEY → 503 limpo.
6. Infra dev completa: Dockerfile multi-stage (usuário não-root), compose com db/redis/api/worker, fila de jobs no Postgres (FOR UPDATE SKIP LOCKED).
7. CI GitHub Actions (custo zero em repo público): ruff, gitleaks (segredos), pytest, pip-audit, integração contra Postgres real.
8. **Bug real corrigido**: superusuário ignora RLS — a API conectava como `app` (superuser) e vazava carteiras entre usuários. Corrigido com role `app_api` NOSUPERUSER; reprovado via API (Maria e João veem só o próprio).

## Verificação real (executado nesta máquina)
- `pytest`: ✅ 25 passed (21 motor + 4 guardrails)
- Docker: ✅ 4 serviços de pé (db healthy, redis, api healthy, worker)
- 23 tabelas criadas por init-script + seed aplicado (3 planos)
- RLS: ✅ provada nos 2 sentidos via role NOSUPERUSER e via API
- E2E via HTTP: cadastro → login → senha errada 401 → criar/listar carteiras → 401 sem token → simulação (12 meses: R$ 2.407,76 com aporte 100 @1% + inflação 0,4% → taxa real 0,5976%/mês) → IA 503 sem chave → OpenAPI lista 8 rotas
- OpenAPI disponível em `/docs`

## Rastreabilidade das 13 áreas
| # | Área | Status |
|---|---|---|
| 1 | Produto e Negócio | ✅ (Sprint 1) |
| 2 | Regulatório/Jurídico | 🟡 guardrails implementados e testados ✅; textos legais pendem de advogado |
| 3 | Motor financeiro | ✅ validado numericamente contra Fraction/precisão-50 |
| 4 | Banco de dados | ✅ execução REAL em Postgres 16 + RLS provada em runtime |
| 5 | Dados e integrações | ⏳ Sprint 4 (Brapi/yfinance + cache) |
| 6 | Back-end | 🟡 API v1, auth, fila ✅; billing (webhook) e e-mails na Sprint 4 |
| 7 | Front-end | ⏳ Sprint 4 (Streamlit) |
| 8 | Segurança | 🟡 Argon2id/JWT rotativo/RLS/CORS restrito/segredos em env ✅; rate limit e headers de segurança na Sprint 4 |
| 9 | Infra/DevOps | 🟡 compose + Dockerfile ✅; deploy staging (Neon/Render) e rollback na Sprint 4 |
| 10 | Observabilidade | ⏳ (custo de IA já persistido no schema) |
| 11 | QA | 🟡 25 testes unitários; E2E Playwright, carga e DAST na Sprint 4 |
| 12 | Documentação | 🟡 README + docs de sprints |
| 13 | Crescimento e suporte | 🟡 (Sprint 1) |

## Riscos e pendências
- R1 (resolvido): vazamento RLS com superusuário — corrigido com `app_api` NOSUPERUSER; em produção (Neon) aplicar o mesmo padrão de 2 roles.
- R2: alíquotas de ações/FII/dividendos marcadas TODO — conferir em fonte oficial na Sprint 4 (junto ao motor completo).
- R3: modelo Gemini não fixado — exige GEMINI_API_KEY para listar modelos (`python -m app.servico_ia`).
- R4: CI ainda não rodou em repo remoto (não há repo GitHub ainda — criar na Sprint 4).

## Perguntas em aberto
1. Criar repositório no GitHub agora (necessário para o CI rodar)? Posso preparar os comandos.
2. Fornecer GEMINI_API_KEY (env `GEMINI_API_KEY`) para eu listar os modelos disponíveis e fixar o modelo — a chave entra só no `.env`, nunca no chat/repo.

## Próxima sprint (4)
Integrações Brapi/yfinance com cache Redis + jobs de cotação; front-end Streamlit (onboarding, dashboard, simuladores, chat); billing; E2E/LGPD tests; deploy staging gratuito com rollback.
