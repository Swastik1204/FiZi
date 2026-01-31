# FIZI Design System & UX Guidelines

**Version:** 1.0  
**Design Vision:** Formula 1 Telemetry × Cyberpunk × Elite Training Lab  
**Core Pillars:** Sporty, Futuristic, High-Performance, Clarity

---

## 1. Visual Identity

### Color Palette
The FIZI palette is aggressive, high-contrast, and optimized for dark-mode environments (gyms, evening runs, VR).

#### Primary Colors (Brand & Action)
*   **FIZI Red (Primary):** The heartbeat of the app. Used for primary actions, active states, and high-intensity metrics.
    *   `fizi-500` (#ef4444): Main action color.
    *   `fizi-600` (#dc2626): Hover states / gradients.
    *   `fizi-950` (#450a0a): Background tints / glow bases.
    *   *Usage:* "Start Workout", Heart Rate > 160bpm, Critical Alerts.

#### Backgrounds (The Lab)
*   **Carbon (Base):** Deep, cool greys/blacks. Provides the "tech" substrate.
    *   `carbon-950` (#030712): Global background. Deepest void.
    *   `carbon-900` (#111827): Card backgrounds, sidebars.
    *   `carbon-800` (#1f2937): Inputs, borders, separators.
    *   *Usage:* Layering depth. Never use pure black (#000000) for UI surfaces, only for shadows.

#### Semantic Accents (Data Layers)
*   **Volt (Data/Neutral):** `#0ea5e9` - Used for time, distance, strictly numerical data.
*   **Pulse (Success/Rhythm):** `#22c55e` - Used for "Good Rep", "In Zone", symmetry alignment.
*   **Flare (Warning/Limit):** `#f59e0b` - Used for "Form Drifting", approaching fatigue limit.

### Typography
A mix of technical display and rigorous utility.

*   **Headings:** `Rajdhani`
    *   *Style:* Uppercase, Bold/SemiBold, variable tracking.
    *   *Usage:* Screen titles, big metric labels (e.g., "POWER", "VELOCITY").
    *   *Feel:* Industrial, HUD, Sci-fi.
*   **Body:** `Inter`
    *   *Style:* Regular/Medium. High x-height for readability.
    *   *Usage:* Instructions, settings, narrative text.
*   **Data:** `JetBrains Mono`
    *   *Style:* Monospaced.
    *   *Usage:* Counters, timers, coordinate data, debug stats. Prevents layout shift during rapid number changes.

### Visual Effects (Glass & Neon)
*   **Glassmorphism:** Used to separate layers without feeling "heavy".
    *   *Rule:* Background `carbon-900` at 50-70% opacity + `backdrop-blur-md` or `xl`.
    *   *Border:* 1px solid `white/10` (top/left) to imitate light source.
*   **Neon / Glow:**
    *   *Active Elements:* `box-shadow: 0 0 15px var(--color-fizi-500-30)`
    *   *Critical Data:* Text shadow for improved visibility against complex camera feeds.

---

## 2. UI Component Design

### Buttons
*   **Primary (The Igniter):**
    *   Gradient `fizi-500` to `fizi-600`.
    *   Slight inner bevel (highlight top 1px).
    *   Hover: Increased brightness + glow expansion.
    *   Shape: 4px rounded corners or angled "cut" corners (chamfered).
*   **Ghost (Secondary):**
    *   Transparent bg + `carbon-700` border + Text `white`.
    *   Hover: `carbon-800` bg + `fizi-400` border.
*   **Danger (Destructive):**
    *   Dark red bg `fizi-900/50` + Red border + Red text.

### Progress & Meters
*   **Fatigue Meter (The Tachometer):**
    *   Curved (arc) or vertical bar.
    *   *Gradient:* Green (Fresh) -> Yellow (Build-up) -> Red (Failure threshold).
    *   *Interaction:* Pulses when entering the red zone.
*   **Rep Quality (The Feedback Loop):**
    *   Instantaneous bar graph next to the rep counter.
    *   Fills left-to-right.
    *   Color changes dynamic based on score: Pulse (Perfect) vs Flare (Sloppy).

### Skeleton Overlays (The Digital Twin)
*   **Joints:**
    *   Rendered as spheres or nodes.
    *   *Color:* Mapped to confidence (Opacity) or stress (Heatmap).
    *   *Red Node:* High joint stress or incorrect angle.
    *   *Green Node:* Optimal alignment.
*   **Bones/Linkages:**
    *   Thin, semi-transparent lines `white/50`.
    *   Thickness increases if the body part is the focus of the exercise (e.g., thicker leg lines during squats).

---

## 3. Motion & Microinteractions

### Core Animations
1.  **Rep Completion:**
    *   *Visual:* A "shockwave" ring expands from the rep counter or center screen.
    *   *Haptic:* Sharp, short impulse (10ms).
    *   *Timing:* 300ms ease-out.
2.  **Posture Correction (The Glitch):**
    *   If form deviates > threshold: The skeleton overlay "glitches" (slight lateral shift or color strobe) to grab attention without covering view.
    *   *UI:* Relevant metric (e.g., knee angle) scales up 1.1x and turns Red/Flare.
3.  **Fatigue Escalation:**
    *   As fatigue > 80%: Introduce subtle vignetting (red tint) at screen edges (Tunnel vision effect).
    *   Heart rate beat animation syncs with actual BPM.

### Interaction Rules
*   **Don't:** Flash full screen white (causes eye strain in dark environments).
*   **Do:** Use "breathing" animations for resting states (e.g., "Ready to start").
*   **Perf:** Animations must run at 60fps. Use CSS transforms, avoid layout thrashing.

---

## 4. Screen-by-Screen UX Flow

### 1. Starting a Session ("The Launch")
*   **Goal:** Psych up the user, confirm safety space.
*   **Flow:**
    1.  Select Workout.
    2.  "Calibrating Space" (Camera feed with grid overlay).
    3.  User steps into silhouette.
    4.  3... 2... 1... (Large, centered, heavy Rajdhani font).
    5.  GO. (Sound effect: Air lock release or bass drop).

### 2. Performing Reps (HUD Mode)
*   **Cognitive Load:** Minimal.
*   **Primary Vision:** Video feed / Mirror + Rep Counter.
*   **Peripheral Vision:** Fatigue bar (left), Velocity/Tempo (right).
*   **Feedback:** Silence means good. Audio cues or visual flares only on deviation.

### 3. Real-time Correction
*   **Scenario:** User's knees cave in during squat.
*   **Reaction:**
    1.  Knee joints on skeleton turn Red.
    2.  Text toast appears: "Push Knees Out".
    3.  Arrow ghosts overlay on video showing outward force vector.
*   **Resolution:** When corrected, joints turn Green, "Good Fix" toast appears briefly.

### 4. Session Review ("The Debrief")
*   **Visuals:** Heatmap of body showing muscle usage/stress.
*   **Data:**
    *   "Power Output" graph.
    *   "Form Consistency" score (0-100%).
*   **Navigation:** Scrubber timeline to jump to "Best Rep" and "Worst Rep".

---

## 5. Accessibility & Safety

### Accessibility Options
*   **Colorblind Mode:**
    *   Replaces Red/Green indicators with Shape/Texture differences.
    *   *Error:* Dashed lines or triangles.
    *   *Success:* Solid lines or circles.
    *   *Palette shift:* Blue/Orange instead of Red/Green.
*   **High Contrast:** Removes glassmorphism transparency, solid black backgrounds.

### Safety Features (VR/AR context)
*   **Motion Sickness:** Ensure a static reference frame (horizon line or grid floor) is always visible.
*   **Fatigue Mode:** If user performance drops wildly (dizziness/injury risk), interface simplifies to just "STOP" and "BREATHE".
*   **Glanceability:** Text sizes scale up if the user is further from the camera/screen.
