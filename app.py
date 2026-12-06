import dash
from dash import html, dcc, Input, Output, State, dash_table, no_update
import dash_leaflet as dl
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.graph_objects as go

import constants as const
import grid_parameters as grid
import helpers
import model
from data import dataframes

DEFAULT_CAPACITY = dataframes['installed_capacity'].to_dict('records')
MAX_CAPACITY = dataframes['installed_capacity_max'].to_dict('records')
TECH_COLUMN = dataframes['installed_capacity'].columns[0]

# Initialize the Dash app
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP], suppress_callback_exceptions=True,
                title="Power System Manager")


def card(title: str, body, header_right=None, **kwargs) -> dbc.Card:
    """A card with a small heading row and optional controls on the right of the heading."""
    header = html.Div([html.H2(title, className="card-title-sm"), header_right],
                      className="d-flex justify-content-between align-items-center mb-2 gap-2 flex-wrap")
    return dbc.Card(dbc.CardBody([header, body]), **kwargs)


def stat_tile(label: str, value_id: str, unit: str) -> dbc.Card:
    return dbc.Card(dbc.CardBody([
        html.Div(label, className="stat-label"),
        html.Div([html.Span("–", id=value_id, className="stat-value"), html.Span(unit, className="stat-unit")]),
    ]), className="stat-tile h-100")


header = html.Header([
    html.Img(src="/assets/Logo_IEE_ohne_Schriftzug.png", className="logo"),
    html.Div([
        html.H1("Power System Manager", className="app-title"),
        html.Div("Dispatch of a simplified Austrian power system over one week", className="app-subtitle"),
    ], className="text-center"),
    html.Img(src="/assets/TU_Graz_Logo.png", className="logo"),
], className="app-header")

welcome = dbc.Modal([
    dbc.ModalHeader(dbc.ModalTitle("Welcome to Power System Manager")),
    dbc.ModalBody(dcc.Markdown('''
        This is a visualization tool based on Dash to let you have a go at managing a power system.

        - The **map** shows a simplified model of the Austrian power system: nine nodes (one for each province)
          and the transmission lines between them. Line thickness shows transmission capacity, colour the peak
          utilization.
        - The **table** below the map lets you redefine the power plant portfolio of the country. Press
          **Run solver** to see how your grid meets the demand.
        - On the **right**, you can plot the demand of one exemplary week and how each technology covers it.

        Feel free to explore and try to minimize both the cost and the $CO_2$ emission!
        ''', mathjax=True)),
    dbc.ModalFooter(dbc.Button("Let's go", id="close-dialog", color="primary")),
], id="my-dialog", is_open=True, centered=True, size="lg")

# Fit the map to the provinces, with some margin for the node labels
_lats = [grid.node_locations[i][0] for i in grid.internal_nodes]
_lons = [grid.node_locations[i][1] for i in grid.internal_nodes]
MAP_BOUNDS = [[min(_lats) - 0.25, min(_lons) - 0.3], [max(_lats) + 0.25, max(_lons) + 0.3]]

grid_map = dl.Map(bounds=MAP_BOUNDS, zoomSnap=0.25, children=[
    dl.TileLayer(
        url='https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/'
            '{z}/{y}/{x}',
        attribution='Tiles &copy; Esri &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors',
        maxZoom=16,
    ),
    dl.LayerGroup(id="lines-layer"),
    *[
        dl.CircleMarker(center=grid.node_locations[i], radius=7, color='white', weight=2,
                        fillColor=helpers.TEXT_PRIMARY, fillOpacity=1,
                        children=dl.Tooltip(grid.node_map[i], permanent=True, direction='top', offset=[0, -6],
                                            className="node-label"))
        for i in grid.internal_nodes
    ],
], className="grid-map")

utilization_legend = html.Div([
    html.Span("Peak line utilization", className="me-2"),
    html.Span("0 %"),
    html.Span(className="legend-ramp mx-2",
              style={"background": f"linear-gradient(to right, {helpers.UTILIZATION_LOW}, "
                                   f"{helpers.UTILIZATION_MID}, {helpers.UTILIZATION_HIGH})"}),
    html.Span("100 %"),
    html.Span("· line width shows capacity", className="ms-2"),
], className="map-legend")

capacity_table = dash_table.DataTable(
    id='editable-table',
    data=DEFAULT_CAPACITY,
    columns=[
        {"name": c if c == TECH_COLUMN else f"{c}", "id": c, "editable": c != TECH_COLUMN,
         **({} if c == TECH_COLUMN else {"type": "numeric"})}
        for c in dataframes['installed_capacity'].columns
    ],
    tooltip_data=[
        {c: {"value": f"Maximum: {row[c]:,.0f} MW", "type": "text"} for c in grid.nodes}
        for row in MAX_CAPACITY
    ],
    tooltip_delay=300,
    tooltip_duration=None,
    editable=True,
    style_as_list_view=True,
    style_table={"overflowX": "auto"},
    style_cell={"fontFamily": helpers.FONT, "fontSize": 13, "padding": "6px 6px", "textAlign": "right",
                "color": helpers.TEXT_PRIMARY, "border": "none", "borderBottom": "1px solid #eeeeee",
                "minWidth": "40px"},
    style_cell_conditional=[{"if": {"column_id": TECH_COLUMN}, "textAlign": "left", "fontWeight": 500,
                             "whiteSpace": "normal", "minWidth": "110px"}],
    style_header={"fontWeight": 600, "backgroundColor": "#f7f7f7", "color": helpers.TEXT_SECONDARY,
                  "borderBottom": "1px solid #dddddd"},
)

portfolio_controls = html.Div([
    dbc.Button("Reset", id="reset-button", color="secondary", outline=True, size="sm"),
    dbc.Button("Run solver", id="run-button", color="primary", size="sm"),
], className="d-flex gap-2")

graph_controls = html.Div([
    dcc.Dropdown(
        id='node-dropdown',
        options=[{'label': 'Austria (all nodes)', 'value': 'Austria'}]
                + [{'label': node, 'value': node} for node in grid.nodes],
        value='Austria', clearable=False, className="graph-dropdown",
    ),
    dcc.Dropdown(
        id='quantity-dropdown',
        options=[{'label': 'Generation mix' if q == 'Stacked Plot' else q, 'value': q} for q in grid.quantities],
        value='Stacked Plot', clearable=False, className="graph-dropdown graph-dropdown-wide",
    ),
], className="d-flex gap-2 flex-wrap")

# App layout
app.layout = html.Div([
    header,
    html.Audio(src="/assets/b423b42.wav", controls=False, autoPlay=True, loop=True),
    welcome,
    # Full-screen spinner while the solver runs
    html.Div(dcc.Loading(type="circle", color="#0d6efd", children=html.Div(id='change-output')),
             className="loading-overlay"),
    dcc.Store(id='original-data', data=DEFAULT_CAPACITY),
    dcc.Store(id='model-store'),
    dcc.Store(id="edge-util", data=[{"i": i, "j": j, "u": 0.0} for (i, j) in grid.monodirectional_lines]),
    dcc.Store(id="total-cost"),
    dcc.Store(id="total-emission"),

    dbc.Container([
        dbc.Row([
            # Left: map and portfolio
            dbc.Col([
                card("Transmission grid", html.Div([grid_map, utilization_legend]), className="mb-3"),
                card("Installed capacity in MW", html.Div([
                    capacity_table,
                    html.Div("Edited cells are highlighted until you run the solver. "
                             "Hover over a cell to see its maximum.", className="hint"),
                    html.Div(id='status-message', className="mt-2"),
                ]), header_right=portfolio_controls, className="mb-3"),
            ], xl=5),

            # Right: results and plot
            dbc.Col([
                dbc.Row([
                    dbc.Col(stat_tile("Total cost", "cost-value", "million €"), xs=6),
                    dbc.Col(stat_tile("Total CO₂ emission", "emission-value", "t CO₂-eq"), xs=6),
                ], className="g-3 mb-3"),
                card("Generation and demand", dcc.Graph(id='graph', className="main-graph",
                                                        config={'displaylogo': False, 'displayModeBar': 'hover'}),
                     header_right=graph_controls, className="mb-3"),
            ], xl=7),
        ], className="g-3"),
    ], fluid=True, className="app-body"),
])


# CALLBACK: Detect changes to the table & re-run model
@app.callback(
    Output('change-output', 'children'),
    Output('status-message', 'children'),
    Output('original-data', 'data'),
    Output('model-store', 'data'),
    Output('edge-util', 'data'),
    Output('total-cost', 'data'),
    Output('total-emission', 'data'),
    Input('run-button', 'n_clicks'),
    State('editable-table', 'data'),
    State('original-data', 'data'),
)
def trigger_model(n_clicks: int, new_data: list[dict], old_data: list[dict]) -> tuple:
    """
    Takes the number of clicks on the run button, new and previous installed capacity data.
    Solves the dispatch model for the whole horizon and returns a status message, the new installed capacity data,
    the dispatch time series, the maximum utilization of each edge, the total cost and the total CO2 emission.
    :param n_clicks: number of clicks
    :param new_data: [{col_id -> row value},...]
    :param old_data: [{col_id -> row value},...]
    :return: ['', status message,
              [{col_id -> row value},...],
              [{'t': hour, 'tech': technology, 'idx': node, 'value': power},...],
              [{'i': node_a, 'j': node_b, 'u': utilization},...],
              total cost in €,
              total CO2 emissions in tCO2]
    """
    def alert(message: str, color: str) -> dbc.Alert:
        return dbc.Alert(message, color=color, className="py-2 mb-0 small", dismissable=True)

    unchanged = (no_update,) * 5
    if n_clicks and helpers.no_change(new_data, old_data):  # the initial call (n_clicks is None) always solves
        return ('', alert("No changes since the last run.", "secondary"), *unchanged)
    if not helpers.valid_input(new_data, dataframes['installed_capacity_max']):
        return ('', alert("Some values are invalid: every value must be a number between 0 and its maximum "
                          "(marked in red).", "danger"), *unchanged)

    capacity_df = helpers.capacity_table_to_df(new_data)
    try:
        result = model.solve(helpers.build_model_input(capacity_df))
    except model.InfeasibleModelError as error:
        return ('', alert(f"No feasible dispatch for this portfolio ({error}).", "warning"), *unchanged)

    edge_list = [{"i": i, "j": j, "u": u} for (i, j), u in helpers.get_relative_utilization(result).items()]
    return ('', None, new_data, helpers.to_timeseries(result), edge_list,
            helpers.total_cost(result, capacity_df), helpers.total_emission(result))


@app.callback(
    Output('editable-table', 'style_data_conditional'),
    Input('editable-table', 'data'),
    Input('original-data', 'data'),
)
def highlight_cells(new_data: list[dict], old_data: list[dict]) -> list[dict]:
    """
    Marks cells that differ from the last solved portfolio, and cells outside 0 to their maximum in red.
    :param new_data: [{col_id -> row value},...]
    :param old_data: [{col_id -> row value},...] of the last run
    :return: style_data_conditional of the table
    """
    styles = []
    for r, (row, old_row, max_row) in enumerate(zip(new_data, old_data, MAX_CAPACITY)):
        for c in grid.nodes:
            try:
                value = float(row[c])
                invalid = pd.isna(value) or not 0 <= value <= float(max_row[c])
            except (KeyError, TypeError, ValueError):
                invalid = True
            if invalid:
                styles.append({"if": {"row_index": r, "column_id": c},
                               "backgroundColor": "#fde2e2", "color": "#b3261e", "fontWeight": 600})
            elif row[c] != old_row.get(c):
                styles.append({"if": {"row_index": r, "column_id": c},
                               "backgroundColor": "#fff4d6", "fontWeight": 600})
    return styles


@app.callback(
    Output('editable-table', 'data'),
    Input('reset-button', 'n_clicks'),
    prevent_initial_call=True,
)
def reset_table(_: int) -> list[dict]:
    """Restores the default power plant portfolio in the table."""
    return DEFAULT_CAPACITY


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
            lines.append(dl.Polyline(
                id=f"{i}-{j}-{round(u, 4)}",
                positions=[grid.node_locations[i], grid.node_locations[j]],
                color=helpers.utilization_color(u),
                opacity=0.9,
                weight=grid.lines[(i, j)] * const.EDGE_WEIGHT,
                children=[dl.Tooltip(html.Span([
                    html.B(f"{grid.node_map[i]} – {grid.node_map[j]}"), html.Br(),
                    f"{grid.lines[(i, j)]:,} MW transmission capacity", html.Br(),
                    f"{round(u * 100)} % peak utilization"]))]))
    return lines


@app.callback(
    Output("cost-value", "children"),
    Output("emission-value", "children"),
    Input('total-cost', 'data'),
    Input('total-emission', 'data')
)
def update_results(cost_result: float | None, emission_result: float | None) -> tuple[str, str]:
    """
    Takes the values for total cost and total CO2 emission and formats them for the stat tiles.
    :param cost_result: total cost in €
    :param emission_result: total CO2 emission in tCO2
    :return: formatted cost, formatted emission
    """
    if cost_result is None or emission_result is None:
        return "–", "–"
    return f"{cost_result / 1e6:,.2f}", f"{emission_result:,.0f}"


# CALLBACK: Update Graph
@app.callback(
    Output('graph', 'figure'),
    Input('node-dropdown', 'value'),
    Input('quantity-dropdown', 'value'),
    Input('model-store', 'data')
)
def update_graph(selected_node: str, selected_quantity: str, solver_data: list[dict] | None) -> go.Figure:
    """
    Takes the selected node and quantity to display from drop-down selection and solver data.
    Returns a figure in form of a dash plotly graph object to display selection.
    :param selected_node: node_id
    :param selected_quantity: quantity
    :param solver_data: long/tidy records of the solver results
    :return: go.Figure()
    """
    if not solver_data and selected_quantity != 'Demand':
        return go.Figure(layout={'template': 'plotly_white', 'xaxis': {'visible': False},
                                 'yaxis': {'visible': False}})
    long_df = pd.DataFrame(solver_data)

    if selected_quantity == 'Stacked Plot':
        return helpers.stacked_plot(selected_node, long_df)
    else:
        return helpers.plot(selected_node, selected_quantity, long_df)


@app.callback(
    Output("my-dialog", "is_open"),
    Input("close-dialog", "n_clicks"),
    prevent_initial_call=True,
)
def toggle_dialog(_: int) -> bool:
    """Closes the welcome dialog."""
    return False


if __name__ == '__main__':
    app.run(debug=True)
