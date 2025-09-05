from dataclasses import dataclass, field
from typing import Dict, Tuple

@dataclass
class GridSnapshot:
    """
        A single‐time‐step snapshot of grid status:
        - demand: {node_id → demand in MW}
        - gen_wind: {node_id → wind_gen in MW}
        - gen_solar: {node_id → solar_gen in MW}
        - storage_level: {node_id → stored energy in MWh}
    """
    demand: Dict[int, float]
    gen_wind: Dict[int, float]
    gen_solar: Dict[int, float]
    storage_level: Dict[int, float]

@dataclass
class FlowResult:
    """
            A single‐time‐step snapshot of grid simulation results:
            - dispatch_gas: {node_id → fossil gas power dispatch in MW}
            - dispatch_biomass: {node_id → biomass power dispatch in MW}
            - dispatch_pumpedstorage: {node_id → hydro pumped storage dispatch in MW}
            - dispatch_runofriver: {node_id → hydro run-of-river power dispatch in MW}
            - flows: {[node_id, node_id] → power flow between nodes in MW}
            - next_storage: {node_id → stored energy in MWh}
    """
    dispatch_gas: Dict[int, float] = field(default_factory=dict)
    dispatch_biomass: Dict[int, float] = field(default_factory=dict)
    dispatch_pumpedstorage: Dict[int, float] = field(default_factory=dict)
    dispatch_runofriver: Dict[int, float] = field(default_factory=dict)
    flows: Dict[Tuple[int, int], float] = field(default_factory=dict)
    next_storage: Dict[int, float] = field(default_factory=dict)