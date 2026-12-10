"""
transformacoes.py
-----------------
FUNCOES REUTILIZAVEIS de transformacao.

A mesma "receita" de limpeza aparece varias vezes no projeto (converter
dinheiro, converter data, tratar codigos especiais...). Em vez de copiar e
colar, escrevemos UMA funcao e chamamos quantas vezes precisar.

Ha dois tipos de funcao aqui:
  1) funcoes que MONTAM um pedaco de SQL (usadas no 2_transformar.py);
  2) funcoes Python comuns (usadas no notebook de analise).
"""


# ===========================================================================
# 1) Funcoes que montam pedacos de SQL
# ===========================================================================
def sql_texto_para_decimal(coluna):
    """
    Dinheiro em texto -> numero DECIMAL.
    Exemplo: "1.500,50" -> 1500.50
      - TRIM tira espacos;  NULLIF transforma '' em NULL;
      - tira o ponto de milhar e troca a virgula por ponto;
      - CAST converte o texto para DECIMAL.
    """
    return (
        f"CAST(REPLACE(REPLACE(NULLIF(TRIM({coluna}), ''), '.', ''), ',', '.')"
        f" AS DECIMAL(12,2))"
    )


def sql_texto_para_data(coluna):
    """
    Data em texto DD/MM/AAAA -> tipo DATE.
    Exemplo: "26/11/2024" -> 2024-11-26
    """
    return f"STR_TO_DATE(NULLIF(TRIM({coluna}), ''), '%d/%m/%Y')"


def sql_mes_ano_para_data(coluna_mes, coluna_ano):
    """
    Mes e ano em colunas separadas -> DATE no dia 1 do mes.
    Exemplo: mes "01" e ano "2025" -> 2025-01-01
    Usa CONCAT para montar o texto "01/01/2025" e depois converte.
    """
    return (
        f"STR_TO_DATE(CONCAT('01/', TRIM({coluna_mes}), '/', TRIM({coluna_ano})),"
        f" '%d/%m/%Y')"
    )


def sql_codigo_ou_nulo(coluna):
    """
    O Portal usa codigos NEGATIVOS no lugar do CNPJ/CPF quando nao ha
    favorecido de verdade:
        -1  = SEM INFORMACAO
        -2  = NAO SE APLICA (saques em dinheiro)
        -11 = Sigiloso
    Esses codigos viram NULL (vazio) na camada Silver.
    """
    return (
        f"CASE WHEN TRIM({coluna}) LIKE '-%' OR TRIM({coluna}) = '' "
        f"THEN NULL ELSE TRIM({coluna}) END"
    )


# ===========================================================================
# 2) Funcoes Python comuns
# ===========================================================================
def valor_br_para_float(texto):
    """Converte '1.500,50' (texto) em 1500.5 (float). Vazio vira None."""
    if texto is None or str(texto).strip() == "":
        return None
    return float(str(texto).replace(".", "").replace(",", "."))


def formatar_reais(valor):
    """Formata um numero como moeda brasileira: 1234.5 -> 'R$ 1.234,50'."""
    texto = f"{float(valor):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")
