# Energieplaner-2.0

**Energieplaner-2.0** is a Dash-based interactive tool 
for simulating and visualizing electrical energy generation and flow 
in a simplified model of the Austrian electricity grid.

## Installation
1. Clone the repository.
2. Install dependencies using the provided `environment.yml` file.
3. Run the application:
   ```bash
   python app.py
   ```

## Structure
| File | Purpose |
|---|---|
| `app.py` | Dash layout and callbacks |
| `model.py` | Multi-period linear dispatch model (PuLP/CBC); the formulation is documented in the module docstring |
| `helpers.py` | Input processing, cost/emission evaluation, plots |
| `data.py` | Loads the spreadsheets in `spreadsheets/` once |
| `grid_parameters.py`, `constants.py`, `datatypes.py` | Grid topology, constants, data classes |

## Model
The whole horizon (`HOURS_TOTAL` hours) is solved as one LP with the hours as a set, so pumped storage is
scheduled over the full week. Wind and solar are fixed by their profiles; biomass, fossil gas, run-of-river and
pumped storage are dispatched at minimum variable cost. Flows to and from neighbouring countries carry a virtual
fee (`IMPORT_FEE`) so they are used only as a last resort; imported energy is valued as grey electricity.
Pumped storage loses `1 - PUMPED_STORAGE_EFFICIENCY` of the charged energy (round-trip losses, taken when charging).
Flows between provinces carry a tiny virtual cost (`INTERNAL_FLOW_COST`) so the solver chooses the least transport
needed instead of arbitrary or circular flows; like `IMPORT_FEE`, it only steers the solver and is not part of the
reported total cost.

## Project Status
Work in Progress