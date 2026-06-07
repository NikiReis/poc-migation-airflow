import json
import logging
import urllib.parse

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

from conv_utils import cleaner, formatter
from conv_utils.utilities import is_valid

logger = logging.getLogger(__name__)

def _apply_mapping(df: pd.DataFrame, col: str, mapping: dict) -> pd.DataFrame:
    if col not in df.columns:
        logger.warning(f"Coluna '{col}' não encontrada para mapeamento")
        return df
    df[col] = df[col].str.strip().str.lower()
    df[col] = df[col].replace(mapping)
    return df


def _extract_cpf(doc: str) -> str:

    if not is_valid(doc):
        return np.nan
    numbers = "".join(filter(str.isdigit, str(doc)))
    return doc if len(numbers) == 11 else np.nan


def _cpf_equal_document(row) -> str:

    if row["cpf"] == row["Documento"]:
        return ""
    return row["Documento"]


def _is_json(value) -> int:
    if not is_valid(value):
        return 0
    try:
        json.loads(value)
        return 1
    except (ValueError, TypeError):
        return 0


def _get_json_type(value: dict) -> str:

    type_mapping = {
        "1": ["label", "config", "type", "value"],
        "2": ["value", "codes"],
        "3": ["exams", "description"],
    }
    keys = list(value.keys())
    for jtype, required_keys in type_mapping.items():
        if all(k in keys for k in required_keys):
            return jtype
    return "ERROR"

# PACIENTES

def transform_patients(df: pd.DataFrame, config: dict) -> pd.DataFrame:
    if df.empty:
        logger.warning("Pacientes: DataFrame vazio")
        return df

    mappings = config.get("mappings", {})
    date_fmt = config.get("date_format", "%Y-%m-%d")
    df = df.copy()
    df.fillna("", inplace=True)

    columns_to_map = [
        ("marital status", "marital_status"),
        ("education",      "education"),
        ("status",         "active"),
        ("nationality",    "nationality"),
        ("address country","country"),
        ("gender",         "gender"),
    ]
    for col, mapping_key in columns_to_map:
        df = _apply_mapping(df, col, mappings.get(mapping_key, {}))

    df.rename(columns={
        "id":                       "patient_code",
        "date of birth":            "birth_date",
        "document":                 "Documento",
        "observations":             "observation",
        "marital status":           "marital_status",
        "status":                   "active",
        "address number":           "number",
        "address postal code":      "zip_code",
        "address neighbordhood":    "neighborhood",
        "address city":             "city",
        "address state":            "state",
        "address country":          "country",
        "address street":           "address",
        "profession":               "occupation",
        "nation healthcare number": "cns",
        "gender":                   "gender",
        "education":                "education",
        "born city":                "birth_place",
        "born state":               "birth_state",
    }, inplace=True)

    df["name"] = (
        df.get("first name", pd.Series("", index=df.index)).fillna("") + " " +
        df.get("last name",  pd.Series("", index=df.index)).fillna("")
    ).apply(cleaner.clear_extra_spaces)

    df["Nome Fiscal"] = (
        df.get("fiscal first name", pd.Series("", index=df.index)).fillna("") + " " +
        df.get("fiscal last name",  pd.Series("", index=df.index)).fillna("")
    ).apply(cleaner.clear_extra_spaces)

    df["cpf"]      = df["Documento"].apply(_extract_cpf)
    df["Documento"] = df.apply(_cpf_equal_document, axis=1)
    df["cpf"]      = df["cpf"].apply(formatter.format_cpf)
    formatter.adjust_patient_cpf(df)

    df["birth_date"]  = df["birth_date"].apply(formatter.format_date, input_format=date_fmt)
    df["birth_state"] = df["birth_state"].apply(formatter.format_state)

    df["state"].replace("", np.nan, inplace=True)
    df["state"].fillna(df.get("address province", pd.Series("", index=df.index)), inplace=True)
    df["state"] = df["state"].apply(formatter.format_state)

    df["zip_code"] = df["zip_code"].apply(formatter.format_zip_code)

    formatter.adjust_patient_email(df)
    formatter.format_phones(df, ["phone", "additional phone"])

    if "insurance" in df.columns:
        df["insurance"].replace("no insurance", np.nan, inplace=True)
        df["healthinsurance_pack"] = df.apply(
            lambda row: formatter.concat_packs({
                "name": row.get("insurance"),
                "code": row.get("insurance card number"),
            }),
            axis=1,
        )

    drop_cols = [
        "first name", "last name", "signed data privacy",
        "signed data marketing", "type", "address province",
        "fiscal first name", "fiscal last name",
        "insurance", "insurance card number",
    ]
    df.drop(columns=drop_cols, inplace=True, errors="ignore")

    df = cleaner.clear_df(df)
    df.replace("", np.nan, inplace=True)
    df.dropna(subset=["name"], inplace=True)
    df.drop_duplicates(subset=["name", "birth_date"], inplace=True)

    logger.info(f"Pacientes transformados: {len(df)} registros")
    return df


# PRONTUÁRIOS (EHR)

def transform_ehr(
    df: pd.DataFrame,
    patients_df: pd.DataFrame,
    config: dict,
) -> pd.DataFrame:

    if df.empty:
        logger.warning("Prontuários: DataFrame vazio")
        return df

    df = df.copy()
    date_fmt = config.get("date_format", "%Y-%m-%d")

    df["is_json"] = df["value"].apply(_is_json)

    records_text = _process_text_records(df.loc[df["is_json"] == 0].copy())
    records_json = _process_json_records(df.loc[df["is_json"] == 1].copy())

    records = pd.concat([records_text, records_json], ignore_index=True)
    records.rename(columns={"patientId": "patient_code", "title": "tab_name"}, inplace=True)

    records["date"] = records["date"].apply(formatter.format_date, input_format=date_fmt)
    records.loc[
        ~records["date"].apply(is_valid), "date"
    ] = pd.Timestamp.today().strftime("%Y-%m-%d")

    records = pd.merge(
        records,
        patients_df[["name", "birth_date", "patient_code"]].rename(columns={
            "name":       "patient_name",
            "birth_date": "patient_birth_date",
        }),
        how="left",
        on="patient_code",
    )

    records["physician_id"] = "404"
    records.drop(columns=["patient_code"], inplace=True)

    records.replace("", np.nan, inplace=True)
    records.dropna(subset=["patient_name", "eventblock_text"], inplace=True)
    records.drop_duplicates(inplace=True)

    logger.info(f"Prontuários transformados: {len(records)} registros")
    return records


def _process_text_records(df: pd.DataFrame) -> pd.DataFrame:
    return df[["date", "title", "value", "patientId"]].rename(columns={
        "title": "eventblock_name",
        "value": "eventblock_text",
    })


def _process_json_records(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    df = df[["date", "title", "value", "patientId"]].copy()
    df["value"] = df["value"].apply(json.loads)
    df["value"] = df["value"].apply(lambda x: [x] if isinstance(x, dict) else x)
    df = df.explode("value", ignore_index=True)
    df["type_json"] = df["value"].apply(_get_json_type)

    types   = df["type_json"].unique()
    results = []

    if "1" in types:
        results.append(_parse_type1(df))
    if "2" in types:
        results.append(_parse_type2(df))
    if "3" in types:
        results.append(_parse_type3(df))
    if "ERROR" in types:
        n = len(df[df["type_json"] == "ERROR"])
        logger.error(f"JSON tipo desconhecido: {n} registro(s) ignorado(s)")

    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()


def _parse_type1(df: pd.DataFrame) -> pd.DataFrame:
    r = df[df["type_json"] == "1"].copy()
    r = pd.concat([r.drop(["value"], axis=1), r["value"].apply(pd.Series)], axis=1)
    r.rename(columns={"label": "eventblock_name", "value": "eventblock_text"}, inplace=True)
    return r[["date", "title", "patientId", "eventblock_name", "eventblock_text"]]


def _parse_type2(df: pd.DataFrame) -> pd.DataFrame:
    r = df[df["type_json"] == "2"].copy()
    r = pd.concat([r.drop(["value"], axis=1), r["value"].apply(pd.Series)], axis=1)
    r["eventblock_text"] = r["codes"].apply(lambda x: ", ".join(x) if isinstance(x, list) else x)
    return r[["date", "title", "patientId", "eventblock_text"]]


def _parse_type3(df: pd.DataFrame) -> pd.DataFrame:
    r = df[df["type_json"] == "3"].copy()
    r = pd.concat([r.drop(["value"], axis=1), r["value"].apply(pd.Series)], axis=1)
    r.rename(columns={"description": "Descrição 2"}, inplace=True)
    r["exams"] = r["exams"].astype(str).str.replace("'", '"', regex=False)
    r["exams"] = r["exams"].apply(json.loads)
    r["exams"] = r["exams"].apply(lambda x: [x] if isinstance(x, dict) else x)
    r = r.explode("exams", ignore_index=True)
    r = pd.concat([r.drop(["exams"], axis=1), r["exams"].apply(pd.Series)], axis=1)
    r.rename(columns={"code": "Exames", "description": "Descrição 1"}, inplace=True)

    id_vars    = ["date", "title", "patientId"]
    value_vars = [c for c in r.columns if c not in id_vars + ["type_json", "amount"]]

    return r.melt(
        id_vars    = id_vars,
        value_vars = value_vars,
        value_name = "eventblock_text",
        var_name   = "eventblock_name",
    )

# AGENDAMENTOS

def transform_scheduling(
    df: pd.DataFrame,
    patients_df: pd.DataFrame,
    config: dict,
) -> pd.DataFrame:

    if df.empty:
        logger.warning("Agendamentos: DataFrame vazio")
        return df

    df           = df.copy()
    mappings     = config.get("mappings", {})
    datetime_fmt = config.get("datetime_format", "%Y-%m-%d %H:%M")

    df.fillna("", inplace=True)

    df.rename(columns={
        "patientId":          "patient_code",
        "start time":         "start_time",
        "end time":           "end_time",
        "comments":           "description",
        "appointment status": "status",
        "agenda":             "physician_id",
    }, inplace=True)

    df["date"]       = df["start_time"].apply(formatter.format_date, input_format=datetime_fmt)
    df["start_time"] = df["start_time"].apply(
        formatter.format_date, input_format=datetime_fmt, output_format="%H:%M:%S"
    )
    df["end_time"]   = df["end_time"].apply(
        formatter.format_date, input_format=datetime_fmt, output_format="%H:%M:%S"
    )

    df = _apply_mapping(df, "status", mappings.get("scheduling_status", {}))

    df["eventprocedure_pack"] = df.apply(
        lambda row: formatter.concat_packs({"name": row.get("service")}),
        axis=1,
    )

    df = pd.merge(
        df,
        patients_df[["name", "birth_date", "patient_code"]].rename(columns={
            "name":       "patient_name",
            "birth_date": "patient_birth_date",
        }),
        how="left",
        on="patient_code",
    )

    df["patient_name_aux"] = (
        df.get("first name", pd.Series("", index=df.index)).fillna("") + " " +
        df.get("last name",  pd.Series("", index=df.index)).fillna("")
    ).apply(cleaner.clear_extra_spaces)
    df["patient_name"].fillna(df["patient_name_aux"], inplace=True)

    df["physician_name"] = df["physician_id"]
    physician_map = {}
    i = 1
    for name in df["physician_id"].unique():
        if name == "":
            physician_map[name] = 204
        else:
            physician_map[name] = i
            i += 1

    df["physician_id"] = df["physician_id"].replace(physician_map)

    # ── Limpeza ──────────────────────────────────────────────────
    drop_cols = [
        "first name", "last name", "lastmodified", "schedule id",
        "eventId", "recurrency type", "service",
        "patient_code", "patient_name_aux", "created",
    ]
    df.drop(columns=drop_cols, inplace=True, errors="ignore")
    df.replace("", np.nan, inplace=True)
    df.dropna(subset=["start_time", "date", "patient_name"], inplace=True)
    df.drop_duplicates(inplace=True)

    logger.info(f"Agendamentos transformados: {len(df)} registros")
    return df


# MÉDICOS

def build_physicians_df(
    scheduling_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Monta o DataFrame de médicos a partir dos agendamentos.
    Substitui o loop com input() manual do notebook.

    Nota: chama antes do replace de physician_id para ainda
    ter acesso ao nome original.
    """
    if "physician_name" not in scheduling_df.columns:
        return scheduling_df[["physician_id"]].drop_duplicates().reset_index(drop=True)

    physicians = (
        scheduling_df[["physician_id", "physician_name"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )

    return physicians
