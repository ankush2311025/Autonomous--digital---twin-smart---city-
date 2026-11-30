import React from 'react';
import { Terminal } from 'lucide-react';

export default function AgentLogPanel({ logs }) {
  return (
    <div className="card">
      <h2>
        <Terminal size={17} /> Multi-Agent Decision Log
      </h2>
      <div className="log-list">
        {(!logs || logs.length === 0) && (
          <div style={{ color: '#64748b', fontSize: '0.82rem' }}>
            Start simulation to observe Traffic, Incident, Emergency, and Coordinator decisions.
          </div>
        )}
        {(logs || []).map((log, idx) => (
          <div key={`${log.tick}-${log.agent}-${idx}`} className={`log-item ${log.agent}`}>
            <div className="log-meta">
              <strong>{log.agent}</strong>
              <span>t = {log.tick}s</span>
            </div>
            <div style={{ fontWeight: 600, color: '#f8fafc' }}>{log.action}</div>
            <div style={{ color: '#cbd5e1' }}>{log.reason}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
