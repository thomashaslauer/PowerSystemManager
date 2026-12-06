from dataclasses import dataclass, field

Node = int
Hour = int


@dataclass
class ModelInput:
    """
    Everything the dispatch model needs for the whole time horizon:
    - hours: ordered list of time steps
    - demand: {(node_id, t) -> demand in MW}
    - gen_wind: {(node_id, t) -> wind generation in MW}
    - gen_solar: {(node_id, t) -> solar generation in MW}
    - capacity: {technology -> {node_id -> installed capacity in MW}}
    - initial_storage: {node_id -> stored energy at the start in MWh}
    - max_storage: {node_id -> storage capacity in MWh}
    """
    hours: list[Hour]
    demand: dict[tuple[Node, Hour], float]
    gen_wind: dict[tuple[Node, Hour], float]
    gen_solar: dict[tuple[Node, Hour], float]
    capacity: dict[str, dict[Node, float]]
    initial_storage: dict[Node, float]
    max_storage: dict[Node, float]


@dataclass
class ModelResult:
    """
    Dispatch results for the whole time horizon:
    - dispatch: {technology -> {(node_id, t) -> power in MW}}; pumped storage is net (discharge - charge)
    - storage_charge / storage_discharge: {(node_id, t) -> power in MW}, both >= 0
    - storage_level: {(node_id, t) -> stored energy at the end of hour t in MWh}
    - imports / exports: {(node_id, t) -> power from / to neighbouring countries in MW}, both >= 0
    - flows: {(node_a, node_b, t) -> net power flow from a to b in MW}, only entries > 0
    - objective: value of the objective function in €
    """
    dispatch: dict[str, dict[tuple[Node, Hour], float]] = field(default_factory=dict)
    storage_charge: dict[tuple[Node, Hour], float] = field(default_factory=dict)
    storage_discharge: dict[tuple[Node, Hour], float] = field(default_factory=dict)
    storage_level: dict[tuple[Node, Hour], float] = field(default_factory=dict)
    imports: dict[tuple[Node, Hour], float] = field(default_factory=dict)
    exports: dict[tuple[Node, Hour], float] = field(default_factory=dict)
    flows: dict[tuple[Node, Node, Hour], float] = field(default_factory=dict)
    objective: float = 0.0
