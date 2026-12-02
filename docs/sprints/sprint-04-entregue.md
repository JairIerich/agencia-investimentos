# Sprint 4 — Integrações, IA multi-provedor e Front (entregue, aguardando aprovação) — 09/10/2026

## Resumo das decisões (≤10 linhas)
1. **IA multi-provedor** (pedido do Jair): `app/ia_provedores.py` abstrai Gemini (google-genai), OpenRouter e qualquer API OpenAI-compatible (`IA_PROVIDER`, `IA_API_KEY`, `IA_MODEL`, `IA_BASE_URL` por env). Guardrails e anonimização de PII ficam FORA do provedor — valem para todos.
2. Sem repo GitHub por decisão do Jair (CI aguardando quando decidir criar).
3. **Cotações**: Brapi (B3) → Yahoo Finance (fallback, endpoint público sem lib pesada), com cache Redis (TTL 5 min, best-effort) e **fonte + data de coleta em TODA resposta** (requisito Sprint 1). Ticker inexistente → 503 estruturado listando fontes tentadas.
4. Fila testada ponta a ponta: job `atualizar_cotacoes` no `jobs_fila` → worker consome (SKIP LOCKED) → cotação gravada na tabela `cotacoes` com fonte.
5. **Front Streamlit** (`app_front/streamlit_app.py`): login/cadastro, dashboard de carteiras, simulador com gráfico, chat IA com aviso CVM visível, cotações com fonte exibida. Rodando em http://localhost:8501.
6. Limitação Streamlit declarada (requisito do brief): autenticação robusta/billing/SEO/multiusuário são limitados em Streamlit — a API já dá tudo isso; o front Streamlit é a camada fase-base. Migração React/Next decidida na Sprint 5, com a API intacta.

## Verificação real (executada)
- pytest: ✅ 25/25
- Cotações via API: PETR4 = R$ 56.00 (fonte: brapi); AAPL = USD 336.64 (fonte: yahoo, fallback); XXXXX = 503 estruturado
- Cache: 2ª chamada retorna `cache: true` com o MESMO `coletado_em` (sem nova chamada à fonte)
- Worker: job `atualizar_cotacoes` → status `concluido` → linha gravada em `cotacoes` (56.0000, brapi)
- Front: health 200 em `/_stcore/health`; API 200
- Bug corrigido nesta sprint: 2× uso errado de `config.x` em vez de `config().x` (cotacoes e main/_redis)

## Rastreabilidade das 13 áreas
| # | Área | Status |
|---|---|---|
| 1 | Produto e Negócio | ✅ (Sprint 1) |
| 2 | Regulatório/Jurídico | 🟡 guardrails multi-provedor ✅; textos legais pendem de advogado |
| 3 | Motor financeiro | ✅ (Sprint 3) |
| 4 | Banco de dados | ✅ (Sprint 2/3) |
| 5 | Dados e integrações | ✅ Brapi+Yahoo+cache+job+fallback (falta agendamento automático e IPCA/CPI) |
| 6 | Back-end | 🟡 auth/carteiras/simulador/cotações/IA ✅; billing (webhook) pendente |
| 7 | Front-end | 🟡 base Streamlit ✅; faltam import de carteira, detalhe de ativo, relatórios PDF/CSV, i18n, tema |
| 8 | Segurança | 🟡 ✅ auth/RLS/segredos; faltam rate limit no app, headers CSP/HSTS |
| 9 | Infra/DevOps | 🟡 compose ✅; sem repo → CI parado; deploy staging pendente |
| 10 | Observabilidade | ⏳ logs simples; Sentry/painel de custo pendente |
| 11 | QA | 🟡 25 unitários ✅; E2E/LGPD/carga pendentes |
| 12 | Documentação | 🟡 README + sprints |
| 13 | Crescimento e suporte | ⏳ |

## Riscos e pendências
- R1: Brapi free sem token tem limite baixo — para uso real, token gratuito no brapi.dev (camada grátis).
- R2: modelo Gemini padrão (`gemini-2.0-flash`) é chute — precisa de `IA_API_KEY` para listar os modelos reais da chave (`python -m app.servico_ia`).
- R3: preços dos planos continuam hipóteses.

## Perguntas em aberto
1. Fornecer `IA_API_KEY` (no `.env`, nunca no chat) para fixar o modelo? `IA_PROVIDER=gemini` ou `openrouter`?
2. Importar carteira de arquivo (CSV/extrato) entra na Sprint 5 junto com relatórios?

## Incremento pós-aprovação (pedido do Jair): aba "use sua própria chave"
- Front: no Chat IA, expander "⚙️ Configurar IA" — escolher provedor (gemini/openrouter/openai-compat), modelo e colar a chave. Chave fica SÓ na memória da sessão do navegador (não salva no banco, não vai a log).
- API: `POST /v1/ia/chat` aceita campo opcional `ia` {provedor, modelo, chave, base_url} — override por requisição; fallback para as variáveis de ambiente.
- Verificado ao vivo: chave inválida no OpenRouter → 503 com erro limpo (401, sem vazar a chave); provedor inválido → 422; sem chave nenhuma → 503 com mensagem orientando onde colocar; logs não contêm a chave (grep = 0).
- Worker "unhealthy" corrigido (herdava healthcheck HTTP da API; agora desabilitado — worker não serve HTTP).

## Próxima sprint (5) — proposta
Billing (webhook idempotente), rate limiting + headers de segurança, relatórios PDF/CSV, import de carteira, testes E2E/LGPD, painel de custo de IA, deploy staging (Neon+Render free) com rollback.
