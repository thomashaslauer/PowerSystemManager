internal_nodes = list(range(9)) # 0:Bgld, 1:Ktn, 2:OÖ, 3:NÖ, 4:Sbg, 5:Stmk, 6:T, 7:Vbg, 8:W
external_nodes = list(range(100, 106))  # 100:CH, 101:GER, 102:IT, 103:HUN, 104:CZ, 105:SLO

# Define the bidirectional transmission capacity between two nodes in MW
lines = {
    (0, 3): 1000, (0, 5): 1000, (0, 103): 1000,
    (1, 5): 500, (1, 6): 1500, (1, 105): 500,
    (2, 3): 1000, (2, 4): 1000, (2, 5): 500, (2, 101): 500,
    (3, 5): 500, (3, 8): 500, (3, 104): 1500,
    (4, 5): 500, (4, 6): 1000,
    (5, 105): 1000,
    (6, 7): 1000, (6, 100): 1000, (6, 101): 1500, (6, 102): 1000,
    (7, 100): 500, (7, 101): 2000
}
# Add reverse direction for bidirectional flows
lines.update({(j, i): cap for (i, j), cap in list(lines.items()) if (j, i) not in lines})

# Example node locations (replace with your real coordinates)
node_locations = {
    0: (47.8405, 16.5252), # Eisenstadt
    1: (46.6257, 14.3137), # Klagenfurt
    2: (48.3069, 14.2859), # Linz
    3: (48.2045, 15.6307), # St. Pölten
    4: (47.8014, 13.0448), # Salzburg
    5: (47.0679, 15.4417), # Graz
    6: (47.2675, 11.3910),# Innsbruck
    7: (47.5018, 9.7454),# Bregenz
    8: (48.2081, 16.3713),# Wien
}

# Define the generation capacity of dispatchable power in MW
max_controllable_gen = {i: c for i, c in enumerate([1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000])}

# Define the initial storage level of power stores in MWh
initial_storage = {i: c for i, c in enumerate([0, 0, 0, 0, 0, 0, 0, 0, 0])}
max_storage = {i: c for i, c in enumerate([100, 100, 100, 100, 100, 100, 100, 100, 100])}
max_discharge = {i: c for i, c in enumerate([500, 500, 500, 500, 500, 500, 500, 500, 500])}
max_charge = {i: c for i, c in enumerate([500, 500, 500, 500, 500, 500, 500, 500, 500])}