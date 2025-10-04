import os
import pandas as pd
import grid_parameters as grid
import plotly.express as px
import plotly.graph_objects as go
from datatypes import *

def load_spreadsheets(folder_path: str) -> dict[str, pd.DataFrame]:
    """
    Loads all spreadsheet files from a folder as pandas dataframes.
    :param folder_path: path to folder containing desirable spreadsheets
    :return: {spreadsheet_id -> dataframe}
    """
    dataframes = {}
    for file in os.listdir(folder_path):
        if file.endswith(".xlsx") or file.endswith(".xls") or file.endswith(".ods"):
            full_path = os.path.join(folder_path, file)
            df_name = os.path.splitext(file)[0]
            dataframes[df_name] = pd.read_excel(full_path)
    return dataframes


from app import dataframes
df_cost = dataframes['technology_cost']

def variable_cost(fuel_cost: float, om_var_cost: float, production: float) -> float:
    """
    Calculates variable cost of energy generation.
    :param fuel_cost: fuel cost of energy generation in €/MWh
    :param om_var_cost: operation and maintenance cost of power plant in €/MWh
    :param production: volume of generated electrical energy in MWh
    :return: variable cost of electrical energy generation in €
    """
    cost = (fuel_cost + om_var_cost) * production
    return cost

def get_dict(df: pd.DataFrame, row: int) -> dict:
    """
    Takes a pandas dataframe and a desired row.
    Returns a dict, comprised of just that row.
    :param df: dataframe
    :param row: row indicator
    :return: {i -> content}
    """
    row_series = df.iloc[row]
    row_series = row_series.drop(labels='timestamp', errors='ignore')  # in case timestamp exists
    return {i: row_series[col] for i, col in enumerate(row_series.index)}

def get_constraint(technology: str, df: pd.DataFrame) -> dict[int, float]:
    """
    Takes a technology and the installed capacity dataframe.
    Returns installed capacities of that technology for all nodes.
    :param technology: technology_id
    :param df: installed capacities in MW of all technologies and nodes
    :return: list of installed capacities in MW
    """
    first_col = df.columns[0]
    matched_rows = df[df[first_col].str.contains(technology, na=False)]
    return matched_rows.iloc[0].tolist()[1:]

def get_generation(capacity_factor: dict[int, float], installed_capacity: dict[int, float]) -> dict[int, float]:
    """
    Takes RES capacity factor and installed capacity for each node.
    Returns RES power generation for each node.
    :param capacity_factor: {node_id -> RES capacity factor}
    :param installed_capacity: {node_id -> RES installed capacity in MW}
    :return: {node_id -> RES power generation in MW}
    """
    generation = {}
    for node in capacity_factor:
        generation[node] = capacity_factor[node] * installed_capacity[node]
    return generation

def get_imports(flows: dict) -> dict:
    """
    Takes a dict with tuples as keys.
    Returns a dict with just the entries of which one value of the key tuple is >= 100,
    the returned dict has as key the remaining value of the original 2-tuple key.
    :param flows: dict with 2-tuple key
    :return: {node_id -> imports}
    """
    result = {}
    for key, value in flows.items():
        if key[0] >= 100:
            result[key[1]] = value
        elif key[1] >= 100:
            result[key[0]] = value
    return result

def normalize_edge(key: tuple) -> tuple:
    """
    Takes a tuple.
    Returns tuple sorted; smaller value first, bigger value second.
    :param key: (a, b)
    :return: (a, b) for a < b, (b, a) for a > b
    """
    a, b = key
    normalized_key = (min(a, b), max(a, b))
    return normalized_key

def no_change(new_data: list[dict], old_data: list[dict]) -> bool:
    """
    Takes two sets of data, checks for equality.
    Returns True if equal, False if different.
    :param new_data: [{col_id -> row value},...]
    :param old_data: [{col_id -> row value},...]
    :return: boolean variable
    """
    for i, (new_row, old_row) in enumerate(zip(new_data, old_data)):
        for key in new_row:
            if new_row[key] != old_row[key]:
                return False
    return True

def valid_input(data: list[dict], limit: pd.DataFrame) -> bool:
    """
    Takes a set of data and a dataframe containing upper bounds.
    Returns False if data exceeds upper bound, True if not.
    :param data: [{col_id -> row value},...]
    :param limit: dataframe containing upper bounds
    :return: boolean value
    """
    limit = limit.to_dict(orient="records")
    for i, (data_row, limit_row) in enumerate(zip(data, limit)):
        for key in data_row:
            if key == 'Technology':
                continue
            try:
                val = float(data_row[key])
                lim = float(limit_row[key])
            except (ValueError, TypeError):
                return False
            if pd.isna(val):        # check if any entry is not a value
                return False
            if val > lim:           # check if any value exceeds its limit
                return False
    return True

def get_investment_cost(installed_capacity: list[dict]) -> float:
    """
    Calculates the total investment cost of a collection of power plants from installed capacities.
    :param installed_capacity: [{col_id -> row value},...]
    :return: investment cost in €
    """
    cost = 0
    i = 1
    for row in installed_capacity:
        tally = 0
        for node in grid.nodes:
            tally = tally + float(row[node])
        cost += tally * df_cost.loc[i, 'investment cost']
        i = i + 1
    return cost

def update_cost(result: FlowResult, gen_solar: dict[int, float], gen_wind: dict[int, float]) -> float:
    """
    Calculates variable cost of current hour power dispatch from FlowResult and solar and wind power generation.
    :param result: single‐time‐step snapshot of grid simulation results
    :param gen_solar: {node_id -> capacity factor}
    :param gen_wind: {node_id -> capacity factor}
    :return: variable cost of power dispatch for current hour in €
    """
    cost = (variable_cost(df_cost.loc[grid.technology_ids['biomass'], 'fuel cost'],
                          df_cost.loc[grid.technology_ids['biomass'], 'operation and maintenance cost'],
                          sum(result.dispatch_biomass.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['fossil_gas'], 'fuel cost'],
                            df_cost.loc[grid.technology_ids['fossil_gas'], 'operation and maintenance cost'],
                            sum(result.dispatch_gas.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['pumped_storage'], 'fuel cost'],
                            df_cost.loc[grid.technology_ids['pumped_storage'], 'operation and maintenance cost'],
                            sum(result.dispatch_pumpedstorage.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['run_of_river'], 'fuel cost'],
                            df_cost.loc[grid.technology_ids['run_of_river'], 'operation and maintenance cost'],
                            sum(result.dispatch_runofriver.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['solar'], 'fuel cost'],
                          df_cost.loc[grid.technology_ids['solar'], 'operation and maintenance cost'],
                          sum(gen_solar.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['wind'], 'fuel cost'],
                            df_cost.loc[grid.technology_ids['wind'], 'operation and maintenance cost'],
                            sum(gen_wind.values()))
            + variable_cost(df_cost.loc[grid.technology_ids['wind']+1, 'fuel cost'],
                            df_cost.loc[grid.technology_ids['wind']+1, 'operation and maintenance cost'],
                            sum(get_imports(result.flows).values())))
    return cost

def update_emission(result: FlowResult, gen_solar: dict[int, float], gen_wind: dict[int, float]) -> float:
    """
    Calculates CO2 emission for current power dispatch from FlowResult and solar and wind power generation.
    :param result: single‐time‐step snapshot of grid simulation results
    :param gen_solar: {node_id -> capacity factor}
    :param gen_wind: {node_id -> capacity factor}
    :return: CO2 emission for current hour in tCO2 from power dispatch
    """
    emission = (df_cost.loc[grid.technology_ids['biomass'], 'variable emission'] * sum(result.dispatch_biomass.values())
                + df_cost.loc[grid.technology_ids['fossil_gas'], 'variable emission'] * sum(result.dispatch_gas.values())
                + df_cost.loc[grid.technology_ids['pumped_storage'], 'variable emission'] * sum(result.dispatch_pumpedstorage.values())
                + df_cost.loc[grid.technology_ids['run_of_river'], 'variable emission'] * sum(result.dispatch_runofriver.values())
                + df_cost.loc[grid.technology_ids['solar'], 'variable emission'] * sum(gen_solar.values())
                + df_cost.loc[grid.technology_ids['wind'], 'variable emission'] * sum(gen_wind.values())
                + df_cost.loc[grid.technology_ids['wind']+1, 'variable emission'] * sum(get_imports(result.flows).values()))
    return emission

def flatten_timeseries(timeseries: pd.DataFrame) -> pd.DataFrame:
    """
    Takes the specific and oddly formatted dataframe timeseries.
    Returns a long/tidy dataframe
    :param timeseries: dataframe
    :return: long/tidy dataframe
    """
    rows = []
    for entry in timeseries:
        t = entry["t"]
        for tech, series in entry.items():
            if tech == "t":
                continue
            for idx, val in series.items():
                idx = int(idx)
                label = grid.node_map.get(idx, str(idx))
                rows.append({"t": t, "tech": tech, "idx": label, "value": val})
    return pd.DataFrame(rows)

def stacked_plot(node: str, df: pd.DataFrame):
    """
    Takes a selected node and a long/tidy dataframe and returns a plotly stacked area plot.
    :param node: selected node
    :param df: long/tidy dataframe
    :return: fig
    """
    if not node == 'Austria':
        df = df[df['idx'] == node]
    fig = px.area(
        df,
        x="t",
        y="value",
        color="tech",
        line_group="idx",
        color_discrete_map=grid.cdm,
        labels=grid.labels
    )
    return fig

def plot(node: str, quantity: str, long_df: pd.DataFrame):
    """
    Takes the selected node and quantity and a long/tidy dataframe.
    Returns a plot of selected quantity at selected node in form of a dash plotly graph object.
    :param node: selected node
    :param quantity: selected quantity
    :param long_df: long/tidy dataframe
    :return: fig
    """
    fig = go.Figure()
    if quantity == 'Demand':
        df = dataframes['demand_nodes']
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df[node],
                fill="tonexty",
                mode="lines"
            )
        )
    else:
        if node == 'Austria':
            df = long_df[long_df["tech"] == quantity]
            df = df.groupby(['t', 'tech'], as_index=False)['value'].sum()
            print(df)
        else:
            df = long_df[(long_df["tech"] == quantity) & (long_df["idx"] == node)]
        fig.add_trace(
            go.Scatter(
                x=df["t"],
                y=df["value"],
                mode="lines",
                fill="tonexty",
                line={'color':grid.cdm[quantity]}
            )
        )
    fig.update_layout(
        xaxis_title="Time in h",
        yaxis_title="Power in MW"
    )
    return fig

def update_utilization(old_utilization: dict[tuple, float], flows: dict[tuple, float]) -> dict[tuple, float]:
    """
    Takes a dict containing the previous maximum power flow over each edge in the network,
    and a dict containing the current power flow over each edge in the network.
    Returns a dict containing the updated maximum power flow over each edge in the network.
    :param old_utilization: {[node_id, node_id] → power flow between nodes in MW}
    :param flows: {[node_id, node_id] → power flow between nodes in MW}
    :return: {[node_id, node_id] → power flow between nodes in MW}
    """
    new_utilization = old_utilization.copy()
    for key, value in flows.items():
        norm_key = normalize_edge(key)
        if value > new_utilization.get(norm_key, float('-inf')):
            new_utilization[norm_key] = value
    return new_utilization

def get_relative_utilization(utilization: dict[tuple, float]) -> dict[tuple, float]:
    """
    Takes a dict containing the maximum power flow over each edge in the network.
    Returns a dict containing the maximum relative utilization of each edge in the network.
    :param utilization: {[node_id, node_id] → power flow between nodes in MW}
    :return: {[node_id, node_id] → utilization of edge}
    """
    relative_utilization = utilization.copy()
    for key, value in relative_utilization.items():
        relative_utilization[key] = value / grid.lines[key]
    return relative_utilization

def color_gradient(value: float) -> str:
    """
    Takes a value between 0 and 1.
    Returns a formated string for a colour gradient from red to green according to the value.
    :param value: float
    :return: formated string: colour
    """
    r = int(255 * value)
    g = int(255 * (1 - value))
    return f'#{r:02x}{g:02x}00'