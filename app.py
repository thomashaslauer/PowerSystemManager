import dash
from dash import html, dcc, Input, Output, State, dash_table, no_update
import dash_leaflet as dl
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import model
import grid_parameters as grid
import helpers
import datatypes
import constants as const

# Initialize the Dash app
app = dash.Dash(__name__, suppress_callback_exceptions=True)

# Load initial data
dataframes = helpers.load_spreadsheets('spreadsheets')

# App layout
app.layout = html.Div([
    html.H1("Energieplaner 2.0"),

    # === MAIN SECTION: Map + Table + Graph ===
    html.Div([
        # Left Section: Map + Table + Button
        html.Div([
            dl.Map(center=const.CENTER_COORDINATES, zoom=const.ZOOM, children=[
                dl.TileLayer(
                    url='https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
                    attribution='&copy; <a href="https://carto.com/">CARTO</a>'
                ),
                *[
                    dl.Marker(position=grid.node_locations[i], children=dl.Tooltip(f"Node {i}"))
                    for i in grid.internal_nodes
                    if i in grid.node_locations
                ],
                dl.LayerGroup(id="lines-layer"),
                dcc.Store(id="edge-util", data=[
                    {"i": i, "j": j, "u": 0.0}
                    for (i, j) in grid.monodirectional_lines
                ])
            ], style={'height': '50%', 'width': '100%', 'background-color': '#6BA3A3'}),
            dbc.Container([
                dash_table.DataTable(
                    id='editable-table',
                    data=dataframes['installed_capacity'].to_dict('records'),
                    columns=[
                        {"name": i, "id": i, "editable": i != "Technology"}
                        for i in dataframes['installed_capacity'].columns
                    ],
                    editable=True
                ),
                html.Div(id='change-output'),
                dcc.Store(id='original-data', data=dataframes['installed_capacity'].to_dict('records'))
            ]),
            dbc.Button("Run Solver", id="run-button", color="primary"),
            dcc.Store(id="total-cost"),
            dcc.Store(id="total-emission"),
            html.Div(id='results-display')
        ], style={'flex': '1', 'min-width': '0', 'height': '90vh'}),

        # Right Section: Graph controls + Graph
        html.Div([
            html.Div([
                html.Label("Select Node"),
                dcc.Dropdown(
                    id='node-dropdown',
                    options=[{'label': node, 'value': node} for node in grid.nodes],
                    value='Bgld',
                    clearable=False
                )
            ], style={'width': '30%', 'display': 'inline-block'}),
            html.Div([
                html.Label("Select Quantity"),
                dcc.Dropdown(
                    id='quantity-dropdown',
                    options=[{'label': q.replace('_', ' ').capitalize(), 'value': q} for q in grid.quantities],
                    value='demand',
                    clearable=False
                )
            ], style={'width': '30%', 'display': 'inline-block', 'marginLeft': '2%'}),
            dcc.Store(id='simulation-store'), #data=initial_timeseries),
            dcc.Graph(id='simulation-graph', style={
                'width': '100%', 'height': '100%', 'background-color': '#6BA3A3'
            }),
        ], style={'flex': '1', 'min-width': '0', 'height': '90vh', 'margin-top': '0px'})
    ], style={'display': 'flex', 'gap': '10px', 'height': '90vh', 'flex-wrap': 'wrap'})
])

# CALLBACK: Detect changes to the table & re-run model
@app.callback(
    Output('change-output', 'children'),
    Output('original-data', 'data'),
    Output('simulation-store', 'data'),
    Output('edge-util', 'data'),
    Output('total-cost', 'data'),
    Output('total-emission', 'data'),
    Input('run-button', 'n_clicks'),
    State('editable-table', 'data'),
    State('original-data', 'data')
)

def trigger_model(n_clicks: int, new_data: list[dict], old_data: list[dict]) -> tuple[str, list[dict[str, list]], list, list, float, float]:
    """
    Takes the number of clicks on the run button, new and previous installed capacity data.
    Returns a retrun message, the new installed capacity data, a timeseries of various optimization model outputs,
    a list of dicts that contains the maximum utilization of each edge in the system, the total cost and total CO2 emission.
    :param n_clicks: number of clicks
    :param new_data: [{col_id -> row value},...]
    :param old_data: [{col_id -> row value},...]
    :return: [return message,
              [{col_id -> row value},...],
              [{key_a -> [value0, value1,...]},...],
              [{'i': node_a, 'j': node_b, 'u': utilization},...],
              total cost in €,
              total CO2 emissions in tCO2]
    """
    if helpers.no_change(new_data, old_data) and n_clicks:      # check if any change has occurred, not on initial execution
        return "No detectable changes", no_update, no_update, no_update, no_update, no_update
    elif not helpers.valid_input(new_data, dataframes['installed_capacity_max']):
        return "Input invalid", no_update, no_update, no_update, no_update, no_update

    installed_capacity_df = pd.DataFrame(new_data)
    cols_to_convert = installed_capacity_df.columns[1:] # Convert all entries except first column to float
    installed_capacity_df[cols_to_convert] = installed_capacity_df[cols_to_convert].apply(pd.to_numeric)

    dataframes['installed_capacity'] = pd.DataFrame(new_data)
    result = datatypes.FlowResult(next_storage=grid.initial_storage)
    timeseries = []
    cost = helpers.get_investment_cost(new_data) # initialize total cost variable with investment cost of all technologies
    emission = 0                                                        # initialize total emission with zero (no 'investment emission')
    utilization = {k: 0 for k in grid.monodirectional_lines}
    for t in range(const.HOURS_TOTAL):
        snapshot = datatypes.GridSnapshot(
            helpers.get_dict(dataframes['demand_nodes'], t),
            helpers.get_generation(helpers.get_dict(dataframes['wind_profile_nodes'], t),
                                   helpers.get_constraint('Wind', installed_capacity_df)),
            helpers.get_generation(helpers.get_dict(dataframes['PV_profile_nodes'], t),
                                   helpers.get_constraint('Solar', installed_capacity_df)),
            result.next_storage
        )
        result = model.model_flow(snapshot, installed_capacity_df)

        timeseries.append({
            't': t,
            'dispatch_gas': result.dispatch_gas,
            'dispatch_biomass': result.dispatch_biomass,
            'dispatch_runofriver': result.dispatch_runofriver,
            'dispatch_pumpedstorage': result.next_storage
        })

        cost += (helpers.update_cost(result)
                + helpers.nondispatchable_cost(snapshot.gen_solar, snapshot.gen_wind))
        emission += (helpers.update_emission(result)
                    + helpers.nondispatchable_emission(snapshot.gen_solar, snapshot.gen_wind))

        utilization = helpers.update_utilization(utilization, result.flows)
    relative_utilization = helpers.get_relative_utilization(utilization)
    edge_list = [
        {"i": i, "j": j, "u": u}
        for (i, j), u in relative_utilization.items()
    ]

    return '', new_data, timeseries, edge_list, cost, emission

@app.callback(
    Output("lines-layer", "children"),
    Input("edge-util", "data")
)
def redraw_lines(edge_list: list[dict]) -> list:
    """
    Takes a list of dicts that contains the maximum utilization of each edge in the system.
    Returns a list containing dash html leaflet polylines for displaying the edges with colour formatting.
    :param edge_list: [{'i': node_a, 'j': node_b, 'u': utilization},...]
    :return: [dl.Polyline(), ...]
    """
    lines = []
    for e in edge_list:
        i, j, u = e["i"], e["j"], e["u"]
        if i in grid.internal_nodes and j in grid.internal_nodes \
           and i in grid.node_locations and j in grid.node_locations:
            color = helpers.color_gradient(u)
            lines.append(dl.Polyline(
                id=f"{i}-{j}-{round(u, 4)}",
                positions=[grid.node_locations[i], grid.node_locations[j]],
                color=color,
                weight=grid.lines[(i,j)] * const.EDGE_WEIGHT,
                children=[dl.Tooltip(html.Span([f"{grid.lines[(i,j)]} MW transmission capacity", html.Br(),
                                                f"{round(u * 100)}% utilization"]))]))
    return lines

@app.callback(
    Output("results-display", "children"),
    Input('total-cost', 'data'),
    Input('total-emission', 'data')
)
def update_results(cost_result: float, emission_result: float) -> list:
    """
    Takes the values for total cost and total CO2 emission.
    Returns a list containing a dash html component for displaying the results.
    :param cost_result: total cost in €
    :param emission_result: total CO2 emission in tCO2
    :return: [html.Div()]
    """
    return [
        html.Div([f"Total cost: {cost_result} Euro",
                  html.Br(),
                  f"Total emission: {emission_result} tCO2"])
    ]

# CALLBACK: Update Graph
@app.callback(
    Output('simulation-graph', 'figure'),
    Input('node-dropdown', 'value'),
    Input('quantity-dropdown', 'value'),
    Input('editable-table', 'data'),
    Input('simulation-store', 'data')
)
def update_graph(selected_node: str, selected_quantity: str, table_data: list[dict], solver_data: pd.DataFrame):
    """
    Takes the selected node and quantity to display from drop-down selection, installed capacity data and solver data.
    Returns a figure in form of a dash plotly graph object to display selection.
    :param selected_node: node_id
    :param selected_quantity: quantity
    :param table_data: [{col_id -> row value},...]
    :param solver_data: dataframe containing solver data
    :return: go.Figure()
    """
    df_key_map = {
        'demand': 'demand_nodes',
        'wind': 'wind_profile_nodes',
        'solar': 'PV_profile_nodes',
        'fossil_gas': 'dispatch_gas',
        'biomass': 'dispatch_biomass',
        'hydro_run-of-river': 'dispatch_runofriver',
        'hydro_pumped_storage': 'dispatch_pumpedstorage'
    }
    df_key = df_key_map.get(selected_quantity)

    # Handle dispatch separately
    if selected_quantity in ['fossil_gas', 'biomass', 'hydro_run-of-river', 'hydro_pumped_storage']:
        dispatch_data = solver_data
        if not dispatch_data:
            return go.Figure().update_layout(title="No simulation data available.")

        if not hasattr(grid, "node_ids") or selected_node not in grid.node_ids:
            return go.Figure().update_layout(title=f"Node ID for {selected_node} not found.")

        node_id = str(grid.node_ids[selected_node])
        x = [entry['t'] for entry in dispatch_data]
        y = [entry[df_key].get(node_id, 0.0) for entry in dispatch_data]

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=y, mode='lines', name=f"{selected_quantity} dispatch"))
        if selected_quantity == 'hydro_pumped_storage':
            fig.update_layout(
                title=f"{selected_quantity.replace('_', ' ').capitalize()} level at {selected_node}",
                xaxis_title="Time in h",
                yaxis_title="stored Energy in MWh",
                template='plotly_white'
            )
            return fig
        fig.update_layout(
            title=f"{selected_quantity.replace('_', ' ').capitalize()} Dispatch at {selected_node}",
            xaxis_title="Time in h",
            yaxis_title="Power in MW",
            template='plotly_white'
        )
        return fig

    # For non-dispatch: load from static dataframes
    if df_key not in dataframes:
        return go.Figure().update_layout(title=f"Data not available for {selected_quantity}")

    df = dataframes[df_key]
    x = df['timestamp'] if 'timestamp' in df.columns else df.index

    if selected_quantity == 'demand':
        y = df[selected_node]

    else:
        ic_df = pd.DataFrame(table_data)
        installed_capacity = float(ic_df.loc[(ic_df['Technology'] == selected_quantity.capitalize()), selected_node].values[0])
        y = df[selected_node] * installed_capacity

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode='lines', name=selected_node))
    fig.update_layout(
        title=f"{selected_quantity.capitalize()} at {selected_node}",
        xaxis_title="Time in h",
        yaxis_title=f"{selected_quantity.capitalize()} in MW",
        template='plotly_white'
    )
    return fig

if __name__ == '__main__':
    app.run(debug=True)