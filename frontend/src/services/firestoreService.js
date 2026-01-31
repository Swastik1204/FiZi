// FIZI Firestore Service
// Handles all Firestore operations with offline support and write-through caching

import { 
  doc, 
  collection, 
  getDoc, 
  getDocs,
  setDoc, 
  updateDoc, 
  addDoc,
  deleteDoc,
  query, 
  where, 
  orderBy, 
  limit,
  startAfter,
  writeBatch,
  onSnapshot,
  serverTimestamp,
  Timestamp,
  increment
} from 'firebase/firestore';
import { db } from '../config/firebase';

// ============================================================================
// EMBEDDING COMPRESSION UTILITIES
// ============================================================================

/**
 * Compress a 128-dimensional embedding to base64
 * @param {number[]} embedding - 128-dimensional float array
 * @returns {string} Base64 encoded Float32Array
 */
export function compressEmbedding(embedding) {
  if (!embedding || embedding.length !== 128) {
    console.warn('Invalid embedding length:', embedding?.length);
    return null;
  }
  const float32 = new Float32Array(embedding);
  const bytes = new Uint8Array(float32.buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

/**
 * Decompress base64 to 128-dimensional embedding
 * @param {string} base64 - Base64 encoded embedding
 * @returns {number[]} 128-dimensional float array
 */
export function decompressEmbedding(base64) {
  if (!base64) return null;
  try {
    const binary = atob(base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    const float32 = new Float32Array(bytes.buffer);
    return Array.from(float32);
  } catch (e) {
    console.error('Failed to decompress embedding:', e);
    return null;
  }
}

// ============================================================================
// USER PROFILE OPERATIONS
// ============================================================================

/**
 * Get user profile document
 * @param {string} userId 
 * @returns {Promise<Object|null>}
 */
export async function getUserProfile(userId) {
  try {
    const docRef = doc(db, 'users', userId);
    const docSnap = await getDoc(docRef);
    return docSnap.exists() ? { id: docSnap.id, ...docSnap.data() } : null;
  } catch (error) {
    console.error('Error getting user profile:', error);
    throw error;
  }
}

/**
 * Create or update user profile
 * @param {string} userId 
 * @param {Object} profileData 
 * @returns {Promise<void>}
 */
export async function setUserProfile(userId, profileData) {
  try {
    const docRef = doc(db, 'users', userId);
    await setDoc(docRef, {
      ...profileData,
      userId,
      updatedAt: serverTimestamp(),
    }, { merge: true });
  } catch (error) {
    console.error('Error setting user profile:', error);
    throw error;
  }
}

/**
 * Initialize new user with default data
 * @param {string} userId 
 * @param {string} email 
 * @param {string|null} displayName 
 * @returns {Promise<Object>}
 */
export async function initializeNewUser(userId, email, displayName = null) {
  const defaultProfile = {
    userId,
    email,
    displayName,
    createdAt: serverTimestamp(),
    lastActiveAt: serverTimestamp(),
    onboardingComplete: false,
    subscriptionTier: 'free',
    bodyProportions: null,
    dominantSide: null,
    experienceLevel: null,
    devices: [],
    settings: {
      audioFeedback: true,
      hapticFeedback: true,
      voiceCoaching: false,
      coachingIntensity: 'full'
    }
  };

  await setUserProfile(userId, defaultProfile);
  
  // Initialize capabilities document
  await setDoc(doc(db, 'users', userId, 'capabilities', 'current'), {
    updatedAt: serverTimestamp(),
    calculatedFromSessions: 0,
    mobility: createDefaultCapability(),
    control: createDefaultCapability(),
    power: createDefaultCapability(),
    symmetry: createDefaultCapability(),
    endurance: createDefaultCapability(),
    tempo: createDefaultCapability()
  });

  // Initialize streaks document
  await setDoc(doc(db, 'users', userId, 'streaks', 'current'), {
    updatedAt: serverTimestamp(),
    currentStreak: { days: 0, startDate: null, lastActiveDate: null },
    longestStreak: { days: 0, startDate: null, endDate: null },
    weeklyActivity: {},
    monthlyTotals: {},
    milestones: []
  });

  // Initialize personal records document
  await setDoc(doc(db, 'users', userId, 'personalRecords', 'current'), {
    updatedAt: serverTimestamp(),
    byExercise: {},
    global: {
      totalSessions: 0,
      totalReps: 0,
      totalMinutes: 0,
      averageQuality: 0
    }
  });

  return defaultProfile;
}

function createDefaultCapability() {
  return {
    current: 0,
    baseline: 0,
    trend: 'stable',
    percentile: 50,
    history: []
  };
}

/**
 * Update user's last active timestamp
 * @param {string} userId 
 */
export async function updateLastActive(userId) {
  try {
    await updateDoc(doc(db, 'users', userId), {
      lastActiveAt: serverTimestamp()
    });
  } catch (error) {
    console.error('Error updating last active:', error);
  }
}

// ============================================================================
// SESSION OPERATIONS
// ============================================================================

/**
 * Create a new workout session
 * @param {string} userId 
 * @param {Object} sessionData 
 * @returns {Promise<string>} Session ID
 */
export async function createSession(userId, sessionData) {
  try {
    const sessionRef = doc(collection(db, 'users', userId, 'sessions'));
    const sessionId = sessionRef.id;
    
    const session = {
      sessionId,
      userId,
      exerciseId: sessionData.exerciseId,
      exerciseType: sessionData.exerciseType || 'strength',
      startedAt: serverTimestamp(),
      endedAt: null,
      duration: 0,
      status: 'active',
      completionReason: null,
      repSummary: {
        totalReps: 0,
        completedSets: 0,
        averageQuality: 0,
        qualityDistribution: {
          optimal: 0,
          good: 0,
          moderate: 0,
          deviation: 0,
          outlier: 0
        }
      },
      cameraQuality: {
        averageScore: 0,
        worstScore: 100,
        issueFrequency: {},
        repositionCount: 0
      },
      fatigueCurve: {
        samples: [],
        peakFatigue: 0,
        fatigueSlope: 0
      },
      safetyEvents: [],
      driftAnalysis: null,
      outlierAnalysis: {
        count: 0,
        indices: [],
        suspicionScore: 0,
        flags: []
      },
      baselineImpact: null,
      insights: [],
      recommendations: [],
      recoveryData: {
        lastSyncedRepIndex: 0,
        pendingReps: [],
        crashRecovered: false
      }
    };

    await setDoc(sessionRef, session);
    
    // Update user's last active
    await updateLastActive(userId);
    
    return sessionId;
  } catch (error) {
    console.error('Error creating session:', error);
    throw error;
  }
}

/**
 * Get a session by ID
 * @param {string} userId 
 * @param {string} sessionId 
 * @returns {Promise<Object|null>}
 */
export async function getSession(userId, sessionId) {
  try {
    const docRef = doc(db, 'users', userId, 'sessions', sessionId);
    const docSnap = await getDoc(docRef);
    return docSnap.exists() ? { id: docSnap.id, ...docSnap.data() } : null;
  } catch (error) {
    console.error('Error getting session:', error);
    throw error;
  }
}

/**
 * Update session document
 * @param {string} userId 
 * @param {string} sessionId 
 * @param {Object} updates 
 */
export async function updateSession(userId, sessionId, updates) {
  try {
    const docRef = doc(db, 'users', userId, 'sessions', sessionId);
    await updateDoc(docRef, {
      ...updates,
      'recoveryData.lastSyncedRepIndex': updates.repSummary?.totalReps || 0
    });
  } catch (error) {
    console.error('Error updating session:', error);
    throw error;
  }
}

/**
 * End a workout session
 * @param {string} userId 
 * @param {string} sessionId 
 * @param {Object} summaryData 
 */
export async function endSession(userId, sessionId, summaryData) {
  try {
    const docRef = doc(db, 'users', userId, 'sessions', sessionId);
    await updateDoc(docRef, {
      endedAt: serverTimestamp(),
      status: 'completed',
      completionReason: summaryData.completionReason || 'user_ended',
      duration: summaryData.duration,
      repSummary: summaryData.repSummary,
      fatigueCurve: summaryData.fatigueCurve,
      driftAnalysis: summaryData.driftAnalysis,
      baselineImpact: summaryData.baselineImpact,
      insights: summaryData.insights || [],
      recommendations: summaryData.recommendations || []
    });

    // Update streak data
    await updateStreakOnSessionComplete(userId);
    
    // Update personal records
    if (summaryData.newRecords) {
      await updatePersonalRecords(userId, summaryData.exerciseId, summaryData.newRecords);
    }

  } catch (error) {
    console.error('Error ending session:', error);
    throw error;
  }
}

/**
 * Mark session as abandoned (user closed without ending)
 * @param {string} userId 
 * @param {string} sessionId 
 */
export async function abandonSession(userId, sessionId) {
  try {
    await updateDoc(doc(db, 'users', userId, 'sessions', sessionId), {
      endedAt: serverTimestamp(),
      status: 'abandoned',
      completionReason: 'user_abandoned'
    });
  } catch (error) {
    console.error('Error abandoning session:', error);
  }
}

/**
 * Get recent sessions for user
 * @param {string} userId 
 * @param {number} count 
 * @param {string|null} exerciseFilter 
 * @returns {Promise<Object[]>}
 */
export async function getRecentSessions(userId, count = 10, exerciseFilter = null) {
  try {
    let q;
    if (exerciseFilter) {
      q = query(
        collection(db, 'users', userId, 'sessions'),
        where('exerciseId', '==', exerciseFilter),
        orderBy('startedAt', 'desc'),
        limit(count)
      );
    } else {
      q = query(
        collection(db, 'users', userId, 'sessions'),
        orderBy('startedAt', 'desc'),
        limit(count)
      );
    }
    
    const snapshot = await getDocs(q);
    return snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
  } catch (error) {
    console.error('Error getting recent sessions:', error);
    throw error;
  }
}

/**
 * Subscribe to active session changes (for crash recovery)
 * @param {string} userId 
 * @param {string} sessionId 
 * @param {Function} callback 
 * @returns {Function} Unsubscribe function
 */
export function subscribeToSession(userId, sessionId, callback) {
  const docRef = doc(db, 'users', userId, 'sessions', sessionId);
  return onSnapshot(docRef, (doc) => {
    if (doc.exists()) {
      callback({ id: doc.id, ...doc.data() });
    }
  });
}

// ============================================================================
// REP OPERATIONS (Batched for efficiency)
// ============================================================================

/**
 * Batch write reps to Firestore
 * @param {string} userId 
 * @param {string} sessionId 
 * @param {Object[]} reps 
 */
export async function batchWriteReps(userId, sessionId, reps) {
  if (!reps || reps.length === 0) return;
  
  try {
    const batch = writeBatch(db);
    
    reps.forEach(rep => {
      const repRef = doc(collection(db, 'users', userId, 'sessions', sessionId, 'reps'));
      batch.set(repRef, {
        repId: repRef.id,
        repIndex: rep.repIndex,
        sessionId,
        startTime: Timestamp.fromMillis(rep.startTime),
        endTime: Timestamp.fromMillis(rep.endTime),
        duration: rep.duration,
        embedding: compressEmbedding(rep.embedding?.vector),
        embeddingVersion: 1,
        distanceToBaseline: rep.distanceToBaseline,
        distanceToSessionMean: rep.distanceToSessionMean || 0,
        quality: rep.quality,
        zone: rep.zone,
        fatigueIndex: rep.fatigueIndex,
        fatigueClassification: rep.fatigueClassification,
        phases: rep.phases || [],
        deviationHotspots: (rep.deviationHotspots || []).slice(0, 3),
        cameraQuality: rep.cameraQuality || 0,
        validationMarkers: rep.validationMarkers || {
          continuityScore: 1,
          physicsScore: 1,
          temporalScore: 1,
          isOutlier: false,
          flags: []
        }
      });
    });

    await batch.commit();
  } catch (error) {
    console.error('Error batch writing reps:', error);
    throw error;
  }
}

/**
 * Get all reps for a session
 * @param {string} userId 
 * @param {string} sessionId 
 * @returns {Promise<Object[]>}
 */
export async function getSessionReps(userId, sessionId) {
  try {
    const q = query(
      collection(db, 'users', userId, 'sessions', sessionId, 'reps'),
      orderBy('repIndex', 'asc')
    );
    
    const snapshot = await getDocs(q);
    return snapshot.docs.map(doc => {
      const data = doc.data();
      return {
        ...data,
        id: doc.id,
        embedding: data.embedding ? { 
          vector: decompressEmbedding(data.embedding) 
        } : null
      };
    });
  } catch (error) {
    console.error('Error getting session reps:', error);
    throw error;
  }
}

// ============================================================================
// BASELINE OPERATIONS
// ============================================================================

/**
 * Get baseline for an exercise
 * @param {string} userId 
 * @param {string} exerciseId 
 * @returns {Promise<Object|null>}
 */
export async function getBaseline(userId, exerciseId) {
  try {
    const docRef = doc(db, 'users', userId, 'baselines', exerciseId);
    const docSnap = await getDoc(docRef);
    if (!docSnap.exists()) return null;
    
    const data = docSnap.data();
    return {
      ...data,
      centroid: data.centroid ? decompressEmbedding(data.centroid) : null,
      clusterInfo: data.clusterInfo ? {
        ...data.clusterInfo,
        clusterCentroids: data.clusterInfo.clusterCentroids?.map(decompressEmbedding)
      } : null
    };
  } catch (error) {
    console.error('Error getting baseline:', error);
    throw error;
  }
}

/**
 * Update baseline for an exercise
 * @param {string} userId 
 * @param {string} exerciseId 
 * @param {Object} baselineData 
 */
export async function updateBaseline(userId, exerciseId, baselineData) {
  try {
    const docRef = doc(db, 'users', userId, 'baselines', exerciseId);
    
    const data = {
      exerciseId,
      hasBaseline: true,
      updatedAt: serverTimestamp(),
      repCount: baselineData.repCount,
      centroid: compressEmbedding(baselineData.centroid),
      centroidVersion: (baselineData.centroidVersion || 0) + 1,
      autoUpdate: baselineData.autoUpdate ?? true,
      updateThreshold: baselineData.updateThreshold ?? 0.15,
      minRepsForUpdate: baselineData.minRepsForUpdate ?? 20
    };

    if (baselineData.clusterInfo) {
      data.clusterInfo = {
        ...baselineData.clusterInfo,
        clusterCentroids: baselineData.clusterInfo.clusterCentroids?.map(compressEmbedding)
      };
    }

    const existingDoc = await getDoc(docRef);
    if (existingDoc.exists()) {
      // Append to drift history
      const existing = existingDoc.data();
      const driftHistory = existing.driftHistory || [];
      driftHistory.push({
        date: new Date().toISOString().split('T')[0],
        direction: baselineData.driftDirection || 'stable',
        magnitude: baselineData.driftMagnitude || 0,
        trigger: 'session_complete'
      });
      data.driftHistory = driftHistory.slice(-30); // Keep last 30 entries
    } else {
      data.createdAt = serverTimestamp();
      data.driftHistory = [];
    }

    await setDoc(docRef, data, { merge: true });
  } catch (error) {
    console.error('Error updating baseline:', error);
    throw error;
  }
}

// ============================================================================
// CAPABILITY OPERATIONS
// ============================================================================

/**
 * Get user capabilities
 * @param {string} userId 
 * @returns {Promise<Object|null>}
 */
export async function getCapabilities(userId) {
  try {
    const docRef = doc(db, 'users', userId, 'capabilities', 'current');
    const docSnap = await getDoc(docRef);
    return docSnap.exists() ? docSnap.data() : null;
  } catch (error) {
    console.error('Error getting capabilities:', error);
    throw error;
  }
}

/**
 * Update capability metrics
 * @param {string} userId 
 * @param {Object} deltas - Capability changes from session
 */
export async function updateCapabilities(userId, deltas) {
  try {
    const docRef = doc(db, 'users', userId, 'capabilities', 'current');
    const existing = await getDoc(docRef);
    
    if (!existing.exists()) {
      console.warn('Capabilities document not found, initializing...');
      return;
    }

    const data = existing.data();
    const today = new Date().toISOString().split('T')[0];

    const updates = {
      updatedAt: serverTimestamp(),
      calculatedFromSessions: increment(1)
    };

    // Update each capability with new value and history
    const capabilities = ['mobility', 'control', 'power', 'symmetry', 'endurance', 'tempo'];
    
    capabilities.forEach(cap => {
      if (deltas[cap] !== undefined) {
        const current = data[cap] || createDefaultCapability();
        const newValue = Math.max(0, Math.min(100, current.current + deltas[cap]));
        const history = [...(current.history || [])];
        
        // Add to history (max 12 weeks)
        if (history.length === 0 || history[history.length - 1].date !== today) {
          history.push({ date: today, value: newValue });
          if (history.length > 12) history.shift();
        } else {
          history[history.length - 1].value = newValue;
        }

        // Calculate trend
        let trend = 'stable';
        if (history.length >= 3) {
          const recent = history.slice(-3).map(h => h.value);
          const slope = (recent[2] - recent[0]) / 2;
          if (slope > 2) trend = 'improving';
          else if (slope < -2) trend = 'declining';
        }

        updates[cap] = {
          current: newValue,
          baseline: current.baseline || newValue,
          trend,
          percentile: current.percentile,
          history
        };
      }
    });

    await updateDoc(docRef, updates);
  } catch (error) {
    console.error('Error updating capabilities:', error);
    throw error;
  }
}

// ============================================================================
// STREAK OPERATIONS
// ============================================================================

/**
 * Get user streaks
 * @param {string} userId 
 * @returns {Promise<Object|null>}
 */
export async function getStreaks(userId) {
  try {
    const docRef = doc(db, 'users', userId, 'streaks', 'current');
    const docSnap = await getDoc(docRef);
    return docSnap.exists() ? docSnap.data() : null;
  } catch (error) {
    console.error('Error getting streaks:', error);
    throw error;
  }
}

/**
 * Update streak data after session completion
 * @param {string} userId 
 */
async function updateStreakOnSessionComplete(userId) {
  try {
    const docRef = doc(db, 'users', userId, 'streaks', 'current');
    const existing = await getDoc(docRef);
    
    if (!existing.exists()) return;

    const data = existing.data();
    const today = new Date().toISOString().split('T')[0];
    const yesterday = new Date(Date.now() - 86400000).toISOString().split('T')[0];
    
    const currentStreak = data.currentStreak || { days: 0, startDate: null, lastActiveDate: null };
    let newStreak = { ...currentStreak };

    // Check if this continues or starts a streak
    if (currentStreak.lastActiveDate === today) {
      // Already active today, no change
    } else if (currentStreak.lastActiveDate === yesterday) {
      // Continuing streak
      newStreak.days += 1;
      newStreak.lastActiveDate = today;
    } else {
      // Starting new streak
      newStreak = {
        days: 1,
        startDate: today,
        lastActiveDate: today
      };
    }

    // Update longest if needed
    let longestStreak = data.longestStreak || { days: 0 };
    if (newStreak.days > longestStreak.days) {
      longestStreak = {
        days: newStreak.days,
        startDate: newStreak.startDate,
        endDate: today
      };
    }

    // Update weekly activity
    const weekNum = getWeekNumber(new Date());
    const weekKey = `${new Date().getFullYear()}-W${weekNum.toString().padStart(2, '0')}`;
    const weeklyActivity = data.weeklyActivity || {};
    
    if (!weeklyActivity[weekKey]) {
      weeklyActivity[weekKey] = { sessions: 0, totalReps: 0, totalMinutes: 0 };
    }
    weeklyActivity[weekKey].sessions += 1;

    // Update monthly totals
    const monthKey = today.substring(0, 7);
    const monthlyTotals = data.monthlyTotals || {};
    
    if (!monthlyTotals[monthKey]) {
      monthlyTotals[monthKey] = { sessions: 0, totalReps: 0, avgQuality: 0 };
    }
    monthlyTotals[monthKey].sessions += 1;

    await updateDoc(docRef, {
      updatedAt: serverTimestamp(),
      currentStreak: newStreak,
      longestStreak,
      weeklyActivity,
      monthlyTotals
    });

  } catch (error) {
    console.error('Error updating streak:', error);
  }
}

function getWeekNumber(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
}

// ============================================================================
// PERSONAL RECORDS OPERATIONS
// ============================================================================

/**
 * Get personal records
 * @param {string} userId 
 * @returns {Promise<Object|null>}
 */
export async function getPersonalRecords(userId) {
  try {
    const docRef = doc(db, 'users', userId, 'personalRecords', 'current');
    const docSnap = await getDoc(docRef);
    return docSnap.exists() ? docSnap.data() : null;
  } catch (error) {
    console.error('Error getting personal records:', error);
    throw error;
  }
}

/**
 * Update personal records
 * @param {string} userId 
 * @param {string} exerciseId 
 * @param {Object} newRecords 
 */
async function updatePersonalRecords(userId, exerciseId, newRecords) {
  try {
    const docRef = doc(db, 'users', userId, 'personalRecords', 'current');
    const existing = await getDoc(docRef);
    
    if (!existing.exists()) return;

    const data = existing.data();
    const byExercise = data.byExercise || {};
    
    if (!byExercise[exerciseId]) {
      byExercise[exerciseId] = {};
    }

    const exerciseRecords = byExercise[exerciseId];
    const timestamp = serverTimestamp();

    // Check and update each record type
    const recordTypes = ['bestQuality', 'bestTempo', 'bestControl', 'bestROM', 'bestSymmetry'];
    
    recordTypes.forEach(type => {
      if (newRecords[type]) {
        const current = exerciseRecords[type];
        if (!current || newRecords[type].value > current.value) {
          exerciseRecords[type] = {
            value: newRecords[type].value,
            sessionId: newRecords[type].sessionId,
            repIndex: newRecords[type].repIndex,
            achievedAt: timestamp
          };
        }
      }
    });

    // Update global stats
    const global = data.global || { totalSessions: 0, totalReps: 0, totalMinutes: 0, averageQuality: 0 };
    global.totalSessions = increment(1);
    global.totalReps = increment(newRecords.sessionReps || 0);
    global.totalMinutes = increment(Math.round((newRecords.sessionDuration || 0) / 60));

    await updateDoc(docRef, {
      updatedAt: serverTimestamp(),
      byExercise,
      'global.totalSessions': increment(1),
      'global.totalReps': increment(newRecords.sessionReps || 0),
      'global.totalMinutes': increment(Math.round((newRecords.sessionDuration || 0) / 60))
    });

  } catch (error) {
    console.error('Error updating personal records:', error);
  }
}

// ============================================================================
// OFFLINE QUEUE MANAGEMENT
// ============================================================================

const OFFLINE_QUEUE_KEY = 'fizi_offline_queue';

/**
 * Get pending offline operations
 * @returns {Object[]}
 */
export function getOfflineQueue() {
  try {
    const queue = localStorage.getItem(OFFLINE_QUEUE_KEY);
    return queue ? JSON.parse(queue) : [];
  } catch {
    return [];
  }
}

/**
 * Add operation to offline queue
 * @param {Object} operation 
 */
export function addToOfflineQueue(operation) {
  const queue = getOfflineQueue();
  queue.push({
    ...operation,
    queuedAt: Date.now(),
    id: `offline_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  });
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(queue));
}

/**
 * Remove operation from offline queue
 * @param {string} operationId 
 */
export function removeFromOfflineQueue(operationId) {
  const queue = getOfflineQueue().filter(op => op.id !== operationId);
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(queue));
}

/**
 * Process all pending offline operations
 * @returns {Promise<{success: number, failed: number}>}
 */
export async function processOfflineQueue() {
  const queue = getOfflineQueue();
  let success = 0;
  let failed = 0;

  for (const operation of queue) {
    try {
      switch (operation.type) {
        case 'createSession':
          await createSession(operation.userId, operation.data);
          break;
        case 'updateSession':
          await updateSession(operation.userId, operation.sessionId, operation.data);
          break;
        case 'batchWriteReps':
          await batchWriteReps(operation.userId, operation.sessionId, operation.data);
          break;
        case 'endSession':
          await endSession(operation.userId, operation.sessionId, operation.data);
          break;
        default:
          console.warn('Unknown offline operation type:', operation.type);
      }
      removeFromOfflineQueue(operation.id);
      success++;
    } catch (error) {
      console.error('Failed to process offline operation:', error);
      failed++;
    }
  }

  return { success, failed };
}

// ============================================================================
// SESSION RECOVERY
// ============================================================================

/**
 * Check for crashed/abandoned sessions that can be recovered
 * @param {string} userId 
 * @returns {Promise<Object|null>}
 */
export async function checkForRecoverableSession(userId) {
  try {
    const q = query(
      collection(db, 'users', userId, 'sessions'),
      where('status', '==', 'active'),
      orderBy('startedAt', 'desc'),
      limit(1)
    );
    
    const snapshot = await getDocs(q);
    if (snapshot.empty) return null;

    const session = { id: snapshot.docs[0].id, ...snapshot.docs[0].data() };
    
    // Check if session is actually recoverable (within last 24 hours)
    const startedAt = session.startedAt?.toDate?.() || new Date(session.startedAt);
    const hoursSinceStart = (Date.now() - startedAt.getTime()) / (1000 * 60 * 60);
    
    if (hoursSinceStart > 24) {
      // Too old, mark as abandoned
      await abandonSession(userId, session.sessionId);
      return null;
    }

    return session;
  } catch (error) {
    console.error('Error checking for recoverable session:', error);
    return null;
  }
}

/**
 * Recover a crashed session
 * @param {string} userId 
 * @param {string} sessionId 
 * @returns {Promise<Object>} Recovered session with reps
 */
export async function recoverSession(userId, sessionId) {
  try {
    const session = await getSession(userId, sessionId);
    if (!session) throw new Error('Session not found');

    // Get any persisted reps
    const reps = await getSessionReps(userId, sessionId);

    // Mark as recovered
    await updateDoc(doc(db, 'users', userId, 'sessions', sessionId), {
      'recoveryData.crashRecovered': true
    });

    return {
      ...session,
      reps,
      recovered: true
    };
  } catch (error) {
    console.error('Error recovering session:', error);
    throw error;
  }
}

// ============================================================================
// ANALYTICS DATA FETCHING
// ============================================================================

/**
 * Get sessions within date range for analytics
 * @param {string} userId 
 * @param {Date} startDate 
 * @param {Date} endDate 
 * @returns {Promise<Object[]>}
 */
export async function getSessionsInRange(userId, startDate, endDate) {
  try {
    const q = query(
      collection(db, 'users', userId, 'sessions'),
      where('startedAt', '>=', Timestamp.fromDate(startDate)),
      where('startedAt', '<=', Timestamp.fromDate(endDate)),
      orderBy('startedAt', 'asc')
    );
    
    const snapshot = await getDocs(q);
    return snapshot.docs.map(doc => ({ id: doc.id, ...doc.data() }));
  } catch (error) {
    console.error('Error getting sessions in range:', error);
    throw error;
  }
}

/**
 * Get capability history for trend analysis
 * @param {string} userId 
 * @param {string} capability 
 * @returns {Promise<Object[]>}
 */
export async function getCapabilityHistory(userId, capability) {
  try {
    const capabilities = await getCapabilities(userId);
    if (!capabilities || !capabilities[capability]) return [];
    return capabilities[capability].history || [];
  } catch (error) {
    console.error('Error getting capability history:', error);
    throw error;
  }
}

export default {
  // User
  getUserProfile,
  setUserProfile,
  initializeNewUser,
  updateLastActive,
  
  // Session
  createSession,
  getSession,
  updateSession,
  endSession,
  abandonSession,
  getRecentSessions,
  subscribeToSession,
  
  // Reps
  batchWriteReps,
  getSessionReps,
  
  // Baseline
  getBaseline,
  updateBaseline,
  
  // Capabilities
  getCapabilities,
  updateCapabilities,
  
  // Streaks
  getStreaks,
  
  // Records
  getPersonalRecords,
  
  // Offline
  getOfflineQueue,
  addToOfflineQueue,
  removeFromOfflineQueue,
  processOfflineQueue,
  
  // Recovery
  checkForRecoverableSession,
  recoverSession,
  
  // Analytics
  getSessionsInRange,
  getCapabilityHistory,
  
  // Utilities
  compressEmbedding,
  decompressEmbedding
};
