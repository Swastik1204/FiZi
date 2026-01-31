import { useMemo } from 'react';

/**
 * FatigueCurve - Visualization of fatigue progression over session
 * Shows warmup, working, and fatigue phases
 */
export default function FatigueCurve({
  data = [], // Array of { repIndex, fatigueValue }
  width = 400,
  height = 180,
  warningThreshold = 0.6,
  criticalThreshold = 0.8,
  phaseMarkers = [], // Array of { rep, label }
  showThresholds = true,
  className = '',
}) {
  const padding = { top: 20, right: 20, bottom: 40, left: 50 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;

  // Calculate scales and paths
  const { points, areaPath, linePath } = useMemo(() => {
    if (data.length === 0) {
      return { points: [], areaPath: '', linePath: '' };
    }

    const xScale = (i) => (i / Math.max(data.length - 1, 1)) * chartWidth;
    const yScale = (v) => chartHeight - v * chartHeight;

    const pts = data.map((d, i) => ({
      ...d,
      x: xScale(i),
      y: yScale(d.fatigueValue),
    }));

    const line = pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
    const area = `${line} L ${chartWidth} ${chartHeight} L 0 ${chartHeight} Z`;

    return { points: pts, areaPath: area, linePath: line };
  }, [data, chartWidth, chartHeight]);

  // Get color based on fatigue value
  const getFatigueColor = (value) => {
    if (value >= criticalThreshold) return '#f83b3b';
    if (value >= warningThreshold) return '#f59e0b';
    if (value >= 0.3) return '#fcd34d';
    return '#22c55e';
  };

  // Phase marker positions
  const markerPositions = useMemo(() => {
    if (data.length === 0 || phaseMarkers.length === 0) return [];
    
    return phaseMarkers.map((marker) => {
      const x = (marker.rep / Math.max(data.length - 1, 1)) * chartWidth;
      return { ...marker, x };
    });
  }, [data.length, phaseMarkers, chartWidth]);

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={className}
    >
      <defs>
        {/* Gradient that changes color based on fatigue */}
        <linearGradient id="fatigueGradient" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0%" stopColor="#22c55e" stopOpacity="0.3" />
          <stop offset="40%" stopColor="#fcd34d" stopOpacity="0.3" />
          <stop offset="70%" stopColor="#f59e0b" stopOpacity="0.3" />
          <stop offset="100%" stopColor="#f83b3b" stopOpacity="0.3" />
        </linearGradient>

        {/* Glow filter */}
        <filter id="fatigueGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <g transform={`translate(${padding.left}, ${padding.top})`}>
        {/* Threshold zones */}
        {showThresholds && (
          <>
            {/* Critical zone */}
            <rect
              x={0}
              y={0}
              width={chartWidth}
              height={chartHeight * (1 - criticalThreshold)}
              fill="#f83b3b"
              fillOpacity={0.1}
            />
            {/* Warning zone */}
            <rect
              x={0}
              y={chartHeight * (1 - criticalThreshold)}
              width={chartWidth}
              height={chartHeight * (criticalThreshold - warningThreshold)}
              fill="#f59e0b"
              fillOpacity={0.1}
            />
          </>
        )}

        {/* Grid lines */}
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const y = chartHeight * (1 - ratio);
          return (
            <g key={ratio}>
              <line
                x1={0}
                y1={y}
                x2={chartWidth}
                y2={y}
                stroke="currentColor"
                strokeWidth="1"
                strokeDasharray={ratio === warningThreshold || ratio === criticalThreshold ? 'none' : '2 4'}
                className={
                  ratio === criticalThreshold ? 'text-fizi-500' :
                  ratio === warningThreshold ? 'text-flare-500' :
                  'text-carbon-800'
                }
              />
              <text
                x={-8}
                y={y + 4}
                textAnchor="end"
                className="fill-carbon-500 text-xs"
              >
                {Math.round(ratio * 100)}%
              </text>
            </g>
          );
        })}

        {/* Threshold labels */}
        {showThresholds && (
          <>
            <text
              x={chartWidth - 4}
              y={chartHeight * (1 - criticalThreshold) + 12}
              textAnchor="end"
              className="fill-fizi-400 text-xs font-medium"
            >
              Critical
            </text>
            <text
              x={chartWidth - 4}
              y={chartHeight * (1 - warningThreshold) + 12}
              textAnchor="end"
              className="fill-flare-400 text-xs font-medium"
            >
              Warning
            </text>
          </>
        )}

        {/* Area fill */}
        {points.length > 0 && (
          <path
            d={areaPath}
            fill="url(#fatigueGradient)"
          />
        )}

        {/* Phase markers */}
        {markerPositions.map((marker, i) => (
          <g key={i}>
            <line
              x1={marker.x}
              y1={0}
              x2={marker.x}
              y2={chartHeight}
              stroke="#00b4f0"
              strokeWidth="1"
              strokeDasharray="4 4"
              opacity={0.5}
            />
            <text
              x={marker.x}
              y={-6}
              textAnchor="middle"
              className="fill-volt-400 text-xs"
            >
              {marker.label}
            </text>
          </g>
        ))}

        {/* Main line - color changes along path */}
        {points.map((point, i) => {
          if (i === 0) return null;
          const prev = points[i - 1];
          
          return (
            <line
              key={i}
              x1={prev.x}
              y1={prev.y}
              x2={point.x}
              y2={point.y}
              stroke={getFatigueColor(point.fatigueValue)}
              strokeWidth="2.5"
              strokeLinecap="round"
              filter="url(#fatigueGlow)"
            />
          );
        })}

        {/* Data points */}
        {points.map((point, i) => (
          <circle
            key={i}
            cx={point.x}
            cy={point.y}
            r="3"
            fill={getFatigueColor(point.fatigueValue)}
          />
        ))}

        {/* Current fatigue indicator (last point) */}
        {points.length > 0 && (
          <g>
            <circle
              cx={points[points.length - 1].x}
              cy={points[points.length - 1].y}
              r="8"
              fill={getFatigueColor(points[points.length - 1].fatigueValue)}
              fillOpacity="0.3"
              className="animate-pulse"
            />
            <circle
              cx={points[points.length - 1].x}
              cy={points[points.length - 1].y}
              r="5"
              fill={getFatigueColor(points[points.length - 1].fatigueValue)}
            />
          </g>
        )}

        {/* X-axis */}
        <text
          x={chartWidth / 2}
          y={chartHeight + 35}
          textAnchor="middle"
          className="fill-carbon-400 text-xs font-medium"
        >
          Repetition
        </text>

        {/* Y-axis */}
        <text
          x={-chartHeight / 2}
          y={-35}
          textAnchor="middle"
          transform="rotate(-90)"
          className="fill-carbon-400 text-xs font-medium"
        >
          Fatigue Index
        </text>
      </g>
    </svg>
  );
}
