import pandas as pd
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

FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
TEXT_PRIMARY = '#191919'
TEXT_SECONDARY = '#666666'
GRID_COLOR = '#ebebeb'
UTILIZATION_LOW = '#1a9850'     # line colour at 0 % utilization (green)
UTILIZATION_MID = '#fee08b'     # line colour at 50 % utilization (yellow)
UTILIZATION_HIGH = '#d73027'    # line colour at 100 % utilization (red)


def _rgba(hex_color: str, alpha: float) -> str:
    r, g, b = (int(hex_color[k:k + 2], 16) for k in (1, 3, 5))
    return f'rgba({r},{g},{b},{alpha})'


def _style(fig: go.Figure) -> go.Figure:
    """
    Applies the common look of all time series plots: recessive grid, legend at the bottom of the figure,
    one tick per day and a unified hover that lists all series of the hovered hour.
    """
    fig.update_layout(
        template='plotly_white',
        font={'family': FONT, 'color': TEXT_PRIMARY, 'size': 13},
        margin={'l': 64, 'r': 16, 't': 32, 'b': 16},
        hovermode='x unified',
        hoverlabel={'font': {'family': FONT}},
        # Anchored to the figure rather than the plot area, so plotly reserves room for it below the
        # tick labels however many rows it wraps into
        legend={'orientation': 'h', 'yref': 'container', 'yanchor': 'bottom', 'y': 0, 'x': 0, 'title': None,
                'traceorder': 'normal', 'font': {'color': TEXT_PRIMARY}},
        plot_bgcolor='white',
        paper_bgcolor='white',
    )
    fig.update_xaxes(title=None, tick0=0, dtick=24, range=[0, const.HOURS_TOTAL - 1], ticksuffix=' h',
                     gridcolor=GRID_COLOR, zeroline=False, showline=False,
                     title_font={'color': TEXT_SECONDARY}, tickfont={'color': TEXT_SECONDARY})
    fig.update_yaxes(title=grid.labels['value'], tickformat=',~s', gridcolor=GRID_COLOR,
                     zerolinecolor='#bdbdbd', title_font={'color': TEXT_SECONDARY},
                     tickfont={'color': TEXT_SECONDARY})
    return fig


def demand_series(node: str) -> pd.Series:
    """
    :param node: node name or 'Austria'
    :return: demand per hour in MW
    """
    df = data.dataframes['demand_nodes'].iloc[:const.HOURS_TOTAL].reset_index(drop=True)
    return df[grid.nodes].sum(axis=1) if node == 'Austria' else df[node]


def _wide(node: str, long_df: pd.DataFrame) -> pd.DataFrame:
    """
    :return: dataframe, index: hour, columns: technology, values: power in MW at the node (or summed over Austria)
    """
    if node != 'Austria':
        long_df = long_df[long_df['idx'] == node]
    return long_df.pivot_table(index='t', columns='tech', values='value', aggfunc='sum')


def stacked_plot(node: str, long_df: pd.DataFrame) -> go.Figure:
    """
    Takes a selected node and a long/tidy dataframe and returns a stacked area plot of the generation mix
    with the demand as a line on top. Pumped storage charging is drawn below zero.
    :param node: selected node name or 'Austria'
    :param long_df: long/tidy dataframe
    :return: fig
    """
    wide = _wide(node, long_df)
    fig = go.Figure()
    for tech in grid.stack_order:
        if tech not in wide or wide[tech].abs().max() < 1e-6:
            continue    # technologies that never run are left out of the plot and the legend
        y = wide[tech]
        color = grid.cdm[tech]
        common = dict(x=wide.index, mode='lines', line={'width': 0, 'color': color}, fillcolor=color,
                      hovertemplate='%{y:,.0f} MW')
        if tech == grid.PUMPED_STORAGE:
            fig.add_trace(go.Scatter(y=y.clip(lower=0), name=tech, stackgroup='supply', **common))
            if y.min() < -1e-6:
                fig.add_trace(go.Scatter(
                    y=y.clip(upper=0), name=f'{tech} (charging)', stackgroup='charging',
                    fillpattern={'shape': '/', 'fgcolor': color, 'bgcolor': 'white', 'solidity': 0.4},
                    **{**common, 'fillcolor': None}))
        else:
            fig.add_trace(go.Scatter(y=y, name=tech, stackgroup='supply', **common))
    demand = demand_series(node)
    fig.add_trace(go.Scatter(x=demand.index, y=demand, name='Demand', mode='lines',
                             line={'color': TEXT_PRIMARY, 'width': 2}, hovertemplate='%{y:,.0f} MW'))
    return _style(fig)


def plot(node: str, quantity: str, long_df: pd.DataFrame) -> go.Figure:
    """
    Returns a plot of the selected quantity at the selected node.
    :param node: selected node name or 'Austria'
    :param quantity: selected quantity
    :param long_df: long/tidy dataframe
    :return: fig
    """
    if quantity == 'Demand':
        y, color = demand_series(node), TEXT_PRIMARY
    else:
        wide = _wide(node, long_df)
        y = wide[quantity] if quantity in wide else pd.Series(0.0, index=range(const.HOURS_TOTAL))
        color = grid.cdm[quantity]
    fig = go.Figure(go.Scatter(x=y.index, y=y, name=quantity, mode='lines', fill='tozeroy',
                               line={'color': color, 'width': 2}, fillcolor=_rgba(color, 0.12),
                               hovertemplate='%{y:,.0f} MW'))
    fig.update_layout(showlegend=False)
    return _style(fig)


def utilization_color(value: float) -> str:
    """
    Takes a value between 0 and 1 (clamped).
    Returns a colour on a green (0) - yellow (0.5) - red (1) ramp.
    :param value: float
    :return: hex colour string
    """
    value = min(max(value, 0.0), 1.0)
    if value <= 0.5:
        start, end, t = UTILIZATION_LOW, UTILIZATION_MID, value * 2
    else:
        start, end, t = UTILIZATION_MID, UTILIZATION_HIGH, (value - 0.5) * 2
    a_rgb = [int(start[k:k + 2], 16) for k in (1, 3, 5)]
    b_rgb = [int(end[k:k + 2], 16) for k in (1, 3, 5)]
    return '#' + ''.join(f'{round(a + (b - a) * t):02x}' for a, b in zip(a_rgb, b_rgb))
