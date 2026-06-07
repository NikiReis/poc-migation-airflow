# POC - Migração para Apache Airflow

Prova de conceito (POC) para migração de pipelines de dados para o **Apache Airflow**.

## Sobre o Projeto

Este repositório contém os artefatos e experimentos desenvolvidos durante a avaliação da viabilidade de migrar pipelines de dados existentes para o Apache Airflow, uma plataforma open-source de orquestração de workflows.

## Tecnologias

- [Apache Airflow](https://airflow.apache.org/) — Orquestração de workflows
- [Python 3.x](https://www.python.org/) — Linguagem principal

## Estrutura do Repositório

```
poc-migation-airflow/
├── dags/               # DAGs do Airflow
├── plugins/            # Plugins customizados
├── tests/              # Testes automatizados
├── requirements.txt    # Dependências Python
└── README.md
```

## Pré-requisitos

- Python 3.8+
- Apache Airflow 2.x

## Instalação

1. Clone o repositório:
   ```bash
   git clone https://github.com/NikiReis/poc-migation-airflow.git
   cd poc-migation-airflow
   ```

2. Crie um ambiente virtual e instale as dependências:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Inicialize o banco de dados do Airflow:
   ```bash
   airflow db init
   ```

4. Inicie o Airflow:
   ```bash
   airflow standalone
   ```

## Uso

Acesse a interface web do Airflow em `http://localhost:8080` e ative as DAGs desejadas.

## Contribuição

Contribuições são bem-vindas! Abra uma *issue* ou envie um *pull request*.

## Licença

Este projeto está licenciado sob a [MIT License](LICENSE).
