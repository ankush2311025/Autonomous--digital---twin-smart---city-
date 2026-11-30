"""FastAPI server exposing Digital Twin state, simulation controls, and experiment APIs."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.config import DEFAULT_ACCIDENT_EDGE, DEFAULT_AMBULANCE_ORIGIN_EDGE, DEFAULT_DEMAND_PER_MIN, DEFAULT_SEED
from backend.engine.runner import SimulationRunner
from backend.sim import is_sumo_available
from backend.twin_state import ControlMode

runner: Optional[SimulationRunner] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global runner
    runner = SimulationRunner(prefer_sumo=True)
    yield
    if runner is not None:
        runner.close()


app = FastAPI(
    title="Multi-Agent Traffic Digital Twin API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ResetRequest(BaseModel):
    seed: int = DEFAULT_SEED
    mode: ControlMode = ControlMode.COORDINATED
    demand_per_min: int = DEFAULT_DEMAND_PER_MIN
    prefer_sumo: Optional[bool] = None


class AccidentRequest(BaseModel):
    edge_id: str = DEFAULT_ACCIDENT_EDGE


class AmbulanceRequest(BaseModel):
    origin_edge: str = DEFAULT_AMBULANCE_ORIGIN_EDGE
    accident_edge: Optional[str] = DEFAULT_ACCIDENT_EDGE


@app.get("/api/health")
def health():
    sumo_ok, sumo_msg = is_sumo_available()
    return {
        "status": "ok",
        "active_backend": runner.get_state().backend_name if runner else "uninitialized",
        "sumo_available": sumo_ok,
        "sumo_detail": sumo_msg,
    }


@app.get("/api/state")
def get_state():
    return runner.get_state().to_dict()


@app.post("/api/control/start")
def start_sim():
    return runner.start().to_dict()


@app.post("/api/control/pause")
def pause_sim():
    return runner.pause().to_dict()


@app.post("/api/control/step")
def step_sim():
    return runner.step_once().to_dict()


@app.post("/api/control/reset")
def reset_sim(req: ResetRequest):
    return runner.reset(
        seed=req.seed,
        mode=req.mode,
        demand_per_min=req.demand_per_min,
        prefer_sumo=req.prefer_sumo,
    ).to_dict()


@app.post("/api/control/trigger-accident")
def trigger_accident(req: AccidentRequest):
    return runner.trigger_accident(edge_id=req.edge_id).to_dict()


@app.post("/api/control/clear-accident")
def clear_accident(req: Optional[AccidentRequest] = None):
    edge = req.edge_id if req else None
    return runner.clear_accident(edge_id=edge).to_dict()


@app.post("/api/control/dispatch-ambulance")
def dispatch_ambulance(req: AmbulanceRequest):
    return runner.dispatch_ambulance(
        origin_edge=req.origin_edge,
        accident_edge=req.accident_edge,
    ).to_dict()


@app.post("/api/export-csv")
def export_csv():
    path = runner.export_csv()
    return {"saved_path": str(path), "filename": path.name}


@app.get("/api/download-csv/{filename}")
def download_csv(filename: str):
    from backend.config import RESULTS_DIR
    file_path = RESULTS_DIR / filename
    return FileResponse(path=str(file_path), filename=filename, media_type="text/csv")
