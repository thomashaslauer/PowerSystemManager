import pulp
import grid_parameters as grid

def model_flow(demand: dict, gen_wind: dict, gen_solar: dict):
    # Define allowed edges and capacities (including external links)
    edges=grid.lines

    # Problem
    prob = pulp.LpProblem("Electricity_Dispatch", pulp.LpMinimize)

    # Decision variables
    g_control = pulp.LpVariable.dicts("g_control", grid.internal_nodes, lowBound=0)
    flow = pulp.LpVariable.dicts("flow", edges, lowBound=0)
    net_flow = pulp.LpVariable.dicts("net_flow", edges)  # allow negative flows if bidirectional
    for (i, j) in edges:
        prob += net_flow[i, j] == flow[i, j] - flow[j, i], f"NetFlow_{i}_{j}"

    # Bound controllable generation
    for i in grid.internal_nodes:
        prob += g_control[i] <= grid.max_controllable_gen[i], f"MaxControlGen_{i}"

    # Power balance at each node
    for i in grid.internal_nodes:
        inflow = pulp.lpSum(net_flow[j, i] for (j, k) in net_flow if k == i)
        outflow = pulp.lpSum(net_flow[i, j] for (k, j) in net_flow if k == i)
        prob += gen_wind[i] + gen_solar[i] + g_control[i] + inflow - outflow == demand[i], f"Balance_{i}"

    # Capacity constraints
    for (i, j), cap in edges.items():
        prob += flow[i, j] <= cap, f"Cap_{i}_{j}"

    # Identify external flows
    external_flows = [
                         flow[i, j] for (i, j) in flow if i in grid.internal_nodes and j in grid.external_nodes
                     ] + [
                         flow[i, j] for (i, j) in flow if i in grid.external_nodes and j in grid.internal_nodes
                     ]

    # Objective: minimize total import/export
    prob += pulp.lpSum(external_flows)

    # Solve
    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[prob.status] != "Optimal":
        raise ValueError(f"Solver failed with status: {pulp.LpStatus[prob.status]}")

    # Results
    dispatch_gen = {i: g_control[i].varValue for i in grid.internal_nodes}
    power_flows = {(i, j): flow[i, j].varValue for (i, j) in flow if flow[i, j].varValue > 0}

    return dispatch_gen, power_flows