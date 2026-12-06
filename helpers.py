import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import constants as const
import data
import grid_parameters as grid
from datatypes import ModelInput, ModelResult


# --- Input processing -------------------------------------------------------------------------------------------------

def capacity_table_to_df(table: list[dict]) -> pd.DataFrame:
    """
    Converts the records of the editable capacity table into a dataframe indexed by technology
    (canonical names from grid_parameters) with one numeric column per node.
    :param table: [{col_id -> row value},...]
    :return: dataframe, index: technology, columns: node names, values: installed capacity in MW
    """
    df = pd.DataFrame(table)
    df = df.set_index(df.columns[0])
    canonical = {t.lower(): t for t in grid.technologies}
    df.index = [canonical.get(str(name).strip().lower(), name) for name in df.index]
    return df[grid.nodes].apply(pd.to_numeric)


def get_capacity(technology: str, capacity_df: pd.DataFrame) -> dict[int, float]:
    """
    Takes a technology and the installed capacity dataframe.
    Returns installed capacities of that technology for all nodes.
    :param technology: technology name
    :param capacity_df: dataframe from capacity_table_to_df
    :return: {node_id -> installed capacity in MW}
    """
    row = capacity_df.loc[technology]
    return {grid.node_ids[name]: float(row[name]) for name in grid.nodes}


def get_profile(df: pd.DataFrame, hours: list[int]) -> dict[tuple[int, int], float]:
    """
    Takes a time series sheet (one row per hour, one column per node) and returns its values per node and hour.
    :param df: dataframe with node names as columns
    :param hours: hours (row positions) to read
    :return: {(node_id, t) -> value}
    """
    return {(grid.node_ids[name], t): float(df[name].iloc[t]) for name in grid.nodes for t in hours}


def build_model_input(capacity_df: pd.DataFrame) -> ModelInput:
    """
    Combines the installed capacities with demand, wind and solar profiles into the model input.
    :param capacity_df: dataframe from capacity_table_to_df
    :return: ModelInput for the whole horizon
    """
    hours = list(range(const.HOURS_TOTAL))
    capacity = {tech: get_capacity(tech, capacity_df) for tech in grid.technologies}
    wind_cf = get_profile(data.dataframes['wind_profile_nodes'], hours)
    solar_cf = get_profile(data.dataframes['PV_profile_nodes'], hours)
    return ModelInput(
        hours=hours,
        demand=get_profile(data.dataframes['demand_nodes'], hours),
        gen_wind={(n, t): cf * capacity[grid.WIND][n] for (n, t), cf in wind_cf.items()},
        gen_solar={(n, t): cf * capacity[grid.SOLAR][n] for (n, t), cf in solar_cf.items()},
        capacity=capacity,
        initial_storage=dict(grid.initial_storage),
        max_storage=dict(grid.max_storage),
    )


def no_change(new_data: list[dict], old_data: list[dict]) -> bool:
    """
    Takes two sets of table data, checks for equality.
    :return: True if equal, False if different
    """
    return new_data == old_data


def valid_input(data_rows: list[dict], limit: pd.DataFrame) -> bool:
    """
    Takes a set of table data and a dataframe containing upper bounds.
    Returns True if every entry is a number between zero and its upper bound.
    :param data_rows: [{col_id -> row value},...]
    :param limit: dataframe containing upper bounds, same layout as the table
    :return: boolean value
    """
    limit_rows = limit.to_dict(orient="records")
    if len(data_rows) != len(limit_rows):
        return False
    for data_row, limit_row in zip(data_rows, limit_rows):
        for key in grid.nodes:
            try:
                val = float(data_row[key])
                lim = float(limit_row[key])
            except (KeyError, ValueError, TypeError):
                return False
            if pd.isna(val) or val < 0 or val > lim:
                return False
    return True


# --- Results ----------------------------------------------------------------------------------------------------------

def energy_per_technology(result: ModelResult) -> dict[str, float]:
    """
    Sums up the energy over all nodes and hours for each technology and for imports.
    Pumped storage counts charged plus discharged energy, as both cause operating cost.
    :return: {technology -> energy in MWh}
    """
    energy = {tech: sum(series.values()) for tech, series in result.dispatch.items()}
    energy[grid.PUMPED_STORAGE] = sum(result.storage_charge.values()) + sum(result.storage_discharge.values())
    energy[grid.IMPORTS] = sum(result.imports.values())
    return energy


def get_investment_cost(capacity_df: pd.DataFrame) -> float:
    """
    Calculates the total investment cost of a collection of power plants from installed capacities.
    :param capacity_df: dataframe from capacity_table_to_df
    :return: investment cost in €
    """
    return sum(capacity_df.loc[tech].sum() * data.tech_value(tech, 'investment cost') for tech in grid.technologies)


def total_cost(result: ModelResult, capacity_df: pd.DataFrame) -> float:
    """
    Investment cost plus variable cost of all generation and of imported grey electricity.
    :return: total cost in €
    """
    variable = sum(data.variable_cost_rate(tech) * e for tech, e in energy_per_technology(result).items())
    return get_investment_cost(capacity_df) + variable


def total_emission(result: ModelResult) -> float:
    """
    :return: CO2 emission of all generation and of imported grey electricity in tCO2
    """
    return sum(data.tech_value(tech, 'variable emission') * e for tech, e in energy_per_technology(result).items())


def to_timeseries(result: ModelResult) -> list[dict]:
    """
    Converts dispatch and imports into long/tidy records for the plots.
    :return: [{'t': hour, 'tech': technology, 'idx': node name, 'value': power in MW},...]
    """
    series = {**result.dispatch, grid.IMPORTS: result.imports}
    return [
        {'t': t, 'tech': tech, 'idx': grid.node_map[n], 'value': value}
        for tech, values in series.items()
        for (n, t), value in values.items()
    ]


def get_relative_utilization(result: ModelResult) -> dict[tuple[int, int], float]:
    """
    Maximum flow over the horizon in either direction, relative to the line capacity.
    :return: {(node_id, node_id) -> utilization between 0 and 1}
    """
    utilization = {line: 0.0 for line in grid.monodirectional_lines}
    for (i, j, _), value in result.flows.items():
        line = (min(i, j), max(i, j))
        utilization[line] = max(utilization[line], value)
    return {line: u / grid.lines[line] for line, u in utilization.items()}


# --- Plots ------------------------------------------------------------------------------------------------------------

def stacked_plot(node: str, df: pd.DataFrame) -> go.Figure:
    """
    Takes a selected node and a long/tidy dataframe and returns a plotly stacked area plot.
    :param node: selected node name or 'Austria'
    :param df: long/tidy dataframe
    :return: fig
    """
    if node == 'Austria':
        df = df.groupby(['t', 'tech'], as_index=False)['value'].sum()
    else:
        df = df[df['idx'] == node]
    return px.area(df, x="t", y="value", color="tech", color_discrete_map=grid.cdm, labels=grid.labels)


def plot(node: str, quantity: str, long_df: pd.DataFrame) -> go.Figure:
    """
    Returns a plot of the selected quantity at the selected node.
    :param node: selected node name or 'Austria'
    :param quantity: selected quantity
    :param long_df: long/tidy dataframe
    :return: fig
    """
    fig = go.Figure()
    if quantity == 'Demand':
        df = data.dataframes['demand_nodes'].iloc[:const.HOURS_TOTAL]
        y = df[grid.nodes].sum(axis=1) if node == 'Austria' else df[node]
        fig.add_trace(go.Scatter(x=list(range(len(df))), y=y, fill="tozeroy", mode="lines"))
    else:
        df = long_df[long_df["tech"] == quantity]
        if node == 'Austria':
            df = df.groupby('t', as_index=False)['value'].sum()
        else:
            df = df[df["idx"] == node]
        fig.add_trace(go.Scatter(x=df["t"], y=df["value"], mode="lines", fill="tozeroy",
                                 line={'color': grid.cdm[quantity]}))
    fig.update_layout(xaxis_title=grid.labels['t'], yaxis_title=grid.labels['value'])
    return fig


def color_gradient(value: float) -> str:
    """
    Takes a value between 0 and 1 (clamped).
    Returns a colour on a gradient from green (0) to red (1).
    :param value: float
    :return: hex colour string
    """
    value = min(max(value, 0.0), 1.0)
    r = int(255 * value)
    g = int(255 * (1 - value))
    return f'#{r:02x}{g:02x}00'
