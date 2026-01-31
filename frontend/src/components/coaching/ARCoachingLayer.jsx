import { useMemo } from 'react';
import GhostOverlay from './GhostOverlay';
import DeviationVectors from './DeviationVectors';
import JointStressIndicators from './JointStressIndicators';
import CameraGuidance from './CameraGuidance';
import SafetyOverlay, { SafetySuppressor } from './SafetyOverlay';

/**
 * ARCoachingLayer - Integrated prescriptive coaching overlay
 * 
 * Combines all coaching components with proper Z-indexing:
 * - z-10: Video feed (external)
 * - z-20: Ghost skeleton
 * - z-30: Live skeleton (external)
 * - z-40: Deviation vectors
 * - z-50: Stress indicators
 * - z-60: Text overlays / toasts
 * - z-70: Camera guidance (setup only)
 * 
 * Safety suppression is handled automatically based on safetyState
 */

export default function ARCoachingLayer({
  // Coaching data from ML backend
  coachingState,       // ARCoachingState from WebSocket
  
  // Live pose data for positioning
  currentLandmarks,    // Current pose landmarks
  
  // Canvas dimensions
  canvasWidth,
  canvasHeight,
  
  // Display modes
  mode = 'workout',    // 'setup' | 'workout' | 'review'
  showCameraQuality = true,
  
  // Feature toggles
  enableGhost = true,
  enableVectors = true,
  enableStress = true,
  
  className = '',
}) {
  // Extract individual states from coaching data
  const {
    ghost,
    deviations,
    stress,
    camera,
    safety,
  } = coachingState || {};

  // Calculate form score from deviations (for ghost opacity)
  const formScore = useMemo(() => {
    if (!deviations?.vectors?.length) return 0.9; // Default good
    
    const avgDeviation = deviations.vectors.reduce(
      (sum, v) => sum + v.deviationMagnitude, 0
    ) / deviations.vectors.length;
    
    // Convert deviation to 0-1 score (higher = better)
    return Math.max(0, 1 - avgDeviation / 45); // 45° max deviation
  }, [deviations]);

  // Fatigue index for vignette effect
  const fatigueIndex = useMemo(() => {
    return stress?.globalStressIndex || 0;
  }, [stress]);

  // Setup mode - show camera guidance prominently
  if (mode === 'setup') {
    return (
      <div className={`absolute inset-0 pointer-events-none ${className}`}>
        {showCameraQuality && camera && (
          <div className="absolute inset-0 flex items-center justify-center pointer-events-auto">
            <CameraGuidance 
              cameraQuality={camera} 
              mode="setup"
              className="max-w-md"
            />
          </div>
        )}
      </div>
    );
  }

  // Workout mode - full coaching layer
  return (
    <div className={`absolute inset-0 pointer-events-none ${className}`}>
      {/* Safety overlay (vignette, warnings) */}
      <SafetyOverlay 
        safetyState={safety}
        fatigueIndex={fatigueIndex}
        showIntensityIndicator={true}
      />

      {/* Ghost skeleton - ideal form */}
      {enableGhost && (
        <SafetySuppressor safetyState={safety} layer="ghost">
          <GhostOverlay
            ghostData={ghost}
            canvasWidth={canvasWidth}
            canvasHeight={canvasHeight}
            formScore={formScore}
          />
        </SafetySuppressor>
      )}

      {/* Deviation vectors - correction arrows */}
      {enableVectors && (
        <SafetySuppressor safetyState={safety} layer="vectors">
          <DeviationVectors
            deviationData={deviations}
            canvasWidth={canvasWidth}
            canvasHeight={canvasHeight}
          />
        </SafetySuppressor>
      )}

      {/* Joint stress indicators - always shown for safety */}
      {enableStress && (
        <JointStressIndicators
          stressData={stress}
          landmarks={currentLandmarks}
          canvasWidth={canvasWidth}
          canvasHeight={canvasHeight}
        />
      )}

      {/* Compact camera quality during workout */}
      {showCameraQuality && camera && mode === 'workout' && (
        <div className="absolute top-4 right-4">
          <CameraGuidance 
            cameraQuality={camera} 
            mode={camera.overallScore < 70 ? 'compact' : 'minimal'}
          />
        </div>
      )}
    </div>
  );
}

/**
 * useCoachingCalculations - Hook for computing coaching data from ML metrics
 * Use this when you need to derive coaching state from raw ML data
 */
export function useCoachingCalculations(liveMetrics, baselineData, poseFrame) {
  return useMemo(() => {
    if (!liveMetrics || !poseFrame) {
      return {
        ghost: { enabled: false, currentFrame: null, opacityMultiplier: 0, temporalOffset: 0 },
        deviations: { enabled: false, vectors: [], maxVisible: 2, suppressionReason: null },
        stress: { enabled: false, joints: [], globalStressIndex: 0, shouldPauseCoaching: false },
        safety: { 
          suppressGhost: true, 
          suppressVectors: true, 
          suppressStress: false,
          suppressionReasons: ['insufficient_data'],
          safetyLevel: 'normal',
          coachingIntensity: 'minimal'
        },
      };
    }

    // Determine safety state
    const suppressionReasons = [];
    if (liveMetrics.poseConfidence && liveMetrics.poseConfidence < 0.7) {
      suppressionReasons.push('low_pose_confidence');
    }
    if (liveMetrics.fatigueIndex > 0.85) {
      suppressionReasons.push('high_fatigue');
    }
    if (liveMetrics.phase === 'transition') {
      suppressionReasons.push('transition_phase');
    }
    if (liveMetrics.repCount < 2) {
      suppressionReasons.push('insufficient_baseline');
    }

    // Calculate coaching intensity based on fatigue
    let coachingIntensity = 'full';
    if (liveMetrics.fatigueIndex > 0.85) coachingIntensity = 'safety_only';
    else if (liveMetrics.fatigueIndex > 0.7) coachingIntensity = 'minimal';
    else if (liveMetrics.fatigueIndex > 0.5) coachingIntensity = 'reduced';

    return {
      ghost: {
        enabled: suppressionReasons.length === 0 && baselineData?.hasBaseline,
        currentFrame: baselineData?.referenceFrame || null,
        opacityMultiplier: 0.4,
        temporalOffset: liveMetrics.phase === 'concentric' ? 75 : -50,
      },
      deviations: {
        enabled: suppressionReasons.length === 0,
        vectors: liveMetrics.postureHints?.map((hint, i) => ({
          jointIndex: hint.jointIndex,
          jointName: hint.jointName,
          currentPosition: poseFrame.landmarks[hint.jointIndex] || { x: 0, y: 0, z: 0 },
          targetPosition: { x: 0, y: 0, z: 0 }, // Would come from baseline
          deviationMagnitude: hint.severity === 'critical' ? 35 : hint.severity === 'warning' ? 20 : 10,
          deviationType: 'angle',
          priority: hint.severity === 'critical' ? 1 : 0.5,
          severity: hint.severity === 'critical' ? 'high' : hint.severity === 'warning' ? 'medium' : 'low',
          correctionText: hint.message,
          correctionDirection: hint.correction,
        })) || [],
        maxVisible: coachingIntensity === 'full' ? 2 : 1,
        suppressionReason: suppressionReasons[0] || null,
      },
      stress: {
        enabled: true, // Always enabled for safety
        joints: [], // Would come from ML analysis
        globalStressIndex: liveMetrics.fatigueIndex,
        shouldPauseCoaching: liveMetrics.fatigueIndex > 0.95,
        criticalJoints: [],
      },
      safety: {
        suppressGhost: suppressionReasons.length > 0,
        suppressVectors: suppressionReasons.includes('unstable_posture') || 
                        suppressionReasons.includes('high_fatigue') ||
                        suppressionReasons.includes('low_pose_confidence'),
        suppressStress: false,
        suppressionReasons,
        safetyLevel: suppressionReasons.includes('high_fatigue') ? 'warning' : 
                     suppressionReasons.length > 0 ? 'caution' : 'normal',
        safetyMessage: suppressionReasons.includes('high_fatigue') ? 'Consider taking a break' : null,
        coachingIntensity,
      },
    };
  }, [liveMetrics, baselineData, poseFrame]);
}
