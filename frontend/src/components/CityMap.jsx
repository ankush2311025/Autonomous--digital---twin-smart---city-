import React from 'react';

const NODES = {
  J1: [200, 400], J2: [400, 400], J3: [600, 400],
  J4: [200, 200], J5: [400, 200], J6: [600, 200],
  W1: [0, 400], W2: [0, 200],
  E1: [800, 400], E2: [800, 200],
  N1: [200, 600], N2: [400, 600], N3: [600, 600],
  S1: [200, 0], S2: [400, 0], S3: [600, 0],
};

const SEGMENTS = [
  ['W1', 'J1'], ['J1', 'J2'], ['J2', 'J3'], ['J3', 'E1'],
  ['W2', 'J4'], ['J4', 'J5'], ['J5', 'J6'], ['J6', 'E2'],
  ['N1', 'J1'], ['J1', 'J4'], ['J4', 'S1'],
  ['N2', 'J2'], ['J2', 'J5'], ['J5', 'S2'],
  ['N3', 'J3'], ['J3', 'J6'], ['J6', 'S3'],
];

// City blocks framing the 2x3 road grid (purely visual context)
const CITY_BLOCKS = [
  { x: 18, y: 18, w: 152, h: 152, type: 'zone' },
  { x: 230, y: 18, w: 140, h: 152, type: 'park' },
  { x: 430, y: 18, w: 140, h: 152, type: 'zone' },
  { x: 630, y: 18, w: 152, h: 152, type: 'zone' },

  { x: 18, y: 230, w: 152, h: 140, type: 'zone' },
  { x: 230, y: 230, w: 140, h: 140, type: 'zone' },
  { x: 430, y: 230, w: 140, h: 140, type: 'park' },
  { x: 630, y: 230, w: 152, h: 140, type: 'zone' },

  { x: 18, y: 430, w: 152, h: 152, type: 'park' },
  { x: 230, y: 430, w: 140, h: 152, type: 'zone' },
  { x: 430, y: 430, w: 140, h: 152, type: 'zone' },
  { x: 630, y: 430, w: 152, h: 152, type: 'zone' },
];

const toSvgY = (y) => 600 - y;

function getPhaseColors(signalState) {
  if (signalState === 'EW_GREEN') return { ew: 'GREEN', ns: 'RED' };
  if (signalState === 'EW_YELLOW') return { ew: 'YELLOW', ns: 'RED' };
  if (signalState === 'NS_GREEN') return { ew: 'RED', ns: 'GREEN' };
  return { ew: 'RED', ns: 'YELLOW' };
}

function TrafficSignalUnit({ x, y, activeColor }) {
  // Compact 3-bulb vertical signal head
  return (
    <g transform={`translate(${x}, ${y})`}>
      <rect x="-5" y="-12" width="10" height="24" rx="3" fill="#090d16" stroke="#475569" strokeWidth="1" />
      <circle cx="0" cy="-7" r="2.6" fill={activeColor === 'RED' ? '#ef4444' : '#3b1518'} />
      <circle cx="0" cy="0" r="2.6" fill={activeColor === 'YELLOW' ? '#facc15' : '#362e11'} />
      <circle cx="0" cy="7" r="2.6" fill={activeColor === 'GREEN' ? '#22c55e' : '#102e1d'} />
    </g>
  );
}

function CarSprite({ isStopped }) {
  const bodyColor = isStopped ? '#f97316' : '#38bdf8';
  const roofColor = isStopped ? '#ea580c' : '#0284c7';
  return (
    <g>
      {/* Chassis facing +X (0 deg) */}
      <rect x="-7.5" y="-4" width="15" height="8" rx="2.2" fill={bodyColor} stroke="#0f172a" strokeWidth="0.7" />
      {/* Windshield & Rear glass */}
      <rect x="1.5" y="-3" width="3.2" height="6" rx="0.8" fill="#0f172a" />
      <rect x="-5.5" y="-3" width="2.2" height="6" rx="0.6" fill="#0f172a" />
      {/* Roof */}
      <rect x="-2.8" y="-2.7" width="3.8" height="5.4" rx="0.8" fill={roofColor} />
      {/* Headlights */}
      <rect x="6.8" y="-3.1" width="1.1" height="1.6" fill="#fef08a" />
      <rect x="6.8" y="1.5" width="1.1" height="1.6" fill="#fef08a" />
      {/* Brake / tail lights */}
      <rect x="-7.8" y="-3.1" width="1.0" height="1.7" fill={isStopped ? '#ff1f1f' : '#991b1b'} />
      <rect x="-7.8" y="1.4" width="1.0" height="1.7" fill={isStopped ? '#ff1f1f' : '#991b1b'} />
    </g>
  );
}

function AmbulanceSprite() {
  return (
    <g>
      {/* Emergency glow */}
      <ellipse cx="0" cy="0" rx="13" ry="8.5" fill="rgba(239,68,68,0.22)" />
      {/* Ambulance box body facing +X */}
      <rect x="-9.5" y="-4.8" width="19" height="9.6" rx="2.2" fill="#f8fafc" stroke="#dc2626" strokeWidth="1" />
      {/* Red side accent stripe */}
      <rect x="-9" y="-4.5" width="11" height="1.3" fill="#dc2626" />
      <rect x="-9" y="3.2" width="11" height="1.3" fill="#dc2626" />
      {/* Cab windshield */}
      <rect x="3.5" y="-3.5" width="3.4" height="7" rx="0.8" fill="#0f172a" />
      {/* Red medical cross on roof */}
      <rect x="-5.5" y="-1" width="5" height="2" fill="#dc2626" />
      <rect x="-4" y="-2.5" width="2" height="5" fill="#dc2626" />
      {/* Roof lightbar (red/blue) */}
      <rect x="0.8" y="-3.6" width="1.8" height="3.2" rx="0.5" fill="#ef4444" />
      <rect x="0.8" y="0.4" width="1.8" height="3.2" rx="0.5" fill="#3b82f6" />
      {/* Headlights */}
      <rect x="8.8" y="-3.5" width="1.2" height="1.8" fill="#fef08a" />
      <rect x="8.8" y="1.7" width="1.2" height="1.8" fill="#fef08a" />
    </g>
  );
}

export default function CityMap({ state }) {
  const edges = state?.edges || {};
  const intersections = state?.intersections || {};
  const vehicles = state?.vehicles || [];
  const blockedSet = new Set(state?.blocked_edges || []);
  const amb = state?.ambulance || {};
  const ambRouteSet = new Set(amb.route || []);
  const phase = state?.system_phase || 'NORMAL';

  const statusText =
    phase === 'INCIDENT'
      ? `Incident Active: Segment ${(state?.blocked_edges || [])[0] || ''} closed — traffic diverting`
      : phase === 'EMERGENCY_PRIORITY'
      ? `Emergency Corridor Active: Ambulance ${amb.current_edge || ''} → ${amb.target_node || ''}`
      : phase === 'RECOVERY'
      ? 'Recovery Mode: Draining residual queues to restore pre-incident baseline'
      : 'Normal Operation: Adaptive traffic flow active across 6 intersections';

  return (
    <div className="card">
      <h2>
        <span className="card-title-left">2D Smart City Traffic Digital Twin</span>
        <span style={{ fontSize: '0.76rem', color: '#94a3b8', fontWeight: 500 }}>
          6 Signalized Intersections (J1–J6)
        </span>
      </h2>

      <div className={`status-strip ${phase}`}>
        <span>{statusText}</span>
        <span>Active Vehicles: {state?.metrics?.active_vehicles ?? 0}</span>
      </div>

      <div className="map-container">
        <svg viewBox="0 0 800 600" width="100%" height="auto" style={{ display: 'block' }}>
          <defs>
            <pattern id="hazardStripe" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <rect width="6" height="12" fill="rgba(220,38,38,0.45)" />
              <rect x="6" width="6" height="12" fill="rgba(250,204,21,0.25)" />
            </pattern>
          </defs>

          {/* Urban ground */}
          <rect x="0" y="0" width="800" height="600" fill="#090f1a" rx="8" />

          {/* City blocks & parks */}
          {CITY_BLOCKS.map((blk, i) => (
            <g key={i}>
              <rect
                x={blk.x}
                y={blk.y}
                width={blk.w}
                height={blk.h}
                rx="6"
                fill={blk.type === 'park' ? '#0c1f1c' : '#101827'}
                stroke={blk.type === 'park' ? '#134e4a' : '#1e293b'}
                strokeWidth="1"
              />
              {blk.type === 'zone' && (
                <>
                  <rect x={blk.x + 12} y={blk.y + 12} width={blk.w * 0.42} height={blk.h * 0.38} rx="3" fill="#162033" />
                  <rect x={blk.x + blk.w * 0.54} y={blk.y + 16} width={blk.w * 0.34} height={blk.h * 0.65} rx="3" fill="#162033" />
                  <rect x={blk.x + 14} y={blk.y + blk.h * 0.58} width={blk.w * 0.36} height={blk.h * 0.28} rx="3" fill="#162033" />
                </>
              )}
            </g>
          ))}

          {/* Road network segments */}
          {SEGMENTS.map(([a, b]) => {
            const [x1, y1Raw] = NODES[a];
            const [x2, y2Raw] = NODES[b];
            const y1 = toSvgY(y1Raw);
            const y2 = toSvgY(y2Raw);
            const isHoriz = Math.abs(x2 - x1) >= Math.abs(y2 - y1);

            const eid1 = `${a}_${b}`;
            const eid2 = `${b}_${a}`;
            const isBlocked = blockedSet.has(eid1) || blockedSet.has(eid2);
            const isAmbRoute = (ambRouteSet.has(eid1) || ambRouteSet.has(eid2)) && !isBlocked;

            const q1 = edges[eid1]?.queue_length || 0;
            const q2 = edges[eid2]?.queue_length || 0;
            const qTotal = q1 + q2;
            const mx = (x1 + x2) / 2;
            const my = (y1 + y2) / 2;

            return (
              <g key={eid1}>
                {/* Road curb / shoulder */}
                <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#334155" strokeWidth="38" strokeLinecap="butt" />
                {/* Asphalt surface */}
                <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#1c222e" strokeWidth="34" strokeLinecap="butt" />

                {/* Ambulance planned/active corridor highlight */}
                {isAmbRoute && (
                  <line
                    x1={x1}
                    y1={y1}
                    x2={x2}
                    y2={y2}
                    stroke="rgba(245, 158, 11, 0.28)"
                    strokeWidth="26"
                  />
                )}

                {/* Center double-yellow median */}
                <line
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke="#ca8a04"
                  strokeWidth="1.6"
                  strokeDasharray={isBlocked ? '4 4' : undefined}
                />

                {/* Dashed white lane hints on both sides */}
                {isHoriz ? (
                  <>
                    <line x1={x1} y1={y1 - 8} x2={x2} y2={y2 - 8} stroke="#475569" strokeWidth="0.8" strokeDasharray="8 10" />
                    <line x1={x1} y1={y1 + 8} x2={x2} y2={y2 + 8} stroke="#475569" strokeWidth="0.8" strokeDasharray="8 10" />
                  </>
                ) : (
                  <>
                    <line x1={x1 - 8} y1={y1} x2={x2 - 8} y2={y2} stroke="#475569" strokeWidth="0.8" strokeDasharray="8 10" />
                    <line x1={x1 + 8} y1={y1} x2={x2 + 8} y2={y2} stroke="#475569" strokeWidth="0.8" strokeDasharray="8 10" />
                  </>
                )}

                {/* Blocked road hazard overlay */}
                {isBlocked && (
                  <>
                    <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="url(#hazardStripe)" strokeWidth="32" />
                    <g transform={`translate(${mx}, ${my})`}>
                      <rect x="-24" y="-13" width="48" height="26" rx="5" fill="#991b1b" stroke="#fecaca" strokeWidth="1.5" />
                      <text textAnchor="middle" dy="-1" fill="#ffffff" fontSize="8.5" fontWeight="800">
                        CLOSED
                      </text>
                      <text textAnchor="middle" dy="9" fill="#fecaca" fontSize="7.5" fontWeight="700">
                        ACCIDENT
                      </text>
                    </g>
                  </>
                )}

                {/* Queue indicator pill */}
                {qTotal > 0 && !isBlocked && (
                  <g transform={`translate(${mx}, ${my - (isHoriz ? 26 : 0)})`}>
                    <rect x="-18" y="-8" width="36" height="15" rx="4" fill="#0f172a" stroke="#334155" strokeWidth="0.9" />
                    <text textAnchor="middle" dy="3" fill="#93c5fd" fontSize="9" fontWeight="700">
                      Q: {qTotal}
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Intersection asphalt boxes, crosswalks, and stop lines */}
          {Object.values(intersections).map((inter) => {
            const sx = inter.x;
            const sy = toSvgY(inter.y);
            const phases = getPhaseColors(inter.signal_state);

            return (
              <g key={`box-${inter.node_id}`} transform={`translate(${sx}, ${sy})`}>
                {/* Priority ring */}
                {inter.priority_active && (
                  <circle r="34" fill="rgba(250,204,21,0.10)" stroke="#facc15" strokeWidth="2.5" strokeDasharray="5 3" />
                )}

                {/* Intersection box */}
                <rect x="-22" y="-22" width="44" height="44" fill="#1c222e" stroke="#334155" strokeWidth="1" />

                {/* White stop lines on each approach */}
                <line x1="-24" y1="2" x2="-24" y2="16" stroke="#e2e8f0" strokeWidth="2.2" />
                <line x1="24" y1="-16" x2="24" y2="-2" stroke="#e2e8f0" strokeWidth="2.2" />
                <line x1="-16" y1="-24" x2="-2" y2="-24" stroke="#e2e8f0" strokeWidth="2.2" />
                <line x1="2" y1="24" x2="16" y2="24" stroke="#e2e8f0" strokeWidth="2.2" />

                {/* Realistic 3-bulb traffic signal heads */}
                <TrafficSignalUnit x={-28} y={-24} activeColor={phases.ew} />
                <TrafficSignalUnit x={28} y={24} activeColor={phases.ns} />

                {/* Junction ID & live phase elapsed seconds */}
                <rect x="-13" y="-9" width="26" height="18" rx="4" fill="#0f172a" stroke="#475569" strokeWidth="1" />
                <text textAnchor="middle" dy="3.5" fill="#f8fafc" fontSize="10" fontWeight="800">
                  {inter.node_id}
                </text>
                <text x="0" y="21" textAnchor="middle" fill="#94a3b8" fontSize="8" fontWeight="600">
                  {inter.phase_elapsed_s}s
                </text>

                {inter.priority_active && (
                  <g transform="translate(0, -32)">
                    <rect x="-24" y="-7" width="48" height="13" rx="3" fill="#ca8a04" />
                    <text textAnchor="middle" dy="3" fill="#0f172a" fontSize="8" fontWeight="800">
                      PRIORITY
                    </text>
                  </g>
                )}
              </g>
            );
          })}

          {/* Boundary Entry/Exit Labels */}
          {['W1', 'W2', 'E1', 'E2', 'N1', 'N2', 'N3', 'S1', 'S2', 'S3'].map((bn) => {
            const [bx, by] = NODES[bn];
            const sy = toSvgY(by);
            const dx = bn.startsWith('W') ? 14 : bn.startsWith('E') ? -14 : 0;
            const dy = bn.startsWith('N') ? 14 : bn.startsWith('S') ? -8 : 4;
            return (
              <text
                key={bn}
                x={bx + dx}
                y={sy + dy}
                textAnchor="middle"
                fill="#94a3b8"
                fontSize="10"
                fontWeight="700"
              >
                {bn}
              </text>
            );
          })}

          {/* Top-down 2D Vehicles (cars first, ambulance rendered on top) */}
          {vehicles
            .slice()
            .sort((a, b) => Number(a.is_emergency) - Number(b.is_emergency))
            .map((v) => {
              const edge = edges[v.edge_id];
              if (!edge) return null;
              const [fx, fy] = NODES[edge.from_node];
              const [tx, ty] = NODES[edge.to_node];

              const vx = fx + (tx - fx) * v.progress_ratio;
              const vy = fy + (ty - fy) * v.progress_ratio;
              const sx = vx;
              const sy = toSvgY(vy);

              const dx = tx - fx;
              const dy = toSvgY(ty) - toSvgY(fy);
              const len = Math.hypot(dx, dy) || 1;
              // Right-hand lane offset relative to SVG travel vector (dx, dy)
              const ox = (-dy / len) * 9;
              const oy = (dx / len) * 9;
              const angleDeg = (Math.atan2(dy, dx) * 180) / Math.PI;

              return (
                <g
                  key={v.vehicle_id}
                  className="vehicle-motion"
                  style={{ transform: `translate(${sx + ox}px, ${sy + oy}px)` }}
                >
                  <g transform={`rotate(${angleDeg})`}>
                    {v.is_emergency ? (
                      <AmbulanceSprite />
                    ) : (
                      <CarSprite isStopped={v.speed_mps < 1.0} />
                    )}
                  </g>
                  {v.is_emergency && (
                    <text
                      y="-13"
                      textAnchor="middle"
                      fill="#fef08a"
                      fontSize="9.5"
                      fontWeight="800"
                    >
                      AMB
                    </text>
                  )}
                </g>
              );
            })}
        </svg>
      </div>

      <div className="legend-row">
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#38bdf8' }} /> Moving Vehicle
        </span>
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#f97316' }} /> Queued Vehicle (Brake Lights)
        </span>
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#f8fafc', border: '2px solid #dc2626' }} /> Ambulance
        </span>
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#f59e0b' }} /> Emergency Corridor
        </span>
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#dc2626' }} /> Closed / Accident Road
        </span>
        <span className="legend-item">
          <span className="legend-dot" style={{ background: '#22c55e' }} /> 3-Bulb Signal (R/Y/G)
        </span>
      </div>
    </div>
  );
}
