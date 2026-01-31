/**
 * Card - Futuristic card component with glassmorphism effect
 */
export function Card({ 
  children, 
  className = '', 
  glow = false,
  glowColor = 'red',
  padding = 'md',
  ...props 
}) {
  const paddingStyles = {
    none: '',
    sm: 'p-3',
    md: 'p-5',
    lg: 'p-6',
  };

  const glowStyles = {
    red: 'shadow-glow-red',
    blue: 'shadow-glow-blue',
    green: 'shadow-glow-green',
  };

  return (
    <div
      className={`
        bg-carbon-900/50 backdrop-blur-sm
        border border-carbon-800
        rounded-xl
        ${paddingStyles[padding]}
        ${glow ? glowStyles[glowColor] : ''}
        ${className}
      `}
      {...props}
    >
      {children}
    </div>
  );
}

/**
 * GlassCard - More transparent glassmorphism variant
 */
export function GlassCard({ children, className = '', ...props }) {
  return (
    <div
      className={`
        bg-white/5 backdrop-blur-md
        border border-white/10
        rounded-xl p-5
        ${className}
      `}
      {...props}
    >
      {children}
    </div>
  );
}

/**
 * StatCard - Card for displaying a single statistic
 */
export function StatCard({ 
  label, 
  value, 
  unit = '', 
  trend = null, // 'up' | 'down' | null
  trendValue = '',
  icon = null,
  color = 'default',
  className = '',
}) {
  const colorStyles = {
    default: 'text-white',
    red: 'text-fizi-400',
    blue: 'text-volt-400',
    green: 'text-pulse-400',
    yellow: 'text-flare-400',
  };

  const trendColors = {
    up: 'text-pulse-400',
    down: 'text-fizi-400',
  };

  return (
    <Card className={className}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-carbon-400 font-medium">{label}</p>
          <div className="mt-1 flex items-baseline gap-1">
            <span className={`text-2xl font-display font-bold ${colorStyles[color]}`}>
              {value}
            </span>
            {unit && (
              <span className="text-sm text-carbon-500">{unit}</span>
            )}
          </div>
          {trend && trendValue && (
            <div className={`mt-1 flex items-center gap-1 text-sm ${trendColors[trend]}`}>
              <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d={trend === 'up' ? 'M5 10l7-7m0 0l7 7m-7-7v18' : 'M19 14l-7 7m0 0l-7-7m7 7V3'}
                />
              </svg>
              <span>{trendValue}</span>
            </div>
          )}
        </div>
        {icon && (
          <div className={`p-2 rounded-lg bg-carbon-800 ${colorStyles[color]}`}>
            {icon}
          </div>
        )}
      </div>
    </Card>
  );
}

export default Card;
