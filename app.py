import dash
from dash import html, dcc, Input, Output, State, dash_table
import dash_leaflet as dl
import plotly.express as px
import pandas as pd
import simulation
import types
import grid_parameters as grid
import helpers



# Initialize the Dash app
app = dash.Dash(__name__, suppress_callback_exceptions=True)

# Load initial data
dataframes = helpers.load_spreadsheets('spreadsheets')
initial_storage = grid.initial_storage

# App layout
app.layout = html.Div([
    html.H1("Energieplaner 2.0"),

    # === MAIN SECTION: Map + Graph ===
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
            dash_table.DataTable(dataframes['installed_capacity'].to_dict('records'),
                             [{"name": i, "id": i} for i in dataframes['installed_capacity'].columns]),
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

if __name__ == '__main__':
    app.run(debug=True)
