# Agência de Investimentos Inteligente

App de investimentos BR/US (ações, FIIs, renda fixa, ativos dos EUA) com IA companheira
que lê carteiras e balanços. **Posicionamento legal: educação e organização — NÃO
recomendação personalizada** (Resolução CVM 178/2023). Fase-base: custo zero.

## Rodar em dev

```bash
cp .env.example .env        # preencha GEMINI_API_KEY (opcional p/ chat)
docker compose up --build   # db + redis + api + worker
# API: http://localhost:8000/docs  (OpenAPI interativa)
```

## Testes

```bash
python -m pytest tests/ -q   # 25 testes (motor com referências exatas + guardrails)
```

## Estrutura

```
app/    FastAPI /v1 (auth, carteiras, simuladores, chat IA com guardrails) + worker
motor/  motor financeiro: só Decimal, HALF_UP documentado, regras tributárias versionadas
db/     schema.sql (baseline), seed.sql, 03-roles.sql, migrations Alembic
tests/  pytest (referências independentes via Fraction)
docs/   sprints, threat model, backup/DR, LGPD, decisões de custo
```

## Segurança essencial

- API conecta como `app_api` (NOSUPERUSER): RLS por usuário é obrigatória — superusuário ignora RLS.
- Senhas Argon2id; JWT curto + refresh rotativo com revogação.
- PII anonimizada antes de ir ao Gemini; saída da IA passa por filtro anti-recomendação.

## Docs

- Sprint 1 (negócio/regulatório): `docs/sprints/sprint-01-aprovada.md`
- Sprint 2 (dados/segurança): `docs/sprints/sprint-02-entregue.md`
- Sprint 3 (dev/devops): `docs/sprints/sprint-03-entregue.md`
- Threat model: `docs/seguranca-threat-model.md` · Incidentes LGPD: `docs/lgpd-resposta-incidentes.md` · Backup: `docs/backup-dr.md`
