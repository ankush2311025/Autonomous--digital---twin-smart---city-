import React from 'react';
import {
  Play,
  Pause,
  RotateCcw,
  AlertTriangle,
  Ambulance,
  CheckCircle2,
  Download,
} from 'lucide-react';

const ACCIDENT_EDGE_OPTIONS = [
  { value: 'J1_J2', label: 'J1 → J2 (Top Main)' },
  { value: 'J2_J5', label: 'J2 → J5 (Center Link)' },
  { value: 'J4_J5', label: 'J4 → J5 (Bottom Main)' },
  { value: 'J2_J3', label: 'J2 → J3 (East Main)' },
];

export default function ControlPanel({
  state,
  mode,
  setMode,
  seed,
  setSeed,
  accidentEdge,
  setAccidentEdge,
  onStart,
  onPause,
  onReset,
  onTriggerAccident,
  onDispatchAmbulance,
  onClearAccident,
  onExportCsv,
  exportMsg,
}) {
  const isRunning = state?.running;
  const hasBlocked = (state?.blocked_edges?.length || 0) > 0;

  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <div className="controls-row">
        {!isRunning ? (
          <button className="btn btn-primary" onClick={onStart}>
            <Play size={15} /> Start
          </button>
        ) : (
          <button className="btn btn-warning" onClick={onPause}>
            <Pause size={15} /> Pause
          </button>
        )}

        <button className="btn btn-secondary" onClick={onReset}>
          <RotateCcw size={15} /> Reset
        </button>

        <button className="btn btn-danger" onClick={onTriggerAccident}>
          <AlertTriangle size={15} /> Trigger Accident
        </button>

        <button className="btn btn-warning" onClick={onDispatchAmbulance}>
          <Ambulance size={15} /> Dispatch Ambulance
        </button>

        <button className="btn btn-success" onClick={onClearAccident} disabled={!hasBlocked}>
          <CheckCircle2 size={15} /> Clear Accident
        </button>

        <button className="btn btn-secondary" onClick={onExportCsv}>
          <Download size={15} /> Export CSV
        </button>
      </div>

      <div className="config-bar">
        <label>
          Control Mode:
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="coordinated">Coordinated Multi-Agent</option>
            <option value="fixed_time">Fixed-Time Baseline</option>
          </select>
        </label>

        <label>
          Accident Link:
          <select
            value={accidentEdge}
            onChange={(e) => setAccidentEdge(e.target.value)}
          >
            {ACCIDENT_EDGE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          Random Seed:
          <input
            type="number"
            value={seed}
            min={1}
            max={9999}
            style={{ width: 78 }}
            onChange={(e) => setSeed(Number(e.target.value) || 42)}
          />
        </label>

        <span style={{ color: '#94a3b8' }}>
          (Click <b>Reset</b> to apply new Mode/Seed)
        </span>

        {exportMsg && (
          <span style={{ color: '#34d399', fontWeight: 600 }}>{exportMsg}</span>
        )}
      </div>
    </div>
  );
}
