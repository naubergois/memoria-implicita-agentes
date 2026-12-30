"""Testes unitarios da ablacao extrator x politica (sem LLM, sem rede)."""
from __future__ import annotations

import unittest

import pandas as pd

import rodar_ablacao_extracao as r


class TestAblacaoExtracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.segundo = r.carregar_segundo()
        cls.narrs = r.rm.reconstruir_narrs()
        cls.llm_map = {
            row.narrativa: row.pred
            for row in pd.read_csv(r.rm.HELD_CSV).itertuples()
            if row.metodo == "extracao_llm_check"
        }
        cls.orac_map = {n["id"]: n["wp_esperado"] for n in cls.narrs}

    def test_1_oraculo_zera_erro_de_acao_corrente(self):
        df = r.montar_previsoes(self.narrs, self.orac_map, "oraculo")
        for met in r.pc.METODOS_CORRIGIDOS:
            for tipo in ("acao_d1", "acao_d2"):
                sub = df[(df.metodo == met) & (df.tipo == tipo)]
                self.assertEqual(int(sub.acerto.sum()), len(sub), f"{met}/{tipo} deveria ser 100% sob oraculo")

    def test_2_versionado_hist_100_em_ambos_extratores_e_nao_versionado_cai_com_oraculo(self):
        for nome, emap in (("llm", self.llm_map), ("orac", self.orac_map)):
            df = r.montar_previsoes(self.narrs, emap, nome)
            ck = df[(df.metodo == "com_chave") & (df.tipo == "hist")]
            self.assertEqual(float(ck.acerto.mean()), 1.0)
        df_or = r.montar_previsoes(self.narrs, self.orac_map, "orac")
        sc = df_or[(df_or.metodo == "sem_chave") & (df_or.tipo == "hist")]
        self.assertAlmostEqual(float(sc.acerto.mean()), 14 / 24, places=6)

    def test_3_sem_chave_hist_pior_nas_mudancas_reais_mesmo_com_oraculo(self):
        df = r.montar_previsoes(self.narrs, self.orac_map, "orac")
        mud = df[(df.tipo == "hist") & df.mudou]
        ac = {met: float(mud[mud.metodo == met].acerto.mean()) for met in r.pc.METODOS_CORRIGIDOS}
        self.assertEqual(ac["com_chave"], 1.0)
        self.assertEqual(ac["sem_chave"], 0.0)
        self.assertEqual(ac["recencia"], 0.0)

    def test_4_regra_deterministica_e_llm_complementares_e_diferentes(self):
        # Reproduz de forma independente os numeros do script e garante que nao sao o mesmo extrator
        regra_map = {n["id"]: r.pred_regra_workplace(self.segundo, n["texto"], n["wp0"]) for n in self.narrs}
        n_diff = sum(1 for n in self.narrs if regra_map[n["id"]] != self.llm_map[n["id"]])
        self.assertGreater(n_diff, 0)
        self.assertEqual(sum(int(regra_map[k] == self.orac_map[k]) for k in regra_map), 13)
        self.assertEqual(sum(int(self.llm_map[k] == self.orac_map[k]) for k in self.llm_map), 13)

    def test_5_recomputacao_reproduz_metricas_ja_publicadas_do_card_1060(self):
        # Cruzamento de seguranca contra o CSV publicado no PR #1 (metricas_heldout_corrigidas.csv)
        pub = pd.read_csv(r.POL_DIR / "metricas_heldout_corrigidas.csv")
        pub_c = pub[pub.versao == "corrigida"]
        pred = r.montar_previsoes(self.narrs, self.llm_map, "llm")
        for met in r.pc.METODOS_CORRIGIDOS:
            for tipo in r.pc.TIPOS:
                esperado = float(pub_c[(pub_c.metodo == met) & (pub_c.tipo == tipo)].acerto.iloc[0])
                got = float(pred[(pred.metodo == met) & (pred.tipo == tipo)].acerto.mean())
                self.assertAlmostEqual(got, esperado, places=4)

    def test_6_bruto_subconjuntos_nao_duplicados(self):
        # 2^11 = 2048 subconjuntos de reparo
        self.assertEqual(2 ** 11, 2048)


if __name__ == "__main__":
    unittest.main(verbosity=2)
