import helpers
import simulation as sim
import constants as const
import datatypes
import grid_parameters as grid

dataframes = helpers.load_spreadsheets('spreadsheets')

result = datatypes.FlowResult(next_storage=grid.initial_storage)
for t in range(const.HOURS_TOTAL):
    snapshot = datatypes.GridSnapshot(helpers.get_dict(dataframes['demand_nodes'], t),
                                  helpers.get_dict(dataframes['wind_profile_nodes'], t),
                                  helpers.get_dict(dataframes['PV_profile_nodes'], t),
                                  result.next_storage)
    result = sim.model_flow(snapshot)

