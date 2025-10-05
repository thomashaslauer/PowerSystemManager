import pandas as pd
import pulp
import grid_parameters as grid
import datatypes
import helpers
import constants as const
from app import dataframes

def model_flow(snapshot: datatypes.GridSnapshot, installed_capacity_df: pd.DataFrame) -> datatypes.FlowResult:
    """
    Takes a single‐time‐step snapshot of the grid status and a dataframe containing the installed capacity per node and technology.
    Returns a single‐time‐step snapshot of grid simulation results.
    :param snapshot: datatypes.GridSnapshot
    :param installed_capacity_df: pd.DataFrame
    :return: datatypes.FlowResult
    """
    # processing the information from installed_capacity_df
    max_fossilgas_gen = helpers.get_constraint('Fossil Gas', installed_capacity_df)
    max_biomass_gen = helpers.get_constraint('Biomass', installed_capacity_df)
    max_runofriver_gen = helpers.get_constraint('Hydro Run-of-river', installed_capacity_df)
    max_pumpedstorage_gen = helpers.get_constraint('Hydro Pumped Storage', installed_capacity_df)

    # Sets and constants
    edges = grid.lines
    internal_nodes = grid.internal_nodes

    # LP problem
    prob = pulp.LpProblem('Electricity_Dispatch', pulp.LpMinimize)

    # Decision variables
    gen_fossil_gas = pulp.LpVariable.dicts("gen_fossil_gas", internal_nodes, lowBound=0)
    gen_biomass = pulp.LpVariable.dicts("gen_biomass", internal_nodes, lowBound=0)
    gen_runofriver = pulp.LpVariable.dicts("gen_runofriver", internal_nodes, lowBound=0)
    flow = pulp.LpVariable.dicts("flow", edges, lowBound=0)
    net_flow = pulp.LpVariable.dicts("net_flow", edges)
    discharge = pulp.LpVariable.dicts("discharge", internal_nodes)

    abs_discharge = pulp.LpVariable.dicts(f"abs_discharge", internal_nodes, lowBound=0)
    abs_net_flow = pulp.LpVariable.dicts(f"abs_net_flow", edges, lowBound=0)

    # Net flow calculation
    for (i, j) in edges:
        prob += net_flow[i, j] == flow[i, j] - flow[j, i], f"NetFlow_{i}_{j}"
        prob += abs_net_flow[i, j] >= net_flow[i, j]
        prob += abs_net_flow[i, j] >= -net_flow[i, j]

    # Virtual import/export constraint
    cost_import = pulp.lpSum(
        abs_net_flow[i, j] * const.IMPORT_FEE
        for (i, j) in edges
        if i >= 100 or j >= 100
    )

    cost_fossilgas = 0
    cost_biomass = 0
    cost_runofriver = 0
    cost_pumpedstorage = 0

    # Constraints
    for i in internal_nodes:
        # Max dispatchable generation
        prob += gen_fossil_gas[i] <= max_fossilgas_gen[i], f"MaxGen_FossilGas_{i}"
        prob += gen_biomass[i] <= max_biomass_gen[i], f"MaxGen_Biomass_{i}"
        prob += gen_runofriver[i] <= max_runofriver_gen[i], f"MaxGen_RunOfRiver_{i}"
        prob += discharge[i] <= max_pumpedstorage_gen[i], f"MaxDischarge_{i}"
        prob += discharge[i] >= -max_pumpedstorage_gen[i], f"MaxCharge_{i}"

        prob += abs_discharge[i] >= discharge[i]
        prob += abs_discharge[i] >= -discharge[i]

        # Calculate cost
        df = dataframes['technology_cost']

        cost_fossilgas += helpers.variable_cost(df.loc[grid.technology_ids['fossil_gas'], 'fuel cost'],
                                                df.loc[grid.technology_ids['fossil_gas'], 'operation and maintenance cost'],
                                                gen_fossil_gas[i])
        cost_biomass += helpers.variable_cost(df.loc[grid.technology_ids['biomass'], 'fuel cost'],
                                              df.loc[grid.technology_ids['biomass'], 'operation and maintenance cost'],
                                              gen_biomass[i])
        cost_runofriver += helpers.variable_cost(df.loc[grid.technology_ids['run_of_river'], 'fuel cost'],
                                                 df.loc[grid.technology_ids['run_of_river'], 'operation and maintenance cost'],
                                                 gen_runofriver[i])
        cost_pumpedstorage += helpers.variable_cost(df.loc[grid.technology_ids['pumped_storage'], 'fuel cost'],
                                                    df.loc[grid.technology_ids['pumped_storage'], 'operation and maintenance cost'],
                                                    abs_discharge[i])

        # Storage limits
        prev_level = snapshot.storage_level[i]
        # Enforce storage never exceeds max storage capacity:
        prob += (prev_level - discharge[i] <= grid.max_storage[i]), f"MaxStorage_{i}"
        # Enforce storage never drops below zero:
        prob += (prev_level - discharge[i] >= 0), f"MinStorage_{i}"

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
            == snapshot.demand[i]
        ), f"PowerBalance_{i}"

    # Transmission capacity constraints
    for (i, j), cap in edges.items():
        prob += flow[i, j] <= cap, f"Cap_{i}_{j}"

    # Objective: minimize total variable cost
    prob += cost_fossilgas + cost_biomass + cost_runofriver + cost_pumpedstorage + cost_import, "Minimize_Total_Cost"

    # Solve
    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[prob.status] != "Optimal":
        raise ValueError(f"Solver failed with status: {pulp.LpStatus[prob.status]}")

    # Extract results
    dispatch_gas = {i: gen_fossil_gas[i].varValue for i in internal_nodes}
    dispatch_biomass = {i: gen_biomass[i].varValue for i in internal_nodes}
    dispatch_runofriver = {i: gen_runofriver[i].varValue for i in internal_nodes}
    dispatch_pumpedstorage = {i: discharge[i].varValue for i in internal_nodes}
    power_flows = {(i, j): net_flow[i, j].varValue for (i, j) in net_flow if net_flow[i, j].varValue > 0}

    # Compute next storage level
    next_storage = {}
    for i in internal_nodes:
        prev = snapshot.storage_level[i]
        next_storage[i] = prev - discharge[i].varValue

    return datatypes.FlowResult(dispatch_gas, dispatch_biomass, dispatch_pumpedstorage, dispatch_runofriver, power_flows, next_storage)