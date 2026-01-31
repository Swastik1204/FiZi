import { useMemo } from 'react';

/**
 * CapabilityRadar - Radar chart for capability profile visualization
 * Shows 6 axes: Mobility, Control, Power, Symmetry, Endurance, Tempo
 */
export default function CapabilityRadar({
  capabilities,
  baseline = null,
  size = 300,
  showLabels = true,
  showBaseline = true,
  animated = true,
  className = '',
}) {
  const axes = ['Mobility', 'Control', 'Power', 'Symmetry', 'Endurance', 'Tempo'];
  const axisKeys = ['mobility', 'control', 'power', 'symmetry', 'endurance', 'tempo'];
  
  const center = size / 2;
  const maxRadius = (size / 2) - 40; // Leave room for labels
  const levels = 5; // Number of concentric circles

  // Calculate points for a data set
  const calculatePoints = useMemo(() => (data) => {
    if (!data) return [];
    
    return axisKeys.map((key, i) => {
      const value = data[key]?.current ?? data[key] ?? 0;
      const normalizedValue = Math.max(0, Math.min(100, value)) / 100;
      const angle = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
      
      return {
        x: center + maxRadius * normalizedValue * Math.cos(angle),
        y: center + maxRadius * normalizedValue * Math.sin(angle),
        value,
        label: axes[i],
      };
    });
  }, [center, maxRadius, axes.length, axisKeys]);

  const currentPoints = calculatePoints(capabilities);
  const baselinePoints = baseline ? calculatePoints(baseline) : null;

  // Generate path string from points
  const pointsToPath = (points) => {
    if (points.length === 0) return '';
    return points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ') + ' Z';
  };

  // Calculate axis end points
  const axisEndPoints = axes.map((_, i) => {
    const angle = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
    return {
      x: center + maxRadius * Math.cos(angle),
      y: center + maxRadius * Math.sin(angle),
      labelX: center + (maxRadius + 25) * Math.cos(angle),
      labelY: center + (maxRadius + 25) * Math.sin(angle),
    };
  });

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      className={className}
    >
      {/* Concentric circles (grid) */}
      {Array.from({ length: levels }).map((_, i) => {
        const radius = maxRadius * ((i + 1) / levels);
        return (
          <circle
            key={`level-${i}`}
            cx={center}
            cy={center}
            r={radius}
            fill="none"
            stroke="currentColor"
            strokeWidth="1"
            className="text-carbon-800"
            strokeDasharray={i === levels - 1 ? 'none' : '2 4'}
          />
        );
      })}

      {/* Axis lines */}
      {axisEndPoints.map((point, i) => (
        <line
          key={`axis-${i}`}
          x1={center}
          y1={center}
          x2={point.x}
          y2={point.y}
          stroke="currentColor"
          strokeWidth="1"
          className="text-carbon-700"
        />
      ))}

      {/* Baseline polygon */}
      {showBaseline && baselinePoints && (
        <path
          d={pointsToPath(baselinePoints)}
          fill="rgba(0, 180, 240, 0.1)"
          stroke="#00b4f0"
          strokeWidth="2"
          strokeDasharray="4 4"
          className={animated ? 'transition-all duration-500' : ''}
        />
      )}

      {/* Current values polygon */}
      <path
        d={pointsToPath(currentPoints)}
        fill="rgba(248, 59, 59, 0.2)"
        stroke="#f83b3b"
        strokeWidth="2"
        className={animated ? 'transition-all duration-500' : ''}
        style={{
          filter: 'drop-shadow(0 0 8px rgba(248, 59, 59, 0.4))',
        }}
      />

      {/* Data points */}
      {currentPoints.map((point, i) => (
        <g key={`point-${i}`}>
          {/* Glow effect */}
          <circle
            cx={point.x}
            cy={point.y}
            r="8"
            fill="rgba(248, 59, 59, 0.3)"
            className={animated ? 'transition-all duration-500' : ''}
          />
          {/* Point */}
          <circle
            cx={point.x}
            cy={point.y}
            r="5"
            fill="#f83b3b"
            className={animated ? 'transition-all duration-500' : ''}
          />
        </g>
      ))}

      {/* Axis labels */}
      {showLabels && axisEndPoints.map((point, i) => {
        const value = currentPoints[i]?.value ?? 0;
        const anchor = point.labelX < center - 10 ? 'end' : point.labelX > center + 10 ? 'start' : 'middle';
        
        return (
          <g key={`label-${i}`}>
            <text
              x={point.labelX}
              y={point.labelY}
              textAnchor={anchor}
              dominantBaseline="middle"
              className="fill-carbon-300 text-xs font-medium"
            >
              {axes[i]}
            </text>
            <text
              x={point.labelX}
              y={point.labelY + 14}
              textAnchor={anchor}
              dominantBaseline="middle"
              className="fill-fizi-400 text-xs font-bold"
            >
              {Math.round(value)}
            </text>
          </g>
        );
      })}

      {/* Legend */}
      <g transform={`translate(${size - 80}, ${size - 40})`}>
        <rect x="0" y="0" width="12" height="12" fill="rgba(248, 59, 59, 0.5)" />
        <text x="16" y="10" className="fill-carbon-400 text-xs">Current</text>
        {showBaseline && baseline && (
          <>
            <rect x="0" y="18" width="12" height="12" fill="rgba(0, 180, 240, 0.5)" strokeDasharray="2 2" stroke="#00b4f0" />
            <text x="16" y="28" className="fill-carbon-400 text-xs">Baseline</text>
          </>
        )}
      </g>
    </svg>
  );
}

/**
 * CapabilityBar - Simple horizontal bar for single capability
 */
export function CapabilityBar({
  label,
  current,
  baseline = null,
  max = 100,
  showTrend = true,
  trend = 'stable',
  className = '',
}) {
  const currentPercent = (current / max) * 100;
  const baselinePercent = baseline !== null ? (baseline / max) * 100 : null;

  const trendIcons = {
    improving: '↑',
    stable: '→',
    declining: '↓',
  };

  const trendColors = {
    improving: 'text-pulse-400',
    stable: 'text-carbon-400',
    declining: 'text-fizi-400',
  };

  return (
    <div className={className}>
      <div className="flex justify-between items-center mb-1">
        <span className="text-sm font-medium text-carbon-300">{label}</span>
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-white">{Math.round(current)}</span>
          {showTrend && (
            <span className={`text-xs ${trendColors[trend]}`}>
              {trendIcons[trend]}
            </span>
          )}
        </div>
      </div>
      <div className="relative h-2 bg-carbon-800 rounded-full overflow-hidden">
        {/* Baseline marker */}
        {baselinePercent !== null && (
          <div
            className="absolute top-0 bottom-0 w-0.5 bg-volt-500 z-10"
            style={{ left: `${baselinePercent}%` }}
          />
        )}
        {/* Current value */}
        <div
          className="h-full bg-gradient-to-r from-fizi-600 to-fizi-400 rounded-full transition-all duration-500"
          style={{ width: `${currentPercent}%` }}
        />
      </div>
    </div>
  );
}
