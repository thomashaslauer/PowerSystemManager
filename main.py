import numpy as np
import helpers
import simulation

dataframes = helpers.load_spreadsheets('spreadsheets')

generation = np.array([])
for t in range(168):
    gen, power_flow = simulation.model_flow(helpers.get_dict(dataframes['demand_nodes'], t), helpers.get_dict(dataframes['wind_profile_nodes'], t), helpers.get_dict(dataframes['PV_profile_nodes'], t))
    generation = np.append(generation, gen[0])