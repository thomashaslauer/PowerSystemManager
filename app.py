import dash
from dash import html, dcc, Input, Output, State, dash_table, no_update
import dash_leaflet as dl
import dash_bootstrap_components as dbc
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
    html.Div([
        html.Img(
            src="/assets/Logo_IEE_ohne_Schriftzug.png",
            style={"height": "100px"}
        ),
        html.H1(
            "Power System Manager",
            style={'font-family': 'sans-serif', 'font-size': '40px', 'font-weight': 'bold'}
        ),
        html.Img(
            src="/assets/TU_Graz_Logo.svg",
            style={"height": "100px"}
        )
    ], style={"display": "flex", "justifyContent": "space-between", "alignItems": "center"}),
    html.Audio(
        src="/assets/b423b42.wav",
        controls=False,
        autoPlay=True,
        loop=True
    ),
    html.Dialog(
        id="my-dialog",
        open=True,
        children=[
            dcc.Markdown('''
            Welcome to **Power System Manager**!
            
            This is a visualization tool based on Dash to let you have a go at managing a power system. On this page 
            you'll find an interactive map of a simplified model of the power system of Austria. It is modeled by nine 
            nodes (one for each province) and edges, representing the transmission lines between them. Below the map, 
            there is an editable table, that allows you to redefine the power plant portfolio of the country. On the 
            right-hand-side of the screen you're able to plot the power demand of one exemplary week and see how your 
            grid meets that demand. 
            
            Feel free to explore and try to minimize both the cost and $CO_2$-emission at the bottom of the page!
            ''', mathjax=True),
            html.Button("Close", id="close-dialog")
        ],
        style={
            "zIndex": 9999,       # ensure it's on top
            "top": "30%",
            "padding": "20px",
            "border": "none",
            "borderRadius": "4px",
            "boxShadow": "0 2px 10px rgba(0,0,0,0.3)",
            "max-width": "33%"
        }
    ),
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
                    dl.Marker(position=grid.node_locations[i], children=dl.Tooltip(f"{grid.node_map[i]}"))
                    for i in grid.internal_nodes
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
                html.Div(
                    dcc.Loading(
                        id="loading-1",
                        type="cube",
                        color="#78184a",
                        children=html.Div(id='change-output')
                    ),
                    style={
                        "zIndex": 9998,
                        "position": "fixed",
                        "top": 0,
                        "left": 0,
                        "width": "100%",
                        "height": "100%",
                        "display": "flex",
                        "align-items": "center",
                        "justifyContent": "center",
                        "pointerEvents": "none"}
                ),
                dcc.Store(id='original-data', data=dataframes['installed_capacity'].to_dict('records'))
            ]),
            dbc.Button("Run Solver", id="run-button", color="primary"),
            dcc.Store(id="total-cost"),
            dcc.Store(id="total-emission"),
            html.Div(id='results-display')
        ], style={'flex': '0.45', 'min-width': '0', 'height': '90vh'}),

        # Right Section: Graph controls + Graph
        html.Div([
            html.Div([
                html.Label("Select Node"),
                dcc.Dropdown(
                    id='node-dropdown',
                    options=[{'label': 'Austria (sum of all nodes)', 'value': 'Austria'}] + [{'label': node, 'value': node} for node in grid.nodes],
                    value='Austria',
                    clearable=False
                )
            ], style={'width': '30%', 'display': 'inline-block', 'marginLeft': '10%'}),
            html.Div([
                html.Label("Select Quantity"),
                dcc.Dropdown(
                    id='quantity-dropdown',
                    options=[{'label': q.replace('_', ' ').capitalize(), 'value': q} for q in grid.quantities],
                    value='Stacked Plot',
                    clearable=False
                )
            ], style={'width': '30%', 'display': 'inline-block', 'marginLeft': '2%'}),
            dcc.Store(id='model-store'), #data=initial_timeseries),
            dcc.Graph(id='graph', style={
                'width': '100%', 'height': '100%', 'background-color': '#6BA3A3'
            }),
        ], style={'flex': '0.55', 'min-width': '0', 'height': '80vh', 'margin-top': '0px'})
    ], style={'display': 'flex', 'gap': '5px', 'height': '90vh', 'flex-wrap': 'wrap'})
])

# CALLBACK: Detect changes to the table & re-run model
@app.callback(
    Output('change-output', 'children'),
    Output('original-data', 'data'),
    Output('model-store', 'data'),
    Output('edge-util', 'data'),
    Output('total-cost', 'data'),
    Output('total-emission', 'data'),
    Input('run-button', 'n_clicks'),
    State('editable-table', 'data'),
    State('original-data', 'data'),
)

def trigger_model(n_clicks: int, new_data: list[dict], old_data: list[dict]) -> tuple[str, list[dict[str, list]], list, list, float, float]:
    """
    Takes the number of clicks on the run button, new and previous installed capacity data.
    Returns a return message, the new installed capacity data, a timeseries of various optimization model outputs,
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
    emission = 0                                 # initialize total emission with zero (no 'investment emission')
    utilization = {k: 0 for k in grid.monodirectional_lines}
    for t in range(const.HOURS_TOTAL):
        wind_generation = helpers.get_generation(helpers.get_dict(dataframes['wind_profile_nodes'], t),
                                   helpers.get_constraint('Wind', installed_capacity_df))
        solar_generation = helpers.get_generation(helpers.get_dict(dataframes['PV_profile_nodes'], t),
                                   helpers.get_constraint('Solar', installed_capacity_df))
        snapshot = datatypes.GridSnapshot(
            helpers.get_dict(dataframes['demand_nodes'], t),
            wind_generation,
            solar_generation,
            result.next_storage
        )
        result = model.model_flow(snapshot, installed_capacity_df)

        timeseries.append({
            't': t,
            'Biomass': result.dispatch_biomass,
            'Fossil Gas': result.dispatch_gas,
            'Hydro Pumped Storage': result.dispatch_pumpedstorage,
            'Hydro Run-of-River': result.dispatch_runofriver,
            'Solar': solar_generation,
            'Wind': wind_generation,
            'Imported Grey Electricity': helpers.get_imports(result.flows)
        })

        cost += helpers.update_cost(result, snapshot.gen_solar, snapshot.gen_wind)
        emission += helpers.update_emission(result, snapshot.gen_solar, snapshot.gen_wind)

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
        html.Div([f"Total cost: {cost_result/1e6:.2f} million €",
                  html.Br(),
                  f"Total emission: {emission_result:.1f} tCO₂-eq"])
    ]

# CALLBACK: Update Graph
@app.callback(
    Output('graph', 'figure'),
    Input('node-dropdown', 'value'),
    Input('quantity-dropdown', 'value'),
    Input('model-store', 'data')
)
def update_graph(selected_node: str, selected_quantity: str, solver_data: pd.DataFrame):
    """
    Takes the selected node and quantity to display from drop-down selection and solver data.
    Returns a figure in form of a dash plotly graph object to display selection.
    :param selected_node: node_id
    :param selected_quantity: quantity
    :param solver_data: dataframe containing solver data
    :return: go.Figure()
    """
    long_df = helpers.flatten_timeseries(solver_data)

    # stacked plot
    if selected_quantity == 'Stacked Plot':
        return helpers.stacked_plot(selected_node, long_df)
    else:
        return helpers.plot(selected_node, selected_quantity, long_df)

@app.callback(
    Output("my-dialog", "open"),
    Input("close-dialog", "n_clicks")
)
def toggle_dialog(close_clicks: int) -> bool:
    """
    Takes the number of clicks on the close-dialog buttons.
    Returns a boolean variable for whether the dialog should be closed.
    :param close_clicks: number of clicks
    :return: False if dialog is supposed to be closed.
    """
    ctx = dash.callback_context

    if not ctx.triggered:
        raise dash.exceptions.PreventUpdate

    trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

    if trigger_id == "close-dialog":
        return False
    return True

if __name__ == '__main__':
    app.run(debug=True)