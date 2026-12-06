<div align="center">

<img src="assets/Logo_IEE_ohne_Schriftzug.png" alt="IEE logo" height="70">&nbsp;&nbsp;&nbsp;&nbsp;<img src="assets/TU_Graz_Logo.png" alt="TU Graz logo" height="70">

# ⚡ Power System Manager

**Take control of the Austrian power grid for one week.**<br>
Rebuild the country's power plant portfolio, run the optimizer and see whether the grid keeps the lights on, and at what cost and CO₂ emission.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Dash](https://img.shields.io/badge/Dash-3.0-008DE4?logo=plotly&logoColor=white)
![PuLP](https://img.shields.io/badge/Solver-PuLP%20%2F%20CBC-2E8B57)
![Status](https://img.shields.io/badge/status-work%20in%20progress-orange)

</div>

---

<!-- Add a screenshot of the running app here, e.g. docs/screenshot.png -->
<!-- ![Power System Manager](docs/screenshot.png) -->

## ✨ Features

- 🗺️ **Interactive grid map**: nine Austrian provinces and six neighbouring countries, connected by transmission lines whose width shows capacity and whose colour shows peak utilization.
- 🏭 **Editable power plant portfolio**: change the installed capacity of each technology per province, within realistic upper limits.
- 🧮 **One-click optimization**: a linear dispatch model finds the cheapest way to meet demand over a whole week, hour by hour.
- 📈 **Generation and demand plots**: a stacked generation mix or any single technology, for Austria as a whole or a single province.
- 💶 **Cost and CO₂ at a glance**: total system cost and emissions update after every run, so you can try to beat both.

## 🚀 Quick start

```bash
git clone --recurse-submodules git@github.com:thomashaslauer/PowerSystemManager.git
cd PowerSystemManager

conda env create -f environment.yml
conda activate Energieplaner2.0_env

python app.py
```

Then open **http://127.0.0.1:8050** in your browser.

> [!TIP]
> Not familiar with conda? The `Conda-Activation-Scripts` submodule creates and activates the environment for you.
> Run `activate_environment_windows.bat` on Windows or `source activate_environment_unix.sh` on Linux/macOS.

## 🎮 How to play

1. **Look at the map** to see how the provinces are connected and how strongly each line is used.
2. **Edit the capacity table.** Changed cells stay highlighted until you run the solver; hover over a cell to see its maximum.
3. **Press _Run solver_** and the model dispatches all plants over the 168 hours of the week.
4. **Check the results**: total cost, CO₂ emission and the generation mix, per province or for all of Austria.
5. **Iterate.** Can you find a portfolio that is both cheap and low-carbon?

## 🧠 The model

The whole horizon (`HOURS_TOTAL` = 168 h) is solved as **one multi-period linear program** with [PuLP](https://coin-or.github.io/pulp/) and the CBC solver, so pumped storage is scheduled across the full week instead of hour by hour.

| Technology | Behaviour in the model |
|---|---|
| 🌬️ Wind, ☀️ Solar | Fixed by hourly profiles per province |
| 🌿 Biomass, 🔥 Fossil gas, 🌊 Run-of-river | Dispatched at minimum variable cost |
| 🔋 Pumped storage | Charged and discharged optimally; loses `1 − PUMPED_STORAGE_EFFICIENCY` of the charged energy |
| 🌍 Imports / exports | Last resort only; imported energy is counted as grey electricity |

Two virtual costs steer the solver but are **not** part of the reported total cost:

- **`IMPORT_FEE`** on flows to and from neighbouring countries, so they are used only when needed.
- **`INTERNAL_FLOW_COST`**, a tiny cost on flows between provinces, so the solver picks the least transport needed instead of arbitrary or circular flows.

The full mathematical formulation (sets, variables, objective and constraints) is documented in the docstring of [`model.py`](model.py). All tunable values live in [`constants.py`](constants.py).

## 🗂️ Project structure

```
├── app.py               # Dash layout and callbacks
├── model.py             # Multi-period linear dispatch model (PuLP/CBC)
├── helpers.py           # Input processing, cost/emission evaluation, plots
├── data.py              # Loads the spreadsheets once at start-up
├── grid_parameters.py   # Nodes, lines, coordinates, technology colours
├── constants.py         # Horizon length, fees, efficiencies
├── datatypes.py         # Model input/result data classes
├── assets/              # Logos and CSS
└── spreadsheets/        # Demand, wind and solar profiles, capacities, costs
```

## 📊 Input data

Profiles, capacities and costs are stored as OpenDocument spreadsheets in [`spreadsheets/`](spreadsheets) and can be edited without touching any code:

| File | Content |
|---|---|
| `demand_nodes.ods` | Hourly demand per province |
| `wind_profile_nodes.ods`, `PV_profile_nodes.ods` | Hourly wind and solar availability per province |
| `installed_capacity.ods` | Default power plant portfolio |
| `installed_capacity_max.ods` | Upper limits for the capacity table |
| `technology_cost.ods` | Investment and variable costs and emissions per technology |
| `power_lines.ods` | Transmission line data (reference only) |

Transmission line capacities used by the model are defined in [`grid_parameters.py`](grid_parameters.py).

## 🎓 Background

Developed as part of a bachelor's thesis at the [Institute of Electricity Economics and Energy Innovation (IEE)](https://www.tugraz.at/institute/iee/home), Graz University of Technology.

**Status:** work in progress.
