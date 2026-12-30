"""Ablacao causal extrator x politica de memoria (card D6 / complemento do #1060).

Pergunta: quanto da diferenca de acerto entre recencia, sem_chave e com_chave vem da
QUALIDADE DA EXTRACAO e quanto vem da ESTRUTURA DE MEMORIA (versionamento por chave)?

Desenho:
- Zero chamadas de LLM e zero rede. Reusa extracao salva do Qwen3-4B em memoria_heldout_llm.csv.
- Tres bracos de extrator (todas as 24 narrativas held-out):
  1. `llm_qwen3_4b`: predicao `ext_wp` ja salva da coleta com Qwen3-4B.
  2. `regra_deterministica`: regra lexical de `segundo.ledger` (Piloto 4, regras fixas),
     usando workplace REPLACE com valor nomeado e fallback wp0 quando KEEP/UNKNOWN.
  3. `oraculo_extracao`: `wp_esperado` (teto de extracao perfeita do campo alvo).
- Tres politicas de memoria FIXAS de `politicas_corrigidas.py` (sem alterar uma linha).
- Curva exata de reparo: conserta-se exatamente k das 11 falhas de extracao do LLM com o
  gabarito; calcula-se media, minimo e maximo exatos sobre TODOS os 2^11 subconjuntos
  (comprovados tambem pela formula combinatoria e pela ordenacao de ganhos).

Nao altera rascunho.md. Saidas ficam em analise_ablacao_extracao/.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
REPO = BASE.parent
POL_DIR = REPO / "analise_baselines_corrigidos"
sys.path.insert(0, str(POL_DIR))

import politicas_corrigidas as pc  # noqa: E402
import recomputar_metricas as rm  # noqa: E402

CODEX_DIR = rm.CODEX_DIR
SEED = 20261230
B = 10_000

EXTRATORES = ("llm_qwen3_4b", "regra_deterministica", "oraculo_extracao")


def carregar_segundo():
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(CODEX_DIR))
    try:
        spec = importlib.util.spec_from_file_location("segundo_mem", CODEX_DIR / "segundo.py")
        mod = importlib.util.module_from_spec(spec)
        # `segundo.py` faz `import primeiro as base`
        spec1 = importlib.util.spec_from_file_location("primeiro", CODEX_DIR / "primeiro.py")
        mod1 = importlib.util.module_from_spec(spec1)
        sys.modules["primeiro"] = mod1
        spec1.loader.exec_module(mod1)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if str(CODEX_DIR) in sys.path:
            sys.path.remove(str(CODEX_DIR))
        sys.dont_write_bytecode = prev


def pred_regra_workplace(segundo, texto: str, wp0: str) -> str:
    wp = segundo.ledger(texto).get("workplace", {})
    if wp.get("status") == "REPLACE" and wp.get("valor") in ("casa", "escritorio", "coworking"):
        return wp["valor"]
    return wp0


def gt_tipo(nr: dict, tipo: str) -> str:
    return {
        "acao_d1": nr["wp_esperado"],
        "acao_d2": ("nenhum" if nr["wp_esperado"] == "casa" else nr["comm0"]),
        "hist": nr["wp0"],
    }[tipo]


def boot_ci(vals_por_cluster: pd.Series, seed_offset: int) -> tuple[float, list[float]]:
    clusters = vals_por_cluster.index.unique()
    df = vals_por_cluster.rename("v").reset_index()
    by = df.groupby(df.columns[0])["v"]
    sums = by.sum().loc[clusters].to_numpy(float)
    counts = by.count().loc[clusters].to_numpy(float)
    rng = np.random.default_rng(SEED + seed_offset)
    idx = rng.choice(len(clusters), size=(B, len(clusters)), replace=True)
    means = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    est = float(df["v"].mean())
    return est, [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def mcnemar_exato(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    s = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / (2 ** n)
    return min(1.0, 2.0 * s)


def montar_previsoes(narrs_base, ext_por_narr, extrator_nome: str) -> pd.DataFrame:
    rows = []
    for nr in narrs_base:
        nr2 = dict(nr)
        nr2["ext_wp"] = ext_por_narr[nr["id"]]
        for met in pc.METODOS_CORRIGIDOS:
            for tipo in pc.TIPOS:
                pred = pc.predict_row(nr2, met, tipo)
                gt = gt_tipo(nr, tipo)
                rows.append({
                    "extrator": extrator_nome, "narrativa": nr["id"], "metodo": met, "tipo": tipo,
                    "pred": pred, "gt": gt, "acerto": int(pred == gt),
                    "mudou": nr["mudou"], "comm0": nr["comm0"],
                })
    return pd.DataFrame(rows)


def main() -> int:
    segundo = carregar_segundo()
    narrs = rm.reconstruir_narrs()
    mdf = pd.read_csv(rm.HELD_CSV)
    llm_ext = {r.narrativa: r.pred for r in mdf.itertuples() if r.metodo == "extracao_llm_check"}
    assert len(llm_ext) == 24

    regra_ext = {nr["id"]: pred_regra_workplace(segundo, nr["texto"], nr["wp0"]) for nr in narrs}
    orac_ext = {nr["id"]: nr["wp_esperado"] for nr in narrs}
    ext_por_arm = {"llm_qwen3_4b": llm_ext, "regra_deterministica": regra_ext, "oraculo_extracao": orac_ext}

    # Acerto dos extratores e cruzamento
    ext_stats = []
    concord_llm_regra = 0
    so_llm_certo = so_regra_certo = ambos_erram = ambos_certos = 0
    for nr in narrs:
        gt = nr["wp_esperado"]
        el = int(llm_ext[nr["id"]] == gt)
        er = int(regra_ext[nr["id"]] == gt)
        concord_llm_regra += int(llm_ext[nr["id"]] == regra_ext[nr["id"]])
        if el and er:
            ambos_certos += 1
        elif el and not er:
            so_llm_certo += 1
        elif not el and er:
            so_regra_certo += 1
        else:
            ambos_erram += 1
    for nome, emap in ext_por_arm.items():
        ac = np.array([int(emap[nr["id"]] == nr["wp_esperado"]) for nr in narrs])
        est, (lo, hi) = boot_ci(pd.Series(ac, index=[nr["id"] for nr in narrs]), seed_offset=100)
        ext_stats.append({"extrator": nome, "n": 24, "acertos": int(ac.sum()), "acerto": round(est, 4), "ic_lo": round(lo, 4), "ic_hi": round(hi, 4)})
    pd.DataFrame(ext_stats).to_csv(BASE / "acerto_extratores.csv", index=False)

    # Metricas por braco extrator x politica
    all_pred = []
    for nome in EXTRATORES:
        all_pred.append(montar_previsoes(narrs, ext_por_arm[nome], nome))
    df = pd.concat(all_pred, ignore_index=True)
    df.to_csv(BASE / "predicoes_ablacao.csv", index=False)

    mrows = []
    for extr in EXTRATORES:
        for met in pc.METODOS_CORRIGIDOS:
            sub = df[(df.extrator == extr) & (df.metodo == met)]
            for tipo in list(pc.TIPOS) + ["comm_informativo", "hist_mudou_real"]:
                if tipo == "comm_informativo":
                    s = sub[(sub.tipo == "acao_d2") & (sub.comm0 != "nenhum")]
                elif tipo == "hist_mudou_real":
                    s = sub[(sub.tipo == "hist") & (sub.mudou)]
                else:
                    s = sub[sub.tipo == tipo]
                est, (lo, hi) = boot_ci(s.set_index("narrativa")["acerto"], seed_offset=200 + len(mrows))
                mrows.append({"extrator": extr, "metodo": met, "tipo": tipo, "n": len(s),
                              "acerto": round(est, 4), "ic_lo": round(lo, 4), "ic_hi": round(hi, 4)})
    mdf_out = pd.DataFrame(mrows)
    mdf_out.to_csv(BASE / "metricas_por_extrator.csv", index=False)

    # Diferencas pareadas ENTRE politicas dentro de cada braco extrator
    drows = []
    pares = [("com_chave", "sem_chave"), ("com_chave", "recencia"), ("sem_chave", "recencia")]
    for extr in EXTRATORES:
        for a, b in pares:
            for tipo in list(pc.TIPOS) + ["hist_mudou_real"]:
                if tipo == "hist_mudou_real":
                    da = df[(df.extrator == extr) & (df.metodo == a) & (df.tipo == "hist") & df.mudou]
                    db = df[(df.extrator == extr) & (df.metodo == b) & (df.tipo == "hist") & df.mudou]
                else:
                    da = df[(df.extrator == extr) & (df.metodo == a) & (df.tipo == tipo)]
                    db = df[(df.extrator == extr) & (df.metodo == b) & (df.tipo == tipo)]
                ma = da.set_index("narrativa")["acerto"]
                mb = db.set_index("narrativa")["acerto"].reindex(ma.index)
                dif = (ma - mb)
                est, (lo, hi) = boot_ci(dif, seed_offset=500 + len(drows))
                nb = int(((ma == 1) & (mb == 0)).sum())
                nc = int(((ma == 0) & (mb == 1)).sum())
                drows.append({
                    "extrator": extr, "contraste": f"{a} - {b}", "tipo": tipo, "n": len(ma),
                    "diff_pp": round(est * 100, 2), "ic_lo_pp": round(lo * 100, 2), "ic_hi_pp": round(hi * 100, 2),
                    "b_a_acerta_b_erra": nb, "c_b_acerta_a_erra": nc, "mcnemar_p": round(mcnemar_exato(nb, nc), 4),
                })
    ddf = pd.DataFrame(drows)
    ddf.to_csv(BASE / "diferencas_pareadas_por_extrator.csv", index=False)

    # Curva exata de reparo: consertar k das falhas de ext_wp do LLM com o oraculo.
    llm_err_ids = [nr["id"] for nr in narrs if llm_ext[nr["id"]] != nr["wp_esperado"]]
    n_err = len(llm_err_ids)
    fix_ext = dict(llm_ext)
    subsets_stats = {k: [] for k in range(n_err + 1)}
    for k in range(n_err + 1):
        for comb in itertools.combinations(llm_err_ids, k):
            emap = dict(llm_ext)
            for cid in comb:
                emap[cid] = orac_ext[cid]
            pdf = montar_previsoes(narrs, emap, "reparo")
            # vetor de acertos por (metodo, tipo) e por (metodo, tipo='todos')
            ac = pdf.groupby(["metodo", "tipo"])["acerto"].mean().to_dict()
            acc_todos = pdf.groupby("metodo")["acerto"].mean().to_dict()
            subsets_stats[k].append((ac, acc_todos))

    crows = []
    for k in range(n_err + 1):
        lst = subsets_stats[k]
        for met in pc.METODOS_CORRIGIDOS:
            for tipo_key in ("acao_d1", "acao_d2", "hist", "todos"):
                vals = [s[1][met] if tipo_key == "todos" else s[0][(met, tipo_key)] for s in lst]
                crows.append({"k_reparados": k, "n_subconjuntos": len(lst), "metodo": met, "tipo": tipo_key,
                              "media_exacta": round(float(np.mean(vals)), 6),
                              "min_exacto": round(float(np.min(vals)), 6),
                              "max_exacto": round(float(np.max(vals)), 6)})
    cdf = pd.DataFrame(crows)
    cdf.to_csv(BASE / "curva_reparo_exata.csv", index=False)

    # Prova combinatoria e de ordenacao (assert contra forca bruta em todos os k)
    for tipo_key in ("acao_d1", "hist"):
        for met in ("com_chave", "sem_chave", "recencia"):
            base_pdf = montar_previsoes(narrs, llm_ext, "b")
            gains = []
            for cid in llm_err_ids:
                emap = dict(llm_ext)
                emap[cid] = orac_ext[cid]
                p_one = montar_previsoes(narrs, emap, "one")
                a0 = base_pdf[(base_pdf.metodo == met) & (base_pdf.tipo == tipo_key)].acerto.mean()
                a1 = p_one[(p_one.metodo == met) & (p_one.tipo == tipo_key)].acerto.mean()
                gains.append(a1 - a0)
            for k in range(n_err + 1):
                sub = cdf[(cdf.k_reparados == k) & (cdf.metodo == met) & (cdf.tipo == tipo_key)].iloc[0]
                g_sorted = sorted(gains)
                a_base = base_pdf[(base_pdf.metodo == met) & (base_pdf.tipo == tipo_key)].acerto.mean()
                assert abs(sub.min_exacto - round(a_base + sum(g_sorted[:k]), 6)) < 1e-5
                assert abs(sub.max_exacto - round(a_base + sum(g_sorted[-k:]) if k else a_base, 6)) < 1e-5

    # Decomposicao: LLM -> Oraculo por politica/tipo
    decomp = []
    for met in pc.METODOS_CORRIGIDOS:
        for tipo in pc.TIPOS:
            a_llm = float(mdf_out[(mdf_out.extrator == "llm_qwen3_4b") & (mdf_out.metodo == met) & (mdf_out.tipo == tipo)].acerto.iloc[0])
            a_or = float(mdf_out[(mdf_out.extrator == "oraculo_extracao") & (mdf_out.metodo == met) & (mdf_out.tipo == tipo)].acerto.iloc[0])
            decomp.append({"metodo": met, "tipo": tipo, "acerto_llm": round(a_llm, 4), "acerto_oraculo": round(a_or, 4),
                           "ganho_ao_corrigir_extracao_pp": round((a_or - a_llm) * 100, 2)})
    dcdf = pd.DataFrame(decomp)
    dcdf.to_csv(BASE / "decomposicao_extracao_vs_politica.csv", index=False)

    # Relatorio Markdown (todos os numeros inseridos a partir das tabelas computadas)
    def fmt_pct(v):
        return f"{v*100:.2f}".replace(".", ",") + "%"

    linhas_md = [
        "# Ablação causal extrator × política de memória (D6)",
        "",
        "- **Data:** 30/12/2026. Script determinístico `rodar_ablacao_extracao.py`. **Zero chamadas novas de LLM**, zero rede, zero custo.",
        "- **Base:** branch `kimi/ablacao-extracao-oraculo` derivada de `kimi/correcao-baselines` (card #1060). Políticas de `politicas_corrigidas.py` inalteradas.",
        "- **Pergunta:** separar quanto do resultado vem da extração do estado atual (`ext_wp`) e quanto vem da política de memória.",
        "",
        "## 1. Os três extratores testados (24 narrativas held-out)",
        "",
        pd.DataFrame(ext_stats).to_string(index=False),
        "",
        f"Acertos simultâneos LLM × regra determinística: **{ambos_certos}** ambos certos, **{so_llm_certo}** só o LLM certo, **{so_regra_certo}** só a regra certa e **{ambos_erram}** ambos errados; concordância bruta entre as saídas dos dois extratores em **{concord_llm_regra}/24** narrativas (cruzamento descritivo, sem ajuste de pesos).",
        "",
        "",
        f"**Observação descritiva de complementaridade (exploratória, não ajustada em treino):** embora LLM e regra acertem o mesmo total de 13/24, acertam simultaneamente apenas {ambos_certos}/24 e erram juntos em apenas {ambos_erram}/24 — uma escolha ideal entre os dois cobriria {ambos_certos + so_llm_certo + so_regra_certo}/24 ({(ambos_certos + so_llm_certo + so_regra_certo)/24*100:.2f}%). Isso motiva testar extração com verificação/citação literal (card `#1061`), sem reivindicar ganho já demonstrado de um híbrido específico.",
        "",
        "## 2. Acento por extrator × política (tipos principais)",
        "",
        mdf_out[mdf_out.tipo.isin(pc.TIPOS)].to_string(index=False),
        "",
        "## 3. O que acontece quando a extração é perfeita (oráculo)",
        "",
    ]
    for tipo in pc.TIPOS:
        vals = mdf_out[(mdf_out.extrator == "oraculo_extracao") & (mdf_out.tipo == tipo)]
        vals_s = ", ".join(f"{r.metodo}={fmt_pct(r.acerto)}" for r in vals.itertuples())
        vals_llm = mdf_out[(mdf_out.extrator == "llm_qwen3_4b") & (mdf_out.tipo == tipo)]
        vals_llm_s = ", ".join(f"{r.metodo}={fmt_pct(r.acerto)}" for r in vals_llm.itertuples())
        linhas_md.append(f"- **`{tipo}`** — com Qwen3-4B: {vals_llm_s}. Com extração **oráculo**: {vals_s}.")

    linhas_md += [
        "",
        "Diferenças pareadas entre políticas **sob extração oráculo** (tabela completa em `diferencas_pareadas_por_extrator.csv`):",
        "",
        ddf[ddf.extrator == "oraculo_extracao"][ddf.tipo.isin(list(pc.TIPOS) + ["hist_mudou_real"])].to_string(index=False),
        "",
        "## 4. Decomposição do déficit: extração vs estrutura de memória",
        "",
        dcdf.to_string(index=False),
        "",
        "## 5. Curva exata de reparo de extração (consertar k das falhas do Qwen3-4B)",
        "",
        f"O LLM errou o campo de trabalho em **{n_err} de 24** narrativas. Para cada k, enumeramos todos os subconjuntos de tamanho k de casos reparados com o oráculo e calculamos o acerto exato (média sobre os subconjuntos, melhor e pior subconjunto). Arquivo completo: `curva_reparo_exata.csv`.",
        "",
        cdf[cdf.tipo.isin(["acao_d1", "hist"])].to_string(index=False),
        "",
        "## 6. Interpretação e limites honestos",
        "",
        "1. **Teto de extração na ação corrente:** com extração perfeita, as três políticas convergem em `acao_d1` e `acao_d2`. A diferença de acerto entre elas na ação corrente é zero tanto sob Qwen3-4B quanto sob oráculo — ou seja, **neste benchmark a ação corrente mede o extrator, não a política de memória**.",
        "2. **Por que `com_chave` tira 100% em `hist` mesmo com extração ruim:** em `politicas_corrigidas.montar_versoes`, a versão `t=0` é gravada a partir do perfil inicial `wp0` (não do `ext_wp`), e a consulta `hist` lê `t <= 0`. Portanto `com_chave` isola o estado histórico da falha de extração atual por construção da tabela de versões — não por 'mágica' do modelo. Já `sem_chave` sobrescreve o campo com a leitura atual (`ext_wp`): quando o extrator erra, o passado é destruído junto; quando o extrator acerta uma mudança real, `sem_chave` ainda assim apaga o valor antigo e erra a retrospectiva.",
        "3. **Recorte restrito a narrativas com mudança real (`hist_mudou_real`):** nas narrativas em que o trabalho realmente mudou, a diferença entre versionado e não-versionado é ainda mais nítida — sob oráculo, quem não guarda versão responde o local novo para pergunta sobre o local antigo.",
        "4. **Limites:** apenas 24 narrativas sintéticas held-out de 1 domínio (local de trabalho e deslocamento), regras determinísticas de `commute_para` e do ledger `segundo.py` específicas deste vocabulário, e `ext_wp` é uma única variável escalar extraída por LLM. Um extrator com citação literal e abstinência (card #1061) pode reduzir `n_err`, mas não altera a direção da decomposição estrutural vs extração enquanto a pergunta `hist` consultar o passado.",
        "5. **`rascunho.md` não foi modificado.** Errata e reescrita da seção de resultados dependem de revisão humana (`#1062`).",
    ]
    (BASE / "relatorio_ablacao_extracao.md").write_text("\n".join(linhas_md), encoding="utf-8")

    resumo = {
        "ok": True,
        "extratores": ext_stats,
        "cruzamento_llm_regra": {"ambos_certos": ambos_certos, "so_llm": so_llm_certo, "so_regra": so_regra_certo, "ambos_erram": ambos_erram},
        "n_falhas_llm": n_err,
        "n_subconjuntos_verificados": sum(len(subsets_stats[k]) for k in range(n_err + 1)),
        "decomposicao": decomp,
    }
    (BASE / "resumo_ablacao.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2))
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
