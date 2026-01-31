import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import firestoreService from '../services/firestoreService';

// ============================================================================
// SESSION STORE - Real-time workout data with persistence
// ============================================================================

const useSessionStore = create((set, get) => ({
  // Session state
  isActive: false,
  sessionId: null,
  exerciseType: null,
  startTime: null,
  
  // Real-time metrics
  currentRep: 0,
  currentSet: 1,
  phase: 'idle', // 'idle' | 'eccentric' | 'concentric' | 'isometric' | 'transition'
  
  // Live performance data
  liveMetrics: {
    fatigueIndex: 0,
    distanceToBaseline: 0,
    zone: 'optimal',
    postureHints: [],
  },
  
  // Accumulated data
  reps: [],
  embeddings: [],
  
  // WebSocket connection
  wsConnected: false,
  
  // Persistence state
  isSyncing: false,
  lastSyncTime: null,
  pendingReps: [],
  userId: null,
  
  // Actions
  startSession: async (sessionId, exerciseType, userId) => {
    set({
      isActive: true,
      sessionId,
      exerciseType,
      startTime: Date.now(),
      currentRep: 0,
      currentSet: 1,
      phase: 'idle',
      reps: [],
      embeddings: [],
      pendingReps: [],
      userId,
      liveMetrics: {
        fatigueIndex: 0,
        distanceToBaseline: 0,
        zone: 'optimal',
        postureHints: [],
      },
    });
  },
  
  endSession: () => {
    const state = get();
    // Flush any pending reps before ending
    if (state.pendingReps.length > 0 && state.userId && state.sessionId) {
      firestoreService.batchWriteReps(state.userId, state.sessionId, state.pendingReps)
        .catch(console.error);
    }
    set({
      isActive: false,
      phase: 'idle',
      pendingReps: [],
    });
  },
  
  setPhase: (phase) => set({ phase }),
  
  incrementRep: () => set((state) => ({ currentRep: state.currentRep + 1 })),
  
  incrementSet: () => set((state) => ({ 
    currentSet: state.currentSet + 1,
    currentRep: 0,
  })),
  
  updateLiveMetrics: (metrics) => set((state) => ({
    liveMetrics: { ...state.liveMetrics, ...metrics },
  })),
  
  addRep: (rep) => {
    const state = get();
    const newReps = [...state.reps, rep];
    const newPendingReps = [...state.pendingReps, rep];
    
    set({
      reps: newReps,
      pendingReps: newPendingReps,
    });
    
    // Auto-flush when batch size reached
    if (newPendingReps.length >= 5 && state.userId && state.sessionId) {
      get().flushPendingReps();
    }
  },
  
  addEmbedding: (embedding) => set((state) => ({
    embeddings: [...state.embeddings, embedding],
  })),
  
  setWsConnected: (connected) => set({ wsConnected: connected }),
  
  // Persistence actions
  flushPendingReps: async () => {
    const state = get();
    if (state.pendingReps.length === 0 || !state.userId || !state.sessionId) return;
    
    const repsToFlush = [...state.pendingReps];
    set({ pendingReps: [], isSyncing: true });
    
    try {
      await firestoreService.batchWriteReps(state.userId, state.sessionId, repsToFlush);
      set({ lastSyncTime: Date.now(), isSyncing: false });
    } catch (error) {
      console.error('Error flushing reps:', error);
      // Add back to pending queue
      set((s) => ({ 
        pendingReps: [...s.pendingReps, ...repsToFlush],
        isSyncing: false 
      }));
    }
  },
  
  syncSessionToFirestore: async (updates) => {
    const state = get();
    if (!state.userId || !state.sessionId) return;
    
    set({ isSyncing: true });
    try {
      await firestoreService.updateSession(state.userId, state.sessionId, updates);
      set({ lastSyncTime: Date.now(), isSyncing: false });
    } catch (error) {
      console.error('Error syncing session:', error);
      set({ isSyncing: false });
    }
  },
  
  recoverFromFirestore: async (userId, recoveredSession) => {
    set({
      isActive: true,
      sessionId: recoveredSession.sessionId,
      exerciseType: recoveredSession.exerciseId,
      startTime: recoveredSession.startedAt?.toDate?.()?.getTime() || Date.now(),
      currentRep: recoveredSession.repSummary?.totalReps || 0,
      currentSet: recoveredSession.repSummary?.completedSets || 1,
      phase: 'idle',
      reps: recoveredSession.reps || [],
      userId,
      liveMetrics: {
        fatigueIndex: recoveredSession.fatigueCurve?.peakFatigue || 0,
        distanceToBaseline: 0,
        zone: 'optimal',
        postureHints: [],
      },
    });
  },
  
  reset: () => set({
    isActive: false,
    sessionId: null,
    exerciseType: null,
    startTime: null,
    currentRep: 0,
    currentSet: 1,
    phase: 'idle',
    liveMetrics: {
      fatigueIndex: 0,
      distanceToBaseline: 0,
      zone: 'optimal',
      postureHints: [],
    },
    reps: [],
    embeddings: [],
    wsConnected: false,
    isSyncing: false,
    lastSyncTime: null,
    pendingReps: [],
    userId: null,
  }),
}));

// ============================================================================
// USER STORE - Profile and capabilities with Firestore sync
// ============================================================================

const useUserStore = create(
  persist(
    (set, get) => ({
      // Profile
      profile: null,
      
      // Capabilities
      capabilities: {
        mobility: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        control: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        power: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        symmetry: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        endurance: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        tempo: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
      },
      
      // Baseline state
      baseline: {
        hasBaseline: false,
        centroid: null,
        repCount: 0,
        lastUpdated: null,
        clusterInfo: null,
      },
      
      // Session history
      sessionHistory: [],
      
      // Sync state
      isSynced: false,
      lastFetchTime: null,
      
      // Actions
      setProfile: (profile) => set({ profile }),
      
      updateCapabilities: (capabilities) => set((state) => ({
        capabilities: { ...state.capabilities, ...capabilities },
      })),
      
      updateBaseline: (baseline) => set((state) => ({
        baseline: { ...state.baseline, ...baseline },
      })),
      
      addSessionToHistory: (session) => set((state) => ({
        sessionHistory: [session, ...state.sessionHistory].slice(0, 50), // Keep last 50
      })),
      
      clearHistory: () => set({ sessionHistory: [] }),
      
      // Firestore sync actions
      syncFromFirestore: async (userId) => {
        try {
          const [profile, capabilities, streaks, records] = await Promise.all([
            firestoreService.getUserProfile(userId),
            firestoreService.getCapabilities(userId),
            firestoreService.getStreaks(userId),
            firestoreService.getPersonalRecords(userId)
          ]);
          
          const sessions = await firestoreService.getRecentSessions(userId, 50);
          
          set({
            profile,
            capabilities: capabilities || get().capabilities,
            sessionHistory: sessions,
            isSynced: true,
            lastFetchTime: Date.now(),
          });
        } catch (error) {
          console.error('Error syncing from Firestore:', error);
        }
      },
      
      syncCapabilitiesToFirestore: async (userId, deltas) => {
        try {
          await firestoreService.updateCapabilities(userId, deltas);
          // Optimistic update
          set((state) => {
            const updated = { ...state.capabilities };
            Object.keys(deltas).forEach(key => {
              if (updated[key]) {
                updated[key] = {
                  ...updated[key],
                  current: Math.max(0, Math.min(100, updated[key].current + deltas[key]))
                };
              }
            });
            return { capabilities: updated };
          });
        } catch (error) {
          console.error('Error syncing capabilities:', error);
        }
      },
      
      syncBaselineToFirestore: async (userId, exerciseId, baselineData) => {
        try {
          await firestoreService.updateBaseline(userId, exerciseId, baselineData);
          set((state) => ({
            baseline: { ...state.baseline, ...baselineData, hasBaseline: true }
          }));
        } catch (error) {
          console.error('Error syncing baseline:', error);
        }
      },
      
      reset: () => set({
        profile: null,
        capabilities: {
          mobility: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
          control: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
          power: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
          symmetry: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
          endurance: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
          tempo: { current: 0, baseline: 0, trend: 'stable', percentile: 50 },
        },
        baseline: {
          hasBaseline: false,
          centroid: null,
          repCount: 0,
          lastUpdated: null,
          clusterInfo: null,
        },
        sessionHistory: [],
        isSynced: false,
        lastFetchTime: null,
      }),
    }),
    {
      name: 'fizi-user-store',
      partialize: (state) => ({
        capabilities: state.capabilities,
        baseline: state.baseline,
        sessionHistory: state.sessionHistory,
      }),
    }
  )
);

// ============================================================================
// SETTINGS STORE - User preferences
// ============================================================================

const useSettingsStore = create(
  persist(
    (set) => ({
      // Theme
      theme: 'fizi', // 'fizi' | 'fizi-light'
      
      // Feedback preferences
      audioFeedback: true,
      hapticFeedback: true,
      voiceCoaching: false,
      
      // Display preferences
      showSkeleton: true,
      showMetrics: true,
      showHints: true,
      compactMode: false,
      
      // Exercise presets
      exercisePresets: [
        { id: 'squat', name: 'Squat', targetReps: 12, targetSets: 3 },
        { id: 'deadlift', name: 'Deadlift', targetReps: 8, targetSets: 4 },
        { id: 'bench', name: 'Bench Press', targetReps: 10, targetSets: 3 },
        { id: 'curl', name: 'Bicep Curl', targetReps: 12, targetSets: 3 },
        { id: 'lunge', name: 'Lunge', targetReps: 10, targetSets: 3 },
      ],
      
      // Actions
      setTheme: (theme) => {
        document.documentElement.setAttribute('data-theme', theme);
        set({ theme });
      },
      
      toggleAudioFeedback: () => set((state) => ({ audioFeedback: !state.audioFeedback })),
      toggleHapticFeedback: () => set((state) => ({ hapticFeedback: !state.hapticFeedback })),
      toggleVoiceCoaching: () => set((state) => ({ voiceCoaching: !state.voiceCoaching })),
      toggleShowSkeleton: () => set((state) => ({ showSkeleton: !state.showSkeleton })),
      toggleShowMetrics: () => set((state) => ({ showMetrics: !state.showMetrics })),
      toggleShowHints: () => set((state) => ({ showHints: !state.showHints })),
      toggleCompactMode: () => set((state) => ({ compactMode: !state.compactMode })),
      
      addExercisePreset: (preset) => set((state) => ({
        exercisePresets: [...state.exercisePresets, preset],
      })),
      
      removeExercisePreset: (id) => set((state) => ({
        exercisePresets: state.exercisePresets.filter((p) => p.id !== id),
      })),
      
      updateExercisePreset: (id, updates) => set((state) => ({
        exercisePresets: state.exercisePresets.map((p) =>
          p.id === id ? { ...p, ...updates } : p
        ),
      })),
    }),
    {
      name: 'fizi-settings-store',
    }
  )
);

// ============================================================================
// PERIPHERAL STORE - Device management
// ============================================================================

const usePeripheralStore = create((set, get) => ({
  // Connected devices
  devices: [],
  
  // Camera state
  cameraActive: false,
  cameraPermission: 'prompt', // 'prompt' | 'granted' | 'denied'
  selectedCamera: null,
  availableCameras: [],
  
  // VR/AR state
  vrSupported: false,
  vrActive: false,
  vrHeadset: null,
  
  // Wearables
  wearables: [],
  
  // Latency tracking
  averageLatencyMs: 0,
  
  // Actions
  addDevice: (device) => set((state) => ({
    devices: [...state.devices.filter((d) => d.id !== device.id), device],
  })),
  
  removeDevice: (deviceId) => set((state) => ({
    devices: state.devices.filter((d) => d.id !== deviceId),
  })),
  
  updateDeviceStatus: (deviceId, status) => set((state) => ({
    devices: state.devices.map((d) =>
      d.id === deviceId ? { ...d, status } : d
    ),
  })),
  
  setCameraActive: (active) => set({ cameraActive: active }),
  setCameraPermission: (permission) => set({ cameraPermission: permission }),
  setSelectedCamera: (camera) => set({ selectedCamera: camera }),
  setAvailableCameras: (cameras) => set({ availableCameras: cameras }),
  
  setVrSupported: (supported) => set({ vrSupported: supported }),
  setVrActive: (active) => set({ vrActive: active }),
  setVrHeadset: (headset) => set({ vrHeadset: headset }),
  
  addWearable: (wearable) => set((state) => ({
    wearables: [...state.wearables.filter((w) => w.id !== wearable.id), wearable],
  })),
  
  removeWearable: (wearableId) => set((state) => ({
    wearables: state.wearables.filter((w) => w.id !== wearableId),
  })),
  
  updateLatency: (latencyMs) => set((state) => ({
    averageLatencyMs: state.averageLatencyMs * 0.9 + latencyMs * 0.1, // Exponential moving average
  })),
  
  reset: () => set({
    devices: [],
    cameraActive: false,
    cameraPermission: 'prompt',
    selectedCamera: null,
    availableCameras: [],
    vrSupported: false,
    vrActive: false,
    vrHeadset: null,
    wearables: [],
    averageLatencyMs: 0,
  }),
}));

// ============================================================================
// UI STORE - Transient UI state
// ============================================================================

const useUIStore = create((set) => ({
  // Sidebar
  sidebarOpen: true,
  sidebarCollapsed: false,
  
  // Modals
  activeModal: null, // 'settings' | 'exercise-select' | 'session-summary' | null
  modalData: null,
  
  // Toasts
  toasts: [],
  
  // Loading states
  isLoading: false,
  loadingMessage: '',
  
  // Actions
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  collapseSidebar: () => set({ sidebarCollapsed: true }),
  expandSidebar: () => set({ sidebarCollapsed: false }),
  
  openModal: (modal, data = null) => set({ activeModal: modal, modalData: data }),
  closeModal: () => set({ activeModal: null, modalData: null }),
  
  addToast: (toast) => set((state) => ({
    toasts: [...state.toasts, { id: Date.now(), ...toast }],
  })),
  
  removeToast: (id) => set((state) => ({
    toasts: state.toasts.filter((t) => t.id !== id),
  })),
  
  setLoading: (isLoading, message = '') => set({ isLoading, loadingMessage: message }),
}));

export {
  useSessionStore,
  useUserStore,
  useSettingsStore,
  usePeripheralStore,
  useUIStore,
};
