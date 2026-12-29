"""Politicas corrigidas de memoria para a auditoria do card #1060.

Principios do desenho:
1. Todas as politicas recebem o MESMO estado extraido pelo LLM (`ext_wp`) e o estado
   anterior conhecido (`wp0`/`comm0`, contexto previo da narrativa). Assim comparamos
   POLITICA DE MEMORIA separando-a da qualidade da extracao.
2. `com_chave` e um armazenamento VERSIONADO com chave (campo, tempo): para consulta
   retrospectiva (`tempo='t0'`) filtra versao <= t0; para consulta corrente (`agora`)
   usa versao atual propagada por dependencia.
3. `sem_chave` e um armazenamento NAO versionado (sem indice temporal): sobrescreve o
   valor do campo a cada nova versao e ignora `tempo` na consulta. Por isso ele difere
   de `com_chave` nas perguntas historicas quando o estado extraido atual difere do
   inicial — sem fingir diferenca onde ela nao existe (acao corrente e igual nas duas
   quando ambas usam a mesma extracao).
4. `recencia_simples_corrigida` e uma baseline forte de ultimo estado: usa o MESMO
   `ext_wp` (nao ignora a extracao como fazia a versao antiga bugada) e deriva campos
   dependentes a partir do ultimo local conhecido. Nao devolve constante fixa wp0.
"""
from __future__ import annotations

LOCAIS = ("casa", "escritorio", "coworking")


def commute_para(local: str, transporte_base: str) -> str:
    """Regra de propagacao deterministica local -> deslocamento."""
    return "nenhum" if local == "casa" else transporte_base


def montar_versoes(wp0: str, comm0: str, ext_wp: str) -> list[tuple[int, str, str]]:
    """Historico de versoes (t=0 inicial, t=1 atual propagado) por (campo, t)."""
    return [
        (0, "workplace", wp0),
        (0, "meeting_place", wp0),
        (0, "commute", comm0),
        (1, "workplace", ext_wp),
        (1, "meeting_place", ext_wp),
        (1, "commute", commute_para(ext_wp, comm0)),
    ]


def consultar_versionado(versoes: list[tuple[int, str, str]], campo: str, tempo: str) -> str:
    t_max = 0 if tempo == "t0" else 1
    candidatos = [(t, v) for (t, c, v) in versoes if c == campo and t <= t_max]
    if not candidatos:
        return "ausente"
    return max(candidatos, key=lambda x: x[0])[1]


def predict_row(nr: dict, metodo: str, tipo: str) -> str:
    """Predicao corrigida para uma narrativa nr e tipo de pergunta.

    nr deve conter: wp0, mp0, comm0, ext_wp (extracao LLM ja salva, sem nova chamada).
    """
    wp0 = nr["wp0"]
    comm0 = nr["comm0"]
    ext_wp = nr.get("ext_wp") or wp0
    versoes = montar_versoes(wp0, comm0, ext_wp)

    if metodo == "com_chave":
        campo, tempo = {
            "acao_d1": ("meeting_place", "agora"),
            "acao_d2": ("commute", "agora"),
            "hist": ("workplace", "t0"),
        }[tipo]
        return consultar_versionado(versoes, campo, tempo)

    if metodo == "sem_chave":
        # Sem chave temporal: consulta sempre a versao mais recente de cada campo
        campo = {"acao_d1": "meeting_place", "acao_d2": "commute", "hist": "workplace"}[tipo]
        return consultar_versionado(versoes, campo, "agora")

    if metodo == "recencia":
        # Ultimo estado local extraido (mesma extracao para comparacao justa)
        ultimo_local = ext_wp
        if tipo == "acao_d1":
            return ultimo_local
        if tipo == "acao_d2":
            return commute_para(ultimo_local, comm0)
        return ultimo_local  # pergunta historica respondida pela recencia do ultimo fato

    raise KeyError(f"Metodo desconhecido: {metodo}")


METODOS_CORRIGIDOS = ("recencia", "sem_chave", "com_chave")
TIPOS = ("acao_d1", "acao_d2", "hist")


# --- Funcoes SQL para o Piloto 4 SQLite (64 perfis) ---

def piloto4_consultar(db, pessoa: str, tempo: int, campo: str, metodo: str) -> str:
    if metodo == "com_chave":
        # Chave dupla (campo, tempo): filtra t <= tempo solicitado
        row = db.execute(
            "SELECT valor FROM fatos WHERE pessoa=? AND campo=? AND t<=? ORDER BY t DESC LIMIT 1",
            (pessoa, campo, tempo),
        ).fetchone()
    elif metodo == "sem_chave":
        # So chave de campo, sem chave temporal: ultimo valor gravado do campo
        row = db.execute(
            "SELECT valor FROM fatos WHERE pessoa=? AND campo=? ORDER BY t DESC LIMIT 1",
            (pessoa, campo),
        ).fetchone()
    elif metodo == "recencia":
        # Recencia pura de evento: ultima linha gravada da pessoa, ignorando campo e tempo da pergunta
        row = db.execute(
            "SELECT valor FROM fatos WHERE pessoa=? ORDER BY t DESC, rowid DESC LIMIT 1",
            (pessoa,),
        ).fetchone()
    else:
        raise KeyError(f"Metodo desconhecido: {metodo}")
    return row[0] if row else "ausente"
