# DECISÕES SPENDAS — CONSTRAINT CUSTO ZERO (fase-base)

Toda escolha de infraestrutura segue: **camada gratuita primeiro, migrável depois, sem lock-in**.

| Componente | Fase-base (custo 0) | Limite da camada free (verificar na Sprint 3) | Migração futura |
|---|---|---|---|
| Desenvolvimento local | Docker Compose (app, API, Postgres, Redis, worker) | — | — |
| PostgreSQL prod/staging | Neon free tier | ~0,5 GB, auto-suspend | Neon paid / AWS RPS |
| Redis prod | Upstash free | ~10k cmds/dia | Upstash paid / Elasticache |
| Hosting API/app | Render free (web service hiberna) | 750h/mês, sleep 15min | Render paid / Fly.io |
| CI/CD | GitHub Actions | grátis em repo público | planos paid |
| IA (Gemini) | Google AI Studio free tier | limite de RPM/RPD por modelo | AI Studio paid |
| Cotações | Brapi free + yfinance | Brapi free ~limitada por dia | Brapi paid / Alpha Vantage |
| E-mail transacional | Resend free (ou SMTP Gmail p/ dev) | ~100/dia | Resend paid |
| Erros/observabilidade | Sentry free + logs estruturados | 5k erros/mês | Sentry paid |

Regras:
1. Nenhuma escolha pode criar lock-in que impeça migrar para provedor pago depois.
2. Sleep do Render free é aceitável na fase-base; se vira problema de UX, migrar para o menor plano pago (primeiro custo real do projeto, ~US$ 7/mês).
3. Toda decisão técnica de sprint deve citar a opção gratuita escolhida em `docs/sprints/sprint-0N-aprovada.md`.
