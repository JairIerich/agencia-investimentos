# Sprint 1 — Negócios e Regulatório (APROVADA em 09/10/2026)

## Resumo das decisões
1. Posicionamento legal: o app é plataforma de organização, educação e análise de perfil — NÃO emite recomendação personalizada de investimento. Decisão estruturante de todo o produto.
2. A IA é motor de leitura e explicação (carteiras, balanços, educação), com guardrails normativos — nunca conselheira.
3. Dois produtos: B2C (pessoa física, freemium) e B2B (assessor de investimento, modelo pagante).
4. B2B alinhado à Resolução CVM 178/2023: o assessor é preposto de intermediário com credenciamento obrigatório; o app exige nº de credenciamento e intermediários vinculados no cadastro.
5. Constraint de custo: TODA a infraestrutura usa camadas gratuitas na fase-base (Docker local, Neon/Postgres free, Upstash free, Render free, Gemini via Google AI Studio free, GitHub Actions free). Migração para planos pagos só após validação de tração.

## Entregas
- Visão, 2 personas (Ana PF, Marcos assessor), recorte de MVP e fora de escopo.
- Monetização: freemium / SaaS Pro (hipótese R$ 29–49/mês) / B2B (hipótese R$ 149–299/mês por assessor). Números = hipóteses a validar, não preços de mercado.
- Métricas definidas por fórmula (LTV, CAC, alvo LTV/CAC ≥ 3).
- GTM 90 dias: SEO/waitlist (1–30), beta fechado 100 usuários (31–60), lançamento + piloto 5 assessores (61–90).
- Enquadramento CVM: lista do que a IA pode/não pode dizer; avisos obrigatórios; vedações do assessor citadas da Resolução 178/2023 Anexo A.
- LGPD: mapeamento de dados, bases legais por finalidade, retenção/exclusão (anonimização de registros fiscais), DPO antes do go-live, incidente com dado financeiro = comunicação ANPD + titular em 3 dias úteis (Resolução CD/ANPD 15/2024).

## Rastreabilidade das 13 áreas
| # | Área | Status |
|---|---|---|
| 1 | Produto e Negócio | ✅ |
| 2 | Regulatório/Jurídico | 🟡 80% (documentos legais pendentes de advogado) |
| 3 | Motor financeiro | ⏳ (contrato de guardrails definido) |
| 4 | Banco de dados | ⏳ (modelo LGPD/consentimento especificado) |
| 5 | Dados e integrações | ⏳ (requisito "fonte e data exibidas" fixado) |
| 6 | Back-end | ⏳ (requisito de bloqueio de recomendação definido) |
| 7 | Front-end | ⏳ (páginas legais + banner de aviso na lista de telas) |
| 8 | Segurança | ⏳ (dado financeiro = critério de risco ANPD) |
| 9 | Infra/DevOps | ⏳ |
| 10 | Observabilidade | ⏳ |
| 11 | QA | 🟡 (casos de teste de guardrail da IA especificados) |
| 12 | Documentação | ⏳ |
| 13 | Crescimento e suporte | 🟡 20% (GTM 90 dias) |

## Riscos
- R1 (alto): guardrail da IA falhar → risco regulatório existencial. Mitigação: filtro em 2 camadas + testes automatizados (Sprint 2).
- R2: textos legais sem revisão de advogado até o fim — pendência rastreada na Definition of Done.
- R3: preços são hipóteses; fixar só após teste de disposição a pagar.

## Perguntas em aberto
1. Nome do produto/marca.
2. ~~Onde persistir artefatos~~ → resolvido: `C:\Users\Jair\projetos\agencia-investimentos`.
3. Assessores reais para piloto B2B: agora ou depois?

## Fontes
- Resolução CVM 178/2023 — https://conteudo.cvm.gov.br/legislacao/resolucoes/resol178.html (consultado 09/10/2026)
- Nota CVM marco regulatório assessores — https://www.gov.br/cvm/pt-br/assuntos/noticias/2023/cvm-edita-marco-regulatorio-para-atividade-de-assessor-de-investimento (09/10/2026)
- ANPD Comunicação de Incidente — https://www.gov.br/anpd/pt-br/assuntos/comunicacao-de-incidentes-de-seguranca-cis (09/10/2026)
- Resolução CD/ANPD 15/2024 — https://www.in.gov.br/en/web/dou/-/resolucao-cd/anpd-n-15-de-24-de-abril-de-2024-556243024 (09/10/2026)
