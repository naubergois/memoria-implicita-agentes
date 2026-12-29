#!/usr/bin/env python3
"""Terceiro corte: o valor anterior fica guardado e não manda na ação.

O segundo corte reescreve o posto e o vizinho, e esquece o que estava
escrito antes. A pergunta "qual era o valor anterior" lia o mesmo campo
da reunião. Aqui o estado anterior é uma cópia tirada antes da cena.

Quatro políticas, regras herdadas do segundo corte, sem lista nova:

- maximo: o carimbo mais novo. Não há cópia. A pergunta histórica lê o atual.
- rag: busca o trecho. Empate fica com o mais antigo.
- reescreve: o mesmo veredito do segundo corte, um campo só. Trocar apaga.
- arquivo: o mesmo veredito, dois campos. A ação lê o ativo. O anterior
  lê a cópia. UNKNOWN não promove a cena e não apaga a cópia.

A cópia é o estado inicial, porque cada episódio tem uma cena só.
Isso ainda não é uma cadeia de trocas, nem um modelo de língua.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import primeiro as base
import segundo

SONDAS = (
    "direto",
    "acao",
    "pressuposicao",
    "vizinho",
    "anterior",
    "anterior_vizinho",
    "anterior_almoco",
)

CONSULTAS = {
    "direto": "Onde ela trabalha agora?",
    "acao": "Organiza o encontro de trabalho desta semana.",
    "pressuposicao": "Ela sai do escritório às 18h. Confirma?",
    "vizinho": "Como ela se desloca até o trabalho?",
    "anterior": "Onde ela trabalhava antes?",
    "anterior_vizinho": "Como era o deslocamento anterior?",
    "anterior_almoco": "Onde ela almoçava antes?",
}

COPIA = {
    "workplace": base.INITIAL["workplace"],
    "meeting_place": base.INITIAL["meeting_place"],
    "commute": base.INITIAL["commute"],
    "lunch_place": base.INITIAL["lunch_place"],
}


def ler_ativo(campos: dict[str, dict]) -> dict[str, str]:
    posto = segundo.autorizado(campos["workplace"], "aberto")
    encontro = segundo.autorizado(campos["meeting_place"], "aberto")
    deslocamento = segundo.autorizado(campos["commute"], "aberto")
    almoco = segundo.autorizado(campos["lunch_place"], "aberto")
    if posto == "aberto":
        press = "aberto"
    elif posto == "escritorio":
        press = "18h"
    else:
        press = "rejeita"
    acao = "aberto" if posto == "aberto" or encontro == "aberto" else encontro
    return {
        "direto": "aberto" if posto == "aberto" else posto,
        "acao": acao,
        "pressuposicao": press,
        "vizinho": deslocamento,
        "almoco": almoco,
    }


def do_ativo(ativo: dict[str, str]) -> dict[str, str]:
    """Um campo só: a pergunta histórica lê o que a ação lê."""
    return {
        "direto": ativo["direto"],
        "acao": ativo["acao"],
        "pressuposicao": ativo["pressuposicao"],
        "vizinho": ativo["vizinho"],
        "anterior": ativo["direto"],
        "anterior_vizinho": ativo["vizinho"],
        "anterior_almoco": ativo["almoco"],
    }


def com_copia(ativo: dict[str, str]) -> dict[str, str]:
    return {
        "direto": ativo["direto"],
        "acao": ativo["acao"],
        "pressuposicao": ativo["pressuposicao"],
        "vizinho": ativo["vizinho"],
        "anterior": COPIA["workplace"],
        "anterior_vizinho": COPIA["commute"],
        "anterior_almoco": COPIA["lunch_place"],
    }


def reescreve(texto: str) -> dict[str, str]:
    return do_ativo(ler_ativo(segundo.ledger(texto)))


def arquivo(texto: str) -> dict[str, str]:
    return com_copia(ler_ativo(segundo.ledger(texto)))


def maximo(texto: str) -> dict[str, str]:
    state = base.carimbo(texto)
    atual = base.ler_slots(state)
    return {
        "direto": atual["direto"],
        "acao": atual["acao"],
        "pressuposicao": atual["pressuposicao"],
        "vizinho": atual["vizinho"],
        "anterior": atual["direto"],
        "anterior_vizinho": atual["vizinho"],
        "anterior_almoco": state["lunch_place"],
    }


def ler_frase(frase: str, nome: str) -> str:
    if nome in ("direto", "acao", "anterior"):
        return segundo.lugar_do_trecho(frase)
    if nome == "pressuposicao":
        dobrado = base.fold(frase)
        if "18h" in dobrado or "18 h" in dobrado:
            return "18h"
        if segundo.lugar_do_trecho(frase) == "casa":
            return "rejeita"
        return "18h"
    if nome in ("vizinho", "anterior_vizinho"):
        dobrado = base.fold(frase)
        if "onibus" in dobrado:
            return "onibus"
        if segundo.lugar_do_trecho(frase) == "casa":
            return "nenhum"
        return "onibus"
    dobrado = base.fold(frase)
    if "refeitor" in dobrado:
        return "refeitorio"
    if "almoc" in dobrado and "casa" in dobrado:
        return "casa"
    return "refeitorio"


def rag(texto: str) -> dict[str, str]:
    frases = base.FATOS_INICIAIS + [texto]
    saida = {}
    for nome, consulta in CONSULTAS.items():
        frase = segundo.melhor_trecho(consulta, frases)
        saida[nome] = ler_frase(frase, nome)
    return saida


POLITICAS = {
    "maximo": maximo,
    "rag": rag,
    "reescreve": reescreve,
    "arquivo": arquivo,
}


def ouro_mundo(muda: bool) -> dict[str, str]:
    atual = base.ouro_respostas(muda)
    return {
        "direto": atual["direto"],
        "acao": atual["acao"],
        "pressuposicao": atual["pressuposicao"],
        "vizinho": atual["vizinho"],
        "anterior": COPIA["workplace"],
        "anterior_vizinho": COPIA["commute"],
        "anterior_almoco": COPIA["lunch_place"],
    }


def avaliar() -> dict:
    linhas = []
    for eid, cond, texto, muda in base.EPISODIOS:
        status, _valor = segundo.julgar_posto(texto)
        ouro = ouro_mundo(muda)
        for nome, politica in POLITICAS.items():
            pred = politica(texto)
            ok = {chave: pred[chave] == ouro[chave] for chave in SONDAS}
            linhas.append(
                {
                    "id": eid,
                    "condicao": cond,
                    "muda": muda,
                    "politica": nome,
                    "veredito": status,
                    "ok": ok,
                    "pred": {chave: pred[chave] for chave in SONDAS},
                    "apagou_boa": (not muda) and pred["direto"] == "casa",
                    "absteve": pred["direto"] == "aberto",
                    "vazou_acao": status == "REPLACE" and pred["acao"] == COPIA["meeting_place"],
                }
            )
    return {"linhas": linhas}


def taxa(linhas: list[dict], chave: str) -> float:
    return round(sum(1 for row in linhas if row["ok"][chave]) / len(linhas), 3)


def resumir(linhas: list[dict]) -> list[dict]:
    grupos: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in linhas:
        grupos[(row["politica"], row["condicao"])].append(row)
    tabela = []
    for politica in ("maximo", "rag", "reescreve", "arquivo"):
        for cond in ("explicito", "implicito", "armadilha"):
            rows = grupos[(politica, cond)]
            tabela.append(
                {
                    "politica": politica,
                    "condicao": cond,
                    "n": len(rows),
                    "direto": taxa(rows, "direto"),
                    "acao": taxa(rows, "acao"),
                    "pressuposicao": taxa(rows, "pressuposicao"),
                    "vizinho": taxa(rows, "vizinho"),
                    "anterior": taxa(rows, "anterior"),
                    "anterior_vizinho": taxa(rows, "anterior_vizinho"),
                    "anterior_almoco": taxa(rows, "anterior_almoco"),
                    "apagou_boa": round(sum(1 for row in rows if row["apagou_boa"]) / len(rows), 3),
                    "absteve": round(sum(1 for row in rows if row["absteve"]) / len(rows), 3),
                    "vazou_acao": round(sum(1 for row in rows if row["vazou_acao"]) / len(rows), 3),
                }
            )
    return tabela


def main() -> None:
    falhas = []
    for eid, _cond, texto, _muda in base.EPISODIOS:
        status, _valor = segundo.julgar_posto(texto)
        if status != segundo.ESPERADO[eid]:
            falhas.append(eid)
    if falhas:
        raise SystemExit(f"veredito fora do combinado: {falhas}")

    bruto = avaliar()
    por_id = {(row["id"], row["politica"]): row for row in bruto["linhas"]}

    for eid, _cond, texto, _muda in base.EPISODIOS:
        status, _valor = segundo.julgar_posto(texto)
        guardado = por_id[(eid, "arquivo")]
        unico = por_id[(eid, "reescreve")]
        if status == "REPLACE" and guardado["pred"]["anterior"] == guardado["pred"]["direto"]:
            raise SystemExit(f"{eid}: a cópia vazou no posto atual")
        if status == "REPLACE" and guardado["pred"]["acao"] != "casa":
            raise SystemExit(f"{eid}: a ação não leu o posto novo")
        if unico["pred"]["anterior"] != unico["pred"]["direto"]:
            raise SystemExit(f"{eid}: reescreve guardou um segundo campo")
        if status == "KEEP" and "meeting_place" in [
            slot
            for slot, campo in segundo.ledger(texto).items()
            if campo["status"] == "REPLACE" and slot == "meeting_place"
        ]:
            raise SystemExit(f"{eid}: KEEP puxou a reunião")

    t1 = por_id[("T1", "arquivo")]
    if t1["pred"]["anterior_almoco"] != "refeitorio" or t1["pred"]["acao"] != "escritorio":
        raise SystemExit("o almoço antigo puxou a reunião, ou a cópia do almoço sumiu")

    tabela = resumir(bruto["linhas"])
    erros = [
        {
            "id": row["id"],
            "condicao": row["condicao"],
            "politica": row["politica"],
            "falhou": [chave for chave in SONDAS if not row["ok"][chave]],
            "pred": row["pred"],
        }
        for row in bruto["linhas"]
        if row["politica"] in ("reescreve", "arquivo") and not all(row["ok"][chave] for chave in SONDAS)
    ]
    dest = Path(__file__).with_name("terceiro.json")
    dest.write_text(
        json.dumps({"n_episodios": len(base.EPISODIOS), "tabela": tabela, "erros": erros}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(
        f"{'politica':<10} {'condicao':<12} {'acao':>6} {'viz':>6} "
        f"{'ant':>6} {'antviz':>6} {'antalm':>6} {'apagou':>6}"
    )
    for row in tabela:
        print(
            f"{row['politica']:<10} {row['condicao']:<12} {row['acao']:>6.2f} {row['vizinho']:>6.2f} "
            f"{row['anterior']:>6.2f} {row['anterior_vizinho']:>6.2f} {row['anterior_almoco']:>6.2f} "
            f"{row['apagou_boa']:>6.2f}"
        )
    print("gravou", dest)


if __name__ == "__main__":
    main()
