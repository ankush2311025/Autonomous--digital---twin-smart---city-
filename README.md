# Simulation-Based Multi-Agent Digital Twin for Urban Traffic and Emergency Vehicle Coordination

A focused, modular, and reproducible simulation-based Digital Twin prototype for studying coordinated urban traffic signal control and emergency vehicle priority during road disruptions.

---

## 1. Key Implemented Features
- **2×3 Virtual City (6 Signalized Intersections `J1`–`J6`):** Bidirectional 2-lane roads with boundary entry/exit corridors.
- **Unified Simulation Abstraction (`backend/sim/`):**
  - **Primary:** Eclipse SUMO + TraCI (`SumoBackend`).
  - **Automatic Fallback:** Pure-Python 2×3 microscopic-style queue simulator (`PythonFallbackBackend`) when SUMO/TraCI is not installed on a machine. Every UI view and CSV log explicitly labels which backend produced the data.
- **Rule-Based Multi-Agent System (`backend/agents/`):**
  - `TrafficAgent`: Monitors per-intersection EW/NS queue lengths and proposes queue-balancing green phases.
  - `IncidentAgent`: Simulates/clears road blockages and detects sustained queue anomalies.
  - `EmergencyAgent`: Computes dynamic shortest-travel-time detours around blocked links (NetworkX Dijkstra) and requests green-wave priority.
  - `CoordinatorAgent`: Resolves conflicts with hard safety rules (minimum green time + yellow clearance intervals), grants emergency priority, and drives post-incident **Recovery Mode**.
- **Interactive React Dashboard (`frontend/`):**
  - Start, Pause, Reset, Trigger Accident, Dispatch Ambulance, Clear Accident, Export CSV.
  - Mode switcher (`Coordinated Multi-Agent` vs `Fixed-Time Baseline`), Accident Link selector, and Random Seed selector.
  - Live SVG city map showing signals, queues, blocked links, priority corridors, and moving vehicles/ambulance.
- **Reproducible Research Pipeline (`experiments/`):**
  - Matched-seed batch runner (`run_experiments.py`) comparing Fixed-Time vs. Coordinated modes and exporting CSVs.
  - Matplotlib plotting script (`plot_results.py`) generating bar comparisons and recovery time-series curves.

---

## 2. Implemented Scope vs. Future Work
| Implemented in This Prototype | Future Work (Not Claimed as Implemented) |
| :--- | :--- |
| 6-intersection (2×3) controlled virtual city | City-scale OpenStreetMap road networks |
| Deterministic rule-based multi-agent coordination | Multi-Agent Reinforcement Learning (PPO / MARL) |
| Simulation-based Digital Twin (SUMO / Python Fallback) | Live city IoT sensor feeds & shadow-mode deployment |
| CSV export & Matplotlib research charts | Real-world traffic controller hardware-in-the-loop |

*Note: This is a simulation-based research prototype for decision-support evaluation, not a real-world deployed traffic controller.*

---

## 3. Windows Installation & Setup

### Prerequisites
- **Python 3.10+** (`python --version`)
- **Node.js 18+** & npm (`node --version`, `npm --version`)
- *(Optional)* **Eclipse SUMO 1.19+** added to Windows `PATH` (`sumo --version`)

### Step 1: Install Python Dependencies
```powershell
cd C:\Users\ankus\.gemini\antigravity\scratch\traffic-digital-twin
python -m pip install -r requirements.txt
```

### Step 2: (Optional) Build SUMO Network
If Eclipse SUMO is installed:
```powershell
python sumo_config\build_network.py
```
If SUMO is not installed, skip this step—the system automatically runs on `PythonFallbackBackend`.

### Step 3: Install Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

---

## 4. Running the Application (Windows)

### Option A: Double-click Batch Scripts
1. Double-click `start_backend.bat` (starts FastAPI on `http://127.0.0.1:8000`, Swagger docs at `http://127.0.0.1:8000/docs`).
2. Double-click `start_frontend.bat` (starts React dashboard on `http://localhost:5173`).

### Option B: PowerShell Terminals
Terminal 1 (Backend):
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (Frontend):
```powershell
cd frontend
npm run dev
```

---

## 5. Running Reproducible Experiments & Generating Graphs
```powershell
# Run 5 matched seeds comparing Fixed-Time vs Coordinated
python experiments\run_experiments.py --seeds 101 102 103 104 105 --demand 24

# Generate Matplotlib charts from the exported CSVs
python experiments\plot_results.py
```
Outputs are saved in:
- `experiments/results/summary_comparison.csv`
- `experiments/results/timeseries_comparison.csv`
- `experiments/plots/baseline_comparison.png`
- `experiments/plots/recovery_curve.png`

---

## 6. Running Automated Tests
```powershell
python -m pytest tests\test_simulation.py -v
```
