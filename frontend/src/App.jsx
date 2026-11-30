import React, { useEffect, useState } from 'react';
import { api } from './api';
import ControlPanel from './components/ControlPanel';
import CityMap from './components/CityMap';
import MetricsPanel from './components/MetricsPanel';
import AgentLogPanel from './components/AgentLogPanel';

function phaseBadgeClass(phase) {
  if (phase === 'INCIDENT') return 'incident';
  if (phase === 'EMERGENCY_PRIORITY') return 'emergency';
  if (phase === 'RECOVERY') return 'recovery';
  return 'normal';
}

export default function App() {
  const [state, setState] = useState(null);
  const [mode, setMode] = useState('coordinated');
  const [seed, setSeed] = useState(42);
  const [accidentEdge, setAccidentEdge] = useState('J1_J2');
  const [error, setError] = useState('');
  const [exportMsg, setExportMsg] = useState('');

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const data = await api.getState();
        if (active) {
          setState(data);
          setError('');
        }
      } catch (err) {
        if (active) setError('Backend unreachable. Start FastAPI on port 8000.');
      }
    };
    poll();
    const timer = setInterval(poll, 350);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  const handleAction = async (fn) => {
    try {
      const next = await fn();
      setState(next);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleExportCsv = async () => {
    try {
      const res = await api.exportCsv();
      setExportMsg(`Saved: ${res.filename}`);
      setTimeout(() => setExportMsg(''), 4000);
    } catch (err) {
      setError(err.message);
    }
  };

  const phase = state?.system_phase || 'NORMAL';

  return (
    <div className="app-shell">
      <header className="header-bar">
        <div className="header-title">
          <h1>Smart City Multi-Agent Traffic Digital Twin</h1>
          <p>2D Real-Time Traffic Monitoring, Incident Response &amp; Emergency Corridor Coordination</p>
        </div>
        <div className="badges">
          <span className="badge backend">
            Backend: {state?.backend_name === 'sumo' ? 'Eclipse SUMO + TraCI' : 'Python Fallback'}
          </span>
          <span className="badge">Mode: {state?.mode || mode}</span>
          <span className="badge">Tick: {state?.tick ?? 0} s</span>
          <span className={`badge ${phaseBadgeClass(phase)}`}>Phase: {phase}</span>
        </div>
      </header>

      {error && (
        <div
          style={{
            background: '#7f1d1d',
            color: '#fecaca',
            padding: '10px 14px',
            borderRadius: 8,
            marginBottom: 12,
            fontSize: '0.86rem',
          }}
        >
          {error}
        </div>
      )}

      <ControlPanel
        state={state}
        mode={mode}
        setMode={setMode}
        seed={seed}
        setSeed={setSeed}
        accidentEdge={accidentEdge}
        setAccidentEdge={setAccidentEdge}
        onStart={() => handleAction(api.start)}
        onPause={() => handleAction(api.pause)}
        onReset={() => handleAction(() => api.reset({ seed, mode, demand_per_min: 18 }))}
        onTriggerAccident={() => handleAction(() => api.triggerAccident(accidentEdge))}
        onDispatchAmbulance={() => handleAction(() => api.dispatchAmbulance(accidentEdge))}
        onClearAccident={() => handleAction(api.clearAccident)}
        onExportCsv={handleExportCsv}
        exportMsg={exportMsg}
      />

      <div className="main-grid">
        <CityMap state={state} />
        <div>
          <MetricsPanel state={state} />
          <AgentLogPanel logs={state?.decision_logs} />
        </div>
      </div>
    </div>
  );
}
