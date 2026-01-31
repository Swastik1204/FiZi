# FIZI Frontend Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           FIZI MOTION INTELLIGENCE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐    ┌──────────────────┐    ┌──────────────────────┐   │
│  │   Camera Feed   │    │  WebSocket Hub   │    │    REST API          │   │
│  │   (MediaPipe)   │───▶│  (Real-time)     │    │  (CRUD/Auth)         │   │
│  └─────────────────┘    └────────┬─────────┘    └──────────┬───────────┘   │
│                                  │                         │               │
│                                  ▼                         ▼               │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                         STATE MANAGEMENT                              │ │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌────────────┐  │ │
│  │  │ SessionStore│  │ UserStore    │  │ SettingsStr │  │ PeriphStore│  │ │
│  │  │ - liveReps  │  │ - profile    │  │ - theme     │  │ - devices  │  │ │
│  │  │ - baseline  │  │ - capabilities│  │ - audio     │  │ - status   │  │ │
│  │  │ - fatigue   │  │ - history    │  │ - haptic    │  │ - latency  │  │ │
│  │  └─────────────┘  └──────────────┘  └─────────────┘  └────────────┘  │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                  │                                         │
│                                  ▼                                         │
│  ┌───────────────────────────────────────────────────────────────────────┐ │
│  │                         UI LAYER                                      │ │
│  │  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌────────────┐  │ │
│  │  │ LiveSession │  │ RepFeedback  │  │ Capability  │  │ Summary    │  │ │
│  │  │ Screen      │  │ Screen       │  │ Profile     │  │ Screen     │  │ │
│  │  └─────────────┘  └──────────────┘  └─────────────┘  └────────────┘  │ │
│  └───────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Hierarchy

```
App
├── ThemeProvider (sporty red-black futuristic)
├── AuthProvider (Firebase)
├── PeripheralProvider (VR/AR/Wearables)
├── WebSocketProvider (real-time)
│
└── Layout
    ├── Sidebar
    │   ├── Logo
    │   ├── Navigation
    │   ├── DeviceStatus
    │   └── UserMenu
    │
    └── MainContent
        └── Routes
            ├── /session/live → LiveSessionScreen
            │   ├── CameraView
            │   │   └── SkeletonOverlay
            │   ├── SessionControls
            │   ├── RealTimeMetrics
            │   │   ├── PhaseIndicator
            │   │   ├── FatigueMeter
            │   │   ├── ControlGauge
            │   │   └── PostureHints
            │   └── RepCounter
            │
            ├── /session/:id/feedback → RepFeedbackScreen
            │   ├── RepTimeline
            │   ├── DistanceGraph
            │   └── CapabilityBreakdown
            │
            ├── /profile → CapabilityProfileScreen
            │   ├── RadarChart
            │   ├── BaselineComparison
            │   └── TrendAnalysis
            │
            ├── /session/:id/summary → SessionSummaryScreen
            │   ├── DriftClassification
            │   ├── CoachingInsights
            │   └── OutlierHighlights
            │
            └── /dashboard → DashboardScreen
                ├── QuickStats
                ├── RecentSessions
                └── GoalProgress
```

## Data Flow

### Real-time Session Flow
```
Camera Frame → MediaPipe (browser) → Pose Landmarks
                                           │
                                           ▼
                              WebSocket → Backend ML Pipeline
                                           │
                              ┌────────────┼────────────┐
                              ▼            ▼            ▼
                         RepDistance  FatigueIdx  PhaseClass
                              │            │            │
                              └────────────┼────────────┘
                                           │
                              WebSocket ◀──┘
                                           │
                                           ▼
                              React State Update
                                           │
                              ┌────────────┼────────────┐
                              ▼            ▼            ▼
                         SkeletonViz  Metrics    Feedback
```

### Post-Session Flow
```
Session End → REST API → Session Analysis
                              │
                    ┌─────────┼─────────┐
                    ▼         ▼         ▼
              DriftPattern  Summary  Recommendations
                    │         │         │
                    └─────────┼─────────┘
                              │
                              ▼
                    Session Summary Screen
```

## State Management Strategy

Using **Zustand** for lightweight, performant state:

### Store Architecture
```typescript
// Session Store - Real-time data
sessionStore = {
  // Live state
  isActive: boolean,
  currentRep: number,
  phase: 'eccentric' | 'concentric' | 'isometric',
  
  // Real-time metrics (updated every frame)
  liveMetrics: {
    fatigueIndex: number,
    distanceToBaseline: number,
    zone: 'optimal' | 'good' | 'moderate' | 'deviation' | 'outlier',
    postureHints: string[],
  },
  
  // Accumulated session data
  reps: RepSnapshot[],
  
  // Actions
  startSession: () => void,
  endSession: () => void,
  processFrame: (landmarks) => void,
}

// User Store - Profile and history
userStore = {
  profile: UserProfile,
  capabilities: CapabilityProfile,
  baseline: BaselineState,
  sessionHistory: SessionSummary[],
}

// Settings Store - Preferences
settingsStore = {
  theme: 'dark' | 'light',
  audioFeedback: boolean,
  hapticFeedback: boolean,
  exercisePresets: ExerciseConfig[],
}

// Peripheral Store - Device management
peripheralStore = {
  connectedDevices: Device[],
  vrHeadset: VRState | null,
  wearables: WearableState[],
  latencyMs: number,
}
```

## Real-time vs Post-Session Rendering

| Data Type | Update Frequency | Render Strategy |
|-----------|------------------|-----------------|
| Skeleton overlay | 30fps | Canvas, requestAnimationFrame |
| Phase indicator | Per phase change | React state |
| Fatigue meter | 2Hz | Throttled React state |
| Rep counter | Per rep | React state |
| Distance graph | Per rep | Buffered, batch update |
| Capability breakdown | Post-rep | Lazy render |
| Session summary | Post-session | Server-side compute |

## Performance Considerations

1. **Canvas-based skeleton rendering** - No React re-renders for pose
2. **Throttled state updates** - Metrics update at 2Hz, not 30fps
3. **Web Workers** - ML inference off main thread
4. **Virtual scrolling** - Rep timeline for long sessions
5. **Lazy loading** - Charts only render when visible

## Future Hardware Integration Points

```
PeripheralManager
├── VRAdapter
│   ├── QuestInterface
│   ├── VisionProInterface
│   └── GenericOpenXR
│
├── ARAdapter
│   ├── ARKitInterface
│   ├── ARCoreInterface
│   └── WebXROverlay
│
├── WearableAdapter
│   ├── IMUInterface
│   ├── HeartRateInterface
│   └── EMGInterface (future)
│
└── HapticAdapter
    ├── ControllerHaptics
    ├── WearableHaptics
    └── EStimInterface (future, safety-critical)
```
