"""
Multi-period linear dispatch model.

All hours of the horizon are one set T of a single LP, so storage is optimised over the whole week
instead of hour by hour.

Sets
    N   internal nodes (Austrian provinces)
    X   external nodes (neighbouring countries)
    L   directed lines (i, j); each physical line appears in both directions
    T   hours

Variables (all >= 0)
    gen[g, n, t]    dispatchable generation of g in {Biomass, Fossil Gas, Run-of-River}   [MW]
    ch[n, t]        pumped storage charging                                               [MW]
    dis[n, t]       pumped storage discharging                                            [MW]
    soc[n, t]       pumped storage level at the end of hour t                             [MWh]
    flow[i, j, t]   power flow on directed line (i, j)                                    [MW]

Objective
    min  sum_t ( sum_{g,n} c_g * gen[g,n,t]
               + sum_n c_ps * (ch[n,t] + dis[n,t])
               + sum_{(i,j) in L, i in X or j in X} fee * flow[i,j,t]
               + sum_{(i,j) in L, i in N and j in N} c_flow * flow[i,j,t] )

    The small cost c_flow on internal flows makes the solver pick the least flow that meets demand, so the flows
    contain no circular or otherwise arbitrary transport between provinces.

Constraints, for all n in N, t in T
    gen[g,n,t] <= cap_g[n]
    ch[n,t] <= cap_ps[n],  dis[n,t] <= cap_ps[n]
    soc[n,t] = soc[n,t-1] + eta * ch[n,t] - dis[n,t] (soc[n,-1] = initial storage, eta = round-trip efficiency)
    soc[n,t] <= max_storage[n]
    wind[n,t] + solar[n,t] + sum_g gen[g,n,t] + dis[n,t] - ch[n,t]
        + sum_{(j,n) in L} flow[j,n,t] - sum_{(n,j) in L} flow[n,j,t] = demand[n,t]
and for all (i,j) in L, t in T
    flow[i,j,t] <= cap_line[i,j]
"""
import pulp

import constants as const
import data
import grid_parameters as grid
from datatypes import ModelInput, ModelResult


class InfeasibleModelError(ValueError):
    """Raised when the solver does not find an optimal solution."""


def solve(inp: ModelInput) -> ModelResult:
    """
    Builds and solves the dispatch LP over all hours at once.
    :param inp: model input for the whole horizon
    :return: dispatch results for the whole horizon
    """
    T = inp.hours
    N = grid.internal_nodes
    L = list(grid.lines)
    G = grid.dispatchable_technologies
    external = set(grid.external_nodes)
    border_lines = [(i, j) for (i, j) in L if i in external or j in external]
    internal_lines = [(i, j) for (i, j) in L if i not in external and j not in external]
    incoming = {n: [(i, j) for (i, j) in L if j == n] for n in N}
    outgoing = {n: [(i, j) for (i, j) in L if i == n] for n in N}

    NT = [(n, t) for n in N for t in T]
    LT = [(i, j, t) for (i, j) in L for t in T]

    prob = pulp.LpProblem('Electricity_Dispatch', pulp.LpMinimize)

    # Decision variables, bounded by installed / transmission capacity
    gen = {
        g: {(n, t): pulp.LpVariable(f"gen_{g.replace(' ', '_').replace('-', '_')}_{n}_{t}",
                                    lowBound=0, upBound=inp.capacity[g][n])
            for (n, t) in NT}
        for g in G
    }
    cap_ps = inp.capacity[grid.PUMPED_STORAGE]
    ch = {(n, t): pulp.LpVariable(f"charge_{n}_{t}", lowBound=0, upBound=cap_ps[n]) for (n, t) in NT}
    dis = {(n, t): pulp.LpVariable(f"discharge_{n}_{t}", lowBound=0, upBound=cap_ps[n]) for (n, t) in NT}
    soc = {(n, t): pulp.LpVariable(f"soc_{n}_{t}", lowBound=0, upBound=inp.max_storage[n]) for (n, t) in NT}
    flow = {(i, j, t): pulp.LpVariable(f"flow_{i}_{j}_{t}", lowBound=0, upBound=grid.lines[i, j])
            for (i, j, t) in LT}

    # Objective: minimise total variable cost plus the virtual fee on cross-border flows
    c_gen = {g: data.variable_cost_rate(g) for g in G}
    c_ps = data.variable_cost_rate(grid.PUMPED_STORAGE)
    prob += (
        pulp.lpSum(c_gen[g] * gen[g][n, t] for g in G for (n, t) in NT)
        + pulp.lpSum(c_ps * (ch[n, t] + dis[n, t]) for (n, t) in NT)
        + pulp.lpSum(const.IMPORT_FEE * flow[i, j, t] for (i, j) in border_lines for t in T)
        + pulp.lpSum(const.INTERNAL_FLOW_COST * flow[i, j, t] for (i, j) in internal_lines for t in T)
    ), "Total_Cost"

    for n in N:
        prev_soc = inp.initial_storage[n]
        for t in T:
            # Storage balance; the round-trip losses are taken when charging
            prob += (soc[n, t] == prev_soc + const.PUMPED_STORAGE_EFFICIENCY * ch[n, t] - dis[n, t],
                     f"StorageBalance_{n}_{t}")
            prev_soc = soc[n, t]

            # Power balance
            prob += (
                inp.gen_wind[n, t] + inp.gen_solar[n, t]
                + pulp.lpSum(gen[g][n, t] for g in G)
                + dis[n, t] - ch[n, t]
                + pulp.lpSum(flow[i, j, t] for (i, j) in incoming[n])
                - pulp.lpSum(flow[i, j, t] for (i, j) in outgoing[n])
                == inp.demand[n, t]
            ), f"PowerBalance_{n}_{t}"

    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise InfeasibleModelError(f"Solver failed with status: {status}")

    return _extract_results(prob, inp, gen, ch, dis, soc, flow, external)


def _extract_results(prob, inp, gen, ch, dis, soc, flow, external) -> ModelResult:
    value = lambda var: var.varValue or 0.0
    N, T = grid.internal_nodes, inp.hours

    result = ModelResult(objective=pulp.value(prob.objective))
    for g, var in gen.items():
        result.dispatch[g] = {k: value(v) for k, v in var.items()}
    result.storage_charge = {k: value(v) for k, v in ch.items()}
    result.storage_discharge = {k: value(v) for k, v in dis.items()}
    result.storage_level = {k: value(v) for k, v in soc.items()}
    result.dispatch[grid.PUMPED_STORAGE] = {
        k: result.storage_discharge[k] - result.storage_charge[k] for k in result.storage_charge
    }
    result.dispatch[grid.WIND] = dict(inp.gen_wind)
    result.dispatch[grid.SOLAR] = dict(inp.gen_solar)

    result.imports = {(n, t): 0.0 for n in N for t in T}
    result.exports = {(n, t): 0.0 for n in N for t in T}
    for (i, j, t), var in flow.items():
        if i in external:
            result.imports[j, t] += value(var)
        elif j in external:
            result.exports[i, t] += value(var)

    # Net flow per physical line; flows in both directions on the same line cancel out
    for (i, j) in grid.monodirectional_lines:
        for t in T:
            net = value(flow[i, j, t]) - value(flow[j, i, t])
            if net > 0:
                result.flows[i, j, t] = net
            elif net < 0:
                result.flows[j, i, t] = -net
    return result
