import csv
import fnmatch
import json
import os
import re

import pandas as pd


def is_valid(text: str) -> bool:
    invalid = ["", "-", "none", "nan", "nat", "null", "n/a", "<na>"]
    return str(text).strip().lower() not in invalid


def validate_acronyms_of_fields(
    df: pd.DataFrame, df_column: str, dict_acronyms: dict, name_acronyms: str
):
    """
    Validates acronyms in a DataFrame column against a dictionary of known acronyms.

    Args:
        df (pd.DataFrame): DataFrame containing the data.
        df_column (str): Name of the column in the DataFrame to validate.
        dict_acronyms (dict): Dictionary of known acronyms.
        name_acronyms (str): Name of the acronyms for error message display.

    Returns:
        None: Prints unknown acronyms found in the DataFrame.
    """
    dict_keys = dict_acronyms.keys()
    unknown_items = [
        item for item in df[df_column].unique() if is_valid(item) and item not in dict_keys
    ]
    if unknown_items:
        print(f"{name_acronyms}: ", ", ".join(unknown_items) + "\n")


def get_file_extensions(path: str) -> list:
    extensions = []
    for _, _, files in os.walk(path):
        for file in sorted(files, key=lambda x: x.lower()):
            if os.path.splitext(file)[1] not in extensions:
                extensions.append(os.path.splitext(file)[1])
    return extensions


def get_file_names(path: str) -> list:
    file_names = []
    for _, _, files in os.walk(path):
        for file in sorted(files, key=lambda x: x.lower()):
            if file not in file_names:
                file_names.append(file)
    return file_names


def get_file_relative_paths(path: str) -> list:
    file_paths = []
    for root, _, files in os.walk(path):
        for file in sorted(files, key=lambda x: x.lower()):
            if file not in file_paths:
                file_paths.append(os.path.join(root, file))
    return file_paths


def df_to_csv(df: pd.DataFrame, file_name: str, export_path: str = "../convertidos/") -> None:
    if not os.path.exists(export_path):
        os.makedirs(export_path)

    df = df.replace("\r\n", "\n", regex=True)
    df = df.replace("\r", "\n", regex=True)

    file_path = os.path.join(export_path, file_name)

    df.to_csv(
        file_path,
        sep=";",
        encoding="utf-8",
        index=False,
        quoting=csv.QUOTE_ALL,
        lineterminator="\n",
    )
    print(f"{file_name} was exported to {file_path}")


def verify_csv(file_path: str, file_name: str, encoding: str = "utf-8", sep: str = ";") -> None:
    header = None
    count_seps = []
    with open(os.path.join(file_path, file_name), "r", encoding=encoding) as file:
        for idx, line in enumerate(file.readlines()):
            if idx == 0:
                print(
                    "Cabeçalho | Separadores: {}\nConteúdo do cabeçalho: ['{}']".format(
                        line.count(sep), line.strip("\n")
                    )
                )
                header = line
                print()
                continue
            count_seps.append(line.count(sep))
            if line.count(sep) > header.count(sep) or line.count(sep) < header.count(sep):
                print("Linha irregular encontrada | ", end="")
                print("Índice: {} | Separadores: {}".format(idx + 1, line.count(sep)))
                print("Conteúdo da linha: ['{}']".format(line.strip("\n")))

                print()
    print(f"Quantidades de separadores por linha encontrados: {set(count_seps)}")


def remove_empty_files(file_dir: str) -> None:
    empty_files = []
    for file in os.listdir(file_dir):
        if os.stat(os.path.join(file_dir, file)).st_size == 0:
            empty_files.append(file)
            os.remove(os.path.join(file_dir, file))
    print(f"{len(empty_files)} files were removed.\nFiles: {empty_files}")


def open_df(
    filename,
    input_path="../originais/",
    sep=";",
    encoding="utf-8",
    sheet_name="",
    skiprows=0,
):
    """
    Opens and reads a DataFrame from a specified file (csv, xls or xlsx).

    Args:
        filename (str): The name of the file to be opened.

        input_path (str, optional): The path to the directory containing the file.
        Defaults to '../originais/'.

        sep (str, optional): The delimiter used for parsing if the file is a CSV.
        Defaults to ';'.

        encoding (str, optional): The character encoding of the file. Defaults to 'utf-8'.
        sheet_name (str, optional): The name of the sheet to read for Excel files.
        Defaults to an empty string.
        skiprows (int, optional): The number of rows to skip at the beginning of the file.

    Returns:
        pd.DataFrame: A Pandas DataFrame containing the data from the file,
        or an empty DataFrame if the file does not exist or is empty.
    """
    df = pd.DataFrame()
    file = os.path.join(input_path, filename)

    if os.path.exists(file):
        if os.path.getsize(file) != 0:
            if filename.endswith(".xlsx"):
                if sheet_name != "":
                    df = pd.read_excel(file, sheet_name=sheet_name, dtype=str)
                else:
                    df = pd.read_excel(file, dtype=str)
            elif filename.endswith(".xls"):
                df = pd.read_excel(file, dtype=str)
            elif filename.endswith(".csv"):
                df = pd.read_csv(file, sep=sep, encoding=encoding, dtype=str, skiprows=skiprows)
            else:
                print(f"WARNING: O arquivo {file}\nnão é um arquivo CSV, XLS ou XLSX.")
        else:
            print(f"WARNING: O arquivo {file} está vazio.")
    else:
        print(f"WARNING: O arquivo {file} não existe.")
    return df


def select_physicians(df):
    """
    Selects the physicians to be migrated.

    Args:
        df (pd.DataFrame): The DataFrame containing the physicians data.

    Returns:
        pd.DataFrame: A Pandas DataFrame containing the selected physicians data.
    """
    wanted_professionals_ids = []
    for index, row in df.iterrows():
        physician_id, physician_name = row["physician_id"], row["physician_name"]
        option = ""
        while option.lower() not in ("s", "n"):
            option = input(
                "Deseja migrar o profissional "
                + str(physician_id)
                + "-"
                + str(physician_name)
                + "?(s/n) "
            )
            if option.lower() == "s":
                wanted_professionals_ids.append(str(physician_id))
    df = df[df["physician_id"].isin(wanted_professionals_ids)]
    return df


def get_filename(pattern, src_path="../originais"):
    """
    Retrieves a list of files from a directory and its subfolders that match a specific
    pattern.

    Parameters:
    pattern (str): The desired pattern of file.
    src_path (str): The path of files.

    Returns:
    list: List of files with the pattern desired.
    """
    filenames = []
    compiled = re.compile(fnmatch.translate(pattern), re.IGNORECASE)
    for file in os.listdir(src_path):
        if compiled.match(file):
            filenames.append(os.path.join(src_path, file))
    return filenames


def get_analysis(
    input_files="../originais",
    input_json="./tables.json",
    analysis_file="../analise.txt",
    files_type=None,
):
    """
    Process files in a directory and generate an analysis report based on JSON data.

    Args:
        input_files (str, optional): The directory path containing the files to be analyzed
        (default is '../originais').
        input_json (str, optional): The path to the JSON data file to be used for analysis
        (default is './tables.json').
        files_type (str, optional): The desired file extension for file filtering
        (default is 'csv').

    Returns:
        dict: A dictionary containing categorized files and their observations.

    This function processes files in the specified directory, reads JSON data, categorizes the
    files based on the JSON data, and generates an analysis report.

    Note:
    - The 'input_files' parameter specifies the directory path to be analyzed.
    - The 'input_json' parameter specifies the path to the JSON data file used for analysis.
    - The 'files_type' parameter allows filtering files based on a specific extension.

    Important:
    - The JSON data must have the following structure:
      {
          "covered": {
              "patients": ...,
              "event_scheduling": ...,
              "event_records": ...,
              "event_attachment": ...,
              "info_physician": ...
          },
          "ignored": ...,
          "uncovered": ...
      }
    """

    def read_json_data(json_, is_file=1):
        """
        Reads JSON data from a file or a JSON object and extracts specific fields.

        Args:
            json_ (str or dict): The JSON file path (if is_file is 1) or a JSON object
            (if is_file is 0).
            is_file (int, optional): Indicates whether the input is a file path (default is 1).

        Returns:
            tuple: A tuple containing the following data extracted from the JSON input:
                - covered patients
                - event scheduling
                - event records
                - event attachment
                - info physician
                - ignored
                - uncovered

        Note:
            If 'is_file' is set to 1, 'json_' should be the path to a JSON file. If 'is_file'
            is set to 0,
            'json_' should be a JSON object (dictionary).

        Important:
            The JSON data must have the following structure:
            {
                "covered": {
                    "patients": ...,
                    "event_scheduling": ...,
                    "event_records": ...,
                    "event_attachment": ...,
                    "info_physician": ...
                },
                "ignored": ...,
                "uncovered": ...
            }
        """
        try:
            if is_file:
                with open(json_, "r") as data:
                    json_data = json.load(data)
            else:
                json_data = json_
            return (
                json_data["covered"]["patients"],
                json_data["covered"]["event_scheduling"],
                json_data["covered"]["event_records"],
                json_data["covered"]["event_attachment"],
                json_data["covered"]["info_physician"],
                json_data["ignored"],
                json_data["uncovered"],
            )
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Erro ao processar o JSON: {str(e)}")
            return None

    def get_files(input_files, file_type=None):
        """
        Retrieves a list of files from a directory and its subfolders that match a specific
        extension or multiple extensions.

        Parameters:
        input_files (str): The path to the directory to be searched.
        file_type (str or None): The desired file extension or None to search among the standard
        extensions.

        Returns:
        list: A list of file names matching the specified extension(s).

        Note:
        If the file types are among the list ["csv", "xls", "xlsx", "json", "xml", "txt"],
        there's no need to specify 'file_type'.
        """
        if file_type is None:
            file_types = ["csv", "xls", "xlsx", "json", "xml", "txt"]
        else:
            file_types = [file_type]
        file_list = [
            file
            for root, _, files in os.walk(input_files)
            for file in files
            if file.endswith(tuple(file_types))
        ]
        if not file_list:
            print(f"Não foram encontrados arquivos com a(s) extensão(ões) {file_types}")
        return list(set(file_list))

    def write_analysis_file(json_data, analysis_file="../analise.txt"):
        """
        Generate an analysis report and save it to a text file.

        Parameters:
        json_data (dict): A JSON data dictionary to be analyzed.
        analysis_file (str, optional): The path to the output analysis file
        (default is '../analise.txt').

        This function generates an analysis report based on the provided JSON data and saves it
        to a text file.
        The report categorizes files based on the data and lists them with appropriate labels.

        The analysis report includes the following categories:
        - "CADASTRO DE PACIENTE" (Patient)
        - "PRONTUÁRIOS" (Event record)
        - "AGENDAMENTOS" (Event scheduling)
        - "ANEXOS" (Event attachment)
        - "PROFISSIONAIS" (Physician information)
        - "JÁ ANALISADAS E NÃO CONTRIBUEM NA CONVERSÃO" (Already analyzed files that don't
        contribute to conversion)
        - "NÃO ANALISADAS EM CONVERSÕES ANTERIORES" (Unanalyzed files from previous conversions)

        The analysis is saved in the specified analysis file with the corresponding files and
        observations.

        Note:
        The 'analysis_file' parameter specifies the path to the output analysis file. By default,
        it's '../analise.txt'.
        """
        (
            patient,
            event_scheduling,
            event_records,
            event_attachment,
            info_physician,
            ignored,
            uncovered,
        ) = read_json_data(json_data, is_file=0)
        list_files = [
            [patient, "CADASTRO DE PACIENTE"],
            [event_records, "PRONTUÁRIOS"],
            [event_scheduling, "AGENDAMENTOS"],
            [event_attachment, "ANEXOS"],
            [info_physician, "PROFISSIONAIS"],
            [ignored, "JÁ ANALISADAS E NÃO CONTRIBUEM NA CONVERSÃO"],
            [uncovered, "NÃO ANALISADAS EM CONVERSÕES ANTERIORES"],
        ]
        with open(analysis_file, "w") as analysis_file:
            for files, label in list_files:
                analysis_file.write(f"{label}:\n\tARQUIVOS:")
                if files:
                    analysis_file.write("\n" + "\n".join(f"    -> {f}" for f in files))
                analysis_file.write("\n\tOBSERVAÇÕES:\n======================\n")
            print("Arquivo analise.txt preenchido")

    list_input_files = get_files(input_files=input_files, file_type=files_type)
    list_input_files = sorted(list_input_files)
    if list_input_files and os.path.exists(input_json):
        try:
            files_type = [
                patient,
                event_scheduling,
                event_records,
                event_attachment,
                info_physician,
                ignored,
                uncovered,
            ] = read_json_data(json_=input_json)
        except Exception as e:
            print(f"Ocorreu um erro inesperado {e}")
            return None
        new_json = {
            "covered": {
                "patients": [],
                "event_scheduling": [],
                "event_records": [],
                "event_attachment": [],
                "info_physician": [],
            },
            "ignored": [],
            "uncovered": [],
        }

        for type_list in files_type:
            for item in type_list:
                if "*" in item:  # Detect pattern
                    pattern = item
                    item = get_filename(pattern, input_files)
                    if len(item) > 1:
                        print(f"Foram encontrados mais de um arquivo com o padrão {pattern}")
                    for i in item:
                        i = i.split("/")[-1]
                        type_list.append(i)

        for file in list_input_files:
            if file in patient:
                new_json["covered"]["patients"].append(file)
            elif file in event_scheduling:
                new_json["covered"]["event_scheduling"].append(file)
            elif file in event_records:
                new_json["covered"]["event_records"].append(file)
            elif file in event_attachment:
                new_json["covered"]["event_attachment"].append(file)
            elif file in info_physician:
                new_json["covered"]["info_physician"].append(file)
            elif file in ignored:
                new_json["ignored"].append(file)
            else:
                new_json["uncovered"].append(file)
        write_analysis_file(json_data=new_json, analysis_file=analysis_file)
        return new_json
    print("O arquivo tables.json não existe ou a pasta de origem dos arquivos está vazia.")
    return None


def concat_html(row, columns):
    """
    Generates a text with concatenation of columns

    Parameters:
    row: The line that you wants change
    columns (list): List of columns that you wants concatenates.

    Returns:
    str: A text with concatenation results.
    """
    text = ""
    for col in columns:
        if is_valid(row[col]):
            text += f"<p><b>{col}</b>: {row[col]}</p>\n"
    return text
