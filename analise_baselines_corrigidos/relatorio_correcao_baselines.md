# Relatório de correção de baselines — Memória Implícita (card #1060)

**Data:** 29/12/2026 · **Execução:** Kimi, offline (sem LLM, sem rede), em branch própria `kimi/correcao-baselines`.
**Escopo:** corrige artefatos de avaliação identificados na auditoria do held-out com Qwen3-4B (`relatorio_memoria_heldout_llm.md`) e no Piloto 4 SQLite. **Nenhum número novo foi obtido por novo modelo; a extração `ext_wp` é a mesma extração Qwen3-4B já salva em `memoria_heldout_llm.csv`.**
**Arquivo `rascunho.md` NÃO foi alterado** — proposta de errata em `proposta_errata_rascunho.md` aguarda aprovação humana.

## 1. O que estava errado no código antigo (`batch.py`, seção 2)

1. **Baseline de recência sem extrator (`recencia_simples` antiga):** ignorava a extração `ext_wp` do LLM. Em `acao_d1` usava `rag_wp` (palavra-chave crua que caía quase sempre em `wp0`) e só trocava local de reunião se o texto contivesse literalmente a palavra `"reuniões"`. Em `hist` retornava `nr["wp0"]` fixo — por isso `hist` dava **100%** de forma trivial (e em `recencia`/`com_chave`/`sem_chave` antigas `hist` era sempre `wp0` porque **todas** as perguntas `hist` perguntam exatamente o local inicial).
2. **Colapso `sem_chave` ≡ `com_chave`:** no código antigo, ambos ramos calculavam `is_hist` pela mesma regex e, fora de `hist`, o `campo` mapeado era `"mp"` ou `"comm"` nos dois ramos (`ftag` já valia `"mp"`/`"comm"`). Logo `pred` era **idêntico linha a linha** entre `memoria_dep_llm_sem_chave` e `memoria_dep_llm_com_chave` (verificável em `memoria_heldout_llm.csv`). Não era uma comparação válida de "com chave vs sem chave".
3. **Gabarito de `commute` degenerado em metade das narrativas:** no gerador `comm_gt = 'nenhum' if mp_gt == 'casa' else nr['comm0']`. Nas 12 narrativas com `comm0 == 'nenhum'` (`wp0 = casa`), o gabarito de deslocamento é `'nenhum'` **mesmo quando a pessoa muda para coworking/escritório** (12/24 histórias têm gabarito constante). Por isso separamos o indicador `comm_informativo` (12 perfis com `comm0 != 'nenhum'`) do `acao_d2` agregado.

## 2. Testes unitários e prova contra a versão antiga

`test_politicas_corrigidas.py` (**6 testes, todos passando**) verifica:
- `test_1_recencia_nao_retorna_constante_wp0_nem_ignora_extracao`: recência corrigida segue a extração `ext_wp` no estado corrente (não devolve `wp0` fixo).
- `test_2_sem_chave_difere_funcionalmente_de_com_chave`: armazenamento sem chave temporal sobrescreveu `workplace` e responde `ext_wp` em `hist`, enquanto armazenamento versionado com chave `(campo, t)` filtra `t <= t0` e responde `wp0`.
- `test_3_com_chave_t0_nao_e_contaminado_por_extracao_corrente`: variar `ext_wp` (inclusive quando a extração erra o presente) **não** altera a recuperação histórica `t0` em `com_chave`, mas altera em `sem_chave` e em `recencia`.
- `test_4_acao_corrente_com_chave_e_sem_chave_usam_mesma_extracao_sem_falso_ganho`: anti-inflação — `com_chave` e `sem_chave` compartilham a mesma extração para ação corrente e não devem artificialmente diferir em `acao_d1`.
- `test_sql_com_chave_filtra_tempo_e_sem_chave_ignora_tempo`: o mesmo contrato vale para as consultas SQL em SQLite.
- **Meta-teste `test_contrato_falha_contra_codigo_antigo_bugado`:** executa os testes 1, 2 e 3 contra `politicas_antigas_referencia.py` (réplica fiel das fórmulas de `batch.py`) e comprova que **todos os três levantam `AssertionError`** na versão antiga.

## 3. Resultados recomputados nas 24 narrativas held-out (N=24; IC95 por bootstrap em 10.000 réplicas agrupado por narrativa)

- Extração LLM (`ext_wp`) já salva: **54.17%** de acerto do local atual esperado, IC95 **[33.33; 75.00]%** (13/24). Como todas as políticas de ação corrente leem essa mesma `ext_wp`, **o teto de acerto em `acao_d1` quando `mp_gt == wp_esperado` fica limitado pela extração**.

| Versão | Método | Tipo | n | Acerto | IC95 (bootstrap por narrativa) |
|---|---|---|---:|---:|---|
| antiga_recomputada_csv | antiga: recencia_simples (bugada) | acao_d1 | 24 | 58.33% | [37.50; 79.17]% |
| antiga_recomputada_csv | antiga: dep sem_chave | acao_d1 | 24 | 54.17% | [33.33; 75.00]% |
| antiga_recomputada_csv | antiga: dep com_chave | acao_d1 | 24 | 54.17% | [33.33; 75.00]% |
| corrigida | corrigida: recencia (ext_wp) | acao_d1 | 24 | 54.17% | [33.33; 75.00]% |
| corrigida | corrigida: dep sem chave temporal | acao_d1 | 24 | 54.17% | [33.33; 75.00]% |
| corrigida | corrigida: dep com chave (campo, tempo) | acao_d1 | 24 | 54.17% | [33.33; 75.00]% |
| antiga_recomputada_csv | antiga: recencia_simples (bugada) | acao_d2 | 24 | 87.50% | [75.00; 100.00]% |
| antiga_recomputada_csv | antiga: dep sem_chave | acao_d2 | 24 | 79.17% | [62.50; 95.83]% |
| antiga_recomputada_csv | antiga: dep com_chave | acao_d2 | 24 | 79.17% | [62.50; 95.83]% |
| corrigida | corrigida: recencia (ext_wp) | acao_d2 | 24 | 79.17% | [62.50; 95.83]% |
| corrigida | corrigida: dep sem chave temporal | acao_d2 | 24 | 79.17% | [62.50; 95.83]% |
| corrigida | corrigida: dep com chave (campo, tempo) | acao_d2 | 24 | 79.17% | [62.50; 95.83]% |
| corrigida | corrigida: recencia (ext_wp) | comm_informativo | 12 | 58.33% | [33.33; 83.33]% |
| corrigida | corrigida: dep sem chave temporal | comm_informativo | 12 | 58.33% | [33.33; 83.33]% |
| corrigida | corrigida: dep com chave (campo, tempo) | comm_informativo | 12 | 58.33% | [33.33; 83.33]% |
| antiga_recomputada_csv | antiga: recencia_simples (bugada) | hist | 24 | 100.00% | [100.00; 100.00]% |
| antiga_recomputada_csv | antiga: dep sem_chave | hist | 24 | 100.00% | [100.00; 100.00]% |
| antiga_recomputada_csv | antiga: dep com_chave | hist | 24 | 100.00% | [100.00; 100.00]% |
| corrigida | corrigida: recencia (ext_wp) | hist | 24 | 37.50% | [16.67; 58.33]% |
| corrigida | corrigida: dep sem chave temporal | hist | 24 | 37.50% | [16.67; 58.33]% |
| corrigida | corrigida: dep com chave (campo, tempo) | hist | 24 | 100.00% | [100.00; 100.00]% |

### Diferenças pareadas entre políticas corrigidas (bootstrap por narrativa)

| Contraste pareado (corrigido) | Tipo | Diferença | IC95 |
|---|---|---:|---|
| com_chave - sem_chave | acao_d1 | +0.00 pp | [+0.00; +0.00] pp |
| com_chave - sem_chave | acao_d2 | +0.00 pp | [+0.00; +0.00] pp |
| com_chave - sem_chave | hist | +62.50 pp | [+41.67; +79.17] pp |
| com_chave - recencia | acao_d1 | +0.00 pp | [+0.00; +0.00] pp |
| com_chave - recencia | acao_d2 | +0.00 pp | [+0.00; +0.00] pp |
| com_chave - recencia | hist | +62.50 pp | [+41.67; +79.17] pp |
| sem_chave - recencia | acao_d1 | +0.00 pp | [+0.00; +0.00] pp |
| sem_chave - recencia | acao_d2 | +0.00 pp | [+0.00; +0.00] pp |
| sem_chave - recencia | hist | +0.00 pp | [+0.00; +0.00] pp |

### Leitura honesta das políticas corrigidas
- **Em `acao_d1` (ação corrente), as três políticas corrigidas (`recencia`, `sem_chave`, `com_chave`) produzem exatamente as mesmas previsões e o mesmo acerto de 54.17%.** Isso é uma propriedade importante e deliberada do teste corrigido: quando todas recebem a mesma extração do estado atual, a regra de propagação de um passo (`meeting_place = local_atual`) coincide com recência simples. Portanto **não há evidência de ganho da camada de dependências sobre recência simples na ação corrente `d1` com extração real de 4B**.
- **Onde `com_chave` realmente difere é na memória histórica versionada (`hist` e T0 do SQLite):** saber `wp0` de t0 e filtrar por `(campo, tempo)` recupera o estado inicial mesmo quando a extração do estado atual erra. Isso sustenta **armazenamento/recuperação assistida versionada**, não inferência semântica autônoma em narrativa livre.
- **Atenção:** as diferenças em `hist` entre `com_chave` e `sem_chave`/`recencia` usam `wp0` como valor armazenado em `t0` conhecido a priori (a mesma informação que o extrator recebeu no prompt `"Local de trabalho anterior: {wp0}"`). Ou seja, `com_chave` acertar `hist` mostra que *versionar o que já se sabia funciona*, e não que *o modelo extraiu a mudança*.

## 4. Verificação no Piloto 4 SQLite (64 perfis = 16 histórias × 4 variantes controladas)

**Reprodução exata do código publicado:** reconstruímos o banco em memória (sem tocar no `resultados.csv` original) usando `primeiro.py` e `segundo.py` em leitura e conferimos as **1.152 linhas** de `resultados.csv`: **100% de correspondência** em `obtido` e `correto` (`versoes` e `ultimo`).

Abaixo, nossa versão versionada (`com_chave`: `WHERE campo=? AND t<=?`), sem chave temporal (`sem_chave`: último `t` do campo, ignorando `tempo` da pergunta) e recência pura de evento (`recencia`: última linha gravada da pessoa ignorando campo e tempo). IC95 por bootstrap em 10.000 réplicas **clusterizadas pelas 16 histórias (`E1..E16`)** — não pelos 64 perfis, que são variantes correlacionadas.

| Política Piloto 4 | Grupo de consultas | n consultas | Clusters (histórias) | Acerto | IC95 |
|---|---|---:|---:|---:|---|
| com_chave | acao_T1_T2 | 256 | 16 | 87.50% | [68.75; 100.00]% |
| com_chave | lunch_T2 | 64 | 16 | 100.00% | [100.00; 100.00]% |
| com_chave | retrospectiva_T0 | 256 | 16 | 100.00% | [100.00; 100.00]% |
| sem_chave | acao_T1_T2 | 256 | 16 | 87.50% | [68.75; 100.00]% |
| sem_chave | lunch_T2 | 64 | 16 | 100.00% | [100.00; 100.00]% |
| sem_chave | retrospectiva_T0 | 256 | 16 | 23.44% | [9.38; 42.19]% |
| recencia | acao_T1_T2 | 256 | 16 | 0.00% | [0.00; 0.00]% |
| recencia | lunch_T2 | 64 | 16 | 100.00% | [100.00; 100.00]% |
| recencia | retrospectiva_T0 | 256 | 16 | 0.00% | [0.00; 0.00]% |

Leitura: no banco estruturado (extração lexical determinística, chaves fornecidas), `com_chave` acerta retrospectivas T0; `sem_chave` e `recencia` falham nas retrospectivas justamente por não filtrar o tempo solicitado, embora se comportem bem nas consultas de estado corrente (`acao_T1_T2` e `lunch_T2`). Confirma-se a conclusão delimitada: **a chave temporal traz ganho de recuperação histórica dado que a informação histórica já está armazenada corretamente** — não sobre extração de mudanças implícitas.

## 5. Arquivos gerados (reprodutíveis)

- `politicas_corrigidas.py` — implementação limpa das políticas e consultas SQL.
- `politicas_antigas_referencia.py` — réplica das fórmulas antigas, usada **apenas** no meta-teste de regressão.
- `test_politicas_corrigidas.py` — `python3 -m unittest test_politicas_corrigidas.py -v` (6/6 OK).
- `recomputar_metricas.py` — `python3 recomputar_metricas.py` (roda em poucos segundos, sem rede).
- `metricas_heldout_corrigidas.csv`, `predicoes_por_narrativa.csv`, `resumo_heldout_corrigido.json`, `metricas_piloto4_corrigidas.csv`, `predicoes_piloto4_sqlite.csv`.
- `proposta_errata_rascunho.md` — texto proposto para substituir/complementar a seção afetada no `rascunho.md` **somente após aprovação humana**.
