# Backup, restore e retenção (fase-base, custo zero)

## Estratégia
| Ambiente | Backup | Frequência | Retenção | Custo |
|---|---|---|---|---|
| Dev (Docker local) | `pg_dump` para pasta versionada FORA do git (`backups/`) | manual, antes de destruir o container | 4 backups | 0 |
| Staging/Prod (Neon free) | Point-in-time restore do próprio Neon (faz parte do serviço) | contínuo | conforme plano Neon free — **conferir limite real na Sprint 3** | 0 |
| Export adicional | dump lógico `pg_dump` agendado (GitHub Action ou cron local) para storage pessoal | semanal | 4 semanas | 0 |

## Regras
1. **Backup criptografado** antes de sair do ambiente (ex.: `gpg -c` ou `7z -p`); a senha vai em gerenciador de segredos, nunca no repo.
2. **Restore testado** = critério de pronto. Procedimento: subir container novo `postgres:16-alpine`, `pg_restore`/`psql < dump.sql`, rodar smoke test (`SELECT count(*) FROM usuarios` + RLS ativa via `pg_policies`), registrar resultado com data. Repetir no mínimo 1× por mês.
3. Retenção LGPD: dados de conta = enquanto o usuário existir; auditoria/billing = mínimos legais fiscais (5 anos — a confirmar com contador/advogado); após exclusão de conta: carteira/conversas apagadas, PII anonimizada, registros legais retidos anonimizados.
4. Dump NUNCA contém segredos do app (senhas são hash; MFA é cifrado) — mas é dado pessoal: guardar criptografado.
