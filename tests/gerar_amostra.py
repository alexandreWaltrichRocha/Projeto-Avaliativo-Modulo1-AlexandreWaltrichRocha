"""
gerar_amostra.py
----------------
Gera uma AMOSTRA SINTETICA (dados inventados) no mesmo formato dos arquivos do
Portal da Transparencia: 12 CSVs mensais dentro de um cpgf_2025.zip.

Para que serve: testar o pipeline inteiro (Raw -> Silver) sem depender do
Google Drive e sem usar dados reais. Ela alimenta os testes automaticos e o CI.

Formato reproduzido: separador ";", todos os campos entre aspas, encoding
latin-1, fim de linha CRLF, valores com virgula decimal e datas DD/MM/AAAA.
Inclui os casos especiais do dado real: codigos -1 (sem informacao), -2 (saque)
e -11 (sigilo), pessoa fisica (CPF mascarado), compra internacional e sigilosas.

Uso:
    python tests/gerar_amostra.py                  # cria data/cpgf_2025.zip
    python tests/gerar_amostra.py outra/pasta.zip  # cria em outro caminho
"""

import io
import random
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

CABECALHO = [
    "CÓDIGO ÓRGÃO SUPERIOR", "NOME ÓRGÃO SUPERIOR", "CÓDIGO ÓRGÃO", "NOME ÓRGÃO",
    "CÓDIGO UNIDADE GESTORA", "NOME UNIDADE GESTORA", "ANO EXTRATO", "MÊS EXTRATO",
    "CPF PORTADOR", "NOME PORTADOR", "CNPJ OU CPF FAVORECIDO", "NOME FAVORECIDO",
    "TRANSAÇÃO", "DATA TRANSAÇÃO", "VALOR TRANSAÇÃO",
]

# (cod superior, nome superior, cod orgao, nome orgao, cod ug, nome ug) - tudo inventado
UNIDADES = [
    ("10000", "Ministerio Ficticio A", "10001", "Orgao Ficticio A1", "100001", "UNIDADE TESTE A1-01"),
    ("10000", "Ministerio Ficticio A", "10001", "Orgao Ficticio A1", "100002", "UNIDADE TESTE A1-02"),
    ("10000", "Ministerio Ficticio A", "10002", "Orgao Ficticio A2", "100003", "UNIDADE TESTE A2-01"),
    ("20000", "Ministerio Ficticio B", "20001", "Orgao Ficticio B1", "200001", "UNIDADE TESTE B1-01"),
]
PORTADORES = [f"PORTADOR TESTE {i:02d}" for i in range(1, 9)]
EMPRESAS = [(f"{i:08d}000{i % 90 + 10}", f"EMPRESA FICTICIA {i:02d} LTDA") for i in range(1, 16)]
PESSOAS = [(f"***.{i:03d}.{i + 100:03d}-**", f"PESSOA FICTICIA {i:02d}") for i in range(1, 6)]

LINHAS_POR_MES = 40
MESES = range(1, 13)
ANO = 2025


def _valor(rng):
    """Valor em reais com 2 casas (sorteia mais compras pequenas que grandes)."""
    faixa = rng.choice([(5, 200), (5, 200), (200, 1000), (1000, 4000)])
    return Decimal(rng.randint(faixa[0] * 100, faixa[1] * 100)) / 100


def _data_compra(rng, mes):
    """Data da compra: do proprio mes do extrato ou do mes anterior (como no dado real)."""
    ano, m = (ANO, mes) if rng.random() < 0.6 else ((ANO, mes - 1) if mes > 1 else (ANO - 1, 12))
    return f"{rng.randint(1, 28):02d}/{m:02d}/{ano}"


def gerar_linhas(rng, mes):
    """Gera as linhas (listas de 15 textos) de um mes e conta os casos especiais."""
    linhas, valor_total, sigilosas = [], Decimal("0"), 0
    for _ in range(LINHAS_POR_MES):
        sup_cod, sup_nome, org_cod, org_nome, ug_cod, ug_nome = rng.choice(UNIDADES)
        base = [sup_cod, sup_nome, org_cod, org_nome, ug_cod, ug_nome, str(ANO), f"{mes:02d}"]
        valor = _valor(rng)
        sorteio = rng.random()
        portador = rng.choice(PORTADORES)
        cpf = f"***.{PORTADORES.index(portador) + 1:03d}.999-**"
        if sorteio < 0.15:      # transacao sigilosa: sem portador, favorecido e data
            resto = ["", "Sigiloso", "-11", "Sigiloso", "Informações protegidas por sigilo", "", ""]
            sigilosas += 1
        elif sorteio < 0.22:    # saque em dinheiro: favorecido "nao se aplica"
            resto = [cpf, portador, "-2", "Não se aplica", "SAQUE CASH/ATM BB", _data_compra(rng, mes), ""]
        elif sorteio < 0.27:    # compra internacional sem favorecido
            resto = [cpf, portador, "-1", "Sem informação", "COMPRA A/V - INT$ - APRES", _data_compra(rng, mes), ""]
        elif sorteio < 0.35:    # compra de pessoa fisica (CPF mascarado)
            doc, nome = rng.choice(PESSOAS)
            resto = [cpf, portador, doc, nome, "COMPRA A/V - R$ - APRES", _data_compra(rng, mes), ""]
        else:                   # compra normal em empresa (CNPJ)
            doc, nome = rng.choice(EMPRESAS)
            resto = [cpf, portador, doc, nome, "COMPRA A/V - R$ - APRES", _data_compra(rng, mes), ""]
        resto[-1] = f"{valor:.2f}".replace(".", ",")
        valor_total += valor
        linhas.append(base + resto)
    return linhas, valor_total, sigilosas


def _csv_em_bytes(linhas):
    """Monta o CSV no formato do Portal: aspas em tudo, ';', CRLF, latin-1."""
    def linha(campos):
        return ";".join('"' + c + '"' for c in campos)
    texto = "\r\n".join([linha(CABECALHO)] + [linha(l) for l in linhas]) + "\r\n"
    return texto.encode("latin-1")


def gerar_zip(caminho_zip, semente=42):
    """Cria o .zip com os 12 CSVs e devolve as estatisticas esperadas."""
    rng = random.Random(semente)
    caminho_zip = Path(caminho_zip)
    caminho_zip.parent.mkdir(parents=True, exist_ok=True)
    stats = {"linhas": 0, "sigilosas": 0, "valor_total": Decimal("0"), "meses": 0}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for mes in MESES:
            linhas, valor, sig = gerar_linhas(rng, mes)
            z.writestr(f"{ANO}{mes:02d}_CPGF.csv", _csv_em_bytes(linhas))
            stats["linhas"] += len(linhas)
            stats["sigilosas"] += sig
            stats["valor_total"] += valor
            stats["meses"] += 1
    caminho_zip.write_bytes(buffer.getvalue())
    return stats


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else "data/cpgf_2025.zip"
    resumo = gerar_zip(destino)
    print(f"Amostra sintetica criada em {destino}: {resumo['linhas']} linhas, "
          f"{resumo['sigilosas']} sigilosas, valor total {resumo['valor_total']}")
