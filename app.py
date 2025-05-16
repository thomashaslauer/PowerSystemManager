import dash
from dash import html, dcc, Input, Output, State, dash_table
import plotly.express as px
import pandas as pd
import simulation
import types
import grid_parameters as grid
import helpers

# Initialize the Dash app
app = dash.Dash(__name__, suppress_callback_exceptions=True)
server = app.server  # For deployment

# Load initial data
dataframes = helpers.load_spreadsheets('spreadsheets')
initial_storage = grid.initial_storage.copy()

# Sample data for installed capacities
installed_capacities = pd.DataFrame({
    'Node': list(grid.internal_nodes),
    'Installed Capacity (MW)': [grid.max_controllable_gen[node] for node in grid.internal_nodes]
})

# App layout
app.layout = html.Div([
    html.H1("Grid Flow Simulator"),

    # Map visualization
    dcc.Graph(id='grid-map'),

    # Editable DataTable for installed capacities
    dash_table.DataTable(
        id='capacity-table',
        columns=[
            {'name': 'Node', 'id': 'Node', 'editable': False},
            {'name': 'Installed Capacity (MW)', 'id': 'Installed Capacity (MW)', 'editable': True}
        ],
        data=installed_capacities.to_dict('records'),
        editable=True
    ),

    # Button to apply changes
    html.Button('Apply Changes', id='apply-button', n_clicks=0),

    # Output graph for results
    dcc.Graph(id='result-graph')
])

# Callback to update the map
@app.callback(
    Output('grid-map', 'figure'),
    Input('capacity-table', 'data')
)
def update_map(table_data):
    df = pd.DataFrame(table_data)
    # Create a map figure based on node locations and capacities
    fig = px.scatter_mapbox(
        df,
        lat=[grid.node_locations[node][0] for node in df['Node']],
        lon=[grid.node_locations[node][1] for node in df['Node']],
        size='Installed Capacity (MW)',
        hover_name='Node',
        zoom=5
    )
    fig.update_layout(mapbox_style="open-street-map")
    return fig

# Callback to apply changes and update the result graph
@app.callback(
    Output('result-graph', 'figure'),
    Input('apply-button', 'n_clicks'),
    State('capacity-table', 'data')
)
def apply_changes(n_clicks, table_data):
    if n_clicks == 0:
        return dash.no_update

    # Update grid parameters based on table data
    for row in table_data:
        node = row['Node']
        capacity = row['Installed Capacity (MW)']
        grid.max_controllable_gen[node] = capacity

    # Run the simulation for a specific time snapshot (e.g., t=0)
    t = 0
    snapshot = types.GridSnapshot(
        demand=helpers.get_dict(dataframes['demand_nodes'], t),
        gen_wind=helpers.get_dict(dataframes['wind_profile_nodes'], t),
        gen_solar=helpers.get_dict(dataframes['PV_profile_nodes'], t),
        storage_level=initial_storage
    )
    result = simulation.model_flow(snapshot)

    # Create a bar chart of dispatchable generation
    df_result = pd.DataFrame({
        'Node': list(result.dispatch_gen.keys()),
        'Dispatch (MW)': list(result.dispatch_gen.values())
    })
    fig = px.bar(df_result, x='Node', y='Dispatch (MW)', title='Dispatchable Generation')
    return fig

if __name__ == '__main__':
    app.run(debug=True)
