# Diagrama do banco (Mermaid)

```mermaid
erDiagram
    usuarios ||--o| perfis_investidor : tem
    usuarios ||--o{ refresh_tokens : autentica
    usuarios ||--o{ tokens_verificacao : verifica
    usuarios ||--o{ assinaturas : assina
    usuarios ||--o{ carteiras : possui
    usuarios ||--o{ conversas_ia : conversa
    usuarios ||--o{ consentimentos : consente
    usuarios ||--o{ pedidos_titular : solicita
    usuarios ||--o| assessores : "pode ser"
    planos ||--o{ assinaturas : define
    assessores ||--o{ carteira_acessos : acessa
    carteiras ||--o{ carteira_acessos : concede
    carteiras ||--o{ posicoes : tem
    carteiras ||--o{ transacoes : registra
    ativos ||--o{ posicoes : compoe
    ativos ||--o{ transacoes : origina
    ativos ||--o{ proventos : paga
    ativos ||--o{ cotacoes : cotado
    conversas_ia ||--o{ mensagens_ia : contém
    regras_tributarias { CHAR_2 jurisdicao TEXT tipo_regra INT versao }
    indices_macro { TEXT nome DATE data_ref NUMERIC valor }
    jobs_fila { TEXT tipo JSONB payload TEXT status }
    eventos_billing { TEXT gateway TEXT event_id }
    logs_auditoria { TEXT acao TEXT entidade }
```

Notas:
- Tabelas com RLS ativo: `carteiras`, `posicoes`, `transacoes`, `conversas_ia`, `mensagens_ia`, `consentimentos`, `pedidos_titular`, `perfis_investidor`.
- `regras_tributarias`, `indices_macro`, `ativos`, `cotacoes`, `planos` são de leitura comum (sem RLS — não contêm dado pessoal).
- `anonimizar_usuario(uuid)` executa a exclusão/anonimização LGPD.
