import os
import pandas as pd
import grid_parameters as grid
from datatypes import *

def variable_cost(fuel_cost, om_var_cost, production):
    cost = (fuel_cost + om_var_cost) * production     #calculates the variable cost of a (caloric) power plant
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

def get_investment_cost(installed_capacity: list[dict], df_cost: pd.DataFrame):
    cost = 0
    i = 1
    for row in installed_capacity:
        tally = 0
        for node in grid.nodes:
            tally = tally + float(row[node])
        cost = cost + tally * df_cost.loc[i, 'investment cost']
        i = i + 1
    return cost

def update_cost(result: FlowResult, df_cost: pd.DataFrame):
    cost = (variable_cost(df_cost.loc[1, 'fuel cost'], df_cost.loc[1, 'operation and maintenance cost'], sum(result.dispatch_biomass.values()))
            + variable_cost(df_cost.loc[2, 'fuel cost'], df_cost.loc[2, 'operation and maintenance cost'], sum(result.dispatch_gas.values()))
            + variable_cost(df_cost.loc[3, 'fuel cost'], df_cost.loc[3, 'operation and maintenance cost'], sum(result.dispatch_pumpedstorage.values()))
            + variable_cost(df_cost.loc[4, 'fuel cost'], df_cost.loc[4, 'operation and maintenance cost'], sum(result.dispatch_runofriver.values())))
    return cost

def update_emission(result: FlowResult, df_cost: pd.DataFrame):
    emission = (df_cost.loc[1, 'variable emission'] * sum(result.dispatch_biomass.values())
                    + df_cost.loc[2, 'variable emission'] * sum(result.dispatch_gas.values())
                    + df_cost.loc[3, 'variable emission'] * sum(result.dispatch_pumpedstorage.values())
                    + df_cost.loc[4, 'variable emission'] * sum(result.dispatch_runofriver.values()))
    return emission

def nondispatchable_cost(gen_solar: dict, gen_wind: dict, df_cost: pd.DataFrame):
    cost = (variable_cost(df_cost.loc[5, 'fuel cost'], df_cost.loc[5, 'operation and maintenance cost'], sum(gen_solar.values()))
            + variable_cost(df_cost.loc[6, 'fuel cost'], df_cost.loc[6, 'operation and maintenance cost'], sum(gen_wind.values())))
    return cost

def nondispatchable_emission(gen_solar: dict, gen_wind: dict, df_cost: pd.DataFrame):
    emission = (df_cost.loc[5, 'variable emission'] * sum(gen_solar.values())
                + df_cost.loc[6, 'variable emission'] * sum(gen_wind.values()))
    return emission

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