"""
config.py
---------
Parametros do projeto + leitura do arquivo .env (credenciais do MySQL).

Nada de senha escrita no codigo: ela fica no .env, que NAO vai para o Git.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos do projeto
# ---------------------------------------------------------------------------
# Este arquivo fica em scripts/, entao a raiz do projeto e a pasta "de cima".
PASTA_RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = PASTA_RAIZ / "data"                 # .zip e .csv (fora do Git)
PASTA_GRAFICOS = PASTA_RAIZ / "graficos"          # PNGs exportados pelo notebook


# ---------------------------------------------------------------------------
# Leitura simples do arquivo .env (sem biblioteca externa)
# ---------------------------------------------------------------------------
def carregar_env():
    """Le o arquivo .env (se existir) e coloca as variaveis em os.environ."""
    arquivo_env = PASTA_RAIZ / ".env"
    if not arquivo_env.exists():
        return
    for linha in arquivo_env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        # ignora linhas vazias e comentarios
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip())


carregar_env()


# ---------------------------------------------------------------------------
# Credenciais do MySQL (vem do .env)
# ---------------------------------------------------------------------------
MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "localhost"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", ""),
    "database": os.environ.get("MYSQL_DATABASE", "cartao_corporativo"),
}


# ---------------------------------------------------------------------------
# O que vamos baixar e processar
# ---------------------------------------------------------------------------
ANO = "2025"

# ID da PASTA do Google Drive onde estao os dados (ja vem preenchido).
# (e o pedaco do link depois de /folders/)
#   https://drive.google.com/drive/folders/ESTE_PEDACO_AQUI
DRIVE_PASTA_ID = "1zJAPGUq1R5fG7YNHejEEaltxXUDOU4bu"

# Na pasta do Drive esta o cpgf_2025.zip. Dentro dele ha 1 CSV por mes:
# 202501_CPGF.csv, 202502_CPGF.csv, ... Todos tem as MESMAS 15 colunas
# e vao para a MESMA tabela raw_cpgf.
PADRAO_CSV = "*_CPGF.csv"
QTD_MESES = 12             # quantos CSVs esperamos encontrar
TABELA_RAW = "raw_cpgf"

# Caracteristicas dos CSVs do Portal da Transparencia
CSV_SEPARADOR = ";"
CSV_ENCODING = "latin-1"   # acentuacao no padrao ISO-8859-1

# Quantas linhas ler/inserir por vez (para nao estourar a memoria)
TAMANHO_BLOCO = 20_000
