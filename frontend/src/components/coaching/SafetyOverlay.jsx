import { useMemo } from 'react';

/**
 * SafetyOverlay - Visual feedback for safety state and coaching suppression
 * Implements fatigue-aware coaching intensity and safety warnings
 */

// Coaching intensity descriptions
const INTENSITY_CONFIG = {
  full: {
    label: 'Full Coaching',
    description: 'All guidance active',
    color: 'text-pulse-400',
    icon: '🎯',
  },
  reduced: {
    label: 'Reduced',
    description: 'Critical cues only',
    color: 'text-flare-400',
    icon: '⚡',
  },
  minimal: {
    label: 'Minimal',
    description: 'Warnings only',
    color: 'text-flare-500',
    icon: '⚠️',
  },
  safety_only: {
    label: 'Safety Mode',
    description: 'Protecting you',
    color: 'text-fizi-400',
    icon: '🛡️',
  },
};

// Safety level visual configs
const SAFETY_VISUALS = {
  normal: {
    bannerClass: '',
    showBanner: false,
    vignetteOpacity: 0,
  },
  caution: {
    bannerClass: 'bg-flare-500/20 border-flare-500/30 text-flare-300',
    showBanner: false,
    vignetteOpacity: 0,
  },
  warning: {
    bannerClass: 'bg-flare-500/30 border-flare-500/50 text-flare-200',
    showBanner: true,
    vignetteOpacity: 0.1,
  },
  critical: {
    bannerClass: 'bg-fizi-500/40 border-fizi-500/50 text-white',
    showBanner: true,
    vignetteOpacity: 0.25,
  },
};

// Human-readable suppression reasons
const SUPPRESSION_MESSAGES = {
  low_pose_confidence: 'Tracking limited',
  high_fatigue: 'High fatigue detected',
  unstable_posture: 'Stabilize your position',
  transition_phase: 'Transitioning...',
  insufficient_baseline: 'Building baseline',
  high_velocity: 'Moving too fast',
  occlusion: 'Body partially hidden',
  user_disabled: 'Coaching paused',
};

export default function SafetyOverlay({ 
  safetyState, 
  fatigueIndex = 0,
  showIntensityIndicator = true,
  className = '' 
}) {
  // Determine what to show based on safety state
  const visualConfig = useMemo(() => {
    if (!safetyState) return SAFETY_VISUALS.normal;
    return SAFETY_VISUALS[safetyState.safetyLevel] || SAFETY_VISUALS.normal;
  }, [safetyState]);

  const intensityConfig = useMemo(() => {
    if (!safetyState) return INTENSITY_CONFIG.full;
    return INTENSITY_CONFIG[safetyState.coachingIntensity] || INTENSITY_CONFIG.full;
  }, [safetyState]);

  // Primary suppression reason to display
  const primaryReason = useMemo(() => {
    if (!safetyState?.suppressionReasons?.length) return null;
    const reason = safetyState.suppressionReasons[0];
    return SUPPRESSION_MESSAGES[reason] || reason;
  }, [safetyState]);

  return (
    <>
      {/* Fatigue vignette effect */}
      {visualConfig.vignetteOpacity > 0 && (
        <div 
          className="absolute inset-0 pointer-events-none z-5"
          style={{
            background: `radial-gradient(ellipse at center, transparent 50%, rgba(239, 68, 68, ${visualConfig.vignetteOpacity}) 100%)`,
          }}
        />
      )}

      {/* Safety warning banner */}
      {visualConfig.showBanner && safetyState?.safetyMessage && (
        <div 
          className={`absolute top-4 left-1/2 -translate-x-1/2 px-4 py-2 rounded-lg border backdrop-blur-sm ${visualConfig.bannerClass} ${className}`}
          style={{ zIndex: 70 }}
        >
          <div className="flex items-center gap-2">
            <span className="animate-pulse">⚠️</span>
            <span className="font-medium text-sm">{safetyState.safetyMessage}</span>
          </div>
        </div>
      )}

      {/* Coaching intensity indicator */}
      {showIntensityIndicator && safetyState?.coachingIntensity !== 'full' && (
        <div 
          className="absolute bottom-4 left-4 flex items-center gap-2 px-3 py-1.5 bg-carbon-900/80 backdrop-blur-sm rounded-lg border border-carbon-700"
          style={{ zIndex: 60 }}
        >
          <span>{intensityConfig.icon}</span>
          <div>
            <p className={`text-xs font-medium ${intensityConfig.color}`}>
              {intensityConfig.label}
            </p>
            {primaryReason && (
              <p className="text-xs text-carbon-500">{primaryReason}</p>
            )}
          </div>
        </div>
      )}

      {/* Fatigue tunnel vision indicator (subtle) */}
      {fatigueIndex > 0.7 && (
        <div 
          className="absolute inset-0 pointer-events-none"
          style={{
            background: `radial-gradient(ellipse at center, transparent 60%, rgba(3, 7, 18, ${(fatigueIndex - 0.7) * 0.5}) 100%)`,
            zIndex: 4,
          }}
        />
      )}
    </>
  );
}

/**
 * SafetySuppressor - HOC/Wrapper to conditionally render children based on safety state
 */
export function SafetySuppressor({ 
  safetyState, 
  layer, // 'ghost' | 'vectors' | 'stress'
  children,
  fallback = null 
}) {
  const shouldSuppress = useMemo(() => {
    if (!safetyState) return false;
    
    switch (layer) {
      case 'ghost':
        return safetyState.suppressGhost;
      case 'vectors':
        return safetyState.suppressVectors;
      case 'stress':
        return safetyState.suppressStress;
      default:
        return false;
    }
  }, [safetyState, layer]);

  if (shouldSuppress) {
    return fallback;
  }

  return children;
}
