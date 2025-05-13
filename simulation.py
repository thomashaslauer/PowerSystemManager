import pulp
import grid_parameters as grid
import datatypes


def model_flow(snapshot: datatypes.GridSnapshot) -> datatypes.FlowResult:
    # Sets and constants
    edges = grid.lines
    internal_nodes = grid.internal_nodes
    external_nodes = grid.external_nodes

    # LP problem
    prob = pulp.LpProblem("Electricity_Dispatch", pulp.LpMinimize)

    # Decision variables
    g_control = pulp.LpVariable.dicts("g_control", internal_nodes, lowBound=0)
    flow = pulp.LpVariable.dicts("flow", edges, lowBound=0)
    net_flow = pulp.LpVariable.dicts("net_flow", edges)
    charge = pulp.LpVariable.dicts("charge", internal_nodes, lowBound=0)
    discharge = pulp.LpVariable.dicts("discharge", internal_nodes, lowBound=0)

    # Net flow calculation
    for (i, j) in edges:
        prob += net_flow[i, j] == flow[i, j] - flow[j, i], f"NetFlow_{i}_{j}"

    # Constraints
    for i in internal_nodes:
        # Max dispatchable generation
        prob += g_control[i] <= grid.max_controllable_gen[i], f"MaxControlGen_{i}"

        # Storage limits
        prob += charge[i] <= grid.max_charge[i], f"MaxCharge_{i}"
        prob += discharge[i] <= grid.max_discharge[i], f"MaxDischarge_{i}"

        # Power balance
        inflow = pulp.lpSum(net_flow[j, i] for (j, k) in net_flow if k == i)
        outflow = pulp.lpSum(net_flow[i, j] for (k, j) in net_flow if k == i)
        prob += (
            snapshot.gen_wind[i]
            + snapshot.gen_solar[i]
            + g_control[i]
            + discharge[i]
            + inflow
            - outflow
            - charge[i]
            == snapshot.demand[i]
        ), f"PowerBalance_{i}"

    # Transmission capacity constraints
    for (i, j), cap in edges.items():
        prob += flow[i, j] <= cap, f"Cap_{i}_{j}"

    # Objective: minimize total import/export
    external_flows = [
        flow[i, j] for (i, j) in flow if (i in internal_nodes and j in external_nodes)
    ] + [
        flow[i, j] for (i, j) in flow if (i in external_nodes and j in internal_nodes)
    ]
    prob += pulp.lpSum(external_flows)

    # Solve
    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[prob.status] != "Optimal":
        raise ValueError(f"Solver failed with status: {pulp.LpStatus[prob.status]}")

    # Extract results
    dispatch_gen = {i: g_control[i].varValue for i in internal_nodes}
    power_flows = {
        (i, j): flow[i, j].varValue for (i, j) in flow if flow[i, j].varValue > 0
    }

    # Compute next storage level
    next_storage = {}
    for i in internal_nodes:
        prev = snapshot.storage_level[i]
        new_level = prev + charge[i].varValue - discharge[i].varValue
        next_storage[i] = max(0.0, min(grid.max_storage[i], new_level))

    return datatypes.FlowResult(dispatch_gen, power_flows, next_storage)
