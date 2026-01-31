import { useMemo } from 'react';

/**
 * CameraGuidance - Setup quality feedback and repositioning hints
 * Helps users position their camera optimally before and during workout
 */

// Quality thresholds
const QUALITY_THRESHOLDS = {
  excellent: 90,
  good: 75,
  acceptable: 60,
  poor: 40,
};

// Issue icons
const ISSUE_ICONS = {
  occlusion: '👁️',
  angle: '🔄',
  distance: '↔️',
  lighting: '💡',
  motion_blur: '🌀',
};

function QualityBar({ score, label, compact = false }) {
  const getColor = () => {
    if (score >= QUALITY_THRESHOLDS.excellent) return 'bg-pulse-500';
    if (score >= QUALITY_THRESHOLDS.good) return 'bg-pulse-400';
    if (score >= QUALITY_THRESHOLDS.acceptable) return 'bg-flare-400';
    return 'bg-fizi-400';
  };

  if (compact) {
    return (
      <div className="flex items-center gap-2">
        <span className="text-xs text-carbon-400 w-16">{label}</span>
        <div className="flex-1 h-1.5 bg-carbon-800 rounded-full overflow-hidden">
          <div 
            className={`h-full ${getColor()} transition-all duration-300`}
            style={{ width: `${score}%` }}
          />
        </div>
        <span className="text-xs text-carbon-300 w-8 text-right">{score}%</span>
      </div>
    );
  }

  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span className="text-carbon-300">{label}</span>
        <span className="text-white font-mono">{score}%</span>
      </div>
      <div className="h-2 bg-carbon-800 rounded-full overflow-hidden">
        <div 
          className={`h-full ${getColor()} transition-all duration-300`}
          style={{ width: `${score}%` }}
        />
      </div>
    </div>
  );
}

function IssueCard({ issue }) {
  const severityColors = {
    low: 'border-carbon-600 bg-carbon-800/50',
    medium: 'border-flare-500/50 bg-flare-500/10',
    high: 'border-fizi-500/50 bg-fizi-500/10',
  };

  const textColors = {
    low: 'text-carbon-300',
    medium: 'text-flare-300',
    high: 'text-fizi-300',
  };

  return (
    <div className={`p-3 rounded-lg border ${severityColors[issue.severity]}`}>
      <div className="flex items-start gap-2">
        <span className="text-lg">{ISSUE_ICONS[issue.type]}</span>
        <div className="flex-1">
          <p className={`text-sm font-medium ${textColors[issue.severity]}`}>
            {issue.suggestion}
          </p>
          {issue.affectedJoints.length > 0 && (
            <p className="text-xs text-carbon-500 mt-1">
              Affects: {issue.affectedJoints.join(', ')}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export default function CameraGuidance({ 
  cameraQuality, 
  mode = 'setup', // 'setup' | 'compact' | 'minimal'
  className = '' 
}) {
  // Overall status assessment
  const status = useMemo(() => {
    if (!cameraQuality) return { level: 'unknown', message: 'Initializing camera...' };
    
    const score = cameraQuality.overallScore;
    if (score >= QUALITY_THRESHOLDS.excellent) {
      return { level: 'excellent', message: 'Excellent tracking quality', color: 'text-pulse-400' };
    }
    if (score >= QUALITY_THRESHOLDS.good) {
      return { level: 'good', message: 'Good tracking quality', color: 'text-pulse-300' };
    }
    if (score >= QUALITY_THRESHOLDS.acceptable) {
      return { level: 'acceptable', message: 'Tracking may be limited', color: 'text-flare-400' };
    }
    if (score >= QUALITY_THRESHOLDS.poor) {
      return { level: 'poor', message: 'Poor tracking - reposition', color: 'text-fizi-400' };
    }
    return { level: 'critical', message: 'Cannot track safely', color: 'text-fizi-300' };
  }, [cameraQuality]);

  // Minimal mode - just a dot indicator
  if (mode === 'minimal') {
    if (!cameraQuality || cameraQuality.overallScore >= QUALITY_THRESHOLDS.excellent) {
      return null; // No indicator when tracking is excellent
    }

    const dotColor = cameraQuality.overallScore >= QUALITY_THRESHOLDS.acceptable 
      ? 'bg-flare-400' 
      : 'bg-fizi-400';

    return (
      <div 
        className={`absolute top-4 right-4 w-3 h-3 rounded-full ${dotColor} animate-pulse ${className}`}
        title={status.message}
      />
    );
  }

  // Compact mode - small bar for during workout
  if (mode === 'compact') {
    return (
      <div className={`flex items-center gap-3 ${className}`}>
        <span className="text-carbon-400 text-sm">📷</span>
        <div className="w-24 h-2 bg-carbon-800 rounded-full overflow-hidden">
          <div 
            className={`h-full transition-all duration-300 ${
              status.level === 'excellent' || status.level === 'good' 
                ? 'bg-pulse-500' 
                : status.level === 'acceptable' 
                  ? 'bg-flare-400' 
                  : 'bg-fizi-400'
            }`}
            style={{ width: `${cameraQuality?.overallScore || 0}%` }}
          />
        </div>
        <span className="text-carbon-300 text-sm font-mono">
          {cameraQuality?.overallScore || 0}%
        </span>
      </div>
    );
  }

  // Full setup mode
  return (
    <div className={`bg-carbon-900/80 backdrop-blur-md rounded-xl border border-carbon-800 p-6 ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-white flex items-center gap-2">
          📷 Camera Setup
        </h3>
        <span className={`text-sm font-medium ${status.color}`}>
          {status.message}
        </span>
      </div>

      {/* Overall Score */}
      <div className="mb-6">
        <div className="flex items-end justify-between mb-2">
          <span className="text-carbon-400 text-sm">Overall Quality</span>
          <span className="text-3xl font-bold text-white font-mono">
            {cameraQuality?.overallScore || 0}%
          </span>
        </div>
        <div className="h-3 bg-carbon-800 rounded-full overflow-hidden">
          <div 
            className={`h-full transition-all duration-500 ${
              status.level === 'excellent' || status.level === 'good' 
                ? 'bg-gradient-to-r from-pulse-500 to-pulse-400' 
                : status.level === 'acceptable' 
                  ? 'bg-gradient-to-r from-flare-500 to-flare-400' 
                  : 'bg-gradient-to-r from-fizi-500 to-fizi-400'
            }`}
            style={{ width: `${cameraQuality?.overallScore || 0}%` }}
          />
        </div>
      </div>

      {/* Sub-scores */}
      {cameraQuality && (
        <div className="space-y-3 mb-6">
          <QualityBar score={cameraQuality.visibilityScore} label="Visibility" compact />
          <QualityBar score={cameraQuality.angleScore} label="Angle" compact />
          <QualityBar score={cameraQuality.distanceScore} label="Distance" compact />
          <QualityBar score={cameraQuality.lightingScore} label="Lighting" compact />
        </div>
      )}

      {/* Issues */}
      {cameraQuality?.issues && cameraQuality.issues.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-sm font-medium text-carbon-400 mb-2">Issues to Address</h4>
          {cameraQuality.issues.map((issue, index) => (
            <IssueCard key={index} issue={issue} />
          ))}
        </div>
      )}

      {/* Reposition Hint */}
      {cameraQuality?.repositionHint && (
        <div className="mt-4 p-4 bg-volt-500/10 border border-volt-500/30 rounded-lg">
          <p className="text-volt-300 text-sm flex items-center gap-2">
            <span>💡</span>
            {cameraQuality.repositionHint}
          </p>
        </div>
      )}

      {/* Ready indicator */}
      {cameraQuality?.isAcceptable && (
        <div className="mt-4 p-3 bg-pulse-500/10 border border-pulse-500/30 rounded-lg text-center">
          <p className="text-pulse-300 font-medium">✓ Ready to begin workout</p>
        </div>
      )}
    </div>
  );
}
