from html import unescape
from re import sub

import numpy as np
import pandas as pd
from unidecode import unidecode

from .utilities import is_valid


def only_numbers(text: str) -> str:
    if is_valid(text):
        return sub(r"[^\d]", "", text)
    return ""


def clear_accents(text: str) -> str:
    if is_valid(text):
        return unidecode(text)
    return ""


def clear_extra_spaces(text: str) -> str:
    if is_valid(text):
        return sub(r"[ ]+", " ", text).strip()
    return ""


def clear_all_spaces(text: str) -> str:
    if is_valid(text):
        return sub(r"[\s]+", "", text).strip()
    return ""


def clear_html_entities(text: str) -> str:
    if is_valid(text):
        return unescape(text)
    return ""


def clear_df_line_breaks(df: pd.DataFrame, inplace=False) -> pd.DataFrame:
    if not inplace:
        df = df.copy()

    for column in df.columns:
        df[column] = df[column].str.strip()

    df.replace({r"(\r\n|\r)": "\n"}, regex=True, inplace=True)

    if not inplace:
        return df


def clear_df_names(
    df: pd.DataFrame, inplace=False, fields=["name", "patient_name"]
) -> pd.DataFrame:
    if not inplace:
        df = df.copy()

    for field in fields:
        if field in df.columns:
            df[field] = df[field].apply(clear_extra_spaces)

    if not inplace:
        return df


def clear_df(df: pd.DataFrame, clear: list = [], inplace=False) -> pd.DataFrame:
    if not inplace:
        df = df.copy()

    df.columns = pd.Index([str(x).strip() for x in df.columns])
    old_cols = df.columns.tolist()

    df.fillna("", inplace=True)

    df = clear_df_line_breaks(df)

    regex = {r"^(|{})$".format("|".join(clear)): np.nan}
    df.replace(regex, regex=True, inplace=True)

    clear_df_names(df, inplace=True)

    df.dropna(axis=1, how="all", inplace=True)
    df.dropna(axis=0, how="all", inplace=True)
    df.drop_duplicates(inplace=True)

    dropped_cols = [x for x in old_cols if x not in df.columns]
    print(f"{len(dropped_cols)} Colunas vazias removidas: {dropped_cols}")

    if not inplace:
        return df
