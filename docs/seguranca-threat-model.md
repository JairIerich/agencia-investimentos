# Modelo de ameaças (STRIDE) + checklist de segurança — fase-base

## 1. Ativos a proteger
1. **Dados financeiros do usuário** (carteiras, transações) — sigilo + integridade.
2. **Credenciais** (senhas, tokens de sessão, MFA).
3. **Chave de IA (GEMINI_API_KEY) e chaves de criptografia**.
4. **Integridade dos cálculos** (regras tributárias versionadas; alteração maliciosa = conselho errado).
5. **Disponibilidade** (fase-base: aceitável degradar; dados nunca).

## 2. STRIDE por superfície
| Superfície | Ameaça | Controle |
|---|---|---|
| Login/conta | **S** sessão roubo; **S** brute force | JWT de curta vida + refresh rotativo com revogação; rate limit + lockout progressivo; Argon2id |
| Login/conta | **I** modificação de e-mail p/ reset | reset exige token de uso único, hash no banco, expiração < 1h |
| API | **R** replays de lançamentos | `idempotency_key` UNIQUE em transações |
| API | **E** escala de privilégio | papéis em tabela + verificação server-side em cada rota; RLS no banco como 2ª barreira |
| API | **I/D** acesso a carteira alheia | RLS `app.current_user_id` + filtro por tenant na camada app; acessos de assessor sempre auditados |
| Upload/import | **T** conteúdo malicioso | validar extensão/tamanho/parse seguro (nunca eval); antivírus na fase paga |
| IA (chat) | **T** prompt injection / bypass de guardrail | entrada sanitizada; system prompt com regras CVM; classificador de SAÍDA bloqueia recomendação; teste automatizado de bypass (Sprint 3) |
| IA (chat) | **I** dados pessoais vazando ao modelo | anonimização de PII antes do envio; nunca enviar chave/carteira bruta além do necessário |
| Cotações (integr.) | **R/S** resposta falsa (MITM, fonte maliciosa) | TLS obrigatório, validação de schema dos dados, saneamento antes de gravar; SSRF: allowlist de domínios de API |
| Banco | **I/D** SQL injection | queries parametrizadas 100% (ORM/psycopg com params); nenhum f-string SQL |
| Banco | **S** dump | credenciais em env/segredo gerenciado; TLS; backup criptografado |
| Web front | **X/CSRF/XSS** | CSP estrita, `SameSite=Lax` + token CSRF em formulários, escape de saída, cookies `HttpOnly Secure` |
| Infra | **E** segredos no repo | `.env.example` sem valores; gitleaks/trufflehog no CI; chaves via variável de ambiente (fase-base) → KMS depois |
| Billing (webhook) | **I** webhook forjado | verificação de assinatura do gateway + `event_id` idempotente |

## 3. OWASP Top 10 — mapeamento rápido
A01 Broken Access Control → RLS + papéis; A02 Crypto Failures → TLS, Argon2id, criptografia de campo p/ MFA; A03 Injection → params + sanitização de prompt; A04 Design → guardrail CVM como controle de desenho; A05 Misconfig → headers de segurança, CORS restrito; A06 Vulnerable Deps → SCA no CI (pip-audit); A07 Auth Failures → lockout, MFA, revogação; A08 Integrity → pin de versões, checksum de dependências; A09 Logging → auditoria sem PII; A10 SSRF → allowlist de saída.

OWASP ASVS: adotar nível 1 obrigatório; nível 2 para autenticação/sessão. Checklist completo no CI a partir da Sprint 3.

## 4. Criptografia e segredos
- Trânsito: TLS 1.2+ (Neon/Upstash já dão TLS; app atrás de proxy com HSTS).
- Repouso: Postgres do Neon criptografado em repouso (fornecido); campo sensível extra (MFA) criptografado em app com chave de env.
- Chaves: fase-base = variáveis de ambiente + `.env` fora do git; rotação = trocar env e reencrypt. Migração futura: KMS (AWS/GCP free tier não cobre bem KMS — manter simples até haver receita).
- `GEMINI_API_KEY` e `DATABASE_URL` nunca em código, log ou repo; scan de segredos no CI.

## 5. Incidentes (LGPD)
Dado financeiro + risco relevante ⇒ comunicar ANPD e titular em **3 dias úteis** do conhecimento (Resolução CD/ANPD 15/2024). Runbook: detecção (alerta) → contenção → avaliação de risco (checklist dos critérios do art. 5º) → comunicação via SEI!ANPD + e-mail aos titulares → relatório de tratamento arquivado. Duplicado em `docs/lgpd-resposta-incidentes.md`.
