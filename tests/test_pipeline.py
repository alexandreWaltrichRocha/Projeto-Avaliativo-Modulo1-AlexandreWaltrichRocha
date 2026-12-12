"""
Teste de ponta a ponta do pipeline (Raw -> Silver) com a AMOSTRA SINTETICA.

ATENCAO: este teste APAGA E RECARREGA as tabelas do banco configurado no .env
e usa a pasta data/. Por seguranca, so roda se CPGF_PIPELINE_TESTE=1 e se a
pasta data/ estiver vazia. No CI (GitHub Actions) isso e configurado sozinho.

Antes de rodar localmente: crie o banco (sql/0_criar_banco.sql) e use um MySQL
de teste. Exemplo:
    CPGF_PIPELINE_TESTE=1 pytest -v
"""

import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "tests"))

from gerar_amostra import gerar_zip  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("CPGF_PIPELINE_TESTE") != "1",
    reason="teste destrutivo: defina CPGF_PIPELINE_TESTE=1 para rodar (usa o banco e a pasta data/)",
)


def rodar(script):
    """Roda um script do pipeline e devolve o resultado (sem lancar excecao)."""
    return subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / script)],
        cwd=RAIZ, capture_output=True, text=True,
    )


def contagens():
    from banco import BancoMySQL
    banco = BancoMySQL()
    try:
        tabela = banco.consultar(
            "SELECT (SELECT COUNT(*) FROM raw_cpgf) AS raw, "
            "(SELECT COUNT(*) FROM silver_orgao) AS orgaos, "
            "(SELECT COUNT(*) FROM silver_unidade_gestora) AS ugs, "
            "(SELECT COUNT(*) FROM silver_favorecido) AS favorecidos, "
            "(SELECT COUNT(*) FROM silver_transacao) AS transacoes, "
            "(SELECT SUM(valor) FROM silver_transacao) AS valor, "
            "(SELECT COUNT(*) FROM silver_transacao WHERE sigilosa = 1) AS sigilosas"
        )
    finally:
        banco.fechar()
    return tabela.iloc[0].to_dict()


@pytest.fixture(scope="module")
def esperado():
    """Prepara a amostra em data/ e roda o pipeline pela primeira vez."""
    pasta = RAIZ / "data"
    if pasta.exists() and any(pasta.iterdir()):
        pytest.fail("a pasta data/ nao esta vazia: nao vou misturar a amostra com dados reais")
    stats = gerar_zip(pasta / "cpgf_2025.zip")
    for script in ("1_extrair.py", "2_transformar.py"):
        r = rodar(script)
        assert r.returncode == 0, f"{script} falhou:\n{r.stdout}\n{r.stderr}"
    return stats


def test_raw_tem_todas_as_linhas_dos_12_meses(esperado):
    assert esperado["meses"] == 12
    assert contagens()["raw"] == esperado["linhas"]


def test_silver_tem_uma_transacao_por_linha_da_raw(esperado):
    c = contagens()
    assert c["transacoes"] == c["raw"] == esperado["linhas"]


def test_valor_total_da_silver_bate_com_o_gerado(esperado):
    assert Decimal(str(contagens()["valor"])).quantize(Decimal("0.01")) == esperado["valor_total"]


def test_sigilosas_foram_marcadas(esperado):
    assert int(contagens()["sigilosas"]) == esperado["sigilosas"]


def test_tabelas_mae_foram_normalizadas(esperado):
    c = contagens()
    assert c["orgaos"] == 3          # 3 orgaos inventados
    assert c["ugs"] == 4             # 4 unidades gestoras inventadas
    assert 0 < c["favorecidos"] <= 20  # empresas + pessoas, sem os codigos negativos


def test_validacao_de_qualidade_passa(esperado):
    r = rodar("validar.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "verificacoes passaram" in r.stdout


def test_pipeline_e_idempotente_nao_duplica_ao_rodar_de_novo(esperado):
    antes = contagens()
    for script in ("1_extrair.py", "2_transformar.py"):
        assert rodar(script).returncode == 0
    assert contagens() == antes
