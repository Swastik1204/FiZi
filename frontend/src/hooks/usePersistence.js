// FIZI Persistence Hooks
// React hooks for session sync, offline tolerance, and crash recovery

import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthState } from 'react-firebase-hooks/auth';
import { auth } from '../config/firebase';
import firestoreService from '../services/firestoreService';

// ============================================================================
// useSessionPersistence - Main session sync hook
// ============================================================================

/**
 * Hook for managing session persistence with offline support
 * @param {Object} options
 * @param {number} options.batchSize - Number of reps to batch before writing (default: 5)
 * @param {number} options.syncInterval - Interval for periodic sync in ms (default: 30000)
 * @returns {Object} Session persistence controls and state
 */
export function useSessionPersistence(options = {}) {
  const { batchSize = 5, syncInterval = 30000 } = options;
  
  const [user] = useAuthState(auth);
  const [sessionId, setSessionId] = useState(null);
  const [isPersisting, setIsPersisting] = useState(false);
  const [lastSyncTime, setLastSyncTime] = useState(null);
  const [pendingReps, setPendingReps] = useState([]);
  const [error, setError] = useState(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  
  const syncIntervalRef = useRef(null);
  const pendingRepsRef = useRef([]);
  
  // Keep ref in sync with state
  useEffect(() => {
    pendingRepsRef.current = pendingReps;
  }, [pendingReps]);

  // Online/offline detection
  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      // Process offline queue when back online
      processOfflineQueue();
    };
    const handleOffline = () => setIsOnline(false);

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);

    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  // Process offline queue
  const processOfflineQueue = useCallback(async () => {
    if (!user) return;
    
    try {
      const result = await firestoreService.processOfflineQueue();
      if (result.success > 0) {
        console.log(`Processed ${result.success} offline operations`);
      }
      if (result.failed > 0) {
        console.warn(`Failed to process ${result.failed} offline operations`);
      }
    } catch (err) {
      console.error('Error processing offline queue:', err);
    }
  }, [user]);

  // Start a new session
  const startSession = useCallback(async (exerciseId, exerciseType = 'strength') => {
    if (!user) {
      setError('User not authenticated');
      return null;
    }

    setIsPersisting(true);
    setError(null);

    try {
      const newSessionId = await firestoreService.createSession(user.uid, {
        exerciseId,
        exerciseType
      });
      
      setSessionId(newSessionId);
      setLastSyncTime(Date.now());
      setPendingReps([]);
      
      return newSessionId;
    } catch (err) {
      setError(err.message);
      
      // Queue for offline processing
      if (!isOnline) {
        firestoreService.addToOfflineQueue({
          type: 'createSession',
          userId: user.uid,
          data: { exerciseId, exerciseType }
        });
      }
      
      return null;
    } finally {
      setIsPersisting(false);
    }
  }, [user, isOnline]);

  // Add a rep (batched)
  const addRep = useCallback(async (repData) => {
    if (!sessionId || !user) return;

    const newPendingReps = [...pendingRepsRef.current, repData];
    setPendingReps(newPendingReps);

    // Batch write when threshold reached
    if (newPendingReps.length >= batchSize) {
      await flushReps();
    }
  }, [sessionId, user, batchSize]);

  // Flush pending reps to Firestore
  const flushReps = useCallback(async () => {
    if (!sessionId || !user || pendingRepsRef.current.length === 0) return;

    const repsToFlush = [...pendingRepsRef.current];
    setPendingReps([]);

    try {
      await firestoreService.batchWriteReps(user.uid, sessionId, repsToFlush);
      setLastSyncTime(Date.now());
    } catch (err) {
      console.error('Error flushing reps:', err);
      
      // Add back to pending if online error
      if (isOnline) {
        setPendingReps(prev => [...prev, ...repsToFlush]);
      } else {
        // Queue for offline processing
        firestoreService.addToOfflineQueue({
          type: 'batchWriteReps',
          userId: user.uid,
          sessionId,
          data: repsToFlush
        });
      }
    }
  }, [sessionId, user, isOnline]);

  // Update session metadata
  const updateSessionData = useCallback(async (updates) => {
    if (!sessionId || !user) return;

    try {
      await firestoreService.updateSession(user.uid, sessionId, updates);
      setLastSyncTime(Date.now());
    } catch (err) {
      console.error('Error updating session:', err);
      
      if (!isOnline) {
        firestoreService.addToOfflineQueue({
          type: 'updateSession',
          userId: user.uid,
          sessionId,
          data: updates
        });
      }
    }
  }, [sessionId, user, isOnline]);

  // End session
  const endSession = useCallback(async (summaryData) => {
    if (!sessionId || !user) return;

    setIsPersisting(true);

    try {
      // Flush any remaining reps
      if (pendingRepsRef.current.length > 0) {
        await flushReps();
      }

      await firestoreService.endSession(user.uid, sessionId, summaryData);
      
      setSessionId(null);
      setPendingReps([]);
      setLastSyncTime(Date.now());
      
      return true;
    } catch (err) {
      setError(err.message);
      
      if (!isOnline) {
        firestoreService.addToOfflineQueue({
          type: 'endSession',
          userId: user.uid,
          sessionId,
          data: summaryData
        });
      }
      
      return false;
    } finally {
      setIsPersisting(false);
    }
  }, [sessionId, user, isOnline, flushReps]);

  // Periodic sync
  useEffect(() => {
    if (!sessionId) return;

    syncIntervalRef.current = setInterval(() => {
      if (pendingRepsRef.current.length > 0) {
        flushReps();
      }
    }, syncInterval);

    return () => {
      if (syncIntervalRef.current) {
        clearInterval(syncIntervalRef.current);
      }
    };
  }, [sessionId, syncInterval, flushReps]);

  // Cleanup on unmount - flush remaining reps
  useEffect(() => {
    return () => {
      if (pendingRepsRef.current.length > 0 && sessionId && user) {
        // Best effort sync on unmount
        firestoreService.batchWriteReps(user.uid, sessionId, pendingRepsRef.current)
          .catch(console.error);
      }
    };
  }, [sessionId, user]);

  return {
    sessionId,
    isPersisting,
    lastSyncTime,
    pendingRepsCount: pendingReps.length,
    error,
    isOnline,
    startSession,
    addRep,
    flushReps,
    updateSessionData,
    endSession,
    processOfflineQueue
  };
}

// ============================================================================
// useSessionRecovery - Crash recovery hook
// ============================================================================

/**
 * Hook for detecting and recovering crashed sessions
 * @returns {Object} Recovery state and controls
 */
export function useSessionRecovery() {
  const [user] = useAuthState(auth);
  const [recoverableSession, setRecoverableSession] = useState(null);
  const [isChecking, setIsChecking] = useState(false);
  const [isRecovering, setIsRecovering] = useState(false);
  const [error, setError] = useState(null);

  // Check for recoverable sessions on mount
  useEffect(() => {
    if (!user) return;

    const checkForRecovery = async () => {
      setIsChecking(true);
      try {
        const session = await firestoreService.checkForRecoverableSession(user.uid);
        setRecoverableSession(session);
      } catch (err) {
        console.error('Error checking for recoverable session:', err);
      } finally {
        setIsChecking(false);
      }
    };

    checkForRecovery();
  }, [user]);

  // Recover session
  const recoverSession = useCallback(async () => {
    if (!user || !recoverableSession) return null;

    setIsRecovering(true);
    setError(null);

    try {
      const recovered = await firestoreService.recoverSession(
        user.uid,
        recoverableSession.sessionId
      );
      setRecoverableSession(null);
      return recovered;
    } catch (err) {
      setError(err.message);
      return null;
    } finally {
      setIsRecovering(false);
    }
  }, [user, recoverableSession]);

  // Dismiss (abandon) recoverable session
  const dismissRecovery = useCallback(async () => {
    if (!user || !recoverableSession) return;

    try {
      await firestoreService.abandonSession(user.uid, recoverableSession.sessionId);
      setRecoverableSession(null);
    } catch (err) {
      console.error('Error dismissing recovery:', err);
    }
  }, [user, recoverableSession]);

  return {
    recoverableSession,
    isChecking,
    isRecovering,
    error,
    recoverSession,
    dismissRecovery
  };
}

// ============================================================================
// useUserProfile - Profile persistence hook
// ============================================================================

/**
 * Hook for managing user profile data
 * @returns {Object} Profile state and controls
 */
export function useUserProfile() {
  const [user] = useAuthState(auth);
  const [profile, setProfile] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Load profile on auth change
  useEffect(() => {
    if (!user) {
      setProfile(null);
      setIsLoading(false);
      return;
    }

    const loadProfile = async () => {
      setIsLoading(true);
      try {
        let userProfile = await firestoreService.getUserProfile(user.uid);
        
        // Initialize new user if no profile exists
        if (!userProfile) {
          userProfile = await firestoreService.initializeNewUser(
            user.uid,
            user.email,
            user.displayName
          );
        }
        
        setProfile(userProfile);
        
        // Update last active
        await firestoreService.updateLastActive(user.uid);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadProfile();
  }, [user]);

  // Update profile
  const updateProfile = useCallback(async (updates) => {
    if (!user) return false;

    try {
      await firestoreService.setUserProfile(user.uid, updates);
      setProfile(prev => ({ ...prev, ...updates }));
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }, [user]);

  // Update body proportions
  const updateBodyProportions = useCallback(async (proportions) => {
    return updateProfile({ bodyProportions: proportions });
  }, [updateProfile]);

  // Update experience level
  const updateExperienceLevel = useCallback(async (level) => {
    return updateProfile({ experienceLevel: level });
  }, [updateProfile]);

  // Complete onboarding
  const completeOnboarding = useCallback(async () => {
    return updateProfile({ onboardingComplete: true });
  }, [updateProfile]);

  return {
    profile,
    isLoading,
    error,
    updateProfile,
    updateBodyProportions,
    updateExperienceLevel,
    completeOnboarding
  };
}

// ============================================================================
// useBaseline - Baseline management hook
// ============================================================================

/**
 * Hook for managing exercise baselines
 * @param {string} exerciseId 
 * @returns {Object} Baseline state and controls
 */
export function useBaseline(exerciseId) {
  const [user] = useAuthState(auth);
  const [baseline, setBaseline] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Load baseline
  useEffect(() => {
    if (!user || !exerciseId) {
      setBaseline(null);
      setIsLoading(false);
      return;
    }

    const loadBaseline = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getBaseline(user.uid, exerciseId);
        setBaseline(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadBaseline();
  }, [user, exerciseId]);

  // Update baseline
  const updateBaseline = useCallback(async (baselineData) => {
    if (!user || !exerciseId) return false;

    try {
      await firestoreService.updateBaseline(user.uid, exerciseId, baselineData);
      
      // Reload to get server timestamp
      const updated = await firestoreService.getBaseline(user.uid, exerciseId);
      setBaseline(updated);
      
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }, [user, exerciseId]);

  return {
    baseline,
    hasBaseline: baseline?.hasBaseline ?? false,
    centroid: baseline?.centroid ?? null,
    isLoading,
    error,
    updateBaseline
  };
}

// ============================================================================
// useSessionHistory - Session history hook
// ============================================================================

/**
 * Hook for fetching session history
 * @param {Object} options
 * @param {number} options.limit - Number of sessions to fetch
 * @param {string} options.exerciseFilter - Filter by exercise ID
 * @returns {Object} History state and controls
 */
export function useSessionHistory(options = {}) {
  const { limit: fetchLimit = 10, exerciseFilter = null } = options;
  
  const [user] = useAuthState(auth);
  const [sessions, setSessions] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  // Load sessions
  useEffect(() => {
    if (!user) {
      setSessions([]);
      setIsLoading(false);
      return;
    }

    const loadSessions = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getRecentSessions(
          user.uid,
          fetchLimit,
          exerciseFilter
        );
        setSessions(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadSessions();
  }, [user, fetchLimit, exerciseFilter]);

  // Refresh sessions
  const refresh = useCallback(async () => {
    if (!user) return;

    setIsLoading(true);
    try {
      const data = await firestoreService.getRecentSessions(
        user.uid,
        fetchLimit,
        exerciseFilter
      );
      setSessions(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }, [user, fetchLimit, exerciseFilter]);

  // Get session with full details
  const getSessionDetails = useCallback(async (sessionId) => {
    if (!user) return null;

    try {
      const session = await firestoreService.getSession(user.uid, sessionId);
      const reps = await firestoreService.getSessionReps(user.uid, sessionId);
      return { ...session, reps };
    } catch (err) {
      setError(err.message);
      return null;
    }
  }, [user]);

  return {
    sessions,
    isLoading,
    error,
    refresh,
    getSessionDetails
  };
}

// ============================================================================
// useStreaks - Streak tracking hook
// ============================================================================

/**
 * Hook for accessing streak data
 * @returns {Object} Streak state
 */
export function useStreaks() {
  const [user] = useAuthState(auth);
  const [streaks, setStreaks] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setStreaks(null);
      setIsLoading(false);
      return;
    }

    const loadStreaks = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getStreaks(user.uid);
        setStreaks(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadStreaks();
  }, [user]);

  return {
    currentStreak: streaks?.currentStreak?.days ?? 0,
    longestStreak: streaks?.longestStreak?.days ?? 0,
    weeklyActivity: streaks?.weeklyActivity ?? {},
    monthlyTotals: streaks?.monthlyTotals ?? {},
    milestones: streaks?.milestones ?? [],
    isLoading,
    error
  };
}

// ============================================================================
// usePersonalRecords - PR tracking hook
// ============================================================================

/**
 * Hook for accessing personal records
 * @returns {Object} PR state
 */
export function usePersonalRecords() {
  const [user] = useAuthState(auth);
  const [records, setRecords] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!user) {
      setRecords(null);
      setIsLoading(false);
      return;
    }

    const loadRecords = async () => {
      setIsLoading(true);
      try {
        const data = await firestoreService.getPersonalRecords(user.uid);
        setRecords(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };

    loadRecords();
  }, [user]);

  // Get PRs for specific exercise
  const getExerciseRecords = useCallback((exerciseId) => {
    return records?.byExercise?.[exerciseId] ?? null;
  }, [records]);

  return {
    records,
    globalStats: records?.global ?? null,
    byExercise: records?.byExercise ?? {},
    getExerciseRecords,
    isLoading,
    error
  };
}

// ============================================================================
// useOfflineStatus - Offline awareness hook
// ============================================================================

/**
 * Hook for tracking online/offline status with queue info
 * @returns {Object} Offline state
 */
export function useOfflineStatus() {
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [pendingOperations, setPendingOperations] = useState(0);

  useEffect(() => {
    const handleOnline = () => setIsOnline(true);
    const handleOffline = () => setIsOnline(false);

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);

    // Check pending operations periodically
    const checkPending = () => {
      const queue = firestoreService.getOfflineQueue();
      setPendingOperations(queue.length);
    };

    checkPending();
    const interval = setInterval(checkPending, 5000);

    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
      clearInterval(interval);
    };
  }, []);

  return {
    isOnline,
    pendingOperations,
    hasPendingSync: pendingOperations > 0
  };
}

export default {
  useSessionPersistence,
  useSessionRecovery,
  useUserProfile,
  useBaseline,
  useSessionHistory,
  useStreaks,
  usePersonalRecords,
  useOfflineStatus
};
