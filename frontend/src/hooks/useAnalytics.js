// FIZI Analytics Hooks
// React hooks for progress trends, capability deltas, and anomaly detection

import { useState, useEffect, useMemo, useCallback } from 'react';
import { useAuthState } from 'react-firebase-hooks/auth';
import { auth } from '../config/firebase';
import firestoreService from '../services/firestoreService';

// ============================================================================
// ANALYTICS UTILITIES
// ============================================================================

/**
 * Calculate linear regression slope
 * @param {number[]} values 
 * @returns {number} Slope
 */
function calculateSlope(values) {
  if (values.length < 2) return 0;
  
  const n = values.length;
  const sumX = (n * (n - 1)) / 2;
  const sumY = values.reduce((a, b) => a + b, 0);
  const sumXY = values.reduce((sum, y, x) => sum + x * y, 0);
  const sumX2 = (n * (n - 1) * (2 * n - 1)) / 6;
  
  return (n * sumXY - sumX * sumY) / (n * sumX2 - sumX * sumX);
}

/**
 * Calculate standard deviation
 * @param {number[]} values 
 * @returns {number}
 */
function calculateStdDev(values) {
  if (values.length < 2) return 0;
  
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const squaredDiffs = values.map(v => Math.pow(v - mean, 2));
  const variance = squaredDiffs.reduce((a, b) => a + b, 0) / values.length;
  
  return Math.sqrt(variance);
}

/**
 * Detect anomalies using z-score
 * @param {number[]} values 
 * @param {number} threshold - Z-score threshold (default 2.5)
 * @returns {number[]} Indices of anomalies
 */
function detectAnomalies(values, threshold = 2.5) {
  if (values.length < 5) return [];
  
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const stdDev = calculateStdDev(values);
  
  if (stdDev === 0) return [];
  
  return values
    .map((v, i) => ({ value: v, index: i, zScore: Math.abs((v - mean) / stdDev) }))
    .filter(item => item.zScore > threshold)
    .map(item => item.index);
}

/**
 * Calculate Pearson correlation coefficient
 * @param {number[]} x 
 * @param {number[]} y 
 * @returns {number}
 */
function calculateCorrelation(x, y) {
  if (x.length !== y.length || x.length < 3) return 0;
  
  const n = x.length;
  const sumX = x.reduce((a, b) => a + b, 0);
  const sumY = y.reduce((a, b) => a + b, 0);
  const sumXY = x.reduce((sum, xi, i) => sum + xi * y[i], 0);
  const sumX2 = x.reduce((sum, xi) => sum + xi * xi, 0);
  const sumY2 = y.reduce((sum, yi) => sum + yi * yi, 0);
  
  const numerator = n * sumXY - sumX * sumY;
  const denominator = Math.sqrt((n * sumX2 - sumX * sumX) * (n * sumY2 - sumY * sumY));
  
  return denominator === 0 ? 0 : numerator / denominator;
}

// ============================================================================
// useProgressTrends - Long-term progress analysis
// ============================================================================

/**
 * Hook for analyzing progress trends over time
 * @param {Object} options
 * @param {number} options.weeks - Number of weeks to analyze (default: 8)
 * @param {string} options.exerciseId - Filter by exercise
 * @returns {Object} Trend analysis results
 */
export function useProgressTrends(options = {}) {
  const { weeks = 8, exerciseId = null } = options;
  
  const [user] = useAuthState(auth);
  const [sessions, setSessions] = useState([]);
  const [capabilities, setCapabilities] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Load historical data
  useEffect(() => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    const loadData = async () => {
      setIsLoading(true);
      try {
        const startDate = new Date();
        startDate.setDate(startDate.getDate() - weeks * 7);
        
        const [sessionsData, capabilitiesData] = await Promise.all([
          firestoreService.getSessionsInRange(user.uid, startDate, new Date()),
          firestoreService.getCapabilities(user.uid)
        ]);
        
        // Filter by exercise if specified
        const filtered = exerciseId
          ? sessionsData.filter(s => s.exerciseId === exerciseId)
          : sessionsData;
        
        setSessions(filtered);
        setCapabilities(capabilitiesData);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadData();
  }, [user, weeks, exerciseId]);

  // Calculate trends
  const trends = useMemo(() => {
    if (sessions.length < 2) {
      return {
        qualityTrend: 'insufficient_data',
        volumeTrend: 'insufficient_data',
        consistencyTrend: 'insufficient_data',
        overallDirection: 'unknown'
      };
    }

    // Quality trend
    const qualityValues = sessions
      .filter(s => s.repSummary?.averageQuality > 0)
      .map(s => s.repSummary.averageQuality);
    const qualitySlope = calculateSlope(qualityValues);

    // Volume trend (reps per session)
    const volumeValues = sessions
      .filter(s => s.repSummary?.totalReps > 0)
      .map(s => s.repSummary.totalReps);
    const volumeSlope = calculateSlope(volumeValues);

    // Consistency (std dev of quality)
    const qualityStdDev = calculateStdDev(qualityValues);
    const consistencyScore = Math.max(0, 100 - qualityStdDev * 2);

    // Determine trend direction
    const getTrendLabel = (slope) => {
      if (slope > 1) return 'improving';
      if (slope < -1) return 'declining';
      return 'stable';
    };

    const qualityTrend = getTrendLabel(qualitySlope);
    const volumeTrend = getTrendLabel(volumeSlope);

    // Overall direction
    let overallDirection = 'stable';
    if (qualitySlope > 0.5 && volumeSlope >= 0) overallDirection = 'improving';
    else if (qualitySlope < -0.5 || volumeSlope < -2) overallDirection = 'declining';

    return {
      qualityTrend,
      qualitySlope: Math.round(qualitySlope * 100) / 100,
      volumeTrend,
      volumeSlope: Math.round(volumeSlope * 100) / 100,
      consistencyScore: Math.round(consistencyScore),
      overallDirection,
      dataPoints: sessions.length
    };
  }, [sessions]);

  // Weekly breakdown
  const weeklyBreakdown = useMemo(() => {
    const breakdown = {};
    
    sessions.forEach(session => {
      const date = session.startedAt?.toDate?.() || new Date(session.startedAt);
      const weekStart = new Date(date);
      weekStart.setDate(date.getDate() - date.getDay());
      const weekKey = weekStart.toISOString().split('T')[0];
      
      if (!breakdown[weekKey]) {
        breakdown[weekKey] = {
          sessions: 0,
          totalReps: 0,
          totalQuality: 0,
          avgQuality: 0
        };
      }
      
      breakdown[weekKey].sessions += 1;
      breakdown[weekKey].totalReps += session.repSummary?.totalReps || 0;
      breakdown[weekKey].totalQuality += session.repSummary?.averageQuality || 0;
    });

    // Calculate averages
    Object.keys(breakdown).forEach(week => {
      breakdown[week].avgQuality = breakdown[week].sessions > 0
        ? Math.round(breakdown[week].totalQuality / breakdown[week].sessions)
        : 0;
    });

    return breakdown;
  }, [sessions]);

  return {
    trends,
    weeklyBreakdown,
    sessionCount: sessions.length,
    capabilities,
    isLoading,
    error
  };
}

// ============================================================================
// useCapabilityDeltas - Track capability changes
// ============================================================================

/**
 * Hook for tracking capability improvements/declines
 * @returns {Object} Capability delta analysis
 */
export function useCapabilityDeltas() {
  const [user] = useAuthState(auth);
  const [capabilities, setCapabilities] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    const loadCapabilities = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getCapabilities(user.uid);
        setCapabilities(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadCapabilities();
  }, [user]);

  // Analyze deltas
  const analysis = useMemo(() => {
    if (!capabilities) return null;

    const capabilityNames = ['mobility', 'control', 'power', 'symmetry', 'endurance', 'tempo'];
    const deltas = {};
    const improvements = [];
    const declines = [];
    
    capabilityNames.forEach(name => {
      const cap = capabilities[name];
      if (!cap) return;
      
      const history = cap.history || [];
      const weekDelta = history.length >= 2
        ? history[history.length - 1].value - history[history.length - 2].value
        : 0;
      const monthDelta = history.length >= 4
        ? history[history.length - 1].value - history[history.length - 4].value
        : 0;
      
      deltas[name] = {
        current: cap.current,
        baseline: cap.baseline,
        fromBaseline: cap.current - cap.baseline,
        weekDelta,
        monthDelta,
        trend: cap.trend,
        percentile: cap.percentile
      };
      
      if (weekDelta > 2) improvements.push({ name, delta: weekDelta });
      if (weekDelta < -2) declines.push({ name, delta: weekDelta });
    });

    // Find strongest and weakest
    const sorted = capabilityNames
      .filter(name => deltas[name])
      .sort((a, b) => deltas[b].current - deltas[a].current);

    return {
      deltas,
      improvements: improvements.sort((a, b) => b.delta - a.delta),
      declines: declines.sort((a, b) => a.delta - b.delta),
      strongest: sorted[0] || null,
      weakest: sorted[sorted.length - 1] || null,
      overallTrend: improvements.length > declines.length ? 'improving' :
                    declines.length > improvements.length ? 'declining' : 'stable'
    };
  }, [capabilities]);

  return {
    capabilities,
    analysis,
    isLoading,
    error
  };
}

// ============================================================================
// useFatigueCorrelation - Fatigue vs volume analysis
// ============================================================================

/**
 * Hook for analyzing fatigue patterns correlated with volume
 * @param {Object} options
 * @param {number} options.sessionCount - Number of sessions to analyze
 * @returns {Object} Fatigue correlation analysis
 */
export function useFatigueCorrelation(options = {}) {
  const { sessionCount = 20 } = options;
  
  const [user] = useAuthState(auth);
  const [sessions, setSessions] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    const loadSessions = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getRecentSessions(user.uid, sessionCount);
        setSessions(data.filter(s => s.fatigueCurve?.samples?.length > 0));
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadSessions();
  }, [user, sessionCount]);

  // Correlation analysis
  const analysis = useMemo(() => {
    if (sessions.length < 5) {
      return {
        correlation: null,
        insight: 'Insufficient data for fatigue analysis',
        recommendation: null
      };
    }

    // Extract data points
    const volumes = sessions.map(s => s.repSummary?.totalReps || 0);
    const peakFatigues = sessions.map(s => s.fatigueCurve?.peakFatigue || 0);
    const qualities = sessions.map(s => s.repSummary?.averageQuality || 0);

    // Calculate correlations
    const volumeFatigueCorr = calculateCorrelation(volumes, peakFatigues);
    const fatigueQualityCorr = calculateCorrelation(peakFatigues, qualities);

    // Find optimal volume (where quality starts declining significantly)
    let optimalVolume = null;
    const sortedByVolume = sessions
      .map(s => ({
        volume: s.repSummary?.totalReps || 0,
        quality: s.repSummary?.averageQuality || 0,
        fatigue: s.fatigueCurve?.peakFatigue || 0
      }))
      .sort((a, b) => a.volume - b.volume);

    // Find inflection point
    for (let i = 1; i < sortedByVolume.length - 1; i++) {
      const prev = sortedByVolume[i - 1];
      const curr = sortedByVolume[i];
      const next = sortedByVolume[i + 1];
      
      if (curr.quality < prev.quality - 5 && next.quality < curr.quality - 2) {
        optimalVolume = prev.volume;
        break;
      }
    }

    // Generate insight
    let insight = '';
    let recommendation = '';

    if (volumeFatigueCorr > 0.7) {
      insight = 'Strong correlation between volume and fatigue. Consider distributing workouts.';
      recommendation = optimalVolume
        ? `Optimal volume appears to be around ${optimalVolume} reps per session.`
        : 'Track more sessions to determine optimal volume.';
    } else if (volumeFatigueCorr > 0.4) {
      insight = 'Moderate fatigue buildup with volume. Good fatigue management.';
      recommendation = 'Maintain current workout structure.';
    } else {
      insight = 'Low correlation suggests good recovery between sets.';
      recommendation = 'Consider increasing volume if goals allow.';
    }

    if (fatigueQualityCorr < -0.5) {
      insight += ' Form degrades significantly when fatigued.';
      recommendation += ' End sets before fatigue exceeds 0.6.';
    }

    return {
      volumeFatigueCorrelation: Math.round(volumeFatigueCorr * 100) / 100,
      fatigueQualityCorrelation: Math.round(fatigueQualityCorr * 100) / 100,
      optimalVolume,
      averagePeakFatigue: Math.round((peakFatigues.reduce((a, b) => a + b, 0) / peakFatigues.length) * 100) / 100,
      insight,
      recommendation,
      dataPoints: sessions.length
    };
  }, [sessions]);

  return {
    analysis,
    sessions,
    isLoading,
    error
  };
}

// ============================================================================
// useAnomalyDetection - Detect suspicious/invalid workouts
// ============================================================================

/**
 * @typedef {Object} AnomalyFlags
 * @property {boolean} impossibleTiming - Reps too fast to be real
 * @property {boolean} perfectConsistency - Suspiciously consistent (possible replay)
 * @property {boolean} physicsViolation - Biomechanically impossible movements
 * @property {boolean} suddenImprovement - Unrealistic skill jump
 * @property {boolean} frameDrops - Camera issues during key moments
 */

/**
 * Hook for detecting potential workout fraud/anomalies
 * @param {string} sessionId - Session to analyze (null for recent sessions)
 * @returns {Object} Anomaly detection results
 */
export function useAnomalyDetection(sessionId = null) {
  const [user] = useAuthState(auth);
  const [anomalies, setAnomalies] = useState([]);
  const [sessionAnalysis, setSessionAnalysis] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    const analyzeAnomalies = async () => {
      setIsLoading(true);
      try {
        if (sessionId) {
          // Analyze specific session
          const session = await firestoreService.getSession(user.uid, sessionId);
          const reps = await firestoreService.getSessionReps(user.uid, sessionId);
          
          const analysis = analyzeSessionForAnomalies(session, reps);
          setSessionAnalysis(analysis);
        } else {
          // Check recent sessions
          const sessions = await firestoreService.getRecentSessions(user.uid, 10);
          
          const allAnomalies = [];
          for (const session of sessions) {
            if (session.outlierAnalysis?.suspicionScore > 0.3) {
              allAnomalies.push({
                sessionId: session.sessionId,
                date: session.startedAt,
                score: session.outlierAnalysis.suspicionScore,
                flags: session.outlierAnalysis.flags
              });
            }
          }
          
          setAnomalies(allAnomalies);
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    analyzeAnomalies();
  }, [user, sessionId]);

  return {
    anomalies,
    sessionAnalysis,
    hasSuspiciousActivity: anomalies.length > 0 || (sessionAnalysis?.suspicionScore > 0.5),
    isLoading,
    error
  };
}

/**
 * Analyze a single session for anomalies
 * @param {Object} session 
 * @param {Object[]} reps 
 * @returns {Object} Analysis results
 */
function analyzeSessionForAnomalies(session, reps) {
  const flags = [];
  let suspicionScore = 0;

  if (!reps || reps.length === 0) {
    return { suspicionScore: 0, flags: [], details: {} };
  }

  // 1. Check for impossibly fast reps
  const durations = reps.map(r => r.duration);
  const avgDuration = durations.reduce((a, b) => a + b, 0) / durations.length;
  
  if (avgDuration < 500) { // Less than 500ms average
    flags.push('impossibleTiming');
    suspicionScore += 0.4;
  }

  // 2. Check for suspicious consistency (std dev too low)
  const qualities = reps.map(r => r.quality?.overall || 0);
  const qualityStdDev = calculateStdDev(qualities);
  
  if (qualityStdDev < 1 && qualities.length > 10) { // Perfectly consistent
    flags.push('perfectConsistency');
    suspicionScore += 0.3;
  }

  // 3. Check validation markers
  const validationIssues = reps.filter(r => {
    const markers = r.validationMarkers || {};
    return markers.continuityScore < 0.7 ||
           markers.physicsScore < 0.7 ||
           markers.isOutlier;
  });

  if (validationIssues.length > reps.length * 0.3) {
    flags.push('physicsViolation');
    suspicionScore += 0.25;
  }

  // 4. Check for outlier patterns
  const distanceAnomalies = detectAnomalies(
    reps.map(r => r.distanceToBaseline || 0),
    2.0
  );

  if (distanceAnomalies.length > reps.length * 0.2) {
    flags.push('outlierPattern');
    suspicionScore += 0.15;
  }

  // 5. Camera quality drops during high-quality reps (suspicious)
  const highQualityReps = reps.filter(r => r.quality?.overall > 90);
  const avgCameraQualityHigh = highQualityReps.length > 0
    ? highQualityReps.reduce((sum, r) => sum + (r.cameraQuality || 100), 0) / highQualityReps.length
    : 100;

  if (avgCameraQualityHigh < 60 && highQualityReps.length > 5) {
    flags.push('frameDrops');
    suspicionScore += 0.2;
  }

  return {
    suspicionScore: Math.min(1, suspicionScore),
    flags,
    details: {
      avgDuration,
      qualityStdDev,
      validationIssueCount: validationIssues.length,
      outlierCount: distanceAnomalies.length,
      avgCameraQuality: avgCameraQualityHigh
    },
    recommendation: suspicionScore > 0.5
      ? 'This session has suspicious patterns and may not count toward progress.'
      : suspicionScore > 0.3
        ? 'Some unusual patterns detected. Session flagged for review.'
        : 'Session appears valid.'
  };
}

// ============================================================================
// useExerciseComparison - Compare performance across exercises
// ============================================================================

/**
 * Hook for comparing user performance across different exercises
 * @returns {Object} Exercise comparison data
 */
export function useExerciseComparison() {
  const [user] = useAuthState(auth);
  const [comparison, setComparison] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setIsLoading(false);
      return;
    }

    const loadComparison = async () => {
      setIsLoading(true);
      try {
        // Get last 30 days of sessions
        const startDate = new Date();
        startDate.setDate(startDate.getDate() - 30);
        
        const sessions = await firestoreService.getSessionsInRange(
          user.uid,
          startDate,
          new Date()
        );

        // Group by exercise
        const byExercise = {};
        
        sessions.forEach(session => {
          const exerciseId = session.exerciseId;
          if (!byExercise[exerciseId]) {
            byExercise[exerciseId] = {
              sessionCount: 0,
              totalReps: 0,
              totalDuration: 0,
              qualities: [],
              fatigueValues: []
            };
          }
          
          byExercise[exerciseId].sessionCount += 1;
          byExercise[exerciseId].totalReps += session.repSummary?.totalReps || 0;
          byExercise[exerciseId].totalDuration += session.duration || 0;
          byExercise[exerciseId].qualities.push(session.repSummary?.averageQuality || 0);
          byExercise[exerciseId].fatigueValues.push(session.fatigueCurve?.peakFatigue || 0);
        });

        // Calculate aggregates
        Object.keys(byExercise).forEach(exerciseId => {
          const data = byExercise[exerciseId];
          data.avgQuality = data.qualities.length > 0
            ? Math.round(data.qualities.reduce((a, b) => a + b, 0) / data.qualities.length)
            : 0;
          data.avgFatigue = data.fatigueValues.length > 0
            ? Math.round((data.fatigueValues.reduce((a, b) => a + b, 0) / data.fatigueValues.length) * 100) / 100
            : 0;
          data.qualityTrend = calculateSlope(data.qualities);
        });

        // Find best and worst exercises
        const exerciseList = Object.entries(byExercise)
          .filter(([_, data]) => data.sessionCount >= 2)
          .sort((a, b) => b[1].avgQuality - a[1].avgQuality);

        setComparison({
          byExercise,
          best: exerciseList[0]?.[0] || null,
          worst: exerciseList[exerciseList.length - 1]?.[0] || null,
          mostPracticed: Object.entries(byExercise)
            .sort((a, b) => b[1].sessionCount - a[1].sessionCount)[0]?.[0] || null,
          totalExercises: Object.keys(byExercise).length
        });

      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadComparison();
  }, [user]);

  return {
    comparison,
    isLoading,
    error
  };
}

// ============================================================================
// useRecommendations - AI-generated recommendations
// ============================================================================

/**
 * Hook for generating workout recommendations based on analytics
 * @returns {Object} Recommendations
 */
export function useRecommendations() {
  const { trends } = useProgressTrends({ weeks: 4 });
  const { analysis: capabilityAnalysis } = useCapabilityDeltas();
  const { analysis: fatigueAnalysis } = useFatigueCorrelation({ sessionCount: 10 });
  
  const recommendations = useMemo(() => {
    const recs = [];

    // Based on trends
    if (trends?.overallDirection === 'declining') {
      recs.push({
        type: 'warning',
        title: 'Performance Decline Detected',
        description: 'Your recent sessions show declining quality. Consider taking a rest day or reducing volume.',
        priority: 'high'
      });
    }

    if (trends?.consistencyScore < 50) {
      recs.push({
        type: 'suggestion',
        title: 'Improve Consistency',
        description: 'Your form varies significantly between sessions. Focus on controlled movements.',
        priority: 'medium'
      });
    }

    // Based on capabilities
    if (capabilityAnalysis?.weakest) {
      const weakest = capabilityAnalysis.weakest;
      const delta = capabilityAnalysis.deltas[weakest];
      
      if (delta && delta.current < 50) {
        recs.push({
          type: 'focus',
          title: `Focus on ${weakest.charAt(0).toUpperCase() + weakest.slice(1)}`,
          description: `Your ${weakest} score is ${delta.current}. Consider exercises that target this area.`,
          priority: 'medium'
        });
      }
    }

    // Based on fatigue
    if (fatigueAnalysis?.averagePeakFatigue > 0.7) {
      recs.push({
        type: 'warning',
        title: 'High Fatigue Levels',
        description: 'You frequently reach high fatigue. Consider shorter sets with more rest.',
        priority: 'high'
      });
    }

    if (fatigueAnalysis?.optimalVolume) {
      recs.push({
        type: 'optimization',
        title: 'Volume Optimization',
        description: `Your form is best when keeping sessions under ${fatigueAnalysis.optimalVolume} reps.`,
        priority: 'low'
      });
    }

    // Encouragement
    if (capabilityAnalysis?.improvements?.length > 0) {
      const improved = capabilityAnalysis.improvements[0];
      recs.push({
        type: 'achievement',
        title: `${improved.name.charAt(0).toUpperCase() + improved.name.slice(1)} Improving!`,
        description: `Your ${improved.name} improved by ${Math.round(improved.delta)} points this week.`,
        priority: 'low'
      });
    }

    return recs.sort((a, b) => {
      const priorityOrder = { high: 0, medium: 1, low: 2 };
      return priorityOrder[a.priority] - priorityOrder[b.priority];
    });
  }, [trends, capabilityAnalysis, fatigueAnalysis]);

  return {
    recommendations,
    hasHighPriority: recommendations.some(r => r.priority === 'high')
  };
}

export default {
  useProgressTrends,
  useCapabilityDeltas,
  useFatigueCorrelation,
  useAnomalyDetection,
  useExerciseComparison,
  useRecommendations
};
