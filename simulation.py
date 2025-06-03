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
    gen_fossil_gas = pulp.LpVariable.dicts("gen_fossil_gas", internal_nodes, lowBound=0)
    gen_biomass = pulp.LpVariable.dicts("gen_biomass", internal_nodes, lowBound=0)
    gen_runofriver = pulp.LpVariable.dicts("gen_runofriver", internal_nodes, lowBound=0)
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
        prob += gen_fossil_gas[i] <= grid.max_controllable_gen[i], f"MaxControlGen_FossilGas_{i}"
        prob += gen_biomass[i] <= grid.max_controllable_gen[i], f"MaxControlGen_Biomass_{i}"
        prob += gen_runofriver[i] <= grid.max_controllable_gen[i], f"MaxControlGen_RunOfRiver_{i}"

        # Storage limits
        prob += charge[i] <= grid.max_charge[i], f"MaxCharge_{i}"
        prob += discharge[i] <= grid.max_discharge[i], f"MaxDischarge_{i}"

        # Power balance
        inflow = pulp.lpSum(net_flow[j, i] for (j, k) in net_flow if k == i)
        outflow = pulp.lpSum(net_flow[i, j] for (k, j) in net_flow if k == i)
        prob += (
            snapshot.gen_wind[i]
            + snapshot.gen_solar[i]
            + gen_fossil_gas[i]
            + gen_biomass[i]
            + gen_runofriver[i]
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
    dispatch_gas = {i: gen_fossil_gas[i].varValue for i in internal_nodes}
    dispatch_biomass = {i: gen_biomass[i].varValue for i in internal_nodes}
    dispatch_runofriver = {i: gen_runofriver[i].varValue for i in internal_nodes}
    power_flows = {
        (i, j): flow[i, j].varValue for (i, j) in flow if flow[i, j].varValue > 0
    }

    # Compute next storage level
    next_storage = {}
    for i in internal_nodes:
        prev = snapshot.storage_level[i]
        new_level = prev + charge[i].varValue - discharge[i].varValue
        next_storage[i] = max(0.0, min(grid.max_storage[i], new_level))

    return datatypes.FlowResult(dispatch_gas, dispatch_biomass, dispatch_runofriver, power_flows, next_storage)