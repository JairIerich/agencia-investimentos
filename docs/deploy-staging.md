# Deploy em staging — camada gratuita (Render + Neon + Upstash)

> Pendente até criar o repositório GitHub (decisão do Jair). O blueprint abaixo
> sobe o ambiente inteiro no plano free quando o repo existir.

## 1. Banco (Neon free) + Redis (Upstash free)
1. neon.tech → criar projeto → copiar `DATABASE_URL` (pooled) e criar role `app_api` com `db/03-roles.sql` via SQL editor (ajustar senhas!).
2. upstash.com → criar Redis → copiar `REDIS_URL`.

## 2. Render free (render.yaml no repositório)

```yaml
services:
  - type: web
    name: agencia-api
    runtime: docker
    dockerfilePath: ./Dockerfile
    plan: free            # hiberna após 15 min sem tráfego (aceitável na fase-base)
    healthCheckPath: /v1/health
    envVars:
      - key: DATABASE_URL          # sync=false p/ Neon pooled? usar pooled do Neon
        sync: false
      - key: ADMIN_DATABASE_URL
        sync: false
      - key: REDIS_URL
        sync: false
      - key: JWT_SECRET
        generateValue: true
      - key: IA_PROVIDER
        sync: false
      - key: IA_API_KEY
        sync: false
      - key: BRAPI_TOKEN
        sync: false
  - type: worker
    name: agencia-worker
    runtime: docker
    plan: free
    envVars:
      - key: DATABASE_ADMIN_URL
        sync: false
      - key: REDIS_URL
        sync: false
```

**Limitações do free tier (aceitas na fase-base):** API hiberna (cold start ~30s);
worker free no Render não existe como "worker" barato — alternativa: cron externo
que acorda a API, ou worker como Background Worker plano pago (primeiro custo real).

## 3. Migrations
Executar `alembic upgrade head` (db/alembic.ini) com `DATABASE_URL` admin apontando ao Neon, uma vez, do CI ou local.

## 4. Rollback
Render: Deployments → "Rollback to this version" (imagens ficam 5 builds).
Banco: Neon point-in-time restore + `pg_dump` semanal (docs/backup-dr.md).

## 5. Custos (fase-base)
R$ 0: Neon free + Upstash free + Render free (web). Primeiro custo real quando
tração justificar: worker ~US$7/mês ou domínio ~R$40/ano.
