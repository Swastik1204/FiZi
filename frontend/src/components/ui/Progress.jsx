/**
 * Progress indicators and meters for FIZI
 * Real-time visualization components
 */

/**
 * ProgressBar - Linear progress indicator
 */
export function ProgressBar({
  value,
  max = 100,
  color = 'red',
  size = 'md',
  showLabel = false,
  label = '',
  animated = false,
  className = '',
}) {
  const percentage = Math.min(100, Math.max(0, (value / max) * 100));

  const colorStyles = {
    red: 'bg-gradient-to-r from-fizi-600 to-fizi-400',
    blue: 'bg-gradient-to-r from-volt-600 to-volt-400',
    green: 'bg-gradient-to-r from-pulse-600 to-pulse-400',
    yellow: 'bg-gradient-to-r from-flare-600 to-flare-400',
    gradient: 'bg-gradient-to-r from-pulse-500 via-flare-500 to-fizi-500',
  };

  const sizeStyles = {
    sm: 'h-1',
    md: 'h-2',
    lg: 'h-3',
  };

  return (
    <div className={className}>
      {showLabel && (
        <div className="flex justify-between mb-1 text-sm">
          <span className="text-carbon-300">{label}</span>
          <span className="text-carbon-400">{Math.round(percentage)}%</span>
        </div>
      )}
      <div className={`bg-carbon-800 rounded-full overflow-hidden ${sizeStyles[size]}`}>
        <div
          className={`
            h-full rounded-full transition-all duration-300
            ${colorStyles[color]}
            ${animated ? 'animate-pulse' : ''}
          `}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

/**
 * CircularProgress - Circular progress/gauge
 */
export function CircularProgress({
  value,
  max = 100,
  size = 120,
  strokeWidth = 8,
  color = 'red',
  showValue = true,
  label = '',
  className = '',
}) {
  const percentage = Math.min(100, Math.max(0, (value / max) * 100));
  const radius = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;
  const strokeDashoffset = circumference - (percentage / 100) * circumference;

  const colorMap = {
    red: '#f83b3b',
    blue: '#00b4f0',
    green: '#22c55e',
    yellow: '#f59e0b',
  };

  return (
    <div className={`relative inline-flex items-center justify-center ${className}`}>
      <svg width={size} height={size} className="-rotate-90">
        {/* Background circle */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth={strokeWidth}
          className="text-carbon-800"
        />
        {/* Progress circle */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={colorMap[color]}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          className="transition-all duration-500"
          style={{
            filter: `drop-shadow(0 0 6px ${colorMap[color]}40)`,
          }}
        />
      </svg>
      {showValue && (
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-display font-bold text-white">
            {Math.round(value)}
          </span>
          {label && (
            <span className="text-xs text-carbon-400 mt-0.5">{label}</span>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * FatigueMeter - Special meter for fatigue visualization
 * Shows zones: Fresh (green) -> Working (yellow) -> Fatigued (red)
 */
export function FatigueMeter({
  value, // 0-1
  size = 'md',
  showLabel = true,
  className = '',
}) {
  const percentage = Math.min(100, Math.max(0, value * 100));
  
  // Determine zone
  let zone, zoneColor, zoneLabel;
  if (percentage < 20) {
    zone = 'fresh';
    zoneColor = 'from-pulse-500 to-pulse-400';
    zoneLabel = 'Fresh';
  } else if (percentage < 40) {
    zone = 'warming';
    zoneColor = 'from-pulse-400 to-flare-400';
    zoneLabel = 'Warming Up';
  } else if (percentage < 60) {
    zone = 'working';
    zoneColor = 'from-flare-500 to-flare-400';
    zoneLabel = 'Working';
  } else if (percentage < 80) {
    zone = 'fatiguing';
    zoneColor = 'from-flare-400 to-fizi-400';
    zoneLabel = 'Fatiguing';
  } else {
    zone = 'exhausted';
    zoneColor = 'from-fizi-600 to-fizi-400';
    zoneLabel = 'Exhausted';
  }

  const sizeStyles = {
    sm: 'h-2',
    md: 'h-3',
    lg: 'h-4',
  };

  return (
    <div className={className}>
      {showLabel && (
        <div className="flex justify-between mb-2">
          <span className="text-sm font-medium text-carbon-300">Fatigue</span>
          <span className={`text-sm font-medium ${
            zone === 'exhausted' || zone === 'fatiguing' ? 'text-fizi-400' :
            zone === 'working' || zone === 'warming' ? 'text-flare-400' :
            'text-pulse-400'
          }`}>
            {zoneLabel}
          </span>
        </div>
      )}
      <div className={`relative bg-carbon-800 rounded-full overflow-hidden ${sizeStyles[size]}`}>
        {/* Zone indicators */}
        <div className="absolute inset-0 flex">
          <div className="w-1/5 bg-pulse-900/30" />
          <div className="w-1/5 bg-pulse-800/20" />
          <div className="w-1/5 bg-flare-900/30" />
          <div className="w-1/5 bg-flare-800/20" />
          <div className="w-1/5 bg-fizi-900/30" />
        </div>
        {/* Progress fill */}
        <div
          className={`
            h-full rounded-full transition-all duration-300
            bg-gradient-to-r ${zoneColor}
          `}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

/**
 * ZoneIndicator - Shows current performance zone
 */
export function ZoneIndicator({ zone, size = 'md', className = '' }) {
  const zoneConfig = {
    optimal: { label: 'Optimal', color: 'bg-pulse-500', textColor: 'text-pulse-100', glow: 'shadow-glow-green' },
    good: { label: 'Good', color: 'bg-pulse-400', textColor: 'text-pulse-100', glow: '' },
    moderate: { label: 'Moderate', color: 'bg-flare-500', textColor: 'text-flare-100', glow: '' },
    deviation: { label: 'Deviation', color: 'bg-flare-400', textColor: 'text-flare-100', glow: '' },
    outlier: { label: 'Outlier', color: 'bg-fizi-500', textColor: 'text-fizi-100', glow: 'shadow-glow-red animate-pulse' },
  };

  const config = zoneConfig[zone] || zoneConfig.moderate;

  const sizeStyles = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-3 py-1 text-sm',
    lg: 'px-4 py-1.5 text-base',
  };

  return (
    <span
      className={`
        inline-flex items-center rounded-full font-semibold
        ${config.color} ${config.textColor} ${config.glow}
        ${sizeStyles[size]}
        ${className}
      `}
    >
      <span className="w-2 h-2 rounded-full bg-current mr-2 animate-pulse" />
      {config.label}
    </span>
  );
}

/**
 * PhaseIndicator - Shows current movement phase
 */
export function PhaseIndicator({ phase, className = '' }) {
  const phaseConfig = {
    idle: { label: 'Ready', color: 'bg-carbon-700', icon: '⏸' },
    eccentric: { label: 'Lowering', color: 'bg-volt-500', icon: '↓' },
    concentric: { label: 'Lifting', color: 'bg-fizi-500', icon: '↑' },
    isometric: { label: 'Hold', color: 'bg-flare-500', icon: '⏹' },
    transition: { label: 'Transition', color: 'bg-carbon-600', icon: '↔' },
  };

  const config = phaseConfig[phase] || phaseConfig.idle;

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      <div className={`w-12 h-12 rounded-xl ${config.color} flex items-center justify-center text-2xl`}>
        {config.icon}
      </div>
      <div>
        <p className="text-xs text-carbon-500 uppercase tracking-wide">Phase</p>
        <p className="text-lg font-display font-bold text-white">{config.label}</p>
      </div>
    </div>
  );
}

export default ProgressBar;
