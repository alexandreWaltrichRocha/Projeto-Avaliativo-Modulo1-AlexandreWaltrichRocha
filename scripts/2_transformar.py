"""
2_transformar.py  -  FASE 2: Transformacao e Camada SILVER
----------------------------------------------------------
Pega a tabela RAW (um CSV "achatado", tudo texto) e distribui os dados nas
4 tabelas SILVER (ja criadas, com PK/FK, pelo sql/0_criar_banco.sql):

    silver_orgao  ->  silver_unidade_gestora  ->  silver_transacao
                                silver_favorecido  ->  silver_transacao

A receita e simples: rodamos alguns comandos SQL, EM ORDEM.
  1. Esvaziamos as tabelas SILVER (para nao duplicar se rodar de novo).
  2. Carregamos primeiro as tabelas "mae" (orgao, unidade gestora,
     favorecido) e por ultimo a tabela "filha" (transacao).

As conversoes de tipo (texto -> DECIMAL, texto -> DATE ...) vem das funcoes
do arquivo transformacoes.py, assim nao repetimos a mesma formula.

Este script ja vem PRONTO: leia com calma, entenda cada SQL e rode (da pasta
raiz do projeto):  python scripts/2_transformar.py
"""

from banco import BancoMySQL
from transformacoes import (
    sql_codigo_ou_nulo,
    sql_mes_ano_para_data,
    sql_texto_para_data,
    sql_texto_para_decimal,
)


# ---------------------------------------------------------------------------
# 1) Esvaziar as tabelas SILVER (idempotencia).
#    Ordem importa por causa das FKs: apagamos as FILHAS antes das MAES.
# ---------------------------------------------------------------------------
LIMPAR_SILVER = [
    "DELETE FROM silver_transacao",
    "DELETE FROM silver_favorecido",
    "DELETE FROM silver_unidade_gestora",
    "DELETE FROM silver_orgao",
]


# ---------------------------------------------------------------------------
# 2) Tabelas MAE
#    O mesmo orgao aparece em milhares de linhas da RAW. O SELECT DISTINCT
#    deixa so uma linha por orgao. O INSERT IGNORE descarta repeticoes do
#    mesmo codigo (ex.: o nome mudou um pouco de um mes para outro).
# ---------------------------------------------------------------------------
SQL_ORGAO = """
INSERT IGNORE INTO silver_orgao
    (cod_orgao, nome_orgao, cod_orgao_superior, nome_orgao_superior)
SELECT DISTINCT
    TRIM(cod_orgao),
    TRIM(nome_orgao),
    TRIM(cod_orgao_superior),
    TRIM(nome_orgao_superior)
FROM raw_cpgf
"""

# Unidade gestora: mesma receita. A coluna cod_orgao e a FK que liga a unidade
# ao seu orgao.
SQL_UNIDADE_GESTORA = """
INSERT IGNORE INTO silver_unidade_gestora (cod_ug, nome_ug, cod_orgao)
SELECT DISTINCT
    TRIM(cod_unidade_gestora),
    TRIM(nome_unidade_gestora),
    TRIM(cod_orgao)
FROM raw_cpgf
"""

# Favorecido: so os "de verdade" (os codigos negativos -1, -2, -11 ficam de
# fora). CPF de pessoa vem mascarado com asteriscos: ***.123.456-**
SQL_FAVORECIDO = """
INSERT IGNORE INTO silver_favorecido
    (cod_favorecido, nome_favorecido, tipo_favorecido)
SELECT DISTINCT
    TRIM(doc_favorecido),
    TRIM(nome_favorecido),
    CASE WHEN doc_favorecido LIKE '*%' THEN 'PF' ELSE 'PJ' END
FROM raw_cpgf
WHERE doc_favorecido NOT LIKE '-%'
"""


# ---------------------------------------------------------------------------
# 3) Tabela FILHA: cada linha da RAW vira uma transacao tipada.
#    As chaves {} sao trocadas pelo SQL que cada funcao do transformacoes.py
#    devolve. Linha por linha:
#      cod_favorecido -> codigos negativos (-1, -2, -11) viram NULL
#      nome_portador  -> o texto 'Sigiloso' vira NULL (NULLIF)
#      data_extrato   -> mes + ano viram uma DATE no dia 1
#      data_transacao -> texto DD/MM/AAAA vira DATE (vazio vira NULL)
#      valor          -> texto '1.500,50' vira DECIMAL 1500.50
#      sigilosa       -> 1 quando o tipo comeca com 'Informa...', senao 0
# ---------------------------------------------------------------------------
SQL_TRANSACAO = f"""
INSERT INTO silver_transacao (
    cod_ug, cod_favorecido, nome_portador, tipo_transacao,
    data_extrato, data_transacao, valor, sigilosa
)
SELECT
    TRIM(cod_unidade_gestora),
    {sql_codigo_ou_nulo('doc_favorecido')},
    NULLIF(TRIM(nome_portador), 'Sigiloso'),
    TRIM(transacao),
    {sql_mes_ano_para_data('mes_extrato', 'ano_extrato')},
    {sql_texto_para_data('data_transacao')},
    {sql_texto_para_decimal('valor_transacao')},
    CASE WHEN transacao LIKE 'Informa%' THEN 1 ELSE 0 END
FROM raw_cpgf
"""

# Ordem de carga: maes primeiro, filha por ultimo
CARGAS = [
    ("silver_orgao", SQL_ORGAO),
    ("silver_unidade_gestora", SQL_UNIDADE_GESTORA),
    ("silver_favorecido", SQL_FAVORECIDO),
    ("silver_transacao", SQL_TRANSACAO),
]


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main():
    banco = None
    try:
        banco = BancoMySQL()

        print("[1/2] Limpando as tabelas SILVER...")
        for comando in LIMPAR_SILVER:
            banco.executar(comando)

        print("[2/2] Carregando RAW -> SILVER...")
        for tabela, comando in CARGAS:
            linhas = banco.executar(comando)
            banco.registrar_log("transformar", tabela, linhas)
            print(f"      {tabela}: {linhas} linhas")

        print("\nPronto! Camada SILVER carregada.")
        print("Proximo passo: abra o notebooks/3_analise.ipynb.")

    except Exception as erro:
        print(f"ERRO na transformacao: {erro}")
        print("Dica: rode um SELECT na raw_cpgf para investigar o dado que "
              "violou a regra (constraint).")
    finally:
        if banco is not None:
            banco.fechar()


if __name__ == "__main__":
    main()
