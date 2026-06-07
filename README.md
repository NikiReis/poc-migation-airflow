# Migration POC v2 - Pipeline ETL (Doctoralia)

## Visão geral

Este projeto implementa uma pipeline ETL local para migração de dados médicos exportados da plataforma Doctoralia para um formato padronizado de carga.

A execução acontece em 3 etapas:

1. Extract: descompacta um arquivo ZIP e lê os CSVs de entrada.
2. Transform: normaliza e converte os dados para tabelas de destino.
3. Load: grava os arquivos convertidos em uma pasta versionada por data/hora.

O fluxo atual está preparado para o cliente `doctoralia`.

## Problema que o projeto se propõe a resolver

Migrações de dados clínicos normalmente chegam com:

* formatos heterogêneos entre campos semelhantes;
* dados incompletos ou inválidos (documento, telefone, email, datas etc.);
* registros com estrutura textual e JSON misturados (especialmente prontuário);
* necessidade de rastreabilidade por execução.

Este POC centraliza essas regras de saneamento para produzir saídas consistentes de:

* pacientes;
* agendamentos;
* prontuários;
* profissionais.

## Soluções implementadas

As principais soluções encontradas e aplicadas no código:

* Extração segura de ZIP com proteção contra Zip Slip (bloqueia caminhos maliciosos como `../../...`).
* Validação fail-fast dos arquivos esperados do cliente antes da transformação.
* Leitura robusta de CSV com `dtype=str`, preservando valores textuais e evitando coerções indesejadas.
* Mapeamentos configuráveis por YAML para status, gênero, escolaridade, nacionalidade etc.
* Higienização padrão de pacientes:

  * consolidação de nome (`first name` + `last name`);
  * extração/normalização de CPF;
  * normalização de UF, CEP, email e telefones;
  * consolidação de observações quando valor inválido precisa ser preservado.
* Tratamento de prontuário com conteúdo texto e JSON em múltiplos formatos (tipos 1, 2 e 3).
* Cruzamento entre entidades por `patient_code` para enriquecer eventos com nome e nascimento do paciente.
* Padronização de agendamentos com datas/horas e mapeamento de status.
* Geração de `physician_id` numérico a partir do valor original de agenda.
* Carga versionada por `run_id` no formato `YYYYMMDD_HHMMSS`.
* Escrita de CSV de saída com padrão consistente (`;`, `utf-8`, aspas em todos os campos).

## Estrutura do projeto

```text
migration_poc_v2/
  configs/
    doctoralia.yaml
  conv_utils/
    cleaner.py
    formatter.py
    utilities.py
  data/
    input/               # ZIP e/ou CSVs de entrada
    staging/             # área temporária de extrações
    convertidos/         # saída final da pipeline
    generate_sample.py   # gera dataset e ZIP de exemplo
  extractor.py
  transformer_doctoralia.py
  loader.py
  run_pipeline_local.py
  pyproject.toml
```

## Requisitos

* Python 3.11+
* Dependências Python declaradas em `pyproject.toml`

Dependências principais:

* pandas
* numpy
* pyyaml
* beautifulsoup4
* unidecode
* html2text
* striprtf

## Como preparar o ambiente

### Opção 1 - usando uv (recomendado se já estiver instalado)

```bash
uv sync
```

### Opção 2 - usando venv + pip

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -U pip
pip install pandas numpy pyyaml beautifulsoup4 unidecode html2text striprtf
```

## Dados de entrada esperados

Para o cliente `doctoralia`, o ZIP precisa conter exatamente estes arquivos:

* `patients.csv`
* `patients_appointments.csv`
* `patients_ehr.csv`

As regras de parse (encoding, separador e formatos de data) ficam em:

* `configs/doctoralia.yaml`

Valores atuais:

* encoding: `utf-8`
* separador: `;`
* data: `%Y-%m-%d`
* data/hora: `%Y-%m-%d %H:%M`

## Como rodar

### 1. (Opcional) Gerar dados de exemplo

```bash
python data/generate_sample.py
```

Isso cria:

* `data/input/patients.csv`
* `data/input/patients_appointments.csv`
* `data/input/patients_ehr.csv`
* `data/input/doctoralia_sample.zip`

### 2. Executar a pipeline local

```bash
python run_pipeline_local.py --client doctoralia --zip doctoralia_sample.zip
```

A pipeline vai:

1. extrair o ZIP em `data/staging/doctoralia/`;
2. transformar os dados;
3. salvar os CSVs convertidos.

## Saída gerada

Os resultados são gravados em:

```text
data/convertidos/doctoralia/<run_id>/
```

Arquivos de saída:

* `patient.csv`
* `event_scheduling.csv`
* `event_record.csv`
* `info-physicians.csv`

Se algum DataFrame estiver vazio, o arquivo correspondente não é exportado (com aviso em log).

## Arquitetura do fluxo

```mermaid
flowchart LR
  A[ZIP em data/input] --> B[extractor.py]
  B --> C[DataFrames em staging]
  C --> D[transformer_doctoralia.py]
  D --> E1[patient.csv]
  D --> E2[event_scheduling.csv]
  D --> E3[event_record.csv]
  D --> E4[info-physicians.csv]
  E1 --> F[loader.py]
  E2 --> F
  E3 --> F
  E4 --> F
  F --> G[data/convertidos/doctoralia/run_id]
```

## Customização por cliente

Para adaptar a outro cliente:

1. criar novo arquivo em `configs/<cliente>.yaml` com `expected_files`, `mappings` e formatos;
2. implementar transformador específico (ex.: `transformer_<cliente>.py`) ou generalizar o atual;
3. ajustar o orquestrador em `run_pipeline_local.py` para carregar o transformador correto.

## Observações importantes

* O fluxo foi escrito com foco em consistência de migração, não em alta performance distribuída.
* Atualmente, o orquestrador importa diretamente `transformer_doctoralia.py`.
* O projeto ainda não possui suíte de testes automatizados integrada para os cenários de ETL.

## Troubleshooting

### Erro: ZIP não encontrado

* Verifique se o arquivo está em `data/input/`.
* Confirme o argumento `--zip`.

### Erro: arquivos esperados não encontrados no ZIP

* Confirme os nomes internos do ZIP.
* Compare com `expected_files` em `configs/doctoralia.yaml`.

### Saída vazia em algum CSV

* Verifique logs de warning durante o passo de transformação.
* Inspecione colunas obrigatórias usadas para `dropna` e deduplicação.

### Datas não convertidas

* Revise `date_format` e `datetime_format` no YAML.
* Garanta que o formato real da origem corresponde ao configurado.

## Roadmap sugerido

* adicionar testes unitários para cada etapa de transformação;
* incluir validação de esquema de entrada por cliente;
* instrumentar métricas de qualidade de dados por execução;
* evoluir para CLI única com subcomandos (`extract`, `transform`, `load`, `run`).

## Licença

Projeto sem licença definida até o momento.
