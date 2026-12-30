# Ablação causal extrator × política de memória (D6)

- **Data:** 30/12/2026. Script determinístico `rodar_ablacao_extracao.py`. **Zero chamadas novas de LLM**, zero rede, zero custo.
- **Base:** branch `kimi/ablacao-extracao-oraculo` derivada de `kimi/correcao-baselines` (card #1060). Políticas de `politicas_corrigidas.py` inalteradas.
- **Pergunta:** separar quanto do resultado vem da extração do estado atual (`ext_wp`) e quanto vem da política de memória.

## 1. Os três extratores testados (24 narrativas held-out)

            extrator  n  acertos  acerto  ic_lo  ic_hi
        llm_qwen3_4b 24       13  0.5417 0.3333   0.75
regra_deterministica 24       13  0.5417 0.3333   0.75
    oraculo_extracao 24       24  1.0000 1.0000   1.00

Acertos simultâneos LLM × regra determinística: **5** ambos certos, **8** só o LLM certo, **8** só a regra certa e **3** ambos errados; concordância bruta entre as saídas dos dois extratores em **7/24** narrativas (cruzamento descritivo, sem ajuste de pesos).


**Observação descritiva de complementaridade (exploratória, não ajustada em treino):** embora LLM e regra acertem o mesmo total de 13/24, acertam simultaneamente apenas 5/24 e erram juntos em apenas 3/24 — uma escolha ideal entre os dois cobriria 21/24 (87.50%). Isso motiva testar extração com verificação/citação literal (card `#1061`), sem reivindicar ganho já demonstrado de um híbrido específico.

## 2. Acento por extrator × política (tipos principais)

            extrator    metodo    tipo  n  acerto  ic_lo  ic_hi
        llm_qwen3_4b  recencia acao_d1 24  0.5417 0.3333 0.7500
        llm_qwen3_4b  recencia acao_d2 24  0.7917 0.6250 0.9583
        llm_qwen3_4b  recencia    hist 24  0.3750 0.2083 0.5833
        llm_qwen3_4b sem_chave acao_d1 24  0.5417 0.3333 0.7500
        llm_qwen3_4b sem_chave acao_d2 24  0.7917 0.6250 0.9167
        llm_qwen3_4b sem_chave    hist 24  0.3750 0.1667 0.5833
        llm_qwen3_4b com_chave acao_d1 24  0.5417 0.3333 0.7500
        llm_qwen3_4b com_chave acao_d2 24  0.7917 0.6250 0.9583
        llm_qwen3_4b com_chave    hist 24  1.0000 1.0000 1.0000
regra_deterministica  recencia acao_d1 24  0.5417 0.3333 0.7500
regra_deterministica  recencia acao_d2 24  0.8333 0.6667 0.9583
regra_deterministica  recencia    hist 24  0.8750 0.7083 1.0000
regra_deterministica sem_chave acao_d1 24  0.5417 0.3333 0.7500
regra_deterministica sem_chave acao_d2 24  0.8333 0.6667 0.9583
regra_deterministica sem_chave    hist 24  0.8750 0.7500 1.0000
regra_deterministica com_chave acao_d1 24  0.5417 0.3333 0.7500
regra_deterministica com_chave acao_d2 24  0.8333 0.6667 0.9583
regra_deterministica com_chave    hist 24  1.0000 1.0000 1.0000
    oraculo_extracao  recencia acao_d1 24  1.0000 1.0000 1.0000
    oraculo_extracao  recencia acao_d2 24  1.0000 1.0000 1.0000
    oraculo_extracao  recencia    hist 24  0.5833 0.3750 0.7917
    oraculo_extracao sem_chave acao_d1 24  1.0000 1.0000 1.0000
    oraculo_extracao sem_chave acao_d2 24  1.0000 1.0000 1.0000
    oraculo_extracao sem_chave    hist 24  0.5833 0.3750 0.7917
    oraculo_extracao com_chave acao_d1 24  1.0000 1.0000 1.0000
    oraculo_extracao com_chave acao_d2 24  1.0000 1.0000 1.0000
    oraculo_extracao com_chave    hist 24  1.0000 1.0000 1.0000

## 3. O que acontece quando a extração é perfeita (oráculo)

- **`acao_d1`** — com Qwen3-4B: recencia=54,17%, sem_chave=54,17%, com_chave=54,17%. Com extração **oráculo**: recencia=100,00%, sem_chave=100,00%, com_chave=100,00%.
- **`acao_d2`** — com Qwen3-4B: recencia=79,17%, sem_chave=79,17%, com_chave=79,17%. Com extração **oráculo**: recencia=100,00%, sem_chave=100,00%, com_chave=100,00%.
- **`hist`** — com Qwen3-4B: recencia=37,50%, sem_chave=37,50%, com_chave=100,00%. Com extração **oráculo**: recencia=58,33%, sem_chave=58,33%, com_chave=100,00%.

Diferenças pareadas entre políticas **sob extração oráculo** (tabela completa em `diferencas_pareadas_por_extrator.csv`):

        extrator             contraste            tipo  n  diff_pp  ic_lo_pp  ic_hi_pp  b_a_acerta_b_erra  c_b_acerta_a_erra  mcnemar_p
oraculo_extracao com_chave - sem_chave         acao_d1 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao com_chave - sem_chave         acao_d2 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao com_chave - sem_chave            hist 24    41.67     20.83      62.5                 10                  0      0.002
oraculo_extracao com_chave - sem_chave hist_mudou_real 10   100.00    100.00     100.0                 10                  0      0.002
oraculo_extracao  com_chave - recencia         acao_d1 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao  com_chave - recencia         acao_d2 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao  com_chave - recencia            hist 24    41.67     20.83      62.5                 10                  0      0.002
oraculo_extracao  com_chave - recencia hist_mudou_real 10   100.00    100.00     100.0                 10                  0      0.002
oraculo_extracao  sem_chave - recencia         acao_d1 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao  sem_chave - recencia         acao_d2 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao  sem_chave - recencia            hist 24     0.00      0.00       0.0                  0                  0      1.000
oraculo_extracao  sem_chave - recencia hist_mudou_real 10     0.00      0.00       0.0                  0                  0      1.000

## 4. Decomposição do déficit: extração vs estrutura de memória

   metodo    tipo  acerto_llm  acerto_oraculo  ganho_ao_corrigir_extracao_pp
 recencia acao_d1      0.5417          1.0000                          45.83
 recencia acao_d2      0.7917          1.0000                          20.83
 recencia    hist      0.3750          0.5833                          20.83
sem_chave acao_d1      0.5417          1.0000                          45.83
sem_chave acao_d2      0.7917          1.0000                          20.83
sem_chave    hist      0.3750          0.5833                          20.83
com_chave acao_d1      0.5417          1.0000                          45.83
com_chave acao_d2      0.7917          1.0000                          20.83
com_chave    hist      1.0000          1.0000                           0.00

## 5. Curva exata de reparo de extração (consertar k das falhas do Qwen3-4B)

O LLM errou o campo de trabalho em **11 de 24** narrativas. Para cada k, enumeramos todos os subconjuntos de tamanho k de casos reparados com o oráculo e calculamos o acerto exato (média sobre os subconjuntos, melhor e pior subconjunto). Arquivo completo: `curva_reparo_exata.csv`.

 k_reparados  n_subconjuntos    metodo    tipo  media_exacta  min_exacto  max_exacto
           0               1  recencia acao_d1      0.541667    0.541667    0.541667
           0               1  recencia    hist      0.375000    0.375000    0.375000
           0               1 sem_chave acao_d1      0.541667    0.541667    0.541667
           0               1 sem_chave    hist      0.375000    0.375000    0.375000
           0               1 com_chave acao_d1      0.541667    0.541667    0.541667
           0               1 com_chave    hist      1.000000    1.000000    1.000000
           1              11  recencia acao_d1      0.583333    0.583333    0.583333
           1              11  recencia    hist      0.393939    0.333333    0.416667
           1              11 sem_chave acao_d1      0.583333    0.583333    0.583333
           1              11 sem_chave    hist      0.393939    0.333333    0.416667
           1              11 com_chave acao_d1      0.583333    0.583333    0.583333
           1              11 com_chave    hist      1.000000    1.000000    1.000000
           2              55  recencia acao_d1      0.625000    0.625000    0.625000
           2              55  recencia    hist      0.412879    0.291667    0.458333
           2              55 sem_chave acao_d1      0.625000    0.625000    0.625000
           2              55 sem_chave    hist      0.412879    0.291667    0.458333
           2              55 com_chave acao_d1      0.625000    0.625000    0.625000
           2              55 com_chave    hist      1.000000    1.000000    1.000000
           3             165  recencia acao_d1      0.666667    0.666667    0.666667
           3             165  recencia    hist      0.431818    0.291667    0.500000
           3             165 sem_chave acao_d1      0.666667    0.666667    0.666667
           3             165 sem_chave    hist      0.431818    0.291667    0.500000
           3             165 com_chave acao_d1      0.666667    0.666667    0.666667
           3             165 com_chave    hist      1.000000    1.000000    1.000000
           4             330  recencia acao_d1      0.708333    0.708333    0.708333
           4             330  recencia    hist      0.450758    0.291667    0.541667
           4             330 sem_chave acao_d1      0.708333    0.708333    0.708333
           4             330 sem_chave    hist      0.450758    0.291667    0.541667
           4             330 com_chave acao_d1      0.708333    0.708333    0.708333
           4             330 com_chave    hist      1.000000    1.000000    1.000000
           5             462  recencia acao_d1      0.750000    0.750000    0.750000
           5             462  recencia    hist      0.469697    0.333333    0.583333
           5             462 sem_chave acao_d1      0.750000    0.750000    0.750000
           5             462 sem_chave    hist      0.469697    0.333333    0.583333
           5             462 com_chave acao_d1      0.750000    0.750000    0.750000
           5             462 com_chave    hist      1.000000    1.000000    1.000000
           6             462  recencia acao_d1      0.791667    0.791667    0.791667
           6             462  recencia    hist      0.488636    0.375000    0.625000
           6             462 sem_chave acao_d1      0.791667    0.791667    0.791667
           6             462 sem_chave    hist      0.488636    0.375000    0.625000
           6             462 com_chave acao_d1      0.791667    0.791667    0.791667
           6             462 com_chave    hist      1.000000    1.000000    1.000000
           7             330  recencia acao_d1      0.833333    0.833333    0.833333
           7             330  recencia    hist      0.507576    0.416667    0.666667
           7             330 sem_chave acao_d1      0.833333    0.833333    0.833333
           7             330 sem_chave    hist      0.507576    0.416667    0.666667
           7             330 com_chave acao_d1      0.833333    0.833333    0.833333
           7             330 com_chave    hist      1.000000    1.000000    1.000000
           8             165  recencia acao_d1      0.875000    0.875000    0.875000
           8             165  recencia    hist      0.526515    0.458333    0.666667
           8             165 sem_chave acao_d1      0.875000    0.875000    0.875000
           8             165 sem_chave    hist      0.526515    0.458333    0.666667
           8             165 com_chave acao_d1      0.875000    0.875000    0.875000
           8             165 com_chave    hist      1.000000    1.000000    1.000000
           9              55  recencia acao_d1      0.916667    0.916667    0.916667
           9              55  recencia    hist      0.545455    0.500000    0.666667
           9              55 sem_chave acao_d1      0.916667    0.916667    0.916667
           9              55 sem_chave    hist      0.545455    0.500000    0.666667
           9              55 com_chave acao_d1      0.916667    0.916667    0.916667
           9              55 com_chave    hist      1.000000    1.000000    1.000000
          10              11  recencia acao_d1      0.958333    0.958333    0.958333
          10              11  recencia    hist      0.564394    0.541667    0.625000
          10              11 sem_chave acao_d1      0.958333    0.958333    0.958333
          10              11 sem_chave    hist      0.564394    0.541667    0.625000
          10              11 com_chave acao_d1      0.958333    0.958333    0.958333
          10              11 com_chave    hist      1.000000    1.000000    1.000000
          11               1  recencia acao_d1      1.000000    1.000000    1.000000
          11               1  recencia    hist      0.583333    0.583333    0.583333
          11               1 sem_chave acao_d1      1.000000    1.000000    1.000000
          11               1 sem_chave    hist      0.583333    0.583333    0.583333
          11               1 com_chave acao_d1      1.000000    1.000000    1.000000
          11               1 com_chave    hist      1.000000    1.000000    1.000000

## 6. Interpretação e limites honestos

1. **Teto de extração na ação corrente:** com extração perfeita, as três políticas convergem em `acao_d1` e `acao_d2`. A diferença de acerto entre elas na ação corrente é zero tanto sob Qwen3-4B quanto sob oráculo — ou seja, **neste benchmark a ação corrente mede o extrator, não a política de memória**.
2. **Por que `com_chave` tira 100% em `hist` mesmo com extração ruim:** em `politicas_corrigidas.montar_versoes`, a versão `t=0` é gravada a partir do perfil inicial `wp0` (não do `ext_wp`), e a consulta `hist` lê `t <= 0`. Portanto `com_chave` isola o estado histórico da falha de extração atual por construção da tabela de versões — não por 'mágica' do modelo. Já `sem_chave` sobrescreve o campo com a leitura atual (`ext_wp`): quando o extrator erra, o passado é destruído junto; quando o extrator acerta uma mudança real, `sem_chave` ainda assim apaga o valor antigo e erra a retrospectiva.
3. **Recorte restrito a narrativas com mudança real (`hist_mudou_real`):** nas narrativas em que o trabalho realmente mudou, a diferença entre versionado e não-versionado é ainda mais nítida — sob oráculo, quem não guarda versão responde o local novo para pergunta sobre o local antigo.
4. **Limites:** apenas 24 narrativas sintéticas held-out de 1 domínio (local de trabalho e deslocamento), regras determinísticas de `commute_para` e do ledger `segundo.py` específicas deste vocabulário, e `ext_wp` é uma única variável escalar extraída por LLM. Um extrator com citação literal e abstinência (card #1061) pode reduzir `n_err`, mas não altera a direção da decomposição estrutural vs extração enquanto a pergunta `hist` consultar o passado.
5. **`rascunho.md` não foi modificado.** Errata e reescrita da seção de resultados dependem de revisão humana (`#1062`).