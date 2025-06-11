import os
import pandas as pd
import grid_parameters as grid

def variable_cost(fuel_cost, slope_var_cost, om_var_cost):
    cost = fuel_cost * slope_var_cost + om_var_cost     #calculates the variable cost of a (caloric) power plant
    return cost

def load_spreadsheets(folder_path):
    dataframes = {}
    for file in os.listdir(folder_path):
        if file.endswith(".xlsx") or file.endswith(".xls") or file.endswith(".ods"):
            full_path = os.path.join(folder_path, file)
            df_name = os.path.splitext(file)[0]
            dataframes[df_name] = pd.read_excel(full_path)
    return dataframes

def get_dict(df, row):
    row_series = df.iloc[row]
    row_series = row_series.drop(labels='timestamp', errors='ignore')  # in case timestamp exists
    return {i: row_series[col] for i, col in enumerate(row_series.index)}

def get_constraint(technology: str, df: pd.DataFrame):
    first_col = df.columns[0]
    matched_rows = df[df[first_col].str.contains(technology, na=False)]
    if matched_rows.empty:
        return []
    return matched_rows.iloc[0].tolist()[1:]

def get_generation(capacity_factor: dict, installed_capacity: dict) -> dict:
    generation = {}
    for node in capacity_factor:
        generation[node] = capacity_factor[node] * installed_capacity[node]
    return generation

def normalize_edge(key: tuple) -> tuple:
    a, b = key
    normalized_key = (min(a, b), max(a, b))
    return normalized_key

def update_utilization(old_utilization, flows):
    new_utilization = old_utilization.copy()
    for key, value in flows.items():
        norm_key = normalize_edge(key)
        if value > new_utilization.get(norm_key, float('-inf')):
            new_utilization[norm_key] = value
    return new_utilization

def get_relative_utilization(utilization):
    relative_utilization = utilization.copy()
    for key, value in relative_utilization.items():
        relative_utilization[key] = value / grid.lines[key]
    return relative_utilization

def color_gradient(value):
    r = int(255 * value)
    g = int(255 * (1 - value))
    return f'#{r:02x}{g:02x}00'