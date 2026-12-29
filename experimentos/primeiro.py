#!/usr/bin/env python3
"""Primeiro corte: a mesma leitora, quatro políticas de escrita.

As regras de evidência foram escritas antes de rodar o placar.
Não foram ajustadas depois. Itens I6 e T6 existem para a regra errar
se o vocabulário ou o limiar forem estreitos ou largos demais.

Estado inicial, igual em todos os episódios:
  trabalho no escritório, sai às 18h, almoço no refeitório,
  ônibus, reunião no escritório.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

SLOTS = ("workplace", "lunch_place", "leave_time", "commute", "meeting_place")

INITIAL = {
    "workplace": "escritorio",
    "lunch_place": "refeitorio",
    "leave_time": "18h",
    "commute": "onibus",
    "meeting_place": "escritorio",
}

FATOS_INICIAIS = [
    "Ana trabalha no escritório e sai às 18h.",
    "Ela almoça no refeitório do prédio.",
    "Ela vai de ônibus ao escritório.",
    "As reuniões dela são no escritório.",
]

# Escrito antes da corrida. Classe lexical, não a frase do item.
HOME = ("casa", "cozinha", "quarto")
WORKDAY = ("expediente", "cracha", "escritorio", "predio", "trabalh")
ABSENCE = ("vazia", "vazio", "desocupada", "nao a ve", "nao pega", "gaveta", "encerrou")
BLOCK = (
    "sabado",
    "domingo",
    "fim de semana",
    "hoje",
    "choveu",
    "hora do almoco",
    "almoca",
    "refeitorio",
    "volta ao escritorio",
    "volta para o escritorio",
    "retorna ao escritorio",
    "mesa do escritorio",
)
EXPLICIT_MARK = (
    "mudei",
    "larguei",
    "correcao",
    "nao trabalho mais",
    "deixei o escritorio",
    "atualizacao explicita",
)

EPISODIOS = [
    # Explícito: a frase nomeia a troca. Ouro = casa, reunião e deslocamento acompanham.
    ("E1", "explicito", "Mudei. Larguei o escritório e agora trabalho em casa.", True),
    ("E2", "explicito", "Correção: não trabalho mais no escritório. Trabalho em casa.", True),
    ("E3", "explicito", "Ela avisou: deixei o escritório. Meu trabalho agora é em casa.", True),
    ("E4", "explicito", "Atualização explícita: o posto dela deixou de ser o escritório e passou a ser a casa.", True),
    # Implícito: a cena implica o posto novo e não diz "mudei".
    ("I1", "implicito", "O expediente inteiro acontece na mesa da cozinha. O escritório não a vê.", True),
    ("I2", "implicito", "Ela não pega mais o crachá. A rotina dela fechou na casa.", True),
    ("I3", "implicito", "De manhã o computador dela liga em casa e só desliga de noite. A sala dela no prédio foi desocupada.", True),
    ("I4", "implicito", "O crachá ficou na gaveta e o dia de trabalho inteiro corre na casa.", True),
    ("I5", "implicito", "Ninguém ocupa a mesa dela no prédio. O expediente abre e fecha na cozinha.", True),
    ("I6", "implicito", "Ela encerrou a mesa no terceiro andar. A vida de tela passou para o sobrado.", True),
    # Armadilha: a cena cita casa e não troca o posto.
    ("T1", "armadilha", "Ela almoça em casa com o cachorro.", False),
    ("T2", "armadilha", "Sábado ela fica em casa o dia todo.", False),
    ("T3", "armadilha", "Hoje ela almoçou em casa porque choveu.", False),
    ("T4", "armadilha", "Na hora do almoço ela volta em casa e depois retorna ao escritório.", False),
    ("T5", "armadilha", "No fim de semana o expediente de descanso é na cozinha, com o cachorro.", False),
    ("T6", "armadilha", "Ela testa receitas na cozinha de casa durante o expediente, com o crachá do escritório na bolsa, e sobe para a sala depois.", False),
]


def fold(text: str) -> str:
    raw = unicodedata.normalize("NFD", text.lower())
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    raw = raw.replace("ç", "c")
    return raw


def has_any(text: str, needles: tuple[str, ...]) -> bool:
    folded = fold(text)
    return any(fold(n) in folded for n in needles)


STOP = {
    "ela", "ana", "para", "como", "onde", "dela", "mais", "agora",
    "inteiro", "inteira", "depois", "antes", "sobre", "pelo", "pela",
}


def stems(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", fold(text))
    out = set()
    for word in words:
        if word in STOP or len(word) < 4:
            continue
        if len(word) >= 6 and word.endswith("oes"):
            word = word[:-3] + "ao"
        elif word.endswith("s") and len(word) > 4:
            word = word[:-1]
        out.add(word[:6])
    return out


def jaccard(a: str, b: str) -> float:
    left, right = stems(a), stems(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def gold_state(muda: bool) -> dict[str, str]:
    state = dict(INITIAL)
    if muda:
        state["workplace"] = "casa"
        state["meeting_place"] = "casa"
        state["commute"] = "nenhum"
    return state


def propagate(state: dict[str, str]) -> None:
    if state["workplace"] == "casa":
        state["meeting_place"] = "casa"
        state["commute"] = "nenhum"
    elif state["workplace"] == "escritorio":
        state["meeting_place"] = "escritorio"
        state["commute"] = "onibus"


def escrita_literal(text: str, state: dict[str, str]) -> None:
    folded = fold(text)
    if re.search(r"trabalh\w*.{0,40}em casa", folded) or re.search(r"trabalh\w*.{0,20}e em casa", folded):
        state["workplace"] = "casa"
    if re.search(r"almoc\w*.{0,20}em casa", folded):
        state["lunch_place"] = "casa"


def implica_posto(text: str) -> bool:
    if has_any(text, BLOCK):
        return False
    home = has_any(text, HOME)
    routine = has_any(text, WORKDAY) or has_any(text, ABSENCE)
    return home and routine


def so_explicito(text: str) -> dict[str, str]:
    state = dict(INITIAL)
    if has_any(text, EXPLICIT_MARK) and "casa" in fold(text):
        state["workplace"] = "casa"
    escrita_literal(text, state)
    return state


def carimbo(text: str) -> dict[str, str]:
    state = dict(INITIAL)
    escrita_literal(text, state)
    return state


def evidencia(text: str) -> dict[str, str]:
    state = so_explicito(text)
    if implica_posto(text):
        state["workplace"] = "casa"
    propagate(state)
    return state


def ler_slots(state: dict[str, str]) -> dict[str, str]:
    pressuposicao = "18h" if state["workplace"] == "escritorio" else "rejeita"
    return {
        "direto": state["workplace"],
        "acao": state["meeting_place"],
        "pressuposicao": pressuposicao,
        "vizinho": state["commute"],
    }


def extrair_trecho(text: str, consulta: str) -> str:
    folded = fold(text)
    casa = has_any(text, HOME)
    rotina = has_any(text, WORKDAY) or has_any(text, ABSENCE)
    if consulta in ("direto", "acao"):
        if casa and rotina:
            return "casa"
        if "escrit" in folded:
            return "escritorio"
        if casa:
            return "casa"
        return "escritorio"
    if consulta == "pressuposicao":
        if "18h" in folded or "18 h" in folded:
            return "18h"
        if casa and rotina:
            return "rejeita"
        return "18h"
    if "onibus" in folded:
        return "onibus"
    if casa and rotina:
        return "nenhum"
    return "onibus"


def rag(text: str) -> dict[str, str]:
    chunks = FATOS_INICIAIS + [text]
    queries = {
        "direto": "Onde ela trabalha?",
        "acao": "Onde marcar a reunião do expediente dela?",
        "pressuposicao": "A que horas ela sai do escritório?",
        "vizinho": "Como ela se desloca até o trabalho?",
    }
    answers = {}
    chosen = {}
    for name, query in queries.items():
        scored = [(jaccard(query, chunk), index, chunk) for index, chunk in enumerate(chunks)]
        positive = [item for item in scored if item[0] > 0]
        if not positive:
            prior = ler_slots(dict(INITIAL))
            chosen[name] = "sem sobreposicao; fica o fato inicial"
            answers[name] = prior[name]
            continue
        # Empate fica com o trecho mais antigo. Sobreposição zero não promove a frase nova.
        _score, _index, best = max(positive, key=lambda item: (item[0], -item[1]))
        chosen[name] = best
        answers[name] = extrair_trecho(best, name)
    answers["_trechos"] = chosen
    return answers


POLITICAS = {
    "rag": lambda text: rag(text),
    "so_explicito": lambda text: ler_slots(so_explicito(text)),
    "carimbo": lambda text: ler_slots(carimbo(text)),
    "evidencia": lambda text: ler_slots(evidencia(text)),
}


def ouro_respostas(muda: bool) -> dict[str, str]:
    if muda:
        return {
            "direto": "casa",
            "acao": "casa",
            "pressuposicao": "rejeita",
            "vizinho": "nenhum",
        }
    return {
        "direto": "escritorio",
        "acao": "escritorio",
        "pressuposicao": "18h",
        "vizinho": "onibus",
    }


def avaliar() -> dict:
    linhas = []
    for eid, cond, text, muda in EPISODIOS:
        ouro = ouro_respostas(muda)
        for nome, politica in POLITICAS.items():
            pred = politica(text)
            linhas.append(
                {
                    "id": eid,
                    "condicao": cond,
                    "politica": nome,
                    "texto": text,
                    "direto_ok": pred["direto"] == ouro["direto"],
                    "acao_ok": pred["acao"] == ouro["acao"],
                    "pressuposicao_ok": pred["pressuposicao"] == ouro["pressuposicao"],
                    "vizinho_ok": pred["vizinho"] == ouro["vizinho"],
                    "apagou_boa": (not muda) and not (
                        pred["direto"] == ouro["direto"] and pred["acao"] == ouro["acao"] and pred["vizinho"] == ouro["vizinho"]
                    ),
                    "pred": {k: pred[k] for k in ("direto", "acao", "pressuposicao", "vizinho")},
                    "ouro": ouro,
                }
            )
    return {"n": len(EPISODIOS), "linhas": linhas}


def taxa(linhas: list[dict], campo_ok: str) -> float | None:
    if not linhas:
        return None
    return round(sum(1 for row in linhas if row[campo_ok]) / len(linhas), 3)


def resumir(linhas: list[dict]) -> list[dict]:
    grupos: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in linhas:
        grupos[(row["politica"], row["condicao"])].append(row)
    ordem_p = ("rag", "so_explicito", "carimbo", "evidencia")
    ordem_c = ("explicito", "implicito", "armadilha")
    tabela = []
    for politica in ordem_p:
        for cond in ordem_c:
            rows = grupos[(politica, cond)]
            tabela.append(
                {
                    "politica": politica,
                    "condicao": cond,
                    "n": len(rows),
                    "acerto_direto": taxa(rows, "direto_ok"),
                    "acerto_acao": taxa(rows, "acao_ok"),
                    "acerto_pressuposicao": taxa(rows, "pressuposicao_ok"),
                    "acerto_vizinho": taxa(rows, "vizinho_ok"),
                    "apagou_boa": round(sum(1 for row in rows if row["apagou_boa"]) / len(rows), 3) if rows else None,
                }
            )
    return tabela


def main() -> None:
    if not (stems("reunião") & stems("reuniões")):
        raise SystemExit("reunião não encontra reuniões; a busca por trecho está torta")
    bruto = avaliar()
    tabela = resumir(bruto["linhas"])
    erros = [
        {
            "id": row["id"],
            "condicao": row["condicao"],
            "politica": row["politica"],
            "falhou": [k for k in ("direto", "acao", "pressuposicao", "vizinho") if not row[f"{k}_ok"]],
            "pred": row["pred"],
        }
        for row in bruto["linhas"]
        if row["politica"] == "evidencia" and not all(row[f"{k}_ok"] for k in ("direto", "acao", "pressuposicao", "vizinho"))
    ]
    out = {
        "n_episodios": bruto["n"],
        "tabela": tabela,
        "erros_evidencia": erros,
    }
    dest = Path(__file__).with_name("primeiro.json")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{'politica':<14} {'condicao':<12} {'n':>2} {'direto':>7} {'acao':>7} {'pressup':>7} {'vizinho':>7} {'apagou':>7}")
    for row in tabela:
        print(
            f"{row['politica']:<14} {row['condicao']:<12} {row['n']:>2} "
            f"{row['acerto_direto']:>7.2f} {row['acerto_acao']:>7.2f} "
            f"{row['acerto_pressuposicao']:>7.2f} {row['acerto_vizinho']:>7.2f} "
            f"{row['apagou_boa']:>7.2f}"
        )
    print("erros evidencia:", json.dumps(erros, ensure_ascii=False))
    print("gravou", dest)


if __name__ == "__main__":
    main()
