// FIZI ML-UI Interface Contracts
// JavaScript with JSDoc type definitions for communication between UI and ML backend

// ============================================================================
// CORE EMBEDDING STRUCTURE (128 dimensions)
// ============================================================================

/**
 * @typedef {Object} EmbeddingComponents
 * @property {number[]} rom - [0:24] Range of motion (24 joints)
 * @property {number[]} tempo - [24:36] Temporal rhythm (12 dims)
 * @property {number[]} velocity - [36:60] Peak velocities (24 joints)
 * @property {number[]} symmetry - [60:84] Left-right symmetry (24 joints)
 * @property {number[]} control - [84:108] Jerk/smoothness (24 joints)
 * @property {number[]} global - [108:128] Session-level features (20 dims)
 */

/**
 * @typedef {Object} PerformanceEmbedding
 * @property {number[]} vector - Full 128-dimensional embedding vector
 * @property {EmbeddingComponents} components - Named slices for interpretability
 * @property {number} timestamp
 * @property {number} repIndex
 */

// ============================================================================
// POSE & SKELETON DATA
// ============================================================================

/**
 * @typedef {Object} PoseLandmark
 * @property {number} x - Normalized [0, 1]
 * @property {number} y - Normalized [0, 1]
 * @property {number} z - Depth estimate
 * @property {number} visibility - Confidence [0, 1]
 */

/**
 * @typedef {Object} PoseFrame
 * @property {PoseLandmark[]} landmarks - 33 MediaPipe landmarks
 * @property {number} timestamp
 * @property {number} frameIndex
 */

/**
 * @typedef {Object} SkeletonRenderData
 * @property {PoseLandmark[]} landmarks
 * @property {Array<[number, number]>} connections - Joint index pairs
 * @property {string[]} jointColors - Per-joint color based on quality
 * @property {number[]} highlighted - Joints needing attention
 * @property {number} visibility - Overall pose visibility
 */

// ============================================================================
// REP & PHASE DETECTION
// ============================================================================

/**
 * Movement phase during exercise
 * @typedef {'eccentric' | 'concentric' | 'isometric' | 'transition'} MovementPhase
 */

/** @type {readonly string[]} */
export const MOVEMENT_PHASES = Object.freeze(['eccentric', 'concentric', 'isometric', 'transition']);

/**
 * @typedef {Object} PhaseSegment
 * @property {MovementPhase} phase
 * @property {number} startFrame
 * @property {number} endFrame
 * @property {number} startTime
 * @property {number} endTime
 * @property {number} duration
 */

/**
 * @typedef {Object} RepQuality
 * @property {number} overall - 0-100
 * @property {number} rom
 * @property {number} tempo
 * @property {number} control
 * @property {number} symmetry
 */

/**
 * @typedef {Object} RepDetection
 * @property {number} repIndex
 * @property {number} startFrame
 * @property {number} endFrame
 * @property {number} duration
 * @property {PhaseSegment[]} phases
 * @property {PerformanceEmbedding} embedding
 * @property {RepQuality} quality
 */

// ============================================================================
// REAL-TIME METRICS (WebSocket messages)
// ============================================================================

/**
 * Performance zone classification
 * @typedef {'optimal' | 'good' | 'moderate' | 'deviation' | 'outlier'} PerformanceZone
 */

/** @type {readonly string[]} */
export const PERFORMANCE_ZONES = Object.freeze(['optimal', 'good', 'moderate', 'deviation', 'outlier']);

/**
 * Fatigue classification levels
 * @typedef {'fresh' | 'warming' | 'working' | 'fatiguing' | 'exhausted'} FatigueClassification
 */

/** @type {readonly string[]} */
export const FATIGUE_CLASSIFICATIONS = Object.freeze(['fresh', 'warming', 'working', 'fatiguing', 'exhausted']);

/**
 * Correction direction for posture hints
 * @typedef {'left' | 'right' | 'up' | 'down' | 'forward' | 'back'} CorrectionDirection
 */

/**
 * @typedef {Object} PostureHint
 * @property {number} jointIndex
 * @property {string} jointName
 * @property {string} message
 * @property {'info' | 'warning' | 'critical'} severity
 * @property {CorrectionDirection} correction
 */

/**
 * @typedef {Object} LiveMetrics
 * @property {MovementPhase} phase - Current movement state
 * @property {number} repCount
 * @property {number} timeInPhase
 * @property {number} fatigueIndex - 0-1, higher = more fatigued
 * @property {FatigueClassification} fatigueClassification
 * @property {number} distanceToBaseline - Performance vs baseline
 * @property {PerformanceZone} zone
 * @property {PostureHint[]} postureHints - Real-time feedback
 */

// ============================================================================
// BASELINE & CAPABILITY
// ============================================================================

/**
 * @typedef {Object} ClusterInfo
 * @property {number} numClusters
 * @property {number} silhouetteScore
 * @property {number[]} clusterSizes
 * @property {number[]} labels
 */

/**
 * @typedef {Object} BaselineState
 * @property {boolean} hasBaseline
 * @property {number[] | null} centroid - 128-dim mean embedding
 * @property {number} repCount
 * @property {string} lastUpdated
 * @property {ClusterInfo | null} clusterInfo
 */

/**
 * Capability trend direction
 * @typedef {'improving' | 'stable' | 'declining'} TrendDirection
 */

/**
 * @typedef {Object} CapabilityScore
 * @property {number} current - 0-100
 * @property {number} baseline
 * @property {TrendDirection} trend
 * @property {number} percentile - vs population
 */

/**
 * @typedef {Object} CapabilityProfile
 * @property {CapabilityScore} mobility
 * @property {CapabilityScore} control
 * @property {CapabilityScore} power
 * @property {CapabilityScore} symmetry
 * @property {CapabilityScore} endurance
 * @property {CapabilityScore} tempo
 */

// ============================================================================
// DRIFT & IMPROVEMENT TRACKING
// ============================================================================

/**
 * Drift pattern classification
 * @typedef {'STABLE' | 'IMPROVING' | 'FATIGUING' | 'INCONSISTENT' | 'WARMUP' | 'BREAKDOWN'} DriftPattern
 */

/** @type {readonly string[]} */
export const DRIFT_PATTERNS = Object.freeze(['STABLE', 'IMPROVING', 'FATIGUING', 'INCONSISTENT', 'WARMUP', 'BREAKDOWN']);

/**
 * @typedef {Object} DriftAnalysis
 * @property {DriftPattern} pattern
 * @property {number} confidence
 * @property {number} trendSlope
 * @property {number[]} changePoints - Rep indices where drift occurred
 * @property {string} description
 */

/**
 * @typedef {Object} ImprovementMetrics
 * @property {number} shortTermGain - Session-to-session
 * @property {number} longTermTrend - Multi-week
 * @property {number} consistency
 * @property {boolean} plateauRisk
 */

// ============================================================================
// SESSION DATA STRUCTURES
// ============================================================================

/**
 * @typedef {Object} SessionConfig
 * @property {string} exerciseType
 * @property {number | null} targetReps
 * @property {number | null} targetSets
 * @property {number} restBetweenSets
 * @property {boolean} enableAudio
 * @property {boolean} enableHaptic
 */

/**
 * @typedef {Object} SessionState
 * @property {string} id
 * @property {string} startTime
 * @property {string | null} endTime
 * @property {boolean} isActive
 * @property {string} exerciseType
 * @property {RepDetection[]} reps - Accumulated data
 * @property {PerformanceEmbedding[]} embeddings
 * @property {number} currentRep - Real-time tracking
 * @property {number} currentSet
 * @property {LiveMetrics | null} liveMetrics
 */

/**
 * Coaching insight type
 * @typedef {'strength' | 'weakness' | 'observation' | 'milestone'} InsightType
 */

/**
 * @typedef {Object} CoachingInsight
 * @property {InsightType} type
 * @property {string} title
 * @property {string} description
 * @property {string} [metric]
 * @property {number} [value]
 */

/**
 * @typedef {Object} SessionSummary
 * @property {string} id
 * @property {string} date
 * @property {string} exerciseType
 * @property {number} duration
 * @property {number} totalReps - Rep statistics
 * @property {number} completedSets
 * @property {number} averageQuality - Performance analysis
 * @property {DriftAnalysis} driftAnalysis
 * @property {number} outlierCount
 * @property {number[]} outlierIndices
 * @property {Partial<CapabilityProfile>} capabilityDeltas - Capability impact
 * @property {CoachingInsight[]} insights - Coaching
 * @property {string[]} recommendations
 */

// ============================================================================
// VISUALIZATION DATA STRUCTURES
// ============================================================================

/**
 * @typedef {Object} ProjectedPoint
 * @property {number} x
 * @property {number} y
 * @property {number} repIndex
 * @property {PerformanceZone} zone
 */

/**
 * @typedef {Object} EmbeddingVisualization
 * @property {ProjectedPoint[]} projectedPoints - 2D projection for scatter plot
 * @property {{x: number, y: number}} centroid
 * @property {Array<Array<{x: number, y: number}>>} clusterBoundaries
 */

/**
 * @typedef {Object} TrajectoryData
 * @property {number[]} repIndices
 * @property {number[]} distances
 * @property {PerformanceZone[]} zones
 * @property {Array<{x: number, y: number}>} trendLine
 */

/**
 * @typedef {Object} FatigueCurve
 * @property {number[]} repIndices
 * @property {number[]} fatigueValues
 * @property {Array<{rep: number, label: string}>} phaseMarkers
 * @property {number} warningThreshold
 * @property {number} criticalThreshold
 */

/**
 * @typedef {Object} CapabilityRadar
 * @property {string[]} axes - ['Mobility', 'Control', 'Power', 'Symmetry', 'Endurance', 'Tempo']
 * @property {number[]} current
 * @property {number[]} baseline
 * @property {number[]} population50th
 */

// ============================================================================
// WEBSOCKET MESSAGE TYPES
// ============================================================================

/**
 * WebSocket message type
 * @typedef {'POSE_FRAME' | 'REP_DETECTED' | 'METRICS_UPDATE' | 'PHASE_CHANGE' | 'POSTURE_ALERT' | 'SESSION_START' | 'SESSION_END' | 'BASELINE_UPDATE' | 'ERROR'} WebSocketMessageType
 */

/** @type {readonly string[]} */
export const WS_MESSAGE_TYPES = Object.freeze([
  'POSE_FRAME',
  'REP_DETECTED',
  'METRICS_UPDATE',
  'PHASE_CHANGE',
  'POSTURE_ALERT',
  'SESSION_START',
  'SESSION_END',
  'BASELINE_UPDATE',
  'ERROR'
]);

/**
 * @template T
 * @typedef {Object} WebSocketMessage
 * @property {WebSocketMessageType} type
 * @property {T} payload
 * @property {number} timestamp
 * @property {string} sessionId
 */

/**
 * @typedef {Object} PoseFramePayload
 * @property {PoseFrame} frame
 * @property {SkeletonRenderData} skeleton
 */

/**
 * @typedef {Object} RepDetectedPayload
 * @property {RepDetection} rep
 * @property {number} sessionTotal
 */

/**
 * @typedef {Object} MetricsUpdatePayload
 * @property {LiveMetrics} metrics
 */

/**
 * @typedef {Object} PhaseChangePayload
 * @property {MovementPhase} previousPhase
 * @property {MovementPhase} newPhase
 * @property {number} timestamp
 */

/**
 * @typedef {Object} PostureAlertPayload
 * @property {PostureHint[]} hints
 * @property {'immediate' | 'ongoing' | 'historical'} urgency
 */

// ============================================================================
// PERIPHERAL & DEVICE TYPES
// ============================================================================

/**
 * Device type
 * @typedef {'camera' | 'vr_headset' | 'ar_device' | 'imu' | 'heart_rate' | 'emg'} DeviceType
 */

/** @type {readonly string[]} */
export const DEVICE_TYPES = Object.freeze(['camera', 'vr_headset', 'ar_device', 'imu', 'heart_rate', 'emg']);

/**
 * Device connection status
 * @typedef {'connected' | 'connecting' | 'disconnected' | 'error'} DeviceStatus
 */

/**
 * @typedef {Object} ConnectedDevice
 * @property {string} id
 * @property {DeviceType} type
 * @property {string} name
 * @property {DeviceStatus} status
 * @property {number | null} batteryLevel
 * @property {number} latencyMs
 * @property {number} lastSeen
 */

/**
 * @typedef {Object} ControllerPose
 * @property {number[]} position
 * @property {number[]} rotation
 */

/**
 * @typedef {Object} VRState
 * @property {boolean} isImmersive
 * @property {{position: number[], rotation: number[]} | null} headsetPose
 * @property {{left: ControllerPose | null, right: ControllerPose | null}} controllers
 */

/**
 * @typedef {Object} WearableData
 * @property {string} deviceId
 * @property {{accelerometer: number[], gyroscope: number[]}} [imuData]
 * @property {number} [heartRate]
 * @property {number[]} [emgSignals]
 */

// ============================================================================
// API REQUEST/RESPONSE TYPES
// ============================================================================

/**
 * @typedef {Object} StartSessionRequest
 * @property {string} exerciseType
 * @property {SessionConfig} config
 */

/**
 * @typedef {Object} StartSessionResponse
 * @property {string} sessionId
 * @property {string} websocketUrl
 */

/**
 * @typedef {Object} GetSessionSummaryRequest
 * @property {string} sessionId
 */

/**
 * @typedef {Object} GetCapabilityProfileResponse
 * @property {CapabilityProfile} profile
 * @property {Array<{date: string, profile: CapabilityProfile}>} history
 */

/**
 * @typedef {Object} UpdateBaselineRequest
 * @property {PerformanceEmbedding[]} embeddings
 */

/**
 * @typedef {Object} UpdateBaselineResponse
 * @property {boolean} success
 * @property {BaselineState} newBaseline
 */

// ============================================================================
// AR COACHING LAYER TYPES
// ============================================================================

/**
 * @typedef {Object} Vector3
 * @property {number} x
 * @property {number} y
 * @property {number} z
 */

/**
 * @typedef {Object} GhostFrame
 * @property {number} timestamp
 * @property {MovementPhase} phase
 * @property {PoseLandmark[]} landmarks - 33 MediaPipe landmarks for ideal pose
 * @property {number} confidence - 0-1, baseline match quality
 */

/**
 * Ghost overlay source type
 * @typedef {'baseline' | 'best_rep' | 'coach_demo'} GhostSource
 */

/**
 * @typedef {Object} GhostOverlayData
 * @property {boolean} enabled
 * @property {GhostFrame | null} currentFrame
 * @property {number} opacityMultiplier - 0-1, based on form score (lower when form is good)
 * @property {number} temporalOffset - ms, positive = ghost leads current pose
 * @property {GhostSource} source
 */

/**
 * Deviation type for correction vectors
 * @typedef {'angle' | 'position' | 'trajectory'} DeviationType
 */

/**
 * Correction direction (extended)
 * @typedef {'left' | 'right' | 'up' | 'down' | 'forward' | 'back' | 'rotate_cw' | 'rotate_ccw'} ExtendedCorrectionDirection
 */

/**
 * @typedef {Object} DeviationVector
 * @property {number} jointIndex - MediaPipe landmark index
 * @property {string} jointName - Human-readable name
 * @property {Vector3} currentPosition - Where joint currently is
 * @property {Vector3} targetPosition - Where joint should be
 * @property {number} deviationMagnitude - Degrees (angle) or cm (position)
 * @property {DeviationType} deviationType
 * @property {number} priority - 0-1, higher = show first
 * @property {'low' | 'medium' | 'high'} severity
 * @property {string} correctionText - "Push knees out", "Chest up"
 * @property {ExtendedCorrectionDirection} correctionDirection
 */

/**
 * Suppression reason for coaching
 * @typedef {'low_pose_confidence' | 'high_fatigue' | 'unstable_posture' | 'transition_phase' | 'insufficient_baseline' | 'high_velocity' | 'occlusion' | 'user_disabled'} SuppressionReason
 */

/** @type {readonly string[]} */
export const SUPPRESSION_REASONS = Object.freeze([
  'low_pose_confidence',
  'high_fatigue',
  'unstable_posture',
  'transition_phase',
  'insufficient_baseline',
  'high_velocity',
  'occlusion',
  'user_disabled'
]);

/**
 * @typedef {Object} DeviationOverlayData
 * @property {boolean} enabled
 * @property {DeviationVector[]} vectors - Pre-sorted by priority
 * @property {number} maxVisible - Typically 2 to avoid overload
 * @property {SuppressionReason | null} suppressionReason
 * @property {number} updateRate - Hz, typically 10
 */

/**
 * Joint stress level (enum replacement)
 * @readonly
 * @enum {number}
 */
export const StressLevel = Object.freeze({
  NORMAL: 0,    // No indicator shown
  ELEVATED: 1,  // Yellow halo, no text
  HIGH: 2,      // Orange pulse, brief warning
  CRITICAL: 3   // Red strobe, audio alert, coaching paused
});

/**
 * Stress factor type
 * @typedef {'angle_limit' | 'velocity_spike' | 'asymmetry' | 'load_duration' | 'fatigue_accumulated'} StressFactor
 */

/** @type {readonly string[]} */
export const STRESS_FACTORS = Object.freeze([
  'angle_limit',
  'velocity_spike',
  'asymmetry',
  'load_duration',
  'fatigue_accumulated'
]);

/**
 * @typedef {Object} JointStress
 * @property {number} jointIndex
 * @property {string} jointName
 * @property {number} stressLevel - Use StressLevel enum values
 * @property {number} stressValue - 0-1 normalized
 * @property {StressFactor[]} stressFactors
 * @property {string | null} warningText
 * @property {'increasing' | 'stable' | 'decreasing'} trend
 */

/**
 * @typedef {Object} StressOverlayData
 * @property {boolean} enabled
 * @property {JointStress[]} joints
 * @property {number} globalStressIndex - 0-1, body-wide stress
 * @property {boolean} shouldPauseCoaching
 * @property {string[]} criticalJoints - Names of joints at critical level
 */

/**
 * Camera issue type
 * @typedef {'occlusion' | 'angle' | 'distance' | 'lighting' | 'motion_blur'} CameraIssueType
 */

/** @type {readonly string[]} */
export const CAMERA_ISSUE_TYPES = Object.freeze(['occlusion', 'angle', 'distance', 'lighting', 'motion_blur']);

/**
 * @typedef {Object} CameraIssue
 * @property {CameraIssueType} type
 * @property {'low' | 'medium' | 'high'} severity
 * @property {string[]} affectedJoints
 * @property {string} suggestion
 */

/**
 * @typedef {Object} BoundingBox
 * @property {number} x - Top-left X (normalized 0-1)
 * @property {number} y - Top-left Y (normalized 0-1)
 * @property {number} width - Width (normalized 0-1)
 * @property {number} height - Height (normalized 0-1)
 */

/**
 * @typedef {Object} CameraQuality
 * @property {number} overallScore - 0-100
 * @property {number} visibilityScore - 0-100, % of joints detected
 * @property {number} angleScore - 0-100, deviation from ideal
 * @property {number} distanceScore - 0-100, body coverage in frame
 * @property {number} lightingScore - 0-100, contrast analysis
 * @property {CameraIssue[]} issues
 * @property {string | null} repositionHint
 * @property {BoundingBox | null} idealZone - Where user should stand
 * @property {boolean} isAcceptable - Above minimum threshold
 */

/**
 * Safety level
 * @typedef {'normal' | 'caution' | 'warning' | 'critical'} SafetyLevel
 */

/** @type {readonly string[]} */
export const SAFETY_LEVELS = Object.freeze(['normal', 'caution', 'warning', 'critical']);

/**
 * Coaching intensity level
 * @typedef {'full' | 'reduced' | 'minimal' | 'safety_only'} CoachingIntensity
 */

/** @type {readonly string[]} */
export const COACHING_INTENSITIES = Object.freeze(['full', 'reduced', 'minimal', 'safety_only']);

/**
 * @typedef {Object} SafetyState
 * @property {boolean} suppressGhost - Per-layer suppression
 * @property {boolean} suppressVectors
 * @property {boolean} suppressStress - Note: Stress indicators rarely suppressed for safety
 * @property {SuppressionReason[]} suppressionReasons - Aggregated reasons
 * @property {SafetyLevel} safetyLevel - Overall safety assessment
 * @property {string | null} safetyMessage
 * @property {CoachingIntensity} coachingIntensity - Fatigue-aware coaching intensity
 */

/**
 * @typedef {Object} ARCoachingState
 * @property {GhostOverlayData} ghost
 * @property {DeviationOverlayData} deviations
 * @property {StressOverlayData} stress
 * @property {CameraQuality} camera
 * @property {SafetyState} safety
 * @property {number} timestamp - Timing metadata
 * @property {number} frameIndex
 * @property {number} latencyMs
 */

/**
 * @typedef {Object} ARCoachingPayload
 * @property {ARCoachingState} coaching
 * @property {LiveMetrics} liveMetrics
 */

// ============================================================================
// RUNTIME VALIDATORS
// ============================================================================

/**
 * Validates that a value is a valid MovementPhase
 * @param {*} value
 * @returns {boolean}
 */
export function isValidMovementPhase(value) {
  return MOVEMENT_PHASES.includes(value);
}

/**
 * Validates that a value is a valid PerformanceZone
 * @param {*} value
 * @returns {boolean}
 */
export function isValidPerformanceZone(value) {
  return PERFORMANCE_ZONES.includes(value);
}

/**
 * Validates that a value is a valid DriftPattern
 * @param {*} value
 * @returns {boolean}
 */
export function isValidDriftPattern(value) {
  return DRIFT_PATTERNS.includes(value);
}

/**
 * Validates that a value is a valid StressLevel
 * @param {*} value
 * @returns {boolean}
 */
export function isValidStressLevel(value) {
  return Object.values(StressLevel).includes(value);
}

/**
 * Validates a PoseLandmark object
 * @param {*} obj
 * @returns {boolean}
 */
export function isValidPoseLandmark(obj) {
  return (
    obj !== null &&
    typeof obj === 'object' &&
    typeof obj.x === 'number' &&
    typeof obj.y === 'number' &&
    typeof obj.z === 'number' &&
    typeof obj.visibility === 'number' &&
    obj.x >= 0 && obj.x <= 1 &&
    obj.y >= 0 && obj.y <= 1 &&
    obj.visibility >= 0 && obj.visibility <= 1
  );
}

/**
 * Validates an embedding vector (128 dimensions)
 * @param {*} vector
 * @returns {boolean}
 */
export function isValidEmbeddingVector(vector) {
  return (
    Array.isArray(vector) &&
    vector.length === 128 &&
    vector.every(v => typeof v === 'number' && !isNaN(v))
  );
}

/**
 * Validates a WebSocket message structure
 * @param {*} msg
 * @returns {boolean}
 */
export function isValidWebSocketMessage(msg) {
  return (
    msg !== null &&
    typeof msg === 'object' &&
    WS_MESSAGE_TYPES.includes(msg.type) &&
    typeof msg.timestamp === 'number' &&
    typeof msg.sessionId === 'string'
  );
}

/**
 * Creates a default LiveMetrics object
 * @returns {LiveMetrics}
 */
export function createDefaultLiveMetrics() {
  return {
    phase: 'isometric',
    repCount: 0,
    timeInPhase: 0,
    fatigueIndex: 0,
    fatigueClassification: 'fresh',
    distanceToBaseline: 0,
    zone: 'optimal',
    postureHints: []
  };
}

/**
 * Creates a default SafetyState object
 * @returns {SafetyState}
 */
export function createDefaultSafetyState() {
  return {
    suppressGhost: false,
    suppressVectors: false,
    suppressStress: false,
    suppressionReasons: [],
    safetyLevel: 'normal',
    safetyMessage: null,
    coachingIntensity: 'full'
  };
}

/**
 * Creates a default CameraQuality object
 * @returns {CameraQuality}
 */
export function createDefaultCameraQuality() {
  return {
    overallScore: 0,
    visibilityScore: 0,
    angleScore: 0,
    distanceScore: 0,
    lightingScore: 0,
    issues: [],
    repositionHint: null,
    idealZone: null,
    isAcceptable: false
  };
}
