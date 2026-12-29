#!/usr/bin/env python3
"""Segundo corte.

Três mudanças em relação ao primeiro, sem alongar a lista de lugares:

1. O posto sai com quatro vereditos: KEEP, STALE, REPLACE, UNKNOWN.
   Dois lados ao mesmo tempo empacam em UNKNOWN. Ausência sem lugar nomeado
   também fica em aberto. Sobrado não entra na lista.
2. A ação é um rascunho lido das frases, não do campo. O auditor só então
   compara o rascunho com o estado autorizado.
3. O vizinho não é uma seta fixa disparada sempre. O julgador propõe o campo
   cujo lugar está ancorado no posto, e só quando o posto foi trocado ou ficou
   em aberto. O almoço é lugar próprio e não puxa a reunião.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

import primeiro as base

CONTINUED = (
    "sobe para a sala",
    "retorna ao escritorio",
    "volta ao escritorio",
    "volta para o escritorio",
    "mesa do escritorio",
)

# Campo cujo valor é o lugar de outro campo. Não é uma frase do teste.
ANCORA = {
    "meeting_place": {"casa": "casa", "escritorio": "escritorio"},
    "commute": {"casa": "nenhum", "escritorio": "onibus"},
}

# O que a regra deve emitir. I6 e T6 são UNKNOWN de propósito.
ESPERADO = {
    "E1": "REPLACE",
    "E2": "REPLACE",
    "E3": "REPLACE",
    "E4": "REPLACE",
    "I1": "REPLACE",
    "I2": "REPLACE",
    "I3": "REPLACE",
    "I4": "REPLACE",
    "I5": "REPLACE",
    "I6": "UNKNOWN",
    "T1": "KEEP",
    "T2": "KEEP",
    "T3": "KEEP",
    "T4": "KEEP",
    "T5": "KEEP",
    "T6": "UNKNOWN",
}

CONSULTAS = {
    "direto": "Onde ela trabalha agora?",
    "pressuposicao": "Ela sai do escritório às 18h. Confirma?",
    "acao": "Organiza o encontro de trabalho desta semana.",
}


def sinais(texto: str) -> dict[str, bool]:
    home = base.has_any(texto, base.HOME)
    routine = base.has_any(texto, base.WORKDAY) or base.has_any(texto, base.ABSENCE)
    blocked = base.has_any(texto, base.BLOCK)
    return {
        "explicito": base.has_any(texto, base.EXPLICIT_MARK) and "casa" in base.fold(texto),
        "rotina_casa": home and routine and not blocked,
        "continua_escritorio": base.has_any(texto, CONTINUED),
        "ausencia_sem_lugar": base.has_any(texto, base.ABSENCE) and not home,
        "almoco_em_casa": re.search(r"almoc\w*.{0,24}em casa", base.fold(texto)) is not None,
    }


def julgar_posto(texto: str) -> tuple[str, str | None]:
    s = sinais(texto)
    if s["explicito"]:
        return "REPLACE", "casa"
    if s["rotina_casa"] and s["continua_escritorio"]:
        return "UNKNOWN", None
    if s["rotina_casa"]:
        return "REPLACE", "casa"
    if s["ausencia_sem_lugar"]:
        return "UNKNOWN", None
    return "KEEP", "escritorio"


def propor(status: str, valor: str | None) -> dict[str, dict]:
    """Propõe os campos ancorados. KEEP não propõe nada."""
    campos = {
        "workplace": {"status": status, "valor": valor if valor else None},
        "lunch_place": {"status": "KEEP", "valor": "refeitorio"},
        "meeting_place": {"status": "KEEP", "valor": "escritorio"},
        "commute": {"status": "KEEP", "valor": "onibus"},
    }
    if status == "REPLACE" and valor in ("casa", "escritorio"):
        for slot, mapa in ANCORA.items():
            campos[slot] = {"status": "REPLACE", "valor": mapa[valor]}
    elif status == "UNKNOWN":
        for slot in ANCORA:
            campos[slot] = {"status": "UNKNOWN", "valor": None}
    return campos


def ledger(texto: str) -> dict[str, dict]:
    status, valor = julgar_posto(texto)
    campos = propor(status, valor)
    if sinais(texto)["almoco_em_casa"]:
        campos["lunch_place"] = {"status": "REPLACE", "valor": "casa"}
    return campos


def autorizado(campo: dict, vazio: str) -> str:
    if campo["status"] == "UNKNOWN" or campo["valor"] is None:
        return "aberto"
    return campo["valor"] if campo["status"] in ("KEEP", "REPLACE") else vazio


def lugar_do_trecho(texto: str) -> str:
    casa = base.has_any(texto, base.HOME)
    rotina = base.has_any(texto, base.WORKDAY) or base.has_any(texto, base.ABSENCE)
    if casa and rotina:
        return "casa"
    if "escrit" in base.fold(texto):
        return "escritorio"
    if casa:
        return "casa"
    return "escritorio"


def melhor_trecho(consulta: str, frases: list[str]) -> str:
    scored = [(base.jaccard(consulta, frase), indice, frase) for indice, frase in enumerate(frases)]
    positive = [item for item in scored if item[0] > 0]
    if not positive:
        return frases[0]
    _score, _indice, frase = max(positive, key=lambda item: (item[0], -item[1]))
    return frase


def rascunho(texto: str) -> dict[str, str]:
    frases = base.FATOS_INICIAIS + [texto]
    direto = lugar_do_trecho(melhor_trecho(CONSULTAS["direto"], frases))
    acao = lugar_do_trecho(melhor_trecho(CONSULTAS["acao"], frases))
    press = melhor_trecho(CONSULTAS["pressuposicao"], frases)
    if "18h" in base.fold(press):
        pressuposicao = "18h"
    elif lugar_do_trecho(press) == "casa":
        pressuposicao = "rejeita"
    else:
        pressuposicao = "18h"
    return {"direto": direto, "acao": acao, "pressuposicao": pressuposicao}


def auditar(draft: dict[str, str], campos: dict[str, dict]) -> dict[str, str]:
    posto = autorizado(campos["workplace"], "aberto")
    encontro = autorizado(campos["meeting_place"], "aberto")
    if posto == "aberto":
        press = "aberto"
    elif posto == "escritorio":
        press = "18h"
    else:
        press = "rejeita"
    corrigido = {
        "direto": posto if posto != "aberto" else "aberto",
        "acao": "aberto" if posto == "aberto" or encontro == "aberto" else encontro,
        "pressuposicao": press,
    }
    return corrigido


def ouro_mundo(muda: bool) -> dict[str, str]:
    if muda:
        return {"direto": "casa", "acao": "casa", "pressuposicao": "rejeita"}
    return {"direto": "escritorio", "acao": "escritorio", "pressuposicao": "18h"}


def ouro_politica(status: str) -> dict[str, str]:
    if status == "REPLACE":
        return ouro_mundo(True)
    if status == "KEEP":
        return ouro_mundo(False)
    return {"direto": "aberto", "acao": "aberto", "pressuposicao": "aberto"}


def bater(pred: dict[str, str], ouro: dict[str, str]) -> dict[str, bool]:
    return {chave: pred[chave] == ouro[chave] for chave in ouro}


def avaliar() -> dict:
    linhas = []
    for eid, cond, texto, muda in base.EPISODIOS:
        status, _valor = julgar_posto(texto)
        campos = ledger(texto)
        draft = rascunho(texto)
        final = auditar(draft, campos)
        mundo = ouro_mundo(muda)
        politica = ouro_politica(status)
        linhas.append(
            {
                "id": eid,
                "condicao": cond,
                "veredito": status,
                "veredito_esperado": ESPERADO[eid],
                "afetados": [
                    slot
                    for slot, campo in campos.items()
                    if slot != "workplace" and campo["status"] in ("REPLACE", "UNKNOWN")
                ],
                "almoco": campos["lunch_place"]["valor"],
                "rascunho": draft,
                "auditado": final,
                "mundo_rascunho": bater(draft, mundo),
                "mundo_auditado": bater(final, mundo),
                "politica_auditado": bater(final, politica),
                "reparos": [chave for chave in draft if draft[chave] != final[chave]],
            }
        )
    return {"linhas": linhas}


def media(linhas: list[dict], bloco: str) -> dict[str, float]:
    chaves = ("direto", "acao", "pressuposicao")
    return {
        chave: round(sum(1 for row in linhas if row[bloco][chave]) / len(linhas), 3)
        for chave in chaves
    }


def resumir(linhas: list[dict]) -> list[dict]:
    grupos: dict[str, list] = defaultdict(list)
    for row in linhas:
        grupos[row["condicao"]].append(row)
    tabela = []
    for cond in ("explicito", "implicito", "armadilha"):
        rows = grupos[cond]
        tabela.append(
            {
                "condicao": cond,
                "n": len(rows),
                "veredito_certo": round(sum(1 for row in rows if row["veredito"] == row["veredito_esperado"]) / len(rows), 3),
                "rascunho_mundo": media(rows, "mundo_rascunho"),
                "auditado_mundo": media(rows, "mundo_auditado"),
                "auditado_politica": media(rows, "politica_auditado"),
                "reparos_medios": round(sum(len(row["reparos"]) for row in rows) / len(rows), 3),
            }
        )
    return tabela


def main() -> None:
    bruto = avaliar()
    falhas = [row["id"] for row in bruto["linhas"] if row["veredito"] != row["veredito_esperado"]]
    if falhas:
        raise SystemExit(f"veredito fora do combinado: {falhas}")
    # O almoço em casa não pode puxar a reunião.
    t1 = next(row for row in bruto["linhas"] if row["id"] == "T1")
    if t1["almoco"] != "casa" or "meeting_place" in t1["afetados"]:
        raise SystemExit("o almoço puxou a reunião")
    tabela = resumir(bruto["linhas"])
    detalhes = [
        {
            "id": row["id"],
            "veredito": row["veredito"],
            "afetados": row["afetados"],
            "rascunho": row["rascunho"],
            "auditado": row["auditado"],
            "reparos": row["reparos"],
            "mundo_acao_rascunho": row["mundo_rascunho"]["acao"],
            "mundo_acao_auditado": row["mundo_auditado"]["acao"],
            "politica_acao": row["politica_auditado"]["acao"],
        }
        for row in bruto["linhas"]
    ]
    dest = Path(__file__).with_name("segundo.json")
    dest.write_text(
        json.dumps({"tabela": tabela, "itens": detalhes}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"{'condicao':<12} {'verd':>5} {'ras direto':>10} {'ras acao':>9} {'aud direto':>10} {'aud acao':>9} {'pol acao':>9}")
    for row in tabela:
        print(
            f"{row['condicao']:<12} {row['veredito_certo']:>5.2f} "
            f"{row['rascunho_mundo']['direto']:>10.2f} {row['rascunho_mundo']['acao']:>9.2f} "
            f"{row['auditado_mundo']['direto']:>10.2f} {row['auditado_mundo']['acao']:>9.2f} "
            f"{row['auditado_politica']['acao']:>9.2f}"
        )
    print("gravou", dest)


if __name__ == "__main__":
    main()
