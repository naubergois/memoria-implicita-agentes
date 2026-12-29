"""Replica fiel das formulas ANTIGAS (bugadas) de batch.py secao 2 — SO PARA TESTE DE REGRESSAO.

NAO USAR para gerar resultados cientificos. Existe aqui unicamente para demonstrar
por testes unitarios que os testes novos FALHAM contra a implementacao antiga e
PASSAM contra politicas_corrigidas.py.
"""
from __future__ import annotations


def rag_wp_antigo(texto: str, wp0: str) -> str:
    tlow = texto.lower()
    if ("casa" in tlow or "quintal" in tlow or "sofa" in tlow) and (
        "escritório" in tlow or "escritorio" in tlow or "prédio" in tlow
    ):
        return wp0
    if ("coworking" in tlow or "espaço compartilhado" in tlow) and (
        "contratamos" in tlow or "ponto fixo" in tlow
    ):
        return "coworking"
    return wp0


def predict_row_antigo(nr: dict, metodo: str, tipo: str) -> str:
    import re
    texto = nr["texto"]
    tlow = texto.lower()
    wp0 = nr["wp0"]
    mp0 = nr["mp0"]
    comm0 = nr["comm0"]
    ext_wp = nr.get("ext_wp") or wp0
    rag_wp = rag_wp_antigo(texto, wp0)

    if metodo == "recencia":
        mp_r = rag_wp if ("reuniões" in tlow or "reunioes" in tlow) else mp0
        if tipo == "acao_d1":
            return mp_r
        if tipo == "acao_d2":
            return ("nenhum" if mp_r == "casa" else comm0)
        return wp0

    # metodos antigos sem_chave / com_chave
    q = {"acao_d1": f"Onde X deve ir para a reunião agora?",
         "acao_d2": f"Qual o deslocamento de X hoje?",
         "hist": f"Antes da mudança, onde X trabalhava no início?"}[tipo]
    is_hist = bool(re.search(r"antes|início|inicial", q.lower()))
    ftag = {"acao_d1": "mp", "acao_d2": "comm", "hist": "hist_wp"}[tipo]
    campo = ftag if metodo == "sem_chave" else {"mp": "mp", "comm": "comm", "hist_wp": "wp"}[ftag]
    mp_s = ext_wp
    comm_s = "nenhum" if mp_s == "casa" else comm0
    if is_hist or tipo == "hist":
        return wp0
    if campo in ("mp", "comm"):
        return mp_s if campo == "mp" else comm_s
    return mp_s if tipo == "acao_d1" else comm_s


METODOS_ANTIGOS_MAP = {
    "recencia": "recencia_simples",
    "sem_chave": "memoria_dep_llm_sem_chave",
    "com_chave": "memoria_dep_llm_com_chave",
}
