# Imagem do projeto: Python + todas as bibliotecas (pipeline e notebook).
# O codigo NAO fica dentro da imagem: o docker-compose monta a pasta do projeto
# em /app, entao os arquivos gerados (graficos, data) aparecem na sua pasta.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
