"""
validar.py
----------
Confere a QUALIDADE dos dados depois que o pipeline rodou.

A ideia: provar, com numeros, que a camada SILVER e uma versao correta da
camada RAW (nada se perdeu, nada foi duplicado, nada ficou "solto").

Como rodar (da pasta raiz do projeto, depois dos scripts 1 e 2):
    python scripts/validar.py

Cada verificacao mostra [OK] ou [FALHA]. Se alguma falhar, o script termina
com codigo de saida 1 (util para automatizar).
"""

import sys

from banco import BancoMySQL
from transformacoes import sql_texto_para_decimal

# (descricao, SQL que devolve UMA linha com duas colunas: obtido, esperado)
# Verificacoes de "bate com a RAW": o obtido (Silver) deve ser igual ao esperado (Raw).
BATE_COM_A_RAW = [
    (
        "Transacoes: Silver tem o mesmo numero de linhas da Raw",
        "SELECT (SELECT COUNT(*) FROM silver_transacao), (SELECT COUNT(*) FROM raw_cpgf)",
    ),
    (
        "Valor total: soma da Silver = soma da Raw (convertida de texto)",
        "SELECT (SELECT SUM(valor) FROM silver_transacao), "
        f"(SELECT SUM({sql_texto_para_decimal('valor_transacao')}) FROM raw_cpgf)",
    ),
    (
        "Orgaos: um registro por codigo de orgao da Raw",
        "SELECT (SELECT COUNT(*) FROM silver_orgao), "
        "(SELECT COUNT(DISTINCT TRIM(cod_orgao)) FROM raw_cpgf)",
    ),
    (
        "Unidades gestoras: uma por codigo de UG da Raw",
        "SELECT (SELECT COUNT(*) FROM silver_unidade_gestora), "
        "(SELECT COUNT(DISTINCT TRIM(cod_unidade_gestora)) FROM raw_cpgf)",
    ),
    (
        "Favorecidos: um por CNPJ/CPF da Raw (sem os codigos negativos)",
        "SELECT (SELECT COUNT(*) FROM silver_favorecido), "
        "(SELECT COUNT(DISTINCT TRIM(doc_favorecido)) FROM raw_cpgf "
        " WHERE doc_favorecido NOT LIKE '-%')",
    ),
    (
        "Extratos: 12 meses carregados (jan a dez de 2025)",
        "SELECT (SELECT COUNT(DISTINCT data_extrato) FROM silver_transacao), 12",
    ),
]

# Verificacoes de "nao deve existir nenhum": o SQL conta problemas e o esperado e 0.
NAO_DEVE_EXISTIR = [
    (
        "Unidade gestora sem orgao (FK orfa)",
        "SELECT COUNT(*) FROM silver_unidade_gestora u "
        "LEFT JOIN silver_orgao o ON u.cod_orgao = o.cod_orgao WHERE o.cod_orgao IS NULL",
    ),
    (
        "Transacao sem unidade gestora (FK orfa)",
        "SELECT COUNT(*) FROM silver_transacao t "
        "LEFT JOIN silver_unidade_gestora u ON t.cod_ug = u.cod_ug WHERE u.cod_ug IS NULL",
    ),
    (
        "Transacao com favorecido que nao existe (FK orfa)",
        "SELECT COUNT(*) FROM silver_transacao t "
        "LEFT JOIN silver_favorecido f ON t.cod_favorecido = f.cod_favorecido "
        "WHERE t.cod_favorecido IS NOT NULL AND f.cod_favorecido IS NULL",
    ),
    (
        "Codigos falsos de favorecido (-1, -2, -11) que sobraram na Silver",
        "SELECT COUNT(*) FROM silver_favorecido WHERE cod_favorecido LIKE '-%'",
    ),
    (
        "Transacao com valor menor ou igual a zero",
        "SELECT COUNT(*) FROM silver_transacao WHERE valor <= 0",
    ),
    (
        "Transacao sigilosa que ainda mostra o nome do portador",
        "SELECT COUNT(*) FROM silver_transacao WHERE sigilosa = 1 AND nome_portador IS NOT NULL",
    ),
    (
        "Transacao sigilosa com favorecido ou data preenchidos",
        "SELECT COUNT(*) FROM silver_transacao WHERE sigilosa = 1 "
        "AND (cod_favorecido IS NOT NULL OR data_transacao IS NOT NULL)",
    ),
]


def valor_unico(banco, sql):
    """Roda o SQL e devolve a primeira linha como lista de valores."""
    tabela = banco.consultar(sql)
    return [tabela.iloc[0, i] for i in range(tabela.shape[1])]


def main():
    banco = BancoMySQL()
    falhas = 0
    print("Validacao da camada Silver\n" + "-" * 60)

    for descricao, sql in BATE_COM_A_RAW:
        obtido, esperado = valor_unico(banco, sql)
        # compara com folga de 1 centavo (valores em float vindos do DECIMAL)
        ok = abs(float(obtido) - float(esperado)) < 0.005
        falhas += 0 if ok else 1
        print(f"[{'OK' if ok else 'FALHA'}] {descricao}")
        print(f"       Silver = {obtido:,.2f}   |   Esperado = {esperado:,.2f}")

    for descricao, sql in NAO_DEVE_EXISTIR:
        problemas = int(valor_unico(banco, sql)[0])
        ok = problemas == 0
        falhas += 0 if ok else 1
        print(f"[{'OK' if ok else 'FALHA'}] {descricao}: {problemas} encontrado(s)")

    banco.fechar()
    print("-" * 60)
    total = len(BATE_COM_A_RAW) + len(NAO_DEVE_EXISTIR)
    if falhas:
        print(f"RESULTADO: {falhas} de {total} verificacoes FALHARAM.")
        sys.exit(1)
    print(f"RESULTADO: as {total} verificacoes passaram. A Silver e fiel a Raw.")


if __name__ == "__main__":
    main()
