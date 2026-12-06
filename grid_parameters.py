internal_nodes = list(range(9)) # 0:Bgld, 1:Ktn, 2:OÖ, 3:NÖ, 4:Sbg, 5:Stmk, 6:T, 7:Vbg, 8:W
external_nodes = list(range(100, 106))  # 100:CH, 101:GER, 102:IT, 103:HUN, 104:CZ, 105:SLO

node_ids = {
    "Bgld": 0,
    "Ktn":  1,
    "OÖ":   2,
    "NÖ":   3,
    "Sbg":  4,
    "Stmk": 5,
    "T":    6,
    "Vbg":  7,
    "W":    8
}

node_map = {i: name for name, i in node_ids.items()}

# Technology names, as used in the spreadsheets (matched case-insensitively) and in the plots
BIOMASS = 'Biomass'
FOSSIL_GAS = 'Fossil Gas'
PUMPED_STORAGE = 'Hydro Pumped Storage'
RUN_OF_RIVER = 'Hydro Run-of-River'
SOLAR = 'Solar'
WIND = 'Wind'
IMPORTS = 'Imported Grey Electricity'

technologies = [BIOMASS, FOSSIL_GAS, PUMPED_STORAGE, RUN_OF_RIVER, SOLAR, WIND]
dispatchable_technologies = [BIOMASS, FOSSIL_GAS, RUN_OF_RIVER]

nodes = [node_map[i] for i in internal_nodes]

quantities = ['Stacked Plot', 'Demand', *technologies, IMPORTS]

# Define the bidirectional transmission capacity between two nodes in MW
lines = {
    (0, 3): 5150, (0, 5): 1660, (0, 103): 3000,
    (1, 5): 3795, (1, 6): 1555, (1, 105): 350,
    (2, 3): 3800, (2, 4): 610, (2, 5): 705, (2, 101): 500,
    (3, 5): 2230, (3, 8): 2700, (3, 104): 1500,
    (4, 5): 610, (4, 6): 5820,
    (5, 105): 2660,
    (6, 7): 2410, (6, 100): 3100, (6, 101): 1500, (6, 102): 1000,
    (7, 100): 1830, (7, 101): 2000
}
monodirectional_lines = lines.copy()
# Add reverse direction for bidirectional flows
lines.update({(j, i): cap for (i, j), cap in list(lines.items()) if (j, i) not in lines})

# Node coordinates
node_locations = {
    0: (47.8405, 16.5252), # Eisenstadt
    1: (46.6257, 14.3137), # Klagenfurt
    2: (48.3069, 14.2859), # Linz
    3: (48.2045, 15.6307), # St. Pölten
    4: (47.8014, 13.0448), # Salzburg
    5: (47.0679, 15.4417), # Graz
    6: (47.2675, 11.3910), # Innsbruck
    7: (47.5018, 9.7454),  # Bregenz
    8: (48.2081, 16.3713), # Wien
    100: (46.9480, 7.4474), # CH
    101: (52.5200, 13.4050), # GER
    102: (41.8967, 12.4822), # IT
    103: (47.4979, 19.0402), # HUN
    104: (50.0755, 14.4378), # CZ
    105: (46.0569, 14.5058) # SLO
}

# Define the initial and max storage level of pumped storage in MWh
initial_storage = {i: 0 for i in internal_nodes}
max_storage = {i: 1000 for i in internal_nodes}

# Colour per technology; checked for colour-vision deficiency in the stacking order below,
# so neighbouring areas in the stacked plot stay distinguishable
cdm = {
    RUN_OF_RIVER: '#257de0',
    BIOMASS: '#ec4647',
    WIND: '#008a17',
    SOLAR: '#f2a600',
    PUMPED_STORAGE: '#00b894',
    FOSSIL_GAS: '#f47230',
    IMPORTS: '#6a4ce2',
}

# Order of the areas in the stacked plot, bottom to top
stack_order = list(cdm)

labels = {
    't': 'Time in h',
    'value': 'Power in MW',
    'tech': 'Technology',
    'idx': 'Node'
}
