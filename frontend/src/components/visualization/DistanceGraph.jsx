import { useMemo } from 'react';

/**
 * DistanceGraph - Line chart showing distance from baseline over reps
 * Color-coded by performance zone
 */
export default function DistanceGraph({
  data = [], // Array of { repIndex, distance, zone }
  width = 400,
  height = 200,
  showZones = true,
  showTrendLine = true,
  interactive = true,
  className = '',
}) {
  const padding = { top: 20, right: 20, bottom: 40, left: 50 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;

  // Zone thresholds (distance values)
  const zones = [
    { name: 'optimal', max: 0.2, color: '#22c55e' },
    { name: 'good', max: 0.4, color: '#86efac' },
    { name: 'moderate', max: 0.6, color: '#f59e0b' },
    { name: 'deviation', max: 0.8, color: '#fbbf24' },
    { name: 'outlier', max: 1.0, color: '#f83b3b' },
  ];

  // Calculate scales
  const { xScale, yScale, maxDistance, points } = useMemo(() => {
    if (data.length === 0) {
      return { xScale: () => 0, yScale: () => 0, maxDistance: 1, points: [] };
    }

    const maxDist = Math.max(...data.map(d => d.distance), 1);
    const xScale = (i) => (i / Math.max(data.length - 1, 1)) * chartWidth;
    const yScale = (d) => chartHeight - (d / maxDist) * chartHeight;

    const points = data.map((d, i) => ({
      ...d,
      x: xScale(i),
      y: yScale(d.distance),
    }));

    return { xScale, yScale, maxDistance: maxDist, points };
  }, [data, chartWidth, chartHeight]);

  // Generate path for the line
  const linePath = useMemo(() => {
    if (points.length === 0) return '';
    return points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
  }, [points]);

  // Generate area path (for gradient fill)
  const areaPath = useMemo(() => {
    if (points.length === 0) return '';
    const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
    return `${line} L ${chartWidth} ${chartHeight} L 0 ${chartHeight} Z`;
  }, [points, chartWidth, chartHeight]);

  // Calculate trend line (simple linear regression)
  const trendLine = useMemo(() => {
    if (!showTrendLine || points.length < 2) return null;

    const n = points.length;
    const sumX = points.reduce((sum, _, i) => sum + i, 0);
    const sumY = points.reduce((sum, p) => sum + p.y, 0);
    const sumXY = points.reduce((sum, p, i) => sum + i * p.y, 0);
    const sumXX = points.reduce((sum, _, i) => sum + i * i, 0);

    const slope = (n * sumXY - sumX * sumY) / (n * sumXX - sumX * sumX);
    const intercept = (sumY - slope * sumX) / n;

    return {
      start: { x: 0, y: intercept },
      end: { x: chartWidth, y: slope * (n - 1) + intercept },
    };
  }, [points, showTrendLine, chartWidth]);

  // Get zone color for a distance value
  const getZoneColor = (distance) => {
    const normalizedDist = distance / maxDistance;
    for (const zone of zones) {
      if (normalizedDist <= zone.max) return zone.color;
    }
    return zones[zones.length - 1].color;
  };

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={className}
    >
      <defs>
        {/* Gradient for area fill */}
        <linearGradient id="areaGradient" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#f83b3b" stopOpacity="0.3" />
          <stop offset="100%" stopColor="#f83b3b" stopOpacity="0" />
        </linearGradient>
        
        {/* Glow filter */}
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2" result="coloredBlur" />
          <feMerge>
            <feMergeNode in="coloredBlur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      <g transform={`translate(${padding.left}, ${padding.top})`}>
        {/* Zone backgrounds */}
        {showZones && zones.map((zone, i) => {
          const prevMax = i === 0 ? 0 : zones[i - 1].max;
          const y1 = chartHeight - (zone.max * chartHeight);
          const y2 = chartHeight - (prevMax * chartHeight);
          const zoneHeight = y2 - y1;

          return (
            <rect
              key={zone.name}
              x={0}
              y={y1}
              width={chartWidth}
              height={zoneHeight}
              fill={zone.color}
              fillOpacity={0.05}
            />
          );
        })}

        {/* Grid lines */}
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const y = chartHeight - ratio * chartHeight;
          return (
            <g key={ratio}>
              <line
                x1={0}
                y1={y}
                x2={chartWidth}
                y2={y}
                stroke="currentColor"
                strokeWidth="1"
                strokeDasharray="2 4"
                className="text-carbon-800"
              />
              <text
                x={-8}
                y={y + 4}
                textAnchor="end"
                className="fill-carbon-500 text-xs"
              >
                {(ratio * maxDistance).toFixed(1)}
              </text>
            </g>
          );
        })}

        {/* Area fill */}
        {points.length > 0 && (
          <path
            d={areaPath}
            fill="url(#areaGradient)"
          />
        )}

        {/* Main line */}
        {points.length > 0 && (
          <path
            d={linePath}
            fill="none"
            stroke="#f83b3b"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            filter="url(#glow)"
          />
        )}

        {/* Trend line */}
        {trendLine && (
          <line
            x1={trendLine.start.x}
            y1={trendLine.start.y}
            x2={trendLine.end.x}
            y2={trendLine.end.y}
            stroke="#00b4f0"
            strokeWidth="1"
            strokeDasharray="4 4"
            opacity={0.7}
          />
        )}

        {/* Data points */}
        {points.map((point, i) => (
          <g key={i}>
            {/* Point glow */}
            <circle
              cx={point.x}
              cy={point.y}
              r="6"
              fill={getZoneColor(point.distance)}
              fillOpacity="0.3"
            />
            {/* Point */}
            <circle
              cx={point.x}
              cy={point.y}
              r="4"
              fill={getZoneColor(point.distance)}
              className={interactive ? 'cursor-pointer hover:r-6 transition-all' : ''}
            />
            {/* Tooltip (shown on hover if interactive) */}
            {interactive && (
              <title>
                Rep {point.repIndex}: Distance {point.distance.toFixed(3)} ({point.zone})
              </title>
            )}
          </g>
        ))}

        {/* X-axis labels */}
        {data.length > 0 && (
          <>
            <text
              x={0}
              y={chartHeight + 20}
              className="fill-carbon-500 text-xs"
            >
              Rep 1
            </text>
            <text
              x={chartWidth}
              y={chartHeight + 20}
              textAnchor="end"
              className="fill-carbon-500 text-xs"
            >
              Rep {data.length}
            </text>
          </>
        )}

        {/* Axis labels */}
        <text
          x={chartWidth / 2}
          y={chartHeight + 35}
          textAnchor="middle"
          className="fill-carbon-400 text-xs font-medium"
        >
          Repetition
        </text>
        <text
          x={-chartHeight / 2}
          y={-35}
          textAnchor="middle"
          transform="rotate(-90)"
          className="fill-carbon-400 text-xs font-medium"
        >
          Distance from Baseline
        </text>
      </g>
    </svg>
  );
}

/**
 * MiniDistanceGraph - Compact sparkline version
 */
export function MiniDistanceGraph({
  data = [],
  width = 100,
  height = 40,
  className = '',
}) {
  const path = useMemo(() => {
    if (data.length === 0) return '';

    const maxDist = Math.max(...data.map(d => d.distance), 0.1);
    const xScale = (i) => (i / Math.max(data.length - 1, 1)) * width;
    const yScale = (d) => height - (d / maxDist) * height;

    return data.map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.distance)}`).join(' ');
  }, [data, width, height]);

  return (
    <svg width={width} height={height} className={className}>
      <path
        d={path}
        fill="none"
        stroke="#f83b3b"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
