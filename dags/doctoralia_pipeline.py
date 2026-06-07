from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_INPUT = PROJECT_ROOT / "data" / "input"
DATA_STAGING = PROJECT_ROOT / "data" / "staging"
DATA_CURATED = PROJECT_ROOT / "data" / "convertidos"
CONFIGS_DIR = PROJECT_ROOT / "configs"


def _load_config(client_id: str) -> dict:
    config_path = CONFIGS_DIR / f"{client_id}.yaml"
    if not config_path.exists():
        raise AirflowFailException(f"Config nao encontrada: {config_path}")

    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@dag(
    dag_id="doctoralia_migration",
    schedule=None,
    catchup=False,
    tags=["migration", "doctoralia"],
    params={
        "client_id": "doctoralia",
        "zip_filename": "doctoralia_sample.zip",
    },
)
def doctoralia_migration_dag():
    @task
    def resolve_runtime() -> dict:
        ctx = get_current_context()
        params = ctx.get("params", {}) or {}
        dag_run = ctx.get("dag_run")
        conf = dag_run.conf if dag_run and dag_run.conf else {}

        client_id = conf.get("client_id", params.get("client_id", "doctoralia"))
        zip_filename = conf.get("zip_filename", params.get("zip_filename", "doctoralia_sample.zip"))

        return {
            "client_id": str(client_id),
            "zip_filename": str(zip_filename),
        }

    @task
    def extract_step(runtime: dict) -> dict:
        from extractor import extract_zip

        client_id = runtime["client_id"]
        zip_filename = runtime["zip_filename"]
        config = _load_config(client_id)

        run_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        staging_dir = DATA_STAGING / client_id / run_id
        zip_path = DATA_INPUT / zip_filename

        if not zip_path.exists():
            raise AirflowFailException(f"ZIP nao encontrado: {zip_path}")

        extracted_files = extract_zip(str(zip_path), str(staging_dir))
        extracted_names = {Path(p).name for p in extracted_files}

        expected_files = config.get("expected_files", [])
        missing = [f for f in expected_files if f not in extracted_names]
        if missing:
            raise AirflowFailException(
                f"Arquivos esperados ausentes no ZIP: {missing}. Encontrados: {sorted(extracted_names)}"
            )

        csv_files = [str(Path(p)) for p in extracted_files if Path(p).suffix.lower() == ".csv"]
        if not csv_files:
            raise AirflowFailException("Nenhum CSV encontrado no ZIP")

        return {
            "client_id": client_id,
            "run_id": run_id,
            "config": config,
            "csv_files": csv_files,
        }

    @task
    def transform_and_load(payload: dict) -> dict:
        from extractor import read_csv
        from loader import save_all
        from transformer_doctoralia import (
            build_physicians_df,
            transform_ehr,
            transform_patients,
            transform_scheduling,
        )

        client_id = payload["client_id"]
        config = payload["config"]
        csv_files = payload["csv_files"]

        table_by_stem = {}
        for csv_path in csv_files:
            stem = Path(csv_path).stem
            table_by_stem[stem] = read_csv(
                csv_path,
                encoding=config.get("source_encoding", "utf-8"),
                sep=config.get("sep", ";"),
            )

        expected = [Path(name).stem for name in config.get("expected_files", [])]
        missing_tables = [name for name in expected if name not in table_by_stem]
        if missing_tables:
            raise AirflowFailException(
                f"Tabelas esperadas nao carregadas: {missing_tables}. Disponiveis: {sorted(table_by_stem.keys())}"
            )

        patients_df = transform_patients(table_by_stem[expected[0]], config)
        records_df = transform_ehr(table_by_stem[expected[2]], patients_df, config)
        scheduling_df = transform_scheduling(table_by_stem[expected[1]], patients_df, config)
        physicians_df = build_physicians_df(scheduling_df)

        outputs = [
            (patients_df, "patient.csv"),
            (scheduling_df, "event_scheduling.csv"),
            (records_df, "event_record.csv"),
            (physicians_df, "info-physicians.csv"),
        ]

        saved = save_all(outputs=outputs, client_id=client_id, output_dir=str(DATA_CURATED))

        return {
            "client_id": client_id,
            "saved_files": saved,
            "saved_count": len(saved),
        }

    transform_and_load(extract_step(resolve_runtime()))


doctoralia_migration = doctoralia_migration_dag()
