# Stores constants that can be imported into any file within the project
HOURS_TOTAL = 168                       # Total length of model in hours
CENTER_COORDINATES = [47.6964, 13.3458] # Coordinates of the geographical center of Austria
ZOOM = 7.25                             # Zoom value for map initialization
EDGE_WEIGHT = 1/400                     # Factor for displaying edge thickness in relation to transmission capacity in 1/MW
IMPORT_FEE = 10000                      # Imaginary fee for import and export of power for minimizing it in solver in €/MW
PUMPED_STORAGE_EFFICIENCY = 0.78        # Round-trip efficiency of pumped storage (energy out / energy in)
INTERNAL_FLOW_COST = 0.01               # Small virtual cost of power flow on internal lines that rules out circular flows in €/MWh
