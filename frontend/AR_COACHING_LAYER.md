# FIZI AR Coaching Layer Specification

**Version:** 1.0  
**Purpose:** Prescriptive real-time form guidance using monocular camera  
**Philosophy:** Show HOW to move, not just what's wrong

---

## 1. Ghost Rep Overlay (The "Ideal Twin")

### Concept
A semi-transparent skeleton showing the user's personal best form, temporally aligned with their current rep phase. The user "chases" their ghost.

### Visual Design
```
┌─────────────────────────────────────────┐
│                                         │
│     👤 ← Current pose (solid)           │
│    👻 ← Ghost pose (translucent)        │
│                                         │
│   Ghost leads by ~100ms during          │
│   concentric phase, trails during       │
│   eccentric phase                       │
└─────────────────────────────────────────┘
```

### Rendering Rules
| Property | Value | Rationale |
|----------|-------|-----------|
| Opacity | 30-50% | Visible but not distracting |
| Color | `volt-400` (cyan) | Distinct from body, colorblind-safe |
| Line Width | 2px (thinner than live) | Subordinate to real skeleton |
| Joint Markers | Hollow circles | Differentiate from solid live joints |

### Temporal Alignment
- **Source:** Personal baseline embedding cluster centroid trajectory
- **Phase Sync:** Ghost phase = Current detected phase (setup → eccentric → transition → concentric → lockout)
- **Lead/Lag:** 
  - Concentric: Ghost leads by 50-100ms (pull user forward)
  - Eccentric: Ghost trails by 50ms (encourage control)

### Fading Rules
| Condition | Ghost Opacity | Reason |
|-----------|---------------|--------|
| Form score > 90% | 20% (subtle) | User doesn't need guidance |
| Form score 70-90% | 40% (visible) | Light correction needed |
| Form score < 70% | 60% (prominent) | Active guidance mode |
| Fatigue > 85% | 0% (hidden) | Reduce cognitive load |
| Low confidence | 0% (hidden) | Don't guide with bad data |

### ML → UI Contract
```typescript
interface GhostFrame {
  timestamp: number;
  phase: RepPhase;
  landmarks: PoseLandmark[];  // 33 MediaPipe landmarks
  confidence: number;         // 0-1, baseline match quality
}

interface GhostOverlayData {
  enabled: boolean;
  currentFrame: GhostFrame | null;
  opacityMultiplier: number;  // 0-1, based on form score
  temporalOffset: number;     // ms, positive = ghost leads
}
```

---

## 2. Deviation Vectors (The "Correction Arrows")

### Concept
Directional arrows overlaid on specific joints showing WHERE and HOW MUCH to move. Like a GPS recalculating your route.

### Visual Design
```
         ↗ (arrow pointing to correct position)
        /
       ●──────○
      current  target
      
Arrow properties:
- Origin: Current joint position
- Direction: Vector to ideal position
- Length: Proportional to deviation magnitude
- Color: Severity gradient (green → yellow → red)
```

### Arrow Encoding
| Deviation | Arrow Length | Color | Pulse |
|-----------|--------------|-------|-------|
| < 5° or 2cm | Hidden | - | - |
| 5-15° | Short (20px) | `pulse-400` | None |
| 15-30° | Medium (40px) | `flare-400` | Slow |
| > 30° | Long (60px) | `fizi-400` | Fast |

### Suppression Rules (Critical for Safety)
```
SUPPRESS correction arrows when:
├── confidence < 0.7 (unreliable pose data)
├── fatigue_index > 0.85 (user is exhausted)
├── phase == "transition" (unstable moment)
├── velocity > threshold (mid-movement, too fast to correct)
├── instability_score > 0.6 (wobbling, balance issues)
└── rep_count < 2 (still calibrating baseline)
```

### Priority Joints (Don't Overwhelm)
Show maximum 2 arrows at once, prioritized by:
1. **Safety-critical joints** (spine, knees under load)
2. **Highest deviation magnitude**
3. **Phase-relevant joints** (hips during squat depth, elbows during press lockout)

### ML → UI Contract
```typescript
interface DeviationVector {
  jointIndex: number;           // MediaPipe landmark index
  jointName: string;            // Human-readable ("left_knee")
  currentPosition: Vector3;     // Current joint position
  targetPosition: Vector3;      // Ideal position from baseline
  deviationMagnitude: number;   // Degrees or centimeters
  deviationType: 'angle' | 'position';
  priority: number;             // 0-1, higher = show first
  correctionText: string;       // "Push knees out", "Chest up"
}

interface DeviationOverlayData {
  enabled: boolean;
  vectors: DeviationVector[];   // Pre-sorted by priority
  maxVisible: number;           // Typically 2
  suppressionReason: string | null;  // For debugging/logging
}
```

---

## 3. Joint Stress Indicators (The "Early Warning System")

### Concept
Highlight joints approaching biomechanical stress limits BEFORE failure. Predictive, not reactive.

### Visual Design
```
Normal Joint:    ○ (hollow, white/grey)
Elevated Stress: ◉ (filled, yellow pulse)
High Stress:     ◉ (filled, red pulse, glow)
Critical:        ◉ (filled, red strobe, haptic)
```

### Stress Calculation Inputs
- **Joint angle** vs. safe ROM limits
- **Velocity** of angle change (jerky = higher stress)
- **Asymmetry** between left/right pairs
- **Historical fatigue** (accumulated stress this session)
- **Phase context** (loaded vs. unloaded positions)

### Phase-Aware Activation
| Phase | Active Stress Joints | Reason |
|-------|---------------------|--------|
| Squat Eccentric | Knees, Hips, Lumbar | Load bearing |
| Squat Concentric | Knees, Ankles | Drive phase |
| Deadlift Lockout | Lumbar, Shoulders | Hyperextension risk |
| Press Eccentric | Shoulders, Elbows | Stretch under load |

### Stress Levels & Response
```typescript
enum StressLevel {
  NORMAL = 0,      // No indicator
  ELEVATED = 1,    // Yellow halo, no text
  HIGH = 2,        // Orange pulse, brief text warning
  CRITICAL = 3     // Red strobe, audio alert, coaching paused
}
```

### ML → UI Contract
```typescript
interface JointStress {
  jointIndex: number;
  jointName: string;
  stressLevel: StressLevel;
  stressValue: number;        // 0-1 normalized
  stressFactors: string[];    // ["angle_limit", "asymmetry"]
  warningText: string | null; // "Knee valgus detected"
}

interface StressOverlayData {
  enabled: boolean;
  joints: JointStress[];
  globalStressIndex: number;  // 0-1, body-wide
  shouldPauseCoaching: boolean;
}
```

---

## 4. Camera Guidance System (The "Setup Assistant")

### Concept
Guide users to position their camera optimally. Bad angles = bad tracking = bad coaching.

### Angle Quality Scoring
```
Score = f(visibility, angle, distance, lighting)

Visibility: % of key joints detected with confidence > 0.8
Angle: Deviation from ideal viewing angle for exercise
Distance: Body coverage in frame (too close/far)
Lighting: Contrast and shadow analysis
```

### Visual Feedback
```
┌─────────────────────────────────────────┐
│  📷 Camera Quality: ████████░░ 78%      │
│                                         │
│  ⚠️ Move camera slightly RIGHT          │
│     Left arm partially occluded         │
│                                         │
│  [Ideal zone overlay on screen]         │
└─────────────────────────────────────────┘
```

### Reposition Hints
| Issue | Hint Text | Icon |
|-------|-----------|------|
| Too close | "Step back or move camera" | ↔️ |
| Too far | "Move closer to camera" | ↔️ |
| Side angle | "Face camera more directly" | 🔄 |
| Occlusion | "Clear space around [body part]" | 👁️ |
| Low light | "Improve lighting if possible" | 💡 |

### Confidence UI During Workout
- **Good (>85%):** No indicator (clean UI)
- **Marginal (70-85%):** Small yellow dot in corner
- **Poor (<70%):** Orange banner: "Tracking limited - results may vary"
- **Critical (<50%):** Red banner: "Cannot track safely - reposition"

### ML → UI Contract
```typescript
interface CameraQuality {
  overallScore: number;        // 0-100
  visibilityScore: number;     // 0-100
  angleScore: number;          // 0-100
  distanceScore: number;       // 0-100
  lightingScore: number;       // 0-100
  
  issues: CameraIssue[];
  repositionHint: string | null;
  idealZone: BoundingBox | null;  // Where user should stand
}

interface CameraIssue {
  type: 'occlusion' | 'angle' | 'distance' | 'lighting';
  severity: 'low' | 'medium' | 'high';
  affectedJoints: string[];
  suggestion: string;
}
```

---

## 5. Safety Rules & Suppression Logic

### Hierarchy of Concerns
```
1. USER SAFETY (always highest priority)
   └── Never encourage movement when unstable
   └── Pause coaching on critical joint stress
   └── Reduce stimuli when fatigued

2. DATA QUALITY
   └── Don't guide with low-confidence data
   └── Suppress during occlusion
   └── Wait for baseline establishment

3. COGNITIVE LOAD
   └── Maximum 2 correction vectors
   └── Fade ghost when form is good
   └── No overlays during rest periods
```

### Global Suppression Conditions
```typescript
interface SafetyState {
  // Suppression flags
  suppressGhost: boolean;
  suppressVectors: boolean;
  suppressStress: boolean;
  
  // Reasons (for logging/debugging)
  suppressionReasons: string[];
  
  // Severity
  safetyLevel: 'normal' | 'caution' | 'warning' | 'critical';
}

function calculateSafetyState(metrics: LiveMetrics): SafetyState {
  const reasons: string[] = [];
  
  // Confidence check
  if (metrics.poseConfidence < 0.7) {
    reasons.push('low_pose_confidence');
  }
  
  // Fatigue check
  if (metrics.fatigueIndex > 0.85) {
    reasons.push('high_fatigue');
  }
  
  // Stability check
  if (metrics.instabilityScore > 0.6) {
    reasons.push('unstable_posture');
  }
  
  // Phase check
  if (metrics.currentPhase === 'transition') {
    reasons.push('transition_phase');
  }
  
  // Baseline check
  if (metrics.repCount < 2) {
    reasons.push('insufficient_baseline');
  }
  
  return {
    suppressGhost: reasons.length > 0,
    suppressVectors: reasons.includes('unstable_posture') || 
                     reasons.includes('high_fatigue') ||
                     reasons.includes('low_pose_confidence'),
    suppressStress: false,  // Always show safety warnings
    suppressionReasons: reasons,
    safetyLevel: calculateSafetyLevel(reasons)
  };
}
```

### Fatigue-Aware Intensity
| Fatigue Level | Coaching Intensity | Rationale |
|---------------|-------------------|-----------|
| 0-50% | Full (ghost + vectors + audio) | User is fresh, can process |
| 50-70% | Reduced (ghost + critical vectors only) | Preserve focus for effort |
| 70-85% | Minimal (critical warnings only) | Don't distract exhausted user |
| 85%+ | Safety only (stress indicators) | Protect from injury |

---

## 6. Update Frequencies & Performance

### Rendering Layers
| Layer | Update Rate | Reason |
|-------|-------------|--------|
| Live Skeleton | 30 fps | Matches camera input |
| Ghost Overlay | 30 fps | Must sync with live |
| Deviation Vectors | 10 fps | Slower = less jitter |
| Stress Indicators | 15 fps | Balance responsiveness/stability |
| Camera Quality | 1 fps | Slow-changing metric |
| UI Text/Toasts | On change | Event-driven |

### Performance Budgets
- **Total overlay render:** < 8ms per frame
- **ML inference:** < 30ms (separate thread/worker)
- **Memory (overlays):** < 50MB

---

## 7. MVP vs Future Features

### MVP (Phase 1)
- [x] Ghost overlay with phase sync
- [x] Basic deviation vectors (top 2 joints)
- [x] Joint stress coloring (3 levels)
- [x] Camera quality score (single number)
- [x] Basic suppression (confidence, fatigue)

### Phase 2 (Near-term)
- [ ] Temporal offset adjustment for ghost
- [ ] Predictive stress (before failure)
- [ ] Audio coaching cues
- [ ] Haptic feedback integration
- [ ] Exercise-specific joint priorities

### Phase 3 (Future)
- [ ] AR glasses integration (true 3D overlay)
- [ ] Depth sensor fusion (if available)
- [ ] Multi-person coaching
- [ ] Real-time form replay ("instant replay")
- [ ] Voice commands ("show ghost", "hide arrows")

---

## 8. Visual Reference

```
┌────────────────────────────────────────────────────────────┐
│ FIZI - Squat Session                    📷 92%  ❤️ 145bpm │
├────────────────────────────────────────────────────────────┤
│                                                            │
│                    ┌─────────┐                             │
│                    │  HEAD   │                             │
│                    └────┬────┘                             │
│              ┌──────────┼──────────┐                       │
│              │     SHOULDERS      │                        │
│              └──────────┬─────────┘                        │
│        Ghost →  👻      │      👤  ← Live                  │
│                    ┌────┴────┐                             │
│                    │  SPINE  │ ← Yellow pulse (stress)     │
│                    └────┬────┘                             │
│              ┌──────────┼──────────┐                       │
│              │       HIPS         │                        │
│              └──────────┬─────────┘                        │
│                   ╱           ╲                            │
│                  ╱   ↗         ╲  ← Correction arrow       │
│            ┌────┴───┐       ┌───┴────┐                     │
│            │ L.KNEE │       │ R.KNEE │ ← Red (high stress) │
│            └────┬───┘       └───┬────┘                     │
│                 │               │                          │
│            ┌────┴───┐       ┌───┴────┐                     │
│            │ L.ANKLE│       │ R.ANKLE│                     │
│            └────────┘       └────────┘                     │
│                                                            │
├────────────────────────────────────────────────────────────┤
│  REP 7/12    ████████░░ 82%    ⚡ FATIGUE ███████░░░ 68%  │
│                                                            │
│  💬 "Push knees out over toes"                             │
└────────────────────────────────────────────────────────────┘
```

---

## 9. Implementation Notes

### Canvas Layering (Z-Index)
```
z-index: 10  - Video feed (bottom)
z-index: 20  - Ghost skeleton
z-index: 30  - Live skeleton  
z-index: 40  - Deviation vectors
z-index: 50  - Stress indicators
z-index: 60  - Text overlays / toasts
z-index: 70  - Camera guidance (during setup only)
```

### Color Constants
```css
--ghost-color: var(--color-volt-400);      /* #38bdf8 */
--vector-safe: var(--color-pulse-400);     /* #4ade80 */
--vector-warn: var(--color-flare-400);     /* #fbbf24 */
--vector-danger: var(--color-fizi-400);    /* #f87171 */
--stress-elevated: var(--color-flare-400); /* #fbbf24 */
--stress-high: var(--color-fizi-500);      /* #ef4444 */
--stress-critical: var(--color-fizi-400);  /* #f87171 + strobe */
```
