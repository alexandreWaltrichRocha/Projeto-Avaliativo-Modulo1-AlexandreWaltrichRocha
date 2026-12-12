# Transparência no Cartão Corporativo do Governo Federal (2025)

![CI](https://github.com/alexandreWaltrichRocha/Projeto-Avaliativo-Modulo1-AlexandreWaltrichRocha/actions/workflows/ci.yml/badge.svg)

**Autor(a):** Alexandre Waltrich Rocha · **Turma:** 09 · **Módulo 1:** Análise de Dados com Python

## 1. O problema

O Cartão de Pagamento do Governo Federal (CPGF), o "cartão corporativo", tem os seus gastos publicados mês a mês no Portal da Transparência. Os dados, porém, chegam **brutos**: um único arquivo "achatado" por mês, com nomes repetidos em milhares de linhas, códigos especiais no lugar de CNPJ/CPF, transações sigilosas e datas e valores em formato de texto. Este projeto transforma os 12 arquivos de 2025 em uma base confiável e organizada e a usa para responder, com evidências, a quatro perguntas: **quem gasta, quanto, com quem e quanto desse gasto o cidadão não consegue fiscalizar**. O público-alvo é a equipe de dados e a diretoria que precisa de informação confiável para decidir.

## 2. Tecnologias e técnicas

| Tecnologia | Para que usei |
|---|---|
| Python 3 | Linguagem do pipeline (scripts de extração e transformação) e do notebook de análise |
| pandas | Leitura dos CSVs em blocos (`chunksize`) e manipulação das tabelas de resultado |
| gdown | Download automático dos dados da pasta do Google Drive da turma |
| MySQL 8 | Banco de dados das camadas Raw, Silver e Gold |
| SQL | Criação do schema (PK, FK, `CHECK`, `NOT NULL`), carga `INSERT ... SELECT`, `JOIN`, `GROUP BY`, `HAVING`, `CASE`, VIEWs e tabelas agregadas |
| mysql-connector-python | Conexão do Python com o MySQL |
| matplotlib e seaborn | Gráficos exportados em PNG na pasta `graficos/` |
| Jupyter Notebook | Análise (SQL, tabelas, gráficos e conclusões) em `notebooks/3_analise.ipynb` |
| Arquitetura Medallion | Organização em camadas Raw → Silver → Gold |
| Docker Compose | Sobe o MySQL, o pipeline e o Jupyter com um único comando (`docker compose up --build`), igual em qualquer computador |
| Git e GitHub | Versionamento, com uma branch por etapa e commits curtos |

## 3. Arquitetura do pipeline

```text
Google Drive (cpgf_2025.zip, 12 CSVs)
        │  scripts/1_extrair.py  (gdown + pandas em blocos)
        ▼
RAW     raw_cpgf  →  cópia fiel dos CSVs, todas as colunas VARCHAR, sem constraints
        │  scripts/2_transformar.py  (INSERT ... SELECT + transformacoes.py)
        ▼
SILVER  silver_orgao, silver_unidade_gestora, silver_favorecido, silver_transacao
        │  notebooks/3_analise.ipynb  (JOIN + GROUP BY)
        ▼
GOLD    vw_transacao_completa, gold_gasto_orgao_mes (tabela), vw_gold_gasto_orgao_mes (VIEW),
        15 perguntas, 5 investigações e gráficos em graficos/
```

- **Raw:** preserva o dado original (separador `;`, encoding `latin-1`, vírgula decimal, datas `DD/MM/AAAA`), o que garante rastreabilidade e auditoria. A carga é idempotente (`TRUNCATE` antes de carregar) e, por isso, rodar de novo não duplica registros.
- **Silver:** limpa e tipa os dados (`DECIMAL`, `DATE`) e os divide em 4 tabelas com chaves e constraints. Os códigos falsos de favorecido (`-1`, `-2` e `-11`) viram `NULL`, e as transações sigilosas são marcadas com `sigilosa = 1`.
- **Gold:** consultas SQL que respondem às perguntas de negócio, mais um resumo mensal por órgão superior, gravado como **tabela** (uma "foto" dos números) e como **VIEW** (recalcula a cada uso).
- **Conferência do pipeline (12 meses):** 160.799 linhas na Raw → 160.799 transações na Silver (189 órgãos, 1.215 unidades gestoras e 38.482 favorecidos).

### Qualidade dos dados

O pipeline corrige as "armadilhas" do dado bruto, e o script `scripts/validar.py` **prova com números** que nada se perdeu no caminho.

| Problema no dado bruto | O que o pipeline faz |
|---|---|
| Valores em texto com vírgula (`1.272,97`) | Convertidos para `DECIMAL(12,2)` |
| Datas em texto `DD/MM/AAAA` e mês/ano separados | Convertidas para `DATE` (a do extrato vira o dia 1 do mês) |
| Códigos falsos no lugar do CNPJ/CPF (`-1`, `-2`, `-11`) | Viram `NULL` e não entram em `silver_favorecido` |
| Transações sigilosas (portador "Sigiloso", sem CPF e sem data) | Marcadas com `sigilosa = 1`, com os campos vazios como `NULL` |
| Órgão, unidade e favorecido repetidos em milhares de linhas | Normalizados em tabelas próprias, com `SELECT DISTINCT` e chaves |

O `validar.py` roda **13 verificações**, entre elas: mesmo número de linhas na Raw e na Silver (160.799), **soma dos valores idêntica** (R$ 122.252.502,30), contagem de órgãos, unidades e favorecidos igual à da Raw, 12 meses carregados, nenhuma chave estrangeira "órfã", nenhum código falso sobrando e nenhuma transação sigilosa mostrando dados que deveriam ser ocultos. Se qualquer uma falhar, o script termina com erro.

## 4. Diagrama Entidade-Relacionamento (DER)

![DER da camada Silver](docs/der.png)

**As 4 tabelas e as chaves**

- `silver_orgao`: **PK** `cod_orgao`. Guarda também o órgão superior (o "guarda-chuva", como um ministério).
- `silver_unidade_gestora`: **PK** `cod_ug`; **FK** `cod_orgao` → `silver_orgao`.
- `silver_favorecido`: **PK** `cod_favorecido` (CNPJ ou CPF mascarado, nunca os códigos negativos).
- `silver_transacao`: **PK** `id_transacao`; **FK** `cod_ug` → `silver_unidade_gestora` (obrigatória) e **FK** `cod_favorecido` → `silver_favorecido` (aceita `NULL`, pois saques e transações sigilosas não têm favorecido).

**Relacionamentos**

- **Órgão 1:N unidade gestora:** um órgão tem várias unidades gestoras, e cada unidade pertence a um só órgão.
- **Unidade gestora 1:N transação:** uma unidade faz várias transações com o cartão.
- **Favorecido 1:N transação:** um favorecido (empresa ou pessoa) recebe várias transações.
- **Órgão N:N favorecido:** um órgão paga a vários favorecidos e um favorecido recebe de vários órgãos. Como o modelo relacional não representa N:N diretamente, ela é **resolvida pela tabela `silver_transacao`**, que funciona como tabela associativa: ela guarda `cod_ug` (que leva ao órgão) e `cod_favorecido`. Para ver "quem pagou a quem" é preciso o `JOIN` das quatro tabelas.

**Constraints extras (8):** `NOT NULL` em `nome_orgao`, `nome_orgao_superior`, `nome_ug`, `cod_orgao` (da unidade) e `nome_favorecido`; `CHECK` em `tipo_favorecido IN ('PJ','PF')`, `valor > 0` e `sigilosa IN (0,1)`.

## 5. Como executar

> **Só quer ver os resultados?** O notebook já está executado: abra `notebooks/3_analise.ipynb` direto aqui no GitHub, sem instalar nada. Os gráficos estão na pasta `graficos/`.

Há duas formas. A **Opção 1 (Docker)** é a mais simples: não precisa instalar Python nem MySQL, nem criar o `.env`, e funciona igual em Windows, macOS e Linux.

### Opção 1: Docker (recomendada)

1. Instale o [Docker](https://www.docker.com/products/docker-desktop/) (Docker Desktop no Windows e no macOS) e deixe-o aberto.
2. Clone o repositório e entre na pasta:

   ```bash
   git clone https://github.com/alexandreWaltrichRocha/Projeto-Avaliativo-Modulo1-AlexandreWaltrichRocha.git
   cd Projeto-Avaliativo-Modulo1-AlexandreWaltrichRocha
   ```

3. Suba tudo com um único comando:

   ```bash
   docker compose up --build
   ```

   Ele sobe o MySQL, cria o banco e as tabelas, baixa os dados, carrega as camadas Raw e Silver, roda a validação (`validar.py`) e abre o Jupyter. **A primeira vez leva alguns minutos.**

4. Quando aparecer a mensagem `PRONTO! Abra no navegador`, abra: <http://localhost:8888/notebooks/notebooks/3_analise.ipynb> e use *Run > Run All Cells* para refazer a análise e os gráficos.

Para desligar, aperte `Ctrl+C` no terminal. Para desligar **e apagar o banco** (recomeçar do zero): `docker compose down -v`.

> A senha padrão do banco é `cpgf123` (só existe dentro do Docker). Para usar outra, crie um arquivo `.env` com a linha `MYSQL_PASSWORD=sua_senha`.
> Se o download do Google Drive falhar, copie o arquivo `cpgf_2025.zip` para uma pasta `data/` na raiz do projeto e rode o comando de novo: ele detecta o arquivo e pula o download.

### Opção 2: sem Docker (Python e MySQL instalados)

Pré-requisitos: **Python 3.10 a 3.13**, **Git** e **MySQL 8** em execução.

1. Clone o repositório e entre na pasta (comandos da opção 1).
2. Crie o ambiente virtual e instale as dependências:

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Crie o arquivo de credenciais a partir do modelo e coloque a **sua** senha do MySQL (o `.env` não vai para o Git):

   ```bash
   cp .env.example .env             # Windows: copy .env.example .env
   ```

4. Crie o banco e as tabelas (pelo MySQL Workbench: *File > Open SQL Script* e execute, ou pelo terminal):

   ```bash
   mysql -u root -p < sql/0_criar_banco.sql
   ```

5. Confira o ambiente:

   ```bash
   python scripts/0_testar_ambiente.py
   ```

6. Rode o pipeline, na ordem:

   ```bash
   python scripts/1_extrair.py      # baixa os dados do Drive e carrega a camada Raw
   python scripts/2_transformar.py  # carrega a camada Silver
   ```

7. Valide a qualidade dos dados (deve terminar com "as 13 verificações passaram"):

   ```bash
   python scripts/validar.py
   ```

8. Abra o notebook e execute as células de cima para baixo (isso também gera os PNGs em `graficos/`):

   ```bash
   jupyter notebook notebooks/3_analise.ipynb
   ```

Os scripts são **idempotentes**: pode rodar os passos 6, 7 e 8 mais de uma vez sem duplicar registros.

## 6. Principais insights

Todos os números abaixo vêm do notebook `notebooks/3_analise.ipynb` (a data usada é a do **extrato**, não a da compra).

### 1. O sigilo é grande e concentrado em dois órgãos

R$ 50,6 milhões (**41,4% do valor**) vêm de transações sigilosas, embora sejam só 24,0% das transações. A **Polícia Federal** (R$ 26,3 mi, 78,7% do seu gasto) e a **Presidência da República** (R$ 22,4 mi, 99,4% do seu gasto) respondem por cerca de **96%** de todo o sigilo.

![Gasto sigiloso](graficos/p13_gasto_sigiloso.png)

### 2. Mais da metade do dinheiro não tem destino identificado

R$ 66,8 milhões (**54,6%**) não trazem favorecido: **sigilo (41,4%)**, **saques (7,6%)** e **compras sem favorecido (5,6%)**. Só R$ 55,5 milhões (45,4%) têm favorecido identificado, e parte dele é uma intermediadora de pagamento, não o fornecedor final.

### 3. O gasto é concentrado em poucos órgãos

A **Polícia Federal** (R$ 33,4 mi) e a **Presidência** (R$ 22,6 mi) somam **45,8%** do total de R$ 122,3 milhões; os 10 maiores órgãos concentram cerca de 74,9%.

![Top 10 órgãos](graficos/p04_top10_orgaos.png)

### 4. O gasto cresce ao longo do ano e dispara em dezembro

O 4º trimestre (R$ 43,8 mi) é **2,5 vezes** o 1º (R$ 17,4 mi). Dezembro (R$ 19,5 mi) foi **54,9% maior** que novembro, e quatro órgãos explicam cerca de 69% dessa alta.

![Gasto por trimestre](graficos/p01_gasto_trimestre.png)

### 5. A maior "empresa" recebedora não é uma loja

A **Pagar.me** (R$ 607 mil, 631 vendas, 95 órgãos) é uma plataforma de pagamentos. Ao todo, **38 intermediadoras** receberam R$ 1,76 milhão (3,5% do pago a empresas), e o extrato mostra o nome delas, não o de quem vendeu.

### 6. Um valor se repete de forma estranha no sigilo

O valor **R$ 1.000,00** aparece em **72,3%** das transações sigilosas (27.961 de 38.663), quase todas na Polícia Federal (23.377) e na Presidência (3.282). É um ponto de atenção, não prova de irregularidade.

### 7. Há órgãos em que o sigilo é regra

Presidência (99,4%), Gabinete da Vice-Presidência (98,9%) e Polícia Federal (78,7%) ficam bem acima da média geral de 41,4%.

![Percentual sigiloso por órgão](graficos/p15_pct_sigiloso_orgao.png)

### 8. O IBGE saca muito mais dinheiro vivo que os demais

O IBGE sacou R$ 5,57 milhões, **63%** do seu gasto, e, junto com a Polícia Federal, responde por cerca de 83% de todo o valor sacado no ano.

## 7. Transparência: o que dá e o que não dá para fiscalizar

**O cidadão só consegue fiscalizar em parte.** Menos da metade do valor (45,4%) tem favorecido identificado. As transações sigilosas (41,4%) não trazem data, portador nem favorecido, e os saques e as compras internacionais (que vêm sempre sem favorecido) completam os 54,6% de destino desconhecido. O sigilo pode ter amparo legal, principalmente em atividades de segurança, mas a base não informa a justificativa, e o fato de o sigilo estar concentrado na Polícia Federal e na Presidência (e de um valor único, R$ 1.000,00, dominar as transações sigilosas) recomenda atenção da fiscalização. Em contrapartida, **dá para fiscalizar bem** o que é público: quem gastou, quanto, em que mês e em que tipo de transação.

## 8. Limitações e melhorias futuras

- A data do extrato **não é** a data da compra (o extrato de janeiro traz compras de novembro e dezembro de 2024); por isso as análises mensais usam `data_extrato`.
- A base **não informa o que foi comprado**, e o nome que consta como favorecido pode ser uma intermediadora de pagamento.
- Há **um único ano** (2025): não dá para dizer se os padrões, como o pico de dezembro, se repetem.
- A busca por intermediadoras é feita pelo **nome** (`LIKE`) e, por isso, é aproximada.
- **Melhorias:** incluir os anos anteriores para comparar sazonalidade; classificar os favorecidos por atividade econômica (CNAE) para ir além das intermediadoras; criar um painel (dashboard) a partir das tabelas Gold; agendar a carga mensal automaticamente; e executar o `validar.py` a cada carga, por exemplo em um fluxo de CI no GitHub Actions, para barrar dados quebrados.

## 9. Extra: práticas de DevOps

> Esta seção é um **extra**. Nada aqui altera ou substitui o que o enunciado pede (pipeline, notebook, DER e README); serve para mostrar que o projeto pode ser **reproduzido e verificado** em qualquer computador.

| Prática | O que faz | Onde está |
|---|---|---|
| Contêineres | Sobe o MySQL, o pipeline e o Jupyter com um comando, igual em qualquer sistema | `Dockerfile`, `docker-compose.yml`, `.dockerignore` |
| Infraestrutura como código | O banco e as tabelas são criados pelo mesmo `sql/0_criar_banco.sql` do enunciado, montado no contêiner | `docker-compose.yml` |
| Segredos fora do código | Senha só no `.env` (ignorado pelo Git); no Docker há uma senha padrão que só existe no contêiner | `.env.example`, `.gitignore` |
| Idempotência | Rodar de novo não duplica dados (`TRUNCATE`/`DELETE` antes de carregar) | `scripts/1_extrair.py`, `scripts/2_transformar.py` |
| Validação de qualidade | 13 verificações provam que a Silver é fiel à Raw | `scripts/validar.py` |
| Testes automáticos | 15 testes: 8 unitários e 7 que rodam o pipeline inteiro com uma **amostra sintética** (dados inventados, 12 meses) | `tests/` |
| Integração contínua (CI) | A cada `push`, o GitHub sobe um MySQL, roda os testes e valida o Docker | `.github/workflows/ci.yml` |
| Observabilidade | Cada etapa do pipeline registra o que fez na tabela `log_carga` | `sql/0_criar_banco.sql` |

**Como rodar os testes** (fora do Docker):

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v                          # roda só os testes unitários (os do pipeline são pulados)
CPGF_PIPELINE_TESTE=1 pytest -v    # inclui o pipeline completo com a amostra sintética
```

> **Atenção:** o modo completo (`CPGF_PIPELINE_TESTE=1`) **recarrega as tabelas do banco configurado no `.env`** e exige a pasta `data/` vazia. Por isso ele não roda por acaso e deve ser usado em um banco de teste. No CI isso é feito automaticamente, em um banco descartável.

**Por que uma amostra sintética?** Os dados reais ficam no Google Drive e não podem ir para o Git. A amostra (`tests/gerar_amostra.py`) reproduz o formato do Portal (`;`, latin-1, vírgula decimal, códigos `-1`, `-2` e `-11`, sigilosas, pessoa física e compra internacional) com nomes e valores inventados, o que permite testar o pipeline em segundos, sem internet e sem expor nenhum dado real.
