import datetime
import json
import re
from typing import Union

import pandas as pd
from html2text import html2text
from striprtf.striprtf import rtf_to_text

from .cleaner import clear_accents, clear_all_spaces, clear_extra_spaces, only_numbers
from .utilities import is_valid


def __load_states():
    __STATES = {
        "ACRE": "AC",
        "ALAGOAS": "AL",
        "AMAPÁ": "AP",
        "AMAZONAS": "AM",
        "BAHIA": "BA",
        "CEARÁ": "CE",
        "DISTRITO FEDERAL": "DF",
        "ESPÍRITO SANTO": "ES",
        "GOIÁS": "GO",
        "MARANHÃO": "MA",
        "MATO GROSSO": "MT",
        "MATO GROSSO DO SUL": "MS",
        "MINAS GERAIS": "MG",
        "PARANÁ": "PR",
        "PARAÍBA": "PB",
        "PARÁ": "PA",
        "PERNAMBUCO": "PE",
        "PIAUÍ": "PI",
        "RIO DE JANEIRO": "RJ",
        "RIO GRANDE DO NORTE": "RN",
        "RIO GRANDE DO SUL": "RS",
        "RONDÔNIA": "RO",
        "RORAIMA": "RR",
        "SANTA CATARINA": "SC",
        "SERGIPE": "SE",
        "SÃO PAULO": "SP",
        "TOCANTINS": "TO",
    }
    aux = {}
    for key, value in __STATES.items():
        aux.update({clear_accents(key).upper(): value})
        aux.update({value: value})
    __STATES.update(aux)
    return __STATES


def __load_ibge_states():
    __IBGE = {
        "11": "RO",
        "12": "AC",
        "13": "AM",
        "14": "RR",
        "15": "PA",
        "16": "AP",
        "17": "TO",
        "21": "MA",
        "22": "PI",
        "23": "CE",
        "24": "RN",
        "25": "PB",
        "26": "PE",
        "27": "AL",
        "28": "SE",
        "29": "BA",
        "31": "MG",
        "32": "ES",
        "33": "RJ",
        "35": "SP",
        "41": "PR",
        "42": "SC",
        "43": "RS",
        "50": "MS",
        "51": "MT",
        "52": "GO",
        "53": "DF",
    }
    return __IBGE


STATES = __load_states()
IBGE_STATES = __load_ibge_states()


def format_state(text: str, ibge: bool = False, extra_fields: dict = {}) -> str:
    if ibge:
        STATES.update(IBGE_STATES)

    if is_valid(text):
        STATES.update(extra_fields)
        text = text.upper()
        return STATES.get(text, "")
    return ""


def format_email(text: str) -> str:
    regex = r"^[a-z0-9][a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$"
    if is_valid(text):
        text = clear_all_spaces(text).lower()
        text = clear_accents(text)
        return text if re.match(regex, text) else ""
    return ""


def adjust_patient_email(df_pat: pd.DataFrame, primary=True):
    """
    Adjusts patient emails in a DataFrame by applying specific transformations and validations.

    Args:
        df_pat (pd.DataFrame): DataFrame containing patient data.
        primary (bool, optional): Specifies whether to adjust the primary email
        or the secondary email.
        Defaults to True (adjusts primary email).

    Returns:
        None: The function modifies the DataFrame in-place.

    Important:
        Dataframe must contain a column named "email" or "email_secondary".
    """
    email = "email" if primary else "email_secondary"
    if "observation" not in df_pat:
        df_pat["observation"] = ""
    df_pat[email].fillna("", inplace=True)
    filter_rows = (
        df_pat[email]
        .str.strip()
        .str.match(
            r"^[a-z0-9][a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$",
            case=False,
            flags=re.IGNORECASE,
        )
    )
    filter_obs = (~filter_rows) & (df_pat[email].str.strip() > "")

    df_pat.loc[filter_rows, email] = df_pat.loc[filter_rows, email].str.lower().str.strip()
    df_pat.loc[filter_obs, "observation"] = (
        df_pat.loc[filter_obs, "observation"] + "\nOutro contato: " + df_pat.loc[filter_obs, email]
    )
    df_pat.loc[~filter_rows, email] = ""


def format_cpf(text: str) -> str:
    if is_valid(text):
        text = only_numbers(text).lstrip("0")
        text = text.zfill(11)
        return text if text != "00000000000" else ""
    return ""


def adjust_patient_cpf(df_pat: pd.DataFrame):
    """
    Adjusts patient CPF (Brazilian identification number) values in a DataFrame by applying specific
    transformations and validations.

    Args:
        df_pat (pd.DataFrame): DataFrame containing patient data.

    Returns:
        None: The function modifies the DataFrame in-place.
    Important:
        Dataframe must contain a column named "cpf".
    """
    if "observation" not in df_pat:
        df_pat["observation"] = ""
    df_pat["cpf"].fillna("", inplace=True)
    filter_rows = df_pat["cpf"].str.strip().str.len() > 11
    filter_obs = (filter_rows) & (df_pat["cpf"].str.strip() > "")

    df_pat.loc[filter_obs, "observation"] += "\nCPF Inválido: " + df_pat.loc[filter_obs, "cpf"]
    df_pat.loc[filter_rows, "cpf"] = ""


def format_zip_code(text: str) -> str:
    if is_valid(text):
        text = only_numbers(text).zfill(8)
        formatted = f"{text[:5]}-{text[5:]}"
        return formatted if text != "00000000" else ""
    return ""


def format_gender(text: str, extra_fields: dict = {}):
    genders = {"M": "M", "F": "F", "MASCULINO": "M", "FEMININO": "F"}
    genders.update(extra_fields)
    if is_valid(text):
        return genders.get(text.upper(), "")
    return ""


def format_marital_status(text: str, extra_fields: dict = {}):
    marital_status = {
        "SOLTEIRO": "si",
        "CASADO": "ma",
        "SEPARADO": "se",
        "DIVORCIADO": "di",
        "VIÚVO": "wi",
        "VIUVO": "wi",
        "UNIÃO ESTÁVEL": "st",
        "UNIAO ESTAVEL": "st",
    }
    marital_status.update(extra_fields)

    if is_valid(text):
        return marital_status.get(text.upper(), "")
    return ""


def format_phone(text: str, ddd_default: str = "00") -> str:
    """Receives a phone number and returns it in the format: '(ddd) x?xxxx-xxxx'.

    Args:
        text (str): Number to be formatted.
        ddd_default (str, optional): DDD in case it does not exist. Defaults to "00".

    Returns:
        str: Formatted number in the format: '(ddd) x?xxxx-xxxx'.
    """
    if not is_valid(text):
        return ""

    original = text
    text = re.sub(r"(\+[\d]{2})", "", text)  # Limpa código de país
    text = only_numbers(text).lstrip("0")
    tam = len(text)

    if tam <= 7:
        return ""
    if tam <= 9:
        text = ddd_default + text
        tam += 2
    if tam > 11:
        return original

    return f"({text[0:2]}) {text[2:-4]}-{text[-4:]}"


def verify_phone(number: str):
    """
    Verifies a phone number and returns its validation status and formatted version.

    Args:
        number (str): The phone number to be verified.

    Returns:
        list: A list containing two elements:
              - The validation status of the phone number:
                  - "I" indicates an invalid number.
                  - "M" indicates a valid mobile number.
                  - "H" indicates a valid home number.
              - The formatted version of the phone number.
    """
    if not is_valid(number):
        return ["I", ""]
    formatted_number = format_phone(number)
    if is_valid(formatted_number):
        if len(formatted_number) == 15:
            return ["M", formatted_number]
        elif len(formatted_number) == 14:
            return ["H", formatted_number]
    return ["I", number]


def format_phones(df: pd.DataFrame, phone_cols: list, patient=True):
    """
    Formats and organizes phone numbers in a DataFrame based on specified columns
    and patient information.

    Args:
        df (pd.DataFrame): DataFrame containing phone number data.
        phone_cols (list): List of columns containing phone numbers to be formatted.
        patient (bool, optional): Specifies whether the DataFrame contains patient information.
                                  Defaults to True.

    Returns:
        None: The function modifies the DataFrame in-place.
    Important:
        phone_cols list must contain the columns exactly as they are named in the DataFrame.
    """
    for idx, row in df.iterrows():
        prefix = "patient_" if not patient else ""
        h_idx = 1 if row.get(f"{prefix}home_phone", "") else 0
        m_idx = 1 if row.get(f"{prefix}mobile_phone", "") else 0
        i_idx = 0
        for phone_col in phone_cols:
            if phone_col not in row:
                continue
            phone_type, phone = verify_phone(row[phone_col])
            if phone.strip():
                if phone_type == "I":
                    if patient:
                        i_idx += 1
                        if phone:
                            df.loc[idx, "Telefone Extra " + str(i_idx)] = phone
                elif phone_type == "H":
                    key = (
                        f"{prefix}home_phone" if not h_idx else "Telefone Fixo Extra " + str(h_idx)
                    )
                    if patient or "Extra" not in key:
                        df.loc[idx, key] = phone
                        h_idx += 1
                elif phone_type == "M":
                    key = f"{prefix}mobile_phone" if not m_idx else "Celular Extra " + str(m_idx)
                    if patient or "Extra" not in key:
                        df.loc[idx, key] = phone
                        m_idx += 1
    df.drop(phone_cols, axis=1, errors="ignore", inplace=True)


def format_date(dt: str, input_format: str = "%d/%m/%Y", output_format: str = "%Y-%m-%d") -> str:
    """Receives a date and convert it from input_format to output_format.

    Args:
        dt (str): Date in the format input_format.
        input_format (str, optional): Defaults to "%d/%m/%Y".
        output_format (str, optional): Defaults to "%Y-%m-%d".

    Returns:
        str: Date in the format output_format.
    """
    if is_valid(dt):
        try:
            dt = datetime.datetime.strptime(dt, input_format)
            if dt < datetime.datetime.strptime("1900-01-01", "%Y-%m-%d"):
                return ""

            if dt > datetime.datetime.now() and "%y" in input_format:  # bug fix for %y format
                dt = dt - datetime.timedelta(days=36525)
                return dt.strftime(output_format)

            return dt.strftime(output_format)
        except ValueError as e:
            print(e, end="\t")
            return ""
    return ""


def concat_packs(content: Union[list, dict]) -> str:
    """Concatenates a dict or a list of dictionaries in the format: 'json::[{key1}:{value1},...{keyN}:{valueN}]' # noqa

    Args:
        content (Union[list, dict]): List of dictionaries or a single dictionary.

    Returns:
        str: String in the format: 'json::[{key1}:{value1},...{keyN}:{valueN}]'
    """
    final = []

    if isinstance(content, list):
        for item in content:
            item = {k: v for k, v in item.items() if is_valid(v)}

            if "name" in item and item != {}:
                final.append(item)

        if final == []:
            return ""

        return "json::{}".format(json.dumps(final)) if final != [] else ""
    elif isinstance(content, dict):
        content = {k: v for k, v in content.items() if is_valid(v)}

        if "name" not in content or content is {}:
            return ""

        return "json::[{}]".format(json.dumps(content))

    raise ValueError("Essa função aceita somente um dicionário ou uma lista de dicionários!")


def concat_list(content: list, sep: str) -> str:
    """Receives a list and returns a string in the format: '{item1}{sep}...{itemN}'

    Args:
        content (list): List of strings.
        sep (str): Separator.

    Returns:
        str: String in the format: '{item1}{sep}...{itemN}'
    """
    if content == []:
        return ""

    content = [x for x in content if is_valid(x)]
    return sep.join(content)


def concat_dict(content: dict, sep: str) -> str:
    """Receives a dictionary and returns a string in the format: '{key1}: {value1}{sep}...{keyN}: {valueN}' # noqa

    Args:
        content (dict): Title for key, value for value.
        sep (str): Separator to be used between each key:value pair.

    Returns:
        str: String in the format '{key}: {value}{sep}' or '' if content is empty.
    """
    if content == {}:
        return ""

    final = ""
    content = {k: v for k, v in content.items() if is_valid(v)}
    for k, v in content.items():
        final += f"{k}: {v}{sep}"
    return final.strip(sep)


def format_html_to_plain(text: str) -> str:
    if is_valid(text):
        return clear_extra_spaces(html2text(text)).strip()
    return ""


def format_rtf_to_plain(text: str) -> str:
    if is_valid(text):
        return rtf_to_text(text)
    return ""
