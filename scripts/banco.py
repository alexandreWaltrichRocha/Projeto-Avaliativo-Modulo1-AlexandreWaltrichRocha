"""
banco.py
--------
Uma CLASSE que organiza tudo o que fazemos com o MySQL.

Por que uma classe? Porque a conexao e as funcoes que usam a conexao ficam
"juntas" num objeto so. Em vez de passar a conexao de funcao em funcao,
criamos o objeto uma vez e chamamos os metodos dele:

    from banco import BancoMySQL

    banco = BancoMySQL()                          # abre a conexao
    banco.executar("DELETE FROM silver_orgao")    # roda um comando
    df = banco.consultar("SELECT * FROM silver_orgao")  # SELECT -> DataFrame
    banco.fechar()                                # fecha a conexao
"""

from decimal import Decimal

import mysql.connector
import pandas as pd
from mysql.connector import Error

from config import MYSQL_CONFIG


class BancoMySQL:
    """Conexao com o MySQL + metodos utilitarios."""

    def __init__(self, configuracao=None):
        # Se nao passar nada, usa as credenciais do .env (config.py)
        self.configuracao = configuracao or MYSQL_CONFIG
        self.conexao = self.conectar()

    # ------------------------------------------------------------------
    def conectar(self):
        """Abre a conexao com o MySQL. Se falhar, mostra um erro claro."""
        try:
            return mysql.connector.connect(**self.configuracao)
        except Error as erro:
            raise RuntimeError(
                "Nao foi possivel conectar ao MySQL em "
                f"{self.configuracao['host']}:{self.configuracao['port']} / "
                f"database '{self.configuracao['database']}'. Verifique o .env "
                "e se voce ja rodou o script 'sql/0_criar_banco.sql'. "
                f"Detalhe: {erro}"
            ) from erro

    # ------------------------------------------------------------------
    def executar(self, sql, parametros=None):
        """
        Executa UM comando (INSERT, UPDATE, DELETE, CREATE, TRUNCATE...).
        'parametros' e uma tupla com os valores dos %s do comando.
        Devolve quantas linhas foram afetadas.
        """
        cursor = self.conexao.cursor()
        cursor.execute(sql, parametros)
        self.conexao.commit()
        linhas_afetadas = cursor.rowcount
        cursor.close()
        return linhas_afetadas

    # ------------------------------------------------------------------
    def inserir_em_lote(self, sql_insert, linhas):
        """
        Insere varias linhas de uma vez (muito mais rapido que uma a uma).
        'linhas' e uma lista de tuplas; 'sql_insert' usa %s nos valores.
        """
        if not linhas:
            return
        cursor = self.conexao.cursor()
        cursor.executemany(sql_insert, linhas)
        self.conexao.commit()
        cursor.close()

    # ------------------------------------------------------------------
    def consultar(self, sql, parametros=None):
        """Roda um SELECT e devolve o resultado como DataFrame do pandas."""
        cursor = self.conexao.cursor()
        cursor.execute(sql, parametros)
        colunas = [descricao[0] for descricao in cursor.description]
        dados = cursor.fetchall()
        cursor.close()
        tabela = pd.DataFrame(dados, columns=colunas)
        # O MySQL devolve DECIMAL como objeto Decimal; convertemos para
        # float para o pandas e o matplotlib conseguirem fazer contas/graficos.
        for coluna in tabela.columns:
            if tabela[coluna].map(lambda v: isinstance(v, Decimal)).any():
                tabela[coluna] = tabela[coluna].astype(float)
        return tabela

    # ------------------------------------------------------------------
    def registrar_log(self, etapa, tabela, linhas):
        """Grava na tabela log_carga o que cada etapa do pipeline fez."""
        self.executar(
            "INSERT INTO log_carga (etapa, tabela, linhas) VALUES (%s, %s, %s)",
            (etapa, tabela, linhas),
        )

    # ------------------------------------------------------------------
    def fechar(self):
        """Fecha a conexao (boa pratica: sempre fechar no final)."""
        if self.conexao.is_connected():
            self.conexao.close()
