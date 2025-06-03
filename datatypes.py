from dataclasses import dataclass, field
from typing import Dict, Tuple

@dataclass
class GridSnapshot:                 # Represents the time-variant properties of the grid in a snapshot
    demand: Dict[int, float]
    gen_wind: Dict[int, float]
    gen_solar: Dict[int, float]
    storage_level: Dict[int, float]

@dataclass
class FlowResult:
    dispatch_gas: Dict[int, float] = field(default_factory=dict)
    dispatch_biomass: Dict[int, float] = field(default_factory=dict)
    dispatch_runofriver: Dict[int, float] = field(default_factory=dict)
    flows: Dict[Tuple[int, int], float] = field(default_factory=dict)
    next_storage: Dict[int, float] = field(default_factory=dict)