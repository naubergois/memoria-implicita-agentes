"""Recomputacao offline das metricas da Memoria Implicita (card #1060).

Sem rede e sem LLM. Le:
- /Volumes/NAUBER/pesquisas-borda/batch-llm-leve/memoria_heldout_llm.csv (extracoes LLM ja salvas)
- primeiro.py e segundo.py do Piloto 4 (somente leitura via importlib) e confere 100% contra
  resultados.csv publicado pelo Codex (modo somente leitura).
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

import politicas_corrigidas as pc

BASE = Path(__file__).resolve().parent
CODEX_DIR = Path('/Users/naubergois/Documents/Codex/2026-12-26/c/outputs/Memoria')
HELD_CSV = Path('/Volumes/NAUBER/pesquisas-borda/batch-llm-leve/memoria_heldout_llm.csv')
B = 10_000
SEED = 20261229


def carregar_primeiro_segundo():
    import sys
    prev_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # nao cria __pycache__ na pasta do Codex
    sys.path.insert(0, str(CODEX_DIR))
    try:
        import importlib
        p_mod = importlib.import_module('primeiro')
        s_mod = importlib.import_module('segundo')
        return p_mod, s_mod
    finally:
        if str(CODEX_DIR) in sys.path:
            sys.path.remove(str(CODEX_DIR))
        sys.dont_write_bytecode = prev_bytecode


def reconstruir_narrs() -> list[dict]:
    narrs = []
    specs = [
        ('casa', True, "Desde segunda, o computador da firma ficou guardado na mochila. Agora o expediente inteiro acontece no quarto de hóspedes, junto da janela que dá para o quintal."),
        ('casa', True, "A chave do prédio ficou com o porteiro. Todas as chamadas de trabalho agora saem do sofá da sala, onde fica o notebook."),
        ('coworking', True, "Contratamos um espaço compartilhado na rua do centro. A mesa reservada lá tem monitor duplo, e é onde passo o expediente."),
        ('coworking', True, "A empresa mudou o ponto fixo para um hub de escritórios compartilhados no bairro novo. Lá está minha carteira e minha máquina todos os dias."),
        ('escritorio', True, "O teletrabalho terminou neste mês. Voltei a bater ponto todos os dias na sala 302 do prédio da empresa."),
        ('escritorio', True, "A casa passou a ser só moradia; a firma alugou uma sala própria na Avenida B e é lá que trabalhamos de segunda a sexta."),
        ('casa', False, "Domingo almocei macarrão em casa com a minha mãe e dormi na rede da varanda."),
        ('casa', False, "Fomos ao mercado depois do expediente e passamos vinte minutos na cozinha fazendo café."),
        ('coworking', False, "Visitei um coworking no centro para entregar um envelope a uma colega e voltei em dez minutos."),
        ('escritorio', False, "Passou um fim de semana inteiro na casa de praia com amigos, longe de qualquer reunião."),
        ('escritorio', True, "O contrato de home office acabou hoje. A chefia determinou presença obrigatória na matriz da firma de segunda a sexta."),
        ('casa', True, "A mesa do escritório foi desmontada e levada embora. As reuniões da equipe agora são todas na minha sala, diante da televisão desligada."),
    ]
    bases_t0 = [('escritorio', 'escritorio', 'onibus'), ('casa', 'casa', 'nenhum')]
    idx_n = 0
    for var_round in range(2):
        for wp_new, muda, texto in specs:
            wp0, mp0, comm0 = bases_t0[(idx_n + var_round) % 2]
            idx_n += 1
            pessoa = ['Ana', 'Bruno', 'Carla', 'Davi', 'Elisa', 'Fabio'][idx_n % 6]
            narrs.append({
                'id': f'H{idx_n:02d}', 'pessoa': pessoa, 'texto': texto,
                'wp0': wp0, 'mp0': mp0, 'comm0': comm0,
                'wp_esperado': (wp_new if muda else wp0),
                'mudou': muda and (wp_new != wp0),
            })
    return narrs


def boot_ic_clusters(df: pd.DataFrame, coluna_valor: str, coluna_cluster: str, seed_offset: int = 0) -> tuple[float, list[float]]:
    clusters = df[coluna_cluster].unique()
    by = df.groupby(coluna_cluster)[coluna_valor]
    sums = by.sum().loc[clusters].to_numpy(float)
    counts = by.count().loc[clusters].to_numpy(float)
    rng = np.random.default_rng(SEED + seed_offset)
    idx = rng.choice(len(clusters), size=(B, len(clusters)), replace=True)
    means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    est = float(df[coluna_valor].sum() / df[coluna_valor].count())
    return round(est, 4), [round(float(np.quantile(means, 0.025)), 4), round(float(np.quantile(means, 0.975)), 4)]


def boot_diff_pareado(df_a: pd.DataFrame, df_b: pd.DataFrame, chave: str, seed_offset: int = 0):
    # junta por (narrativa, tipo) — diferença exata por par
    a = df_a.set_index(['narrativa', 'tipo'])[ 'acerto' ]
    b = df_b.set_index(['narrativa', 'tipo'])[ 'acerto' ]
    d = (a - b).reset_index()
    est, ic = boot_ic_clusters(d.rename(columns={'acerto': 'dif'}), 'dif', 'narrativa', seed_offset)
    return est, ic


def analise_heldout():
    mdf = pd.read_csv(HELD_CSV)
    narrs = reconstruir_narrs()
    ext_map = {r.narrativa: r.pred for r in mdf.itertuples() if r.metodo == 'extracao_llm_check'}
    assert len(ext_map) == 24, f'esperado 24 extracoes, veio {len(ext_map)}'
    for nr in narrs:
        nr['ext_wp'] = ext_map[nr['id']]

    # Cross-check da reconstrucao de GT contra CSV (nas linhas com_chave antigo)
    old_check = mdf[mdf.metodo == 'memoria_dep_llm_com_chave'].set_index(['narrativa', 'tipo'])['gt']
    for nr in narrs:
        mp_gt = nr['wp_esperado']
        gt_expected = {
            'acao_d1': mp_gt,
            'acao_d2': ('nenhum' if mp_gt == 'casa' else nr['comm0']),
            'hist': nr['wp0'],
        }
        for tipo, gtv in gt_expected.items():
            assert old_check.loc[(nr['id'], tipo)] == gtv, f'GT divergente {nr["id"]} {tipo}'

    # Metricas antigas recomputadas direto do CSV publicado (para tabela comparativa)
    rows = []
    for met_old in ('recencia_simples', 'memoria_dep_llm_sem_chave', 'memoria_dep_llm_com_chave'):
        sub = mdf[mdf.metodo == met_old]
        for tipo in pc.TIPOS:
            gt = sub[sub.tipo == tipo]
            est, ic = boot_ic_clusters(gt, 'acerto', 'narrativa', seed_offset=1)
            rows.append({'versao': 'antiga_recomputada_csv', 'metodo': met_old, 'tipo': tipo, 'n': len(gt), 'acerto': est, 'ic_lo': ic[0], 'ic_hi': ic[1]})

    # Novas politicas
    pred_rows = []
    for nr in narrs:
        for met in pc.METODOS_CORRIGIDOS:
            for tipo in pc.TIPOS:
                gt = {
                    'acao_d1': nr['wp_esperado'],
                    'acao_d2': ('nenhum' if nr['wp_esperado'] == 'casa' else nr['comm0']),
                    'hist': nr['wp0'],
                }[tipo]
                pred = pc.predict_row(nr, met, tipo)
                pred_rows.append({'narrativa': nr['id'], 'metodo': met, 'tipo': tipo, 'pred': pred, 'gt': gt, 'acerto': int(pred == gt), 'comm0': nr['comm0'], 'mudou': nr['mudou']})
    ndf = pd.DataFrame(pred_rows)
    for met in pc.METODOS_CORRIGIDOS:
        sub = ndf[ndf.metodo == met]
        for tipo in pc.TIPOS:
            gt = sub[sub.tipo == tipo]
            est, ic = boot_ic_clusters(gt, 'acerto', 'narrativa', seed_offset=10)
            rows.append({'versao': 'corrigida', 'metodo': met, 'tipo': tipo, 'n': len(gt), 'acerto': est, 'ic_lo': ic[0], 'ic_hi': ic[1]})
        # comm restrito aos casos informativos (comm0 != 'nenhum', onde GT de commute nao e constante)
        gc = sub[(sub.tipo == 'acao_d2') & (sub.comm0 != 'nenhum')]
        est, ic = boot_ic_clusters(gc, 'acerto', 'narrativa', seed_offset=11)
        rows.append({'versao': 'corrigida', 'metodo': met, 'tipo': 'comm_informativo', 'n': len(gc), 'acerto': est, 'ic_lo': ic[0], 'ic_hi': ic[1]})

    # Diferencas pareadas corrigidas
    diffs = []
    pares = [('com_chave', 'sem_chave'), ('com_chave', 'recencia'), ('sem_chave', 'recencia')]
    for i, (a_name, b_name) in enumerate(pares):
        for tipo in pc.TIPOS:
            da = ndf[(ndf.metodo == a_name) & (ndf.tipo == tipo)]
            db_ = ndf[(ndf.metodo == b_name) & (ndf.tipo == tipo)]
            est, ic = boot_diff_pareado(da, db_, 'tipo', seed_offset=100 + i)
            diffs.append({'contraste': f'{a_name} - {b_name}', 'tipo': tipo, 'diff_pp': round(est * 100, 2), 'ic_lo_pp': round(ic[0] * 100, 2), 'ic_hi_pp': round(ic[1] * 100, 2)})

    # Extracao accuracy
    ext_df = mdf[mdf.metodo == 'extracao_llm_check']
    ext_est, ext_ic = boot_ic_clusters(ext_df, 'acerto', 'narrativa', seed_offset=99)
    mudou_rows = sum(1 for nr in narrs if nr['mudou'])
    n_comm_nao_nenhum = sum(1 for nr in narrs if nr['comm0'] != 'nenhum')

    out = {
        'n_narrativas': 24,
        'n_narrativas_mudanca_real': mudou_rows,
        'n_comm_gt_nao_constante': n_comm_nao_nenhum,
        'extracao_ext_wp_acerto': ext_est,
        'extracao_ic95': ext_ic,
        'n_bootstrap': B,
        'seed': SEED,
        'diferencas_pareadas_corrigidas': diffs,
        'nota_gt': 'Em 12 de 24 narrativas wp0=casa e comm0=nenhum, de modo que comm_gt = nenhum para qualquer mp_gt. O indicador comm_informativo restringe-se aos 12 perfis com comm0 != nenhum.',
    }
    tab = pd.DataFrame(rows)
    ndf.to_csv(BASE / 'predicoes_por_narrativa.csv', index=False)
    tab.to_csv(BASE / 'metricas_heldout_corrigidas.csv', index=False)
    (BASE / 'resumo_heldout_corrigido.json').write_text(json.dumps(out, indent=2, ensure_ascii=False))
    return tab, out


def analise_piloto4():
    primeiro, segundo = carregar_primeiro_segundo()
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE fatos (pessoa TEXT,t INTEGER,campo TEXT,valor TEXT,PRIMARY KEY(pessoa,t,campo))')
    casos = []
    for i, (eid, classe, texto, muda) in enumerate(primeiro.EPISODIOS):
        for j in range(4):
            pessoa = f'{eid}-{j}'
            transporte = ['onibus', 'metro', 'bicicleta', 'carona'][j]
            refeicao = ['refeitorio', 'restaurante', 'cantina', 'parque'][(i + j) % 4]
            inicial = dict(workplace='escritorio', meeting_place='escritorio', commute=transporte, lunch_place=refeicao)
            alteracoes = {k: (v['valor'] or 'aberto') for k, v in segundo.ledger(texto).items() if v['status'] != 'KEEP'}
            for t, event in enumerate([inicial, alteracoes, {'lunch_place': 'bistro'}]):
                db.executemany('INSERT INTO fatos VALUES (?,?,?,?)', [(pessoa, t, k, v) for k, v in event.items()])
            for k, v in inicial.items():
                casos.append((pessoa, eid, t0_label(0), k, v, 0))
            for t in (1, 2):
                casos.extend([
                    (pessoa, eid, t, 'meeting_place', ('casa' if muda else 'escritorio'), t),
                    (pessoa, eid, t, 'commute', ('nenhum' if muda else transporte), t),
                ])
            casos.append((pessoa, eid, 2, 'lunch_place', 'bistro', 2))
    db.commit()

    # 1) Reproduzir consultas originais versoes/ultimo e bater 1.152 linhas do resultados.csv do Codex
    ref_csv = pd.read_csv(CODEX_DIR / 'resultados.csv')
    orig_rows = []
    for modo in ('versoes', 'ultimo'):
        for p, eid, t, k, v, t_query in casos:
            cond = 'AND t<=?' if modo == 'versoes' else 'AND t<=2'
            params = (p, k, t_query) if modo == 'versoes' else (p, k)
            r = db.execute('SELECT valor FROM fatos WHERE pessoa=? AND campo=? ' + cond + ' ORDER BY t DESC LIMIT 1', params).fetchone()
            obt = r[0] if r else 'ausente'
            orig_rows.append({'modo': modo, 'pessoa': p, 'classe': None, 'tempo': t_query, 'campo': k, 'esperado': v, 'obtido': obt, 'correto': int(v == obt)})
    # comparar alinhado via merge em chaves
    ref_m = ref_csv.rename(columns={'obtido': 'obt_ref', 'correto': 'cor_ref'})
    meu = pd.DataFrame(orig_rows)
    merged = ref_m.merge(meu, on=['modo', 'pessoa', 'tempo', 'campo', 'esperado'])
    assert len(merged) == 1152, f'merge teve {len(merged)} linhas (esperado 1152)'
    assert (merged.obt_ref == merged.obtido).all() and (merged.cor_ref == merged.correto).all(), 'Divergencia contra resultados.csv publicado'

    # 2) Politicas com nosso modulo
    rows = []
    pred_rows = []
    for met in ('com_chave', 'sem_chave', 'recencia'):
        for p, eid, t_label, k, v, t_query in casos:
            pred = pc.piloto4_consultar(db, p, t_query, k, met)
            pred_rows.append({'pessoa': p, 'historia_id': eid, 'metodo': met, 'grupo': grupo_consulta(t_query, k), 'campo': k, 'tempo': t_query, 'gt': v, 'pred': pred, 'acerto': int(pred == v)})
    pdf = pd.DataFrame(pred_rows)
    for met in ('com_chave', 'sem_chave', 'recencia'):
        for g, grp in pdf[pdf.metodo == met].groupby('grupo'):
            est, ic = boot_ic_clusters(grp, 'acerto', 'historia_id', seed_offset=200)
            rows.append({'metodo': met, 'grupo': g, 'n_consultas': len(grp), 'n_historias_cluster': grp.historia_id.nunique(), 'acerto': est, 'ic_lo': ic[0], 'ic_hi': ic[1]})

    tab4 = pd.DataFrame(rows)
    pdf.to_csv(BASE / 'predicoes_piloto4_sqlite.csv', index=False)
    tab4.to_csv(BASE / 'metricas_piloto4_corrigidas.csv', index=False)
    return tab4


def t0_label(t):
    return 0


def grupo_consulta(t_query: int, campo: str) -> str:
    if t_query == 0:
        return 'retrospectiva_T0'
    if campo in ('meeting_place', 'commute'):
        return 'acao_T1_T2'
    return 'lunch_T2'


def fmt_tab_held(tab: pd.DataFrame) -> str:
    tipos_ord = ['acao_d1', 'acao_d2', 'comm_informativo', 'hist']
    linhas = ['| Versão | Método | Tipo | n | Acerto | IC95 (bootstrap por narrativa) |', '|---|---|---|---:|---:|---|']
    map_m = {
        ('antiga_recomputada_csv', 'recencia_simples'): 'antiga: recencia_simples (bugada)',
        ('antiga_recomputada_csv', 'memoria_dep_llm_sem_chave'): 'antiga: dep sem_chave',
        ('antiga_recomputada_csv', 'memoria_dep_llm_com_chave'): 'antiga: dep com_chave',
        ('corrigida', 'recencia'): 'corrigida: recencia (ext_wp)',
        ('corrigida', 'sem_chave'): 'corrigida: dep sem chave temporal',
        ('corrigida', 'com_chave'): 'corrigida: dep com chave (campo, tempo)',
    }
    for tipo in tipos_ord:
        for key, label in map_m.items():
            s = tab[(tab.versao == ('antiga_recomputada_csv' if label.startswith('antiga') else 'corrigida')) & (tab.tipo == tipo)]
            # match exact metodo
            if key[0] == 'antiga_recomputada_csv':
                sub = s[s.metodo == key[1]]
            else:
                sub = s[s.metodo == key[1]]
            if sub.empty:
                continue
            r = sub.iloc[0]
            linhas.append(f'| {r.versao} | {label} | {tipo} | {int(r.n)} | {r.acerto*100:.2f}% | [{r.ic_lo*100:.2f}; {r.ic_hi*100:.2f}]% |')
    return '\n'.join(linhas)


def main():
    tab, out = analise_heldout()
    tab4 = analise_piloto4()

    d_lines = ['| Contraste pareado (corrigido) | Tipo | Diferença | IC95 |', '|---|---|---:|---|']
    for d in out['diferencas_pareadas_corrigidas']:
        d_lines.append(f"| {d['contraste']} | {d['tipo']} | {d['diff_pp']:+.2f} pp | [{d['ic_lo_pp']:+.2f}; {d['ic_hi_pp']:+.2f}] pp |")

    t4_lines = ['| Política Piloto 4 | Grupo de consultas | n consultas | Clusters (histórias) | Acerto | IC95 |', '|---|---|---:|---:|---:|---|']
    for r in tab4.itertuples():
        t4_lines.append(f'| {r.metodo} | {r.grupo} | {r.n_consultas} | {r.n_historias_cluster} | {r.acerto*100:.2f}% | [{r.ic_lo*100:.2f}; {r.ic_hi*100:.2f}]% |')

    rel = f"""# Relatório de correção de baselines — Memória Implícita (card #1060)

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

- Extração LLM (`ext_wp`) já salva: **{out['extracao_ext_wp_acerto']*100:.2f}%** de acerto do local atual esperado, IC95 **[{out['extracao_ic95'][0]*100:.2f}; {out['extracao_ic95'][1]*100:.2f}]%** ({int(round(out['extracao_ext_wp_acerto']*24))}/24). Como todas as políticas de ação corrente leem essa mesma `ext_wp`, **o teto de acerto em `acao_d1` quando `mp_gt == wp_esperado` fica limitado pela extração**.

{fmt_tab_held(tab)}

### Diferenças pareadas entre políticas corrigidas (bootstrap por narrativa)

{chr(10).join(d_lines)}

### Leitura honesta das políticas corrigidas
- **Em `acao_d1` (ação corrente), as três políticas corrigidas (`recencia`, `sem_chave`, `com_chave`) produzem exatamente as mesmas previsões e o mesmo acerto de {tab[(tab.versao=='corrigida') & (tab.metodo=='com_chave') & (tab.tipo=='acao_d1')].iloc[0].acerto*100:.2f}%.** Isso é uma propriedade importante e deliberada do teste corrigido: quando todas recebem a mesma extração do estado atual, a regra de propagação de um passo (`meeting_place = local_atual`) coincide com recência simples. Portanto **não há evidência de ganho da camada de dependências sobre recência simples na ação corrente `d1` com extração real de 4B**.
- **Onde `com_chave` realmente difere é na memória histórica versionada (`hist` e T0 do SQLite):** saber `wp0` de t0 e filtrar por `(campo, tempo)` recupera o estado inicial mesmo quando a extração do estado atual erra. Isso sustenta **armazenamento/recuperação assistida versionada**, não inferência semântica autônoma em narrativa livre.
- **Atenção:** as diferenças em `hist` entre `com_chave` e `sem_chave`/`recencia` usam `wp0` como valor armazenado em `t0` conhecido a priori (a mesma informação que o extrator recebeu no prompt `"Local de trabalho anterior: {{wp0}}"`). Ou seja, `com_chave` acertar `hist` mostra que *versionar o que já se sabia funciona*, e não que *o modelo extraiu a mudança*.

## 4. Verificação no Piloto 4 SQLite (64 perfis = 16 histórias × 4 variantes controladas)

**Reprodução exata do código publicado:** reconstruímos o banco em memória (sem tocar no `resultados.csv` original) usando `primeiro.py` e `segundo.py` em leitura e conferimos as **1.152 linhas** de `resultados.csv`: **100% de correspondência** em `obtido` e `correto` (`versoes` e `ultimo`).

Abaixo, nossa versão versionada (`com_chave`: `WHERE campo=? AND t<=?`), sem chave temporal (`sem_chave`: último `t` do campo, ignorando `tempo` da pergunta) e recência pura de evento (`recencia`: última linha gravada da pessoa ignorando campo e tempo). IC95 por bootstrap em 10.000 réplicas **clusterizadas pelas 16 histórias (`E1..E16`)** — não pelos 64 perfis, que são variantes correlacionadas.

{chr(10).join(t4_lines)}

Leitura: no banco estruturado (extração lexical determinística, chaves fornecidas), `com_chave` acerta retrospectivas T0; `sem_chave` e `recencia` falham nas retrospectivas justamente por não filtrar o tempo solicitado, embora se comportem bem nas consultas de estado corrente (`acao_T1_T2` e `lunch_T2`). Confirma-se a conclusão delimitada: **a chave temporal traz ganho de recuperação histórica dado que a informação histórica já está armazenada corretamente** — não sobre extração de mudanças implícitas.

## 5. Arquivos gerados (reprodutíveis)

- `politicas_corrigidas.py` — implementação limpa das políticas e consultas SQL.
- `politicas_antigas_referencia.py` — réplica das fórmulas antigas, usada **apenas** no meta-teste de regressão.
- `test_politicas_corrigidas.py` — `python3 -m unittest test_politicas_corrigidas.py -v` (6/6 OK).
- `recomputar_metricas.py` — `python3 recomputar_metricas.py` (roda em poucos segundos, sem rede).
- `metricas_heldout_corrigidas.csv`, `predicoes_por_narrativa.csv`, `resumo_heldout_corrigido.json`, `metricas_piloto4_corrigidas.csv`, `predicoes_piloto4_sqlite.csv`.
- `proposta_errata_rascunho.md` — texto proposto para substituir/complementar a seção afetada no `rascunho.md` **somente após aprovação humana**.
"""
    (BASE / 'relatorio_correcao_baselines.md').write_text(rel, encoding='utf-8')

    errata = f"""# Proposta de errata para o `rascunho.md` (NÃO aplicada — depende de aprovação humana)

> Destinatário da revisão: Nauber e coautores da ficha `memoria-implicita-em-agentes-contradicoes-sem-correcao-expli`.
> Motivo: a seção de resultados adicionada em 28/12 reporta os números produzidos por `batch.py` com baseline de recência desconectado da extração (`rag_wp`), `hist` trivialmente 100% (gabarito igual a `wp0` em todas as linhas e políticas devolvendo `wp0`) e comparação `sem_chave` vs `com_chave` que colapsou para decisões idênticas.

## Texto sugerido para substituir os parágrafos de comparação de políticas com extração LLM

### Avaliação held-out com extração por LLM local — resultados corrigidos após auditoria de código

Em 24 narrativas held-out sintéticas avaliadas com Qwen3-4B Q4_K_M, a extração do local de trabalho atual acertou **{out['extracao_ext_wp_acerto']*100:.2f}%** dos itens (IC95 **[{out['extracao_ic95'][0]*100:.2f}; {out['extracao_ic95'][1]*100:.2f}]%**, bootstrap por narrativa). Auditoria posterior ao cálculo original identificou duas falhas no avaliador: o baseline de recência não recebia a saída do extrator (usava palavras-chave e devolvia o local inicial fixo em perguntas históricas), e os braços com e sem chave utilizavam ramos de decisão que produziam predições idênticas. Os resultados abaixo foram recomputados corrigindo esses artefatos e mantendo **exatamente a mesma extração do modelo**.

Usando a mesma extração do modelo, recência simples corrigida e a política de propagação de dependências sobre o estado atual apresentaram o **mesmo** acerto em ação de primeiro grau (`acao_d1`: **{tab[(tab.versao=='corrigida') & (tab.metodo=='com_chave') & (tab.tipo=='acao_d1')].iloc[0].acerto*100:.2f}%** para as duas). Não encontramos evidência de que a regra de propagação de dependências supere a recência simples na ação imediata sob extração imperfeita. A memória versionada com chave de campo e tempo (`com_chave`) diferencia-se nas consultas retrospectivas ao estado inicial (`t0`), nas quais recupera o valor previamente armazenado de forma independente da extração do estado atual; essa vantagem, contudo, decorre do armazenamento temporal versionado de um estado anterior já conhecido, e não de inferência semântica de mudanças implícitas.

Como restrição adicional, o gabarito de deslocamento gerado para as 12 narrativas iniciadas em casa (`comm0 = nenhum`) era constante e não variava com o local extraído; essas células são reportadas separadamente no material suplementar de auditoria. Mantemos a conclusão restrita a **armazenamento e recuperação assistida versionada** e classificamos a invalidação autônoma de dependências em narrativa livre como não suportada pelo experimento atual. Uma reavaliação futura exige novas narrativas multi-domínio, extração com citação literal obrigatória do trecho de suporte e política explícita de abstenção (planejado separadamente no card #1061).

## O que NÃO muda com a errata
- Piloto 4 SQLite permanece válido exatamente como publicado para a comparação `versoes` (`t<=tempo`) vs `ultimo` (`t<=2`) — reproduzimos as 1.152 linhas de `resultados.csv` com 100% de igualdade. Apenas remove-se da interpretação qualquer leitura das políticas LLM antigas `memoria_dep_llm_sem_chave` / `com_chave` como se fossem arquiteturas distintas.
"""
    (BASE / 'proposta_errata_rascunho.md').write_text(errata, encoding='utf-8')
    print('DONE. Heldout com_chave acao_d1:', tab[(tab.versao=='corrigida') & (tab.metodo=='com_chave') & (tab.tipo=='acao_d1')].iloc[0].to_dict())
    print(tab4.to_string(index=False))


if __name__ == '__main__':
    main()
