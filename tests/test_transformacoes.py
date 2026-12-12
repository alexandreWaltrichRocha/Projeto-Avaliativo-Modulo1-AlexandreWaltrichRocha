"""Testes unitarios das funcoes de scripts/transformacoes.py (nao usam banco)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import transformacoes as t  # noqa: E402


def test_valor_br_para_float_converte_virgula_decimal():
    assert t.valor_br_para_float("1272,97") == 1272.97


def test_valor_br_para_float_remove_ponto_de_milhar():
    assert t.valor_br_para_float("1.500,50") == 1500.5


def test_valor_br_para_float_vazio_vira_none():
    assert t.valor_br_para_float("") is None
    assert t.valor_br_para_float("   ") is None
    assert t.valor_br_para_float(None) is None


def test_formatar_reais_usa_padrao_brasileiro():
    assert t.formatar_reais(1234.5) == "R$ 1.234,50"
    assert t.formatar_reais(0) == "R$ 0,00"
    assert t.formatar_reais(122252502.30) == "R$ 122.252.502,30"


def test_sql_texto_para_decimal_trata_milhar_vazio_e_virgula():
    sql = t.sql_texto_para_decimal("valor_transacao")
    assert "NULLIF(TRIM(valor_transacao), '')" in sql   # vazio vira NULL
    assert "REPLACE" in sql and "DECIMAL(12,2)" in sql


def test_sql_texto_para_data_usa_formato_dia_mes_ano():
    assert "'%d/%m/%Y'" in t.sql_texto_para_data("data_transacao")


def test_sql_mes_ano_para_data_monta_dia_1():
    sql = t.sql_mes_ano_para_data("mes_extrato", "ano_extrato")
    assert "CONCAT('01/'" in sql


def test_sql_codigo_ou_nulo_zera_codigos_negativos():
    sql = t.sql_codigo_ou_nulo("doc_favorecido")
    assert "LIKE '-%'" in sql and "THEN NULL" in sql
