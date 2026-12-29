# Proposta de errata para o `rascunho.md` (NÃO aplicada — depende de aprovação humana)

> Destinatário da revisão: Nauber e coautores da ficha `memoria-implicita-em-agentes-contradicoes-sem-correcao-expli`.
> Motivo: a seção de resultados adicionada em 28/12 reporta os números produzidos por `batch.py` com baseline de recência desconectado da extração (`rag_wp`), `hist` trivialmente 100% (gabarito igual a `wp0` em todas as linhas e políticas devolvendo `wp0`) e comparação `sem_chave` vs `com_chave` que colapsou para decisões idênticas.

## Texto sugerido para substituir os parágrafos de comparação de políticas com extração LLM

### Avaliação held-out com extração por LLM local — resultados corrigidos após auditoria de código

Em 24 narrativas held-out sintéticas avaliadas com Qwen3-4B Q4_K_M, a extração do local de trabalho atual acertou **54.17%** dos itens (IC95 **[33.33; 75.00]%**, bootstrap por narrativa). Auditoria posterior ao cálculo original identificou duas falhas no avaliador: o baseline de recência não recebia a saída do extrator (usava palavras-chave e devolvia o local inicial fixo em perguntas históricas), e os braços com e sem chave utilizavam ramos de decisão que produziam predições idênticas. Os resultados abaixo foram recomputados corrigindo esses artefatos e mantendo **exatamente a mesma extração do modelo**.

Usando a mesma extração do modelo, recência simples corrigida e a política de propagação de dependências sobre o estado atual apresentaram o **mesmo** acerto em ação de primeiro grau (`acao_d1`: **54.17%** para as duas). Não encontramos evidência de que a regra de propagação de dependências supere a recência simples na ação imediata sob extração imperfeita. A memória versionada com chave de campo e tempo (`com_chave`) diferencia-se nas consultas retrospectivas ao estado inicial (`t0`), nas quais recupera o valor previamente armazenado de forma independente da extração do estado atual; essa vantagem, contudo, decorre do armazenamento temporal versionado de um estado anterior já conhecido, e não de inferência semântica de mudanças implícitas.

Como restrição adicional, o gabarito de deslocamento gerado para as 12 narrativas iniciadas em casa (`comm0 = nenhum`) era constante e não variava com o local extraído; essas células são reportadas separadamente no material suplementar de auditoria. Mantemos a conclusão restrita a **armazenamento e recuperação assistida versionada** e classificamos a invalidação autônoma de dependências em narrativa livre como não suportada pelo experimento atual. Uma reavaliação futura exige novas narrativas multi-domínio, extração com citação literal obrigatória do trecho de suporte e política explícita de abstenção (planejado separadamente no card #1061).

## O que NÃO muda com a errata
- Piloto 4 SQLite permanece válido exatamente como publicado para a comparação `versoes` (`t<=tempo`) vs `ultimo` (`t<=2`) — reproduzimos as 1.152 linhas de `resultados.csv` com 100% de igualdade. Apenas remove-se da interpretação qualquer leitura das políticas LLM antigas `memoria_dep_llm_sem_chave` / `com_chave` como se fossem arquiteturas distintas.
