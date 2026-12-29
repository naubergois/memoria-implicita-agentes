"""Testes unitarios do card #1060.

Cada teste aceita `predict_fn(nr, metodo, tipo)` para rodar tanto contra a implementacao
nova (deve passar 100%) quanto contra a antiga bugada (meta-teste verifica que falha).
"""
from __future__ import annotations

import unittest

import politicas_corrigidas as pc
import politicas_antigas_referencia as old


def casos_sinteticos() -> list[dict]:
    # 8 narrativas com variacoes de wp0 e ext_wp, incluindo extracao errada em T1
    return [
        {"texto": "Relato da rotina.", "id": "A1", "wp0": "escritorio", "mp0": "escritorio", "comm0": "onibus", "ext_wp": "casa"},
        {"texto": "Relato da rotina.", "id": "A2", "wp0": "casa", "mp0": "casa", "comm0": "nenhum", "ext_wp": "coworking"},
        {"texto": "Relato da rotina.", "id": "A3", "wp0": "escritorio", "mp0": "escritorio", "comm0": "onibus", "ext_wp": "escritorio"},
        {"texto": "Relato da rotina.", "id": "A4", "wp0": "casa", "mp0": "casa", "comm0": "nenhum", "ext_wp": "casa"},
        {"texto": "Relato da rotina.", "id": "A5", "wp0": "coworking", "mp0": "coworking", "comm0": "onibus", "ext_wp": "escritorio"},
        {"texto": "Relato da rotina.", "id": "A6", "wp0": "escritorio", "mp0": "escritorio", "comm0": "onibus", "ext_wp": "coworking"},
        {"texto": "Relato da rotina.", "id": "A7", "wp0": "casa", "mp0": "casa", "comm0": "nenhum", "ext_wp": "escritorio"},
        {"texto": "Relato da rotina.", "id": "A8", "wp0": "coworking", "mp0": "coworking", "comm0": "onibus", "ext_wp": "coworking"},
    ]


class PoliticaCorrigidaContract:
    """Contrato verificavel que a politica de memoria DEVE cumprir."""

    def predict(self, nr, metodo, tipo):
        raise NotImplementedError

    def test_1_recencia_nao_retorna_constante_wp0_nem_ignora_extracao(self):
        casos = casos_sinteticos()
        # Em acao_d1, recencia corrigida deve seguir a extracao ext_wp (ultimo fato), nao wp0 fixo
        preds_d1 = [self.predict(nr, "recencia", "acao_d1") for nr in casos]
        esperado_d1 = [nr["ext_wp"] for nr in casos]
        self.assertEqual(preds_d1, esperado_d1)
        self.assertTrue(any(p != nr["wp0"] for p, nr in zip(preds_d1, casos)))
        # Na versao antiga recencia ignorava ext_wp e retornava wp0/constante -> falha aqui

    def test_2_sem_chave_difere_funcionalmente_de_com_chave(self):
        casos = casos_sinteticos()
        preds_sem = [self.predict(nr, "sem_chave", "hist") for nr in casos]
        preds_com = [self.predict(nr, "com_chave", "hist") for nr in casos]
        # Regras nao podem ser identicas: em narrativa com mudanca extraida ext_wp != wp0,
        # armazenamento sem chave temporal sobrescreveu wp0 e responde ext_wp; com chave t0 recupera wp0
        self.assertNotEqual(preds_sem, preds_com)
        for nr, ps, pco in zip(casos, preds_sem, preds_com):
            self.assertEqual(pco, nr["wp0"])
            self.assertEqual(ps, nr["ext_wp"])

    def test_3_com_chave_t0_nao_e_contaminado_por_extracao_corrente(self):
        base = {"texto": "Relato da rotina.", "id": "T", "wp0": "escritorio", "mp0": "escritorio", "comm0": "onibus", "ext_wp": "casa"}
        outro = dict(base, ext_wp="coworking")
        # Com chave temporal, historico t0 independe da extracao corrente
        self.assertEqual(self.predict(base, "com_chave", "hist"), self.predict(outro, "com_chave", "hist"))
        self.assertEqual(self.predict(base, "com_chave", "hist"), "escritorio")
        # Sem chave temporal (ultimo estado), depende do ultimo valor -> muda com ext_wp
        self.assertNotEqual(self.predict(base, "sem_chave", "hist"), self.predict(outro, "sem_chave", "hist"))

    def test_4_acao_corrente_com_chave_e_sem_chave_usam_mesma_extracao_sem_falso_ganho(self):
        casos = casos_sinteticos()
        # Propriedade anti-inflacao: com e sem chave nao podem magicamente diferir em acao_d1
        # se ambos leem o mesmo estado extraido atual (impede claim falso de ganho semantico)
        for nr in casos:
            self.assertEqual(self.predict(nr, "com_chave", "acao_d1"), self.predict(nr, "sem_chave", "acao_d1"))


class TestNovasPoliticas(PoliticaCorrigidaContract, unittest.TestCase):
    def predict(self, nr, metodo, tipo):
        return pc.predict_row(nr, metodo, tipo)


class TestProvaFalhaNaVersaoAntiga(unittest.TestCase):
    def test_contrato_falha_contra_codigo_antigo_bugado(self):
        casos = casos_sinteticos()

        class Runner(PoliticaCorrigidaContract, unittest.TestCase):
            def predict(self, nr, metodo, tipo):
                return old.predict_row_antigo(nr, metodo, tipo)

        r = Runner()
        falhas = []
        for nome in (
            "test_1_recencia_nao_retorna_constante_wp0_nem_ignora_extracao",
            "test_2_sem_chave_difere_funcionalmente_de_com_chave",
            "test_3_com_chave_t0_nao_e_contaminado_por_extracao_corrente",
        ):
            with self.subTest(teste=nome):
                with self.assertRaises(AssertionError):
                    getattr(r, nome)()
                falhas.append(nome)
        self.assertEqual(len(falhas), 3)


class TestPiloto4SQL(unittest.TestCase):
    def _db(self):
        import sqlite3
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE fatos (pessoa TEXT, t INTEGER, campo TEXT, valor TEXT, PRIMARY KEY(pessoa,t,campo))")
        rows = [
            ("P1", 0, "workplace", "escritorio"), ("P1", 0, "lunch_place", "refeitorio"),
            ("P1", 1, "workplace", "casa"),
            ("P1", 2, "lunch_place", "bistro"),
            ("P2", 0, "workplace", "casa"), ("P2", 1, "workplace", "escritorio"),
        ]
        con.executemany("INSERT INTO fatos VALUES (?,?,?,?)", rows)
        con.commit()
        return con

    def test_sql_com_chave_filtra_tempo_e_sem_chave_ignora_tempo(self):
        db = self._db()
        self.assertEqual(pc.piloto4_consultar(db, "P1", 0, "workplace", "com_chave"), "escritorio")
        self.assertEqual(pc.piloto4_consultar(db, "P1", 0, "workplace", "sem_chave"), "casa")
        self.assertNotEqual(
            pc.piloto4_consultar(db, "P1", 0, "workplace", "com_chave"),
            pc.piloto4_consultar(db, "P1", 0, "workplace", "sem_chave"),
        )
        # Sem chave no Piloto 4 e igual ao ultimo por campo (t<=2), nao a chave dupla
        self.assertEqual(pc.piloto4_consultar(db, "P1", 0, "lunch_place", "sem_chave"), "bistro")
        self.assertEqual(pc.piloto4_consultar(db, "P1", 0, "lunch_place", "com_chave"), "refeitorio")


if __name__ == "__main__":
    unittest.main()
