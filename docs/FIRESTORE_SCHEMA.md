# FIZI Firestore Schema Design

## Overview

This document defines the Firestore database schema for persisting FIZI fitness data.
Optimized for read/write costs, offline tolerance, and user data isolation.

---

## Schema Architecture

```
firestore/
├── users/{userId}/                          # User profile & aggregates
│   ├── profile                              # Body proportions, experience, devices
│   ├── capabilities                         # Rolling capability metrics
│   ├── baselines/{exerciseId}               # Per-exercise baselines
│   ├── sessions/{sessionId}/                # Workout sessions
│   │   └── reps/{repId}                     # Rep-level data (subcollection)
│   ├── streaks                              # Streak tracking
│   └── personalRecords                      # PRs document
│
└── exercises/{exerciseId}                   # Exercise metadata (global)
```

---

## Collection Details

### 1. users/{userId}

Root document with user metadata.

```json
{
  "userId": "string",
  "email": "string",
  "displayName": "string | null",
  "createdAt": "timestamp",
  "lastActiveAt": "timestamp",
  "onboardingComplete": "boolean",
  "subscriptionTier": "free | premium",
  
  // Body proportions (normalized ratios)
  "bodyProportions": {
    "armSpanRatio": 1.0,        // arm_span / height
    "legLengthRatio": 0.45,     // leg_length / height  
    "torsoLengthRatio": 0.30,   // torso_length / height
    "shoulderWidthRatio": 0.25, // shoulder_width / height
    "hipWidthRatio": 0.18       // hip_width / height
  },
  
  "dominantSide": "left | right | ambidextrous",
  "experienceLevel": "beginner | intermediate | advanced | elite",
  
  // Device metadata
  "devices": [{
    "deviceId": "string",
    "type": "camera | vr_headset | ar_device | imu",
    "name": "string",
    "lastUsed": "timestamp",
    "capabilities": {
      "resolution": "720p | 1080p | 4k",
      "fps": 30,
      "hasDepth": false
    }
  }],
  
  // Settings
  "settings": {
    "audioFeedback": true,
    "hapticFeedback": true,
    "voiceCoaching": false,
    "coachingIntensity": "full | reduced | minimal"
  }
}
```

### 2. users/{userId}/capabilities

Single document for rolling capability metrics.

```json
{
  "updatedAt": "timestamp",
  "calculatedFromSessions": 10,
  
  "mobility": {
    "current": 72,
    "baseline": 65,
    "trend": "improving | stable | declining",
    "percentile": 68,
    "history": [
      { "date": "2026-01-15", "value": 68 },
      { "date": "2026-01-22", "value": 70 },
      { "date": "2026-01-29", "value": 72 }
    ]
  },
  "control": { /* same structure */ },
  "power": { /* same structure */ },
  "symmetry": { /* same structure */ },
  "endurance": { /* same structure */ },
  "tempo": { /* same structure */ }
}
```

### 3. users/{userId}/baselines/{exerciseId}

Per-exercise baseline embeddings.

```json
{
  "exerciseId": "squat",
  "hasBaseline": true,
  "createdAt": "timestamp",
  "updatedAt": "timestamp",
  "repCount": 150,
  
  // Compressed centroid (128-dim → base64 encoded Float32Array)
  "centroid": "base64_encoded_string",
  "centroidVersion": 2,
  
  // Cluster info for multi-modal baselines
  "clusterInfo": {
    "numClusters": 2,
    "silhouetteScore": 0.73,
    "clusterSizes": [89, 61],
    "clusterCentroids": ["base64_1", "base64_2"]
  },
  
  // Baseline drift tracking
  "driftHistory": [
    {
      "date": "2026-01-15",
      "direction": "improving",
      "magnitude": 0.12,
      "trigger": "session_complete"
    }
  ],
  
  // Auto-update settings
  "autoUpdate": true,
  "updateThreshold": 0.15,  // Minimum drift to trigger update
  "minRepsForUpdate": 20
}
```

### 4. users/{userId}/sessions/{sessionId}

Session-level data with camera quality and fatigue tracking.

```json
{
  "sessionId": "string (UUID)",
  "userId": "string",
  "exerciseId": "squat",
  "exerciseType": "strength | mobility | cardio",
  
  // Timestamps
  "startedAt": "timestamp",
  "endedAt": "timestamp | null",
  "duration": 1845,  // seconds
  
  // Completion state
  "status": "active | completed | abandoned | crashed",
  "completionReason": "user_ended | target_reached | fatigue_limit | error",
  
  // Rep summary (avoid reading all reps)
  "repSummary": {
    "totalReps": 45,
    "completedSets": 3,
    "averageQuality": 78,
    "qualityDistribution": {
      "optimal": 12,
      "good": 20,
      "moderate": 10,
      "deviation": 3,
      "outlier": 0
    }
  },
  
  // Camera quality summary
  "cameraQuality": {
    "averageScore": 82,
    "worstScore": 45,
    "issueFrequency": {
      "occlusion": 3,
      "lighting": 1,
      "angle": 0
    },
    "repositionCount": 2
  },
  
  // Fatigue curve (sampled)
  "fatigueCurve": {
    "samples": [
      { "rep": 1, "fatigue": 0.0, "classification": "fresh" },
      { "rep": 10, "fatigue": 0.15, "classification": "warming" },
      { "rep": 20, "fatigue": 0.35, "classification": "working" },
      { "rep": 35, "fatigue": 0.55, "classification": "fatiguing" },
      { "rep": 45, "fatigue": 0.72, "classification": "exhausted" }
    ],
    "peakFatigue": 0.72,
    "fatigueSlope": 0.016
  },
  
  // Safety events
  "safetyEvents": [
    {
      "timestamp": "timestamp",
      "repIndex": 32,
      "type": "joint_stress | form_breakdown | fatigue_warning",
      "severity": "caution | warning | critical",
      "joints": ["left_knee"],
      "action": "coaching_paused | user_warned | session_ended"
    }
  ],
  
  // Drift analysis
  "driftAnalysis": {
    "pattern": "FATIGUING",
    "confidence": 0.87,
    "trendSlope": 0.023,
    "changePoints": [15, 32],
    "description": "Form degraded after rep 32"
  },
  
  // Outlier tracking (anti-cheat)
  "outlierAnalysis": {
    "count": 0,
    "indices": [],
    "suspicionScore": 0.0,
    "flags": []
  },
  
  // Baseline impact
  "baselineImpact": {
    "contributedToBaseline": true,
    "repsUsed": 35,
    "baselineShift": 0.08
  },
  
  // Coaching insights (generated post-session)
  "insights": [
    {
      "type": "strength | weakness | observation | milestone",
      "title": "Tempo Consistency",
      "description": "Your eccentric phase was 15% more controlled than last week",
      "metric": "tempo",
      "value": 0.15
    }
  ],
  
  // Recommendations
  "recommendations": [
    "Focus on maintaining depth in final 5 reps",
    "Consider reducing weight if fatigue exceeds 0.6"
  ],
  
  // Recovery metadata
  "recoveryData": {
    "lastSyncedRepIndex": 45,
    "pendingReps": [],
    "crashRecovered": false
  }
}
```

### 5. users/{userId}/sessions/{sessionId}/reps/{repId}

Rep-level subcollection for detailed analysis.

```json
{
  "repId": "string (UUID)",
  "repIndex": 1,
  "sessionId": "string",
  
  // Timestamps
  "startTime": "timestamp",
  "endTime": "timestamp",
  "duration": 2450,  // ms
  
  // Performance embedding (compressed)
  "embedding": "base64_encoded_128_floats",
  "embeddingVersion": 1,
  
  // Distance metrics
  "distanceToBaseline": 0.23,
  "distanceToSessionMean": 0.08,
  
  // Quality assessment
  "quality": {
    "overall": 82,
    "rom": 85,
    "tempo": 78,
    "control": 84,
    "symmetry": 80
  },
  "zone": "good",
  
  // Fatigue state
  "fatigueIndex": 0.15,
  "fatigueClassification": "warming",
  
  // Phase breakdown
  "phases": [
    { "phase": "eccentric", "duration": 1200, "quality": 85 },
    { "phase": "isometric", "duration": 300, "quality": 90 },
    { "phase": "concentric", "duration": 950, "quality": 78 }
  ],
  
  // Deviation hotspots (top 3 joints)
  "deviationHotspots": [
    {
      "jointIndex": 25,
      "jointName": "left_knee",
      "deviationType": "angle",
      "magnitude": 12.5,
      "severity": "medium",
      "correctionText": "Push knees out"
    }
  ],
  
  // Camera quality at this rep
  "cameraQuality": 78,
  
  // Anti-cheat markers
  "validationMarkers": {
    "continuityScore": 0.98,    // Frame-to-frame consistency
    "physicsScore": 0.95,       // Biomechanically plausible
    "temporalScore": 0.97,      // Timing matches expected patterns
    "isOutlier": false,
    "flags": []
  }
}
```

### 6. users/{userId}/streaks

Streak and consistency tracking.

```json
{
  "updatedAt": "timestamp",
  
  "currentStreak": {
    "days": 7,
    "startDate": "2026-01-25",
    "lastActiveDate": "2026-01-31"
  },
  
  "longestStreak": {
    "days": 21,
    "startDate": "2025-12-01",
    "endDate": "2025-12-21"
  },
  
  "weeklyActivity": {
    "2026-W05": { "sessions": 4, "totalReps": 180, "totalMinutes": 95 },
    "2026-W04": { "sessions": 5, "totalReps": 225, "totalMinutes": 120 }
  },
  
  "monthlyTotals": {
    "2026-01": { "sessions": 18, "totalReps": 810, "avgQuality": 76 }
  },
  
  "milestones": [
    { "type": "first_session", "achievedAt": "timestamp" },
    { "type": "100_reps", "achievedAt": "timestamp" },
    { "type": "7_day_streak", "achievedAt": "timestamp" }
  ]
}
```

### 7. users/{userId}/personalRecords

Personal records document.

```json
{
  "updatedAt": "timestamp",
  
  "byExercise": {
    "squat": {
      "bestQuality": {
        "value": 95,
        "sessionId": "string",
        "repIndex": 12,
        "achievedAt": "timestamp"
      },
      "bestTempo": {
        "value": 98,
        "sessionId": "string",
        "repIndex": 8,
        "achievedAt": "timestamp"
      },
      "bestControl": { /* same */ },
      "bestROM": { /* same */ },
      "bestSymmetry": { /* same */ },
      "longestSet": {
        "reps": 25,
        "sessionId": "string",
        "achievedAt": "timestamp"
      },
      "mostRepsInSession": {
        "count": 75,
        "sessionId": "string",
        "achievedAt": "timestamp"
      }
    }
  },
  
  "global": {
    "totalSessions": 45,
    "totalReps": 2025,
    "totalMinutes": 1350,
    "averageQuality": 74
  }
}
```

### 8. exercises/{exerciseId} (Global)

Exercise metadata (not user-specific).

```json
{
  "exerciseId": "squat",
  "name": "Barbell Squat",
  "category": "strength | mobility | cardio | compound",
  "targetMuscles": ["quadriceps", "glutes", "hamstrings"],
  "difficulty": "intermediate",
  
  // Ideal form parameters
  "formCriteria": {
    "minDepthAngle": 90,
    "kneeTrackingTolerance": 15,
    "backAngleTolerance": 20
  },
  
  // Phase timing guidelines
  "phaseTiming": {
    "eccentricMin": 1000,
    "eccentricIdeal": 2000,
    "eccentricMax": 4000,
    "concentricMin": 800,
    "concentricIdeal": 1500,
    "concentricMax": 3000
  },
  
  // Population statistics (for percentile calc)
  "populationStats": {
    "qualityMean": 68,
    "qualityStd": 15,
    "updated": "timestamp"
  }
}
```

---

## Indexing Strategy

### Composite Indexes Required

```
// Session queries
users/{userId}/sessions:
  - (status, startedAt DESC)
  - (exerciseId, startedAt DESC)
  - (startedAt DESC)

// Rep queries (within session)
users/{userId}/sessions/{sessionId}/reps:
  - (repIndex ASC)
  - (zone, repIndex ASC)
  - (isOutlier, repIndex ASC)
```

### Automatic Indexes
- userId, sessionId (document IDs)
- All timestamp fields

---

## Read/Write Cost Optimization

### Design Decisions

1. **Denormalization**: Session document contains `repSummary` to avoid reading all reps
2. **Compressed embeddings**: 128 floats → base64 (~700 bytes vs 2KB JSON)
3. **Sampled fatigue curve**: Store 5-10 samples, not per-rep
4. **Batch rep writes**: Client batches 5-10 reps before write
5. **Capability history**: Rolling 12-week window, not infinite

### Estimated Costs (per session)

| Operation | Reads | Writes |
|-----------|-------|--------|
| Start session | 1 | 1 |
| Per rep (batched 5) | 0 | 1 |
| End session | 1 | 2 |
| Load history (10 sessions) | 10 | 0 |
| Load session detail | 2 | 0 |
| **Typical 45-rep session** | **~5** | **~12** |

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FIZI Data Flow                               │
└─────────────────────────────────────────────────────────────────────┘

┌──────────────┐    WebSocket     ┌──────────────┐    REST API    ┌──────────────┐
│   Camera     │ ───────────────▶ │   Backend    │ ◀────────────▶ │   Firestore  │
│   (Frames)   │                  │   (FastAPI)  │                │   (Persist)  │
└──────────────┘                  └──────────────┘                └──────────────┘
                                         │
                                         │ ML Processing
                                         ▼
                                  ┌──────────────┐
                                  │  ML Models   │
                                  │  (Embedding) │
                                  └──────────────┘
                                         │
              ┌──────────────────────────┼──────────────────────────┐
              │                          │                          │
              ▼                          ▼                          ▼
       ┌──────────────┐          ┌──────────────┐          ┌──────────────┐
       │ Live Metrics │          │  Rep Data    │          │  Session     │
       │ (WebSocket)  │          │  (Batched)   │          │  Summary     │
       └──────────────┘          └──────────────┘          └──────────────┘
              │                          │                          │
              │         ┌────────────────┼────────────────┐         │
              │         │                │                │         │
              ▼         ▼                ▼                ▼         ▼
       ┌─────────────────────────────────────────────────────────────────┐
       │                         Frontend (React)                        │
       │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
       │  │ Session     │  │ Local       │  │ Persistence │             │
       │  │ Store       │  │ Storage     │  │ Queue       │             │
       │  │ (Zustand)   │  │ (IndexedDB) │  │ (Offline)   │             │
       │  └─────────────┘  └─────────────┘  └─────────────┘             │
       │         │                │                │                     │
       │         └────────────────┼────────────────┘                     │
       │                          │                                      │
       │                          ▼                                      │
       │                  ┌─────────────┐                                │
       │                  │  Firestore  │  ◀─── Offline Sync            │
       │                  │  SDK        │                                │
       │                  └─────────────┘                                │
       └─────────────────────────────────────────────────────────────────┘
```

---

## MVP vs Scale-Ready Split

### MVP (Week 1-2)
- [ ] User profile document
- [ ] Session documents (no subcollection reps)
- [ ] Basic capability tracking
- [ ] Session history list
- [ ] Offline write queue

### Scale-Ready (Week 3-4)
- [ ] Rep subcollections with batched writes
- [ ] Compressed embeddings
- [ ] Baseline versioning
- [ ] Streak calculations
- [ ] Personal records
- [ ] Anti-cheat markers
- [ ] Population percentiles

### Future (Post-MVP)
- [ ] Real-time leaderboards
- [ ] Social features (share PRs)
- [ ] Coach dashboard
- [ ] Export/import data
- [ ] GDPR deletion endpoint

---

## Security Rules Summary

See `firestore.rules` for full implementation.

Key principles:
1. Users can only read/write their own data
2. Exercise metadata is read-only for users
3. Validation on write (schema enforcement)
4. Rate limiting via Cloud Functions
5. Anti-cheat validation on backend only
