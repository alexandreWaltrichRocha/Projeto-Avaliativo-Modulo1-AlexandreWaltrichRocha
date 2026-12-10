"""
0_testar_ambiente.py  -  FASE 0: o ambiente esta pronto?
--------------------------------------------------------
Rode este arquivo ANTES dos outros:

    python scripts/0_testar_ambiente.py

(rode sempre da pasta raiz do projeto, a que tem o PASSO_A_PASSO.docx)

Ele confere, um por um, tudo de que o projeto precisa e diz o que fazer quando
algo estiver errado:

    1. versao do Python
    2. bibliotecas instaladas
    3. arquivo .env existe
    4. de onde virao os dados (Drive ou pasta data/)
    5. o MySQL esta ligado e a senha do .env esta certa
    6. o banco cartao_corporativo ja foi criado (sql/0_criar_banco.sql)

Quando todos mostrarem [OK], pode seguir para o 1_extrair.py.
"""

import importlib
import sys

import config

problemas = 0


def ok(texto):
    print(f"[OK]   {texto}")


def falhou(texto, dica):
    """Mostra o erro e a dica de como resolver."""
    global problemas
    problemas += 1
    print(f"[ERRO] {texto}")
    print(f"       -> {dica}")


# ---------------------------------------------------------------------------
# 1) Versao do Python
# ---------------------------------------------------------------------------
versao = sys.version_info
if versao >= (3, 10):
    ok(f"Python {versao.major}.{versao.minor}.{versao.micro}")
else:
    falhou(
        f"Python {versao.major}.{versao.minor} e muito antigo",
        "instale o Python 3.10 ou mais novo (python.org/downloads)",
    )


# ---------------------------------------------------------------------------
# 2) Bibliotecas
# ---------------------------------------------------------------------------
BIBLIOTECAS = [
    # (nome para importar, nome para o pip)
    ("gdown", "gdown"),
    ("pandas", "pandas"),
    ("mysql.connector", "mysql-connector-python"),
    ("matplotlib", "matplotlib"),
    ("seaborn", "seaborn"),
    ("ipykernel", "ipykernel"),
]
for modulo, pacote in BIBLIOTECAS:
    try:
        importlib.import_module(modulo)
        ok(f"biblioteca {pacote}")
    except ImportError:
        falhou(
            f"biblioteca {pacote} nao encontrada",
            "ative o ambiente virtual (.venv) e rode: pip install -r requirements.txt",
        )


# ---------------------------------------------------------------------------
# 3) Arquivo .env
# ---------------------------------------------------------------------------
if (config.PASTA_RAIZ / ".env").exists():
    ok("arquivo .env encontrado")
else:
    falhou(
        "arquivo .env nao encontrado",
        "copie o modelo:  copy .env.example .env   e preencha a sua senha do MySQL",
    )


# ---------------------------------------------------------------------------
# 4) Dados: pasta data/ ou Google Drive
# ---------------------------------------------------------------------------
csvs = list(config.PASTA_DADOS.glob(config.PADRAO_CSV))
zips = list(config.PASTA_DADOS.glob("*.zip"))
if zips or len(csvs) >= config.QTD_MESES:
    ok("os dados ja estao na pasta data/ (o download do Drive sera pulado)")
else:
    ok("os dados serao baixados do Drive pelo 1_extrair.py")


# ---------------------------------------------------------------------------
# 5) Conexao com o servidor MySQL  (sem escolher o banco ainda)
# ---------------------------------------------------------------------------
try:
    import mysql.connector

    servidor = {k: v for k, v in config.MYSQL_CONFIG.items() if k != "database"}
    conexao = mysql.connector.connect(**servidor)
    versao_mysql = getattr(conexao, "server_info", None) or conexao.get_server_info()
    ok(f"conectou no MySQL {versao_mysql} "
       f"({servidor['host']}:{servidor['port']}, usuario {servidor['user']})")

    # -----------------------------------------------------------------------
    # 6) O banco existe?
    # -----------------------------------------------------------------------
    cursor = conexao.cursor()
    cursor.execute("SHOW DATABASES LIKE %s", (config.MYSQL_CONFIG["database"],))
    if cursor.fetchone():
        ok(f"banco '{config.MYSQL_CONFIG['database']}' existe")
    else:
        falhou(
            f"banco '{config.MYSQL_CONFIG['database']}' ainda nao existe",
            "rode o sql/0_criar_banco.sql no MySQL Workbench",
        )
    cursor.close()
    conexao.close()

except ImportError:
    pass  # a biblioteca ja foi reportada no passo 2
except Exception as erro:
    falhou(
        f"nao foi possivel conectar ao MySQL: {erro}",
        "o MySQL esta ligado? A senha no .env esta certa? "
        "(veja a tabela de erros comuns no PASSO_A_PASSO.docx)",
    )


# ---------------------------------------------------------------------------
print()
if problemas == 0:
    print("Tudo certo! Pode rodar:  python scripts/1_extrair.py")
else:
    print(f"{problemas} problema(s) para resolver. Corrija e rode este teste de novo.")
    sys.exit(1)
