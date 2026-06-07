import logging
import zipfile
import pandas as pd
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_zip(zip_path: str, extract_to: str) -> list[str]:
    """
    Descompacta um ZIP para o diretório destino.
    Retorna lista com os caminhos dos arquivos extraídos.

    Inclui proteção contra Zip Slip: impede que arquivos
    com caminhos como ../../etc/passwd escapem do diretório destino.
    """
    zip_path   = Path(zip_path)
    extract_to = Path(extract_to)

    extract_to.mkdir(parents=True, exist_ok=True)

    if not zip_path.exists():
        raise FileNotFoundError(f"ZIP não encontrado: {zip_path}")

    if not zipfile.is_zipfile(zip_path):
        raise ValueError(f"Arquivo não é um ZIP válido: {zip_path}")

    extracted_files = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            dest_path = (extract_to / member).resolve()
            if not str(dest_path).startswith(str(extract_to.resolve())):
                raise ValueError(f"Caminho suspeito no ZIP (zip slip): {member}")
            zf.extract(member, extract_to)
            extracted_files.append(str(extract_to / member))

    logger.info(f"Extraídos {len(extracted_files)} arquivo(s) de {zip_path.name}")
    return extracted_files


def read_csv(file_path: str, encoding: str = "utf-8", sep: str = ";") -> pd.DataFrame:
    """
    Lê um CSV respeitando encoding e separador do config do cliente.
    Usa dtype=str para preservar o comportamento do notebook original
    (open_df do utilities.py também usa dtype=str).
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    logger.info(f"Lendo: {file_path.name}")
    
    df = pd.read_csv(
        file_path,
        sep          = sep,
        encoding     = encoding,
        dtype        = str,
        on_bad_lines = "warn",
    )
    df.fillna("", inplace=True)

    logger.info(f"  → {len(df)} linhas | colunas: {list(df.columns)}")
    return df


def extract_and_read(
    zip_path: str,
    staging_dir: str,
    encoding: str = "utf-8",
    sep: str = ";",
    expected_files: list[str] = None,
) -> dict[str, pd.DataFrame]:
    """
    Extrai o ZIP e lê todos os CSVs encontrados.

    Retorna dicionário:
      {
        "patients":               DataFrame,
        "patients_appointments":  DataFrame,
        "patients_ehr":           DataFrame,
      }

    A chave é o nome do arquivo sem extensão — bate com
    expected_files do config e com as chaves usadas no transformer.

    Se expected_files for informado, valida que todos estão
    presentes antes de prosseguir (fail fast).
    """
    extracted_files = extract_zip(zip_path, staging_dir)

    if expected_files:
        extracted_names = {Path(f).name for f in extracted_files}
        missing = [f for f in expected_files if f not in extracted_names]
        if missing:
            raise ValueError(
                f"Arquivos esperados não encontrados no ZIP: {missing}\n"
                f"Encontrados: {list(extracted_names)}"
            )

    dataframes = {}
    for file_path in extracted_files:
        path = Path(file_path)
        if path.suffix.lower() == ".csv":
            table_name = path.stem
            dataframes[table_name] = read_csv(file_path, encoding=encoding, sep=sep)
        else:
            logger.warning(f"Formato ignorado: {path.name}")

    if not dataframes:
        raise ValueError(f"Nenhum CSV encontrado no ZIP: {zip_path}")

    logger.info(f"Extract concluído: {list(dataframes.keys())}")
    return dataframes
