"""
Loads the input spreadsheets once and provides lookups into them.
Every other module imports its data from here, which keeps the import graph acyclic.
"""
import os
import pandas as pd

SPREADSHEET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'spreadsheets')


def load_spreadsheets(folder_path: str) -> dict[str, pd.DataFrame]:
    """
    Loads all spreadsheet files from a folder as pandas dataframes.
    :param folder_path: path to folder containing desirable spreadsheets
    :return: {spreadsheet_id -> dataframe}
    """
    dataframes = {}
    for file in sorted(os.listdir(folder_path)):
        if file.endswith((".xlsx", ".xls", ".ods")):
            df_name = os.path.splitext(file)[0]
            dataframes[df_name] = pd.read_excel(os.path.join(folder_path, file))
    return dataframes


def _prepare_technology_cost(df: pd.DataFrame) -> pd.DataFrame:
    """
    Turns the raw technology cost sheet into a numeric table indexed by lower-case technology name.
    The sheet's first row holds units and has no technology name, so it is dropped.
    """
    df = df.rename(columns={df.columns[0]: 'Technology'}).dropna(subset=['Technology'])
    df['Technology'] = df['Technology'].str.strip().str.lower()
    return df.set_index('Technology').apply(pd.to_numeric)


dataframes = load_spreadsheets(SPREADSHEET_DIR)
technology_cost = _prepare_technology_cost(dataframes['technology_cost'])


def tech_value(technology: str, column: str) -> float:
    """
    Looks up one value of the technology cost table; technology names are matched case-insensitively.
    :param technology: technology name, e.g. 'Hydro Run-of-River'
    :param column: column name, e.g. 'fuel cost'
    :return: value
    """
    return float(technology_cost.loc[technology.strip().lower(), column])


def variable_cost_rate(technology: str) -> float:
    """
    :param technology: technology name
    :return: variable cost of generation (fuel + operation and maintenance) in €/MWh
    """
    return tech_value(technology, 'fuel cost') + tech_value(technology, 'operation and maintenance cost')
