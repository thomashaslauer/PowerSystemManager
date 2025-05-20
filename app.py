import dash
from dash import html, dcc, Input, Output, State, callback, dash_table
import dash_leaflet as dl
import dash_bootstrap_components as dbc
import pandas as pd
import simulation as sim
import grid_parameters as grid
import helpers
import datatypes
import constants as const

# Initialize the Dash app
app = dash.Dash(__name__, suppress_callback_exceptions=True)

# Load initial data
dataframes = helpers.load_spreadsheets('spreadsheets')
initial_storage = grid.initial_storage

# App layout
app.layout = html.Div([
    html.H1("Energieplaner 2.0"),

    # === MAIN SECTION: Map + Table + Graph ===
    html.Div([
        # Left Section: Map + Table
        html.Div([
            dl.Map(center=[47.6964, 13.3458], zoom=7.25, children=[
                dl.TileLayer(
                    url='https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
                    attribution='&copy; <a href="https://carto.com/">CARTO</a>'
                ), *[
                    dl.Marker(position=grid.node_locations[i], children=dl.Tooltip(f"Node {i}"))
                    for i in grid.internal_nodes
                    if i in grid.node_locations
                ], *[
                    dl.Polyline(positions=[grid.node_locations[i], grid.node_locations[j]])
                    for (i, j) in grid.lines
                    if i in grid.internal_nodes and j in grid.internal_nodes
                        and i in grid.node_locations and j in grid.node_locations
                ]
            ], style={
                'height': '50%', 'width': '100%', 'background-color': '#6BA3A3'
            }),
            dbc.Container([
                dash_table.DataTable(id='editable-table',
                                     data=dataframes['installed_capacity'].to_dict('records'),
                                     columns=[
                                         {"name": i, "id": i, "editable": i != "Technology"}
                                         for i in dataframes['installed_capacity'].columns
                                     ],
                                     editable=True
                                     ),
                html.Div(id='change-output'),
                dcc.Store(id='original-data', data=dataframes['installed_capacity'].to_dict('records'))
            ])
        ], style={'flex': '1', 'min-width': '0', 'height': '90vh'}),


        # Right Section: Graph
        html.Div([
            dcc.Graph(style={
                'width': '100%', 'height': '100%', 'background-color': '#6BA3A3'
            }),
        ], style={
            'flex': '1', 'min-width': '0', 'height': '90vh', 'margin-top': '0px'
        })
    ], style={'display': 'flex', 'gap': '10px', 'height': '90vh', 'flex-wrap': 'wrap'})
])

@app.callback(
    Output('change-output', 'children'),
    Output('original-data', 'data'),
    Input('editable-table', 'data'),
    State('original-data', 'data')
)

def detect_change(new_data, old_data):
    if new_data == old_data:
        return dash.no_update, old_data

    # Run Simulation
    result = datatypes.FlowResult(next_storage=grid.initial_storage)
    dataframes['installed_capacity'] = pd.DataFrame(new_data)
    for t in range(const.HOURS_TOTAL):
        snapshot = datatypes.GridSnapshot(helpers.get_dict(dataframes['demand_nodes'], t),
                                          helpers.get_dict(dataframes['wind_profile_nodes'], t),
                                          helpers.get_dict(dataframes['PV_profile_nodes'], t),
                                          result.next_storage)
        result = sim.model_flow(snapshot)

    for i, (new_row, old_row) in enumerate(zip(new_data, old_data)):
        for key in new_row:
            if new_row[key] != old_row[key]:
                return f"Changed value in row {i}, column '{key}' from {old_row[key]} to {new_row[key]}", new_data

    return "No detectable changes", new_data

if __name__ == '__main__':
    app.run(debug=True)