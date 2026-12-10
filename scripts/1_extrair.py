"""
1_extrair.py  -  FASE 1: Extracao e Camada RAW
----------------------------------------------
Passo a passo:
  1. Baixa a pasta de dados do Google Drive (o cpgf_2025.zip) para data/.
  2. Abre o .zip e deixa os 12 CSVs mensais (202501_CPGF.csv ...) em data/.
  3. Insere todas as linhas, SEM nenhuma alteracao, na tabela raw_cpgf.

A camada RAW e uma copia fiel do CSV: todas as colunas sao texto (VARCHAR).
A tabela ja foi criada pelo script sql/0_criar_banco.sql.

E o mesmo desenho do mini projeto (so que com mais arquivos).
Rode da pasta raiz do projeto:  python scripts/1_extrair.py
"""

import zipfile
from pathlib import Path

import gdown
import pandas as pd

import config
from banco import BancoMySQL


# ---------------------------------------------------------------------------
# Funcoes de apoio: o que ja existe na pasta data/?
# ---------------------------------------------------------------------------
def listar_csvs():
    """Devolve a lista (em ordem) dos CSVs mensais que estao em data/."""
    return sorted(config.PASTA_DADOS.glob(config.PADRAO_CSV))


def listar_zips():
    """Devolve a lista dos arquivos .zip que estao em data/."""
    return sorted(config.PASTA_DADOS.glob("*.zip"))


# ---------------------------------------------------------------------------
# Passo 1 - Baixar a pasta do Google Drive
# ---------------------------------------------------------------------------
def baixar_dados():
    """Baixa a pasta do Drive para data/ (so se os dados ainda nao estiverem la)."""
    config.PASTA_DADOS.mkdir(exist_ok=True)

    if listar_zips() or len(listar_csvs()) >= config.QTD_MESES:
        print("[1/3] Os dados ja estao na pasta data/ - pulando o download.")
        return

    print("[1/3] Baixando os dados da pasta do Google Drive...")
    try:
        gdown.download_folder(
            id=config.DRIVE_PASTA_ID, output=str(config.PASTA_DADOS), quiet=True
        )
    except Exception as erro:
        raise RuntimeError(
            "nao deu para baixar do Drive. Confira a internet, o DRIVE_PASTA_ID e se a "
            "pasta esta compartilhada como 'Qualquer pessoa com o link'. "
            f"Detalhe: {erro}"
        ) from erro


# ---------------------------------------------------------------------------
# Passo 2 - Tirar os CSVs de dentro do .zip
# ---------------------------------------------------------------------------
def extrair_zips():
    """Copia para data/ todos os CSVs que estiverem dentro dos arquivos .zip."""
    for caminho_zip in listar_zips():
        with zipfile.ZipFile(caminho_zip) as zip_aberto:
            for nome in zip_aberto.namelist():
                if not nome.lower().endswith(".csv"):
                    continue
                # Path(nome).name = so o nome do arquivo, sem subpastas
                destino = config.PASTA_DADOS / Path(nome).name
                destino.write_bytes(zip_aberto.read(nome))

    quantidade = len(listar_csvs())
    if quantidade < config.QTD_MESES:
        raise RuntimeError(
            f"esperava {config.QTD_MESES} CSVs em data/ e encontrei {quantidade}. "
            "Confira se a pasta do Drive tem o cpgf_2025.zip e se esta compartilhada "
            "como 'Qualquer pessoa com o link'. Se precisar, use o Plano B do "
            "PASSO_A_PASSO.docx."
        )
    print(f"[2/3] {quantidade} CSVs prontos na pasta data/.")


# ---------------------------------------------------------------------------
# Passo 3 - Carregar UM CSV na tabela RAW
# ---------------------------------------------------------------------------
def carregar_csv(banco, caminho_csv, tabela):
    """Le um CSV, em blocos, e insere tudo na tabela RAW.

    As colunas do CSV estao na MESMA ordem das colunas da tabela (definidas no
    0_criar_banco.sql). Por isso podemos inserir "na ordem", sem escrever o
    nome de cada coluna.
    """
    total = 0
    with pd.read_csv(
        caminho_csv,
        sep=config.CSV_SEPARADOR,       # colunas separadas por ";"
        encoding=config.CSV_ENCODING,   # acentuacao dos arquivos do governo
        dtype=str,                      # tudo como texto (camada RAW)
        keep_default_na=False,          # campo vazio continua "" (nao NaN)
        chunksize=config.TAMANHO_BLOCO,  # le em pedacos para poupar memoria
    ) as pedacos:
        for pedaco in pedacos:
            linhas = pedaco.values.tolist()
            marcadores = ", ".join(["%s"] * len(pedaco.columns))  # um %s por coluna
            comando = f"INSERT INTO {tabela} VALUES ({marcadores})"
            banco.inserir_em_lote(comando, linhas)
            total += len(linhas)

    print(f"      {caminho_csv.name}: {total} linhas")
    return total


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main():
    banco = None
    try:
        baixar_dados()
        extrair_zips()

        banco = BancoMySQL()

        print(f"[3/3] Carregando os CSVs na tabela {config.TABELA_RAW}...")
        # esvazia a tabela ANTES de carregar: rodar de novo nao duplica dados
        banco.executar(f"TRUNCATE TABLE {config.TABELA_RAW}")

        total_geral = 0
        for caminho_csv in listar_csvs():
            total_geral += carregar_csv(banco, caminho_csv, config.TABELA_RAW)

        banco.registrar_log("extrair", config.TABELA_RAW, total_geral)
        print(f"\nPronto! {total_geral} linhas na camada RAW.")
        print("Proximo passo: python scripts/2_transformar.py")

    except zipfile.BadZipFile:
        print("ERRO: o arquivo .zip esta corrompido. Apague a pasta data/ "
              "e rode de novo.")
    except Exception as erro:  # qualquer outro problema
        print(f"ERRO na extracao: {erro}")
    finally:
        if banco is not None:
            banco.fechar()


if __name__ == "__main__":
    main()
