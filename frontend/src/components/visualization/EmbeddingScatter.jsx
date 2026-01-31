import { useMemo } from 'react';

/**
 * EmbeddingScatter - 2D visualization of embedding space
 * Shows rep embeddings projected to 2D with clustering
 */
export default function EmbeddingScatter({
  points = [], // Array of { x, y, repIndex, zone, label? }
  centroid = null, // { x, y }
  clusterBoundaries = [], // Array of polygon arrays
  width = 400,
  height = 400,
  showCentroid = true,
  showLabels = false,
  interactive = true,
  selectedIndex = null,
  onPointClick = null,
  className = '',
}) {
  const padding = 30;
  const chartSize = Math.min(width, height) - padding * 2;

  // Zone colors
  const zoneColors = {
    optimal: '#22c55e',
    good: '#86efac',
    moderate: '#f59e0b',
    deviation: '#fbbf24',
    outlier: '#f83b3b',
  };

  // Calculate scale to fit all points
  const { scaledPoints, scaledCentroid, scale } = useMemo(() => {
    if (points.length === 0) {
      return { scaledPoints: [], scaledCentroid: null, scale: 1 };
    }

    const allX = points.map(p => p.x);
    const allY = points.map(p => p.y);
    
    if (centroid) {
      allX.push(centroid.x);
      allY.push(centroid.y);
    }

    const minX = Math.min(...allX);
    const maxX = Math.max(...allX);
    const minY = Math.min(...allY);
    const maxY = Math.max(...allY);

    const rangeX = maxX - minX || 1;
    const rangeY = maxY - minY || 1;
    const maxRange = Math.max(rangeX, rangeY);

    const scaleVal = chartSize / maxRange;
    const offsetX = (chartSize - rangeX * scaleVal) / 2;
    const offsetY = (chartSize - rangeY * scaleVal) / 2;

    const transform = (p) => ({
      ...p,
      x: (p.x - minX) * scaleVal + offsetX + padding,
      y: (p.y - minY) * scaleVal + offsetY + padding,
    });

    return {
      scaledPoints: points.map(transform),
      scaledCentroid: centroid ? transform(centroid) : null,
      scale: scaleVal,
    };
  }, [points, centroid, chartSize, padding]);

  // Transform cluster boundaries
  const scaledBoundaries = useMemo(() => {
    if (clusterBoundaries.length === 0 || points.length === 0) return [];
    
    // Use same transform as points
    const allX = points.map(p => p.x);
    const allY = points.map(p => p.y);
    const minX = Math.min(...allX);
    const minY = Math.min(...allY);

    return clusterBoundaries.map(boundary => 
      boundary.map(p => ({
        x: (p.x - minX) * scale + (chartSize - (Math.max(...allX) - minX) * scale) / 2 + padding,
        y: (p.y - minY) * scale + (chartSize - (Math.max(...allY) - minY) * scale) / 2 + padding,
      }))
    );
  }, [clusterBoundaries, points, scale, chartSize, padding]);

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={className}
    >
      <defs>
        {/* Glow filter for points */}
        <filter id="pointGlow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="3" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>

        {/* Centroid glow */}
        <radialGradient id="centroidGlow">
          <stop offset="0%" stopColor="#00b4f0" stopOpacity="0.6" />
          <stop offset="100%" stopColor="#00b4f0" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Background grid */}
      <g className="text-carbon-900">
        {Array.from({ length: 11 }).map((_, i) => {
          const pos = padding + (chartSize / 10) * i;
          return (
            <g key={i}>
              <line
                x1={pos}
                y1={padding}
                x2={pos}
                y2={padding + chartSize}
                stroke="currentColor"
                strokeWidth="1"
                opacity={i === 5 ? 0.3 : 0.1}
              />
              <line
                x1={padding}
                y1={pos}
                x2={padding + chartSize}
                y2={pos}
                stroke="currentColor"
                strokeWidth="1"
                opacity={i === 5 ? 0.3 : 0.1}
              />
            </g>
          );
        })}
      </g>

      {/* Cluster boundaries */}
      {scaledBoundaries.map((boundary, i) => (
        <path
          key={`boundary-${i}`}
          d={boundary.map((p, j) => `${j === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ') + ' Z'}
          fill="rgba(248, 59, 59, 0.05)"
          stroke="#f83b3b"
          strokeWidth="1"
          strokeDasharray="4 4"
          opacity={0.5}
        />
      ))}

      {/* Centroid */}
      {showCentroid && scaledCentroid && (
        <g>
          {/* Glow effect */}
          <circle
            cx={scaledCentroid.x}
            cy={scaledCentroid.y}
            r="25"
            fill="url(#centroidGlow)"
          />
          {/* Cross marker */}
          <line
            x1={scaledCentroid.x - 10}
            y1={scaledCentroid.y}
            x2={scaledCentroid.x + 10}
            y2={scaledCentroid.y}
            stroke="#00b4f0"
            strokeWidth="2"
          />
          <line
            x1={scaledCentroid.x}
            y1={scaledCentroid.y - 10}
            x2={scaledCentroid.x}
            y2={scaledCentroid.y + 10}
            stroke="#00b4f0"
            strokeWidth="2"
          />
          {/* Label */}
          <text
            x={scaledCentroid.x}
            y={scaledCentroid.y - 15}
            textAnchor="middle"
            className="fill-volt-400 text-xs font-medium"
          >
            Baseline
          </text>
        </g>
      )}

      {/* Connection lines from points to centroid */}
      {showCentroid && scaledCentroid && scaledPoints.map((point, i) => (
        <line
          key={`connection-${i}`}
          x1={point.x}
          y1={point.y}
          x2={scaledCentroid.x}
          y2={scaledCentroid.y}
          stroke={zoneColors[point.zone] || zoneColors.moderate}
          strokeWidth="1"
          opacity={0.2}
        />
      ))}

      {/* Data points */}
      {scaledPoints.map((point, i) => {
        const isSelected = selectedIndex === point.repIndex;
        const color = zoneColors[point.zone] || zoneColors.moderate;

        return (
          <g
            key={i}
            className={interactive ? 'cursor-pointer' : ''}
            onClick={() => interactive && onPointClick?.(point)}
          >
            {/* Glow */}
            <circle
              cx={point.x}
              cy={point.y}
              r={isSelected ? 12 : 8}
              fill={color}
              fillOpacity={isSelected ? 0.4 : 0.2}
            />
            {/* Point */}
            <circle
              cx={point.x}
              cy={point.y}
              r={isSelected ? 6 : 4}
              fill={color}
              stroke={isSelected ? 'white' : 'none'}
              strokeWidth={isSelected ? 2 : 0}
              filter={isSelected ? 'url(#pointGlow)' : 'none'}
            />
            {/* Label */}
            {(showLabels || isSelected) && (
              <text
                x={point.x}
                y={point.y - 10}
                textAnchor="middle"
                className="fill-carbon-300 text-xs"
              >
                {point.label || `Rep ${point.repIndex}`}
              </text>
            )}
            {/* Tooltip */}
            {interactive && (
              <title>
                Rep {point.repIndex} - {point.zone}
              </title>
            )}
          </g>
        );
      })}

      {/* Legend */}
      <g transform={`translate(${width - 100}, ${height - 90})`}>
        <text x="0" y="0" className="fill-carbon-400 text-xs font-medium">Zone</text>
        {Object.entries(zoneColors).map(([zone, color], i) => (
          <g key={zone} transform={`translate(0, ${12 + i * 14})`}>
            <circle cx="6" cy="0" r="4" fill={color} />
            <text x="16" y="4" className="fill-carbon-400 text-xs capitalize">
              {zone}
            </text>
          </g>
        ))}
      </g>
    </svg>
  );
}
