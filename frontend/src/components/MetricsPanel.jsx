import React from 'react';
import { Activity } from 'lucide-react';

export default function MetricsPanel({ state }) {
  const m = state?.metrics || {};
  const amb = state?.ambulance || {};

  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h2>
        <Activity size={17} /> Live Performance Metrics
      </h2>
      <div className="kpi-grid">
        <div className="kpi-box">
          <div className="kpi-label">Ambulance Travel Time</div>
          <div className="kpi-value">
            {m.ambulance_travel_time_s ? `${m.ambulance_travel_time_s.toFixed(1)} s` : '—'}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: 2 }}>
            {amb.arrived
              ? 'Arrived at incident'
              : amb.active
              ? `On ${amb.current_edge} | Route: ${(amb.route || []).join(' → ')}`
              : 'Not dispatched'}
          </div>
        </div>

        <div className="kpi-box">
          <div className="kpi-label">Avg Waiting Time</div>
          <div className="kpi-value">{(m.avg_waiting_time_s ?? 0).toFixed(2)} s</div>
          <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: 2 }}>
            Pre-incident baseline: {(m.pre_incident_wait_baseline_s ?? 0).toFixed(2)} s
          </div>
        </div>

        <div className="kpi-box">
          <div className="kpi-label">Queue Length (Mean / Max)</div>
          <div className="kpi-value">
            {(m.mean_queue_length ?? 0).toFixed(2)} / {m.max_queue_length ?? 0}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: 2 }}>
            Total queued: {m.total_queue_length ?? 0} vehicles
          </div>
        </div>

        <div className="kpi-box">
          <div className="kpi-label">Recovery Time</div>
          <div className="kpi-value">
            {m.recovery_time_s !== null && m.recovery_time_s !== undefined
              ? `${m.recovery_time_s.toFixed(0)} s`
              : state?.system_phase === 'RECOVERY'
              ? 'Recovering...'
              : '—'}
          </div>
          <div style={{ fontSize: '0.72rem', color: '#94a3b8', marginTop: 2 }}>
            Throughput: {m.throughput_vehicles ?? 0} | Active: {m.active_vehicles ?? 0}
          </div>
        </div>
      </div>
    </div>
  );
}
