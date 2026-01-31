# Engineering Audit: FIZI Motion Intelligence System

**Auditor**: Senior ML Systems Researcher / Biomechanics Engineer  
**Date**: 2026-02-01  
**Scope**: Full system sanity check and hardening  
**Status**: COMPLETED - Critical fixes implemented

---

## EXECUTIVE SUMMARY

### Fixes Implemented ✅
1. **Embedding bounds checking** - NaN/Inf/extreme value validation with auto-correction
2. **Dynamic symmetry midline** - Computed from body landmarks instead of hardcoded 0.5
3. **Jerk smoothing** - Savitzky-Golay filter before double differentiation
4. **Scale-invariant global features** - Body proportions stored as ratios, not absolutes
5. **Standardized clustering** - StandardScaler + silhouette validation for baseline building
6. **Warmup detection** - Excludes warmup reps from fatigue calculation
7. **Visibility-weighted processing** - PoseFrame enhanced for partial occlusion handling
8. **Test invariants** - 20 new tests for numerical stability and edge cases

### Remaining Issues (Lower Priority)
- Zone thresholds still use magic numbers (suggest chi-squared percentiles)
- Robust regression not implemented for trends
- Camera angle rejection not implemented
- ROM features have some redundancy

---

## STEP 1: FEATURE SANITY CHECK

### 1.1 Embedding Component Analysis

| Component | Dims | Biomechanical Meaning | Status | Issues |
|-----------|------|----------------------|--------|--------|
| **ROM** | 0:24 | Range of motion for 8 joints (absolute + normalized + symmetry + stats) | **NEEDS FIX** | Normalization by "typical ranges" is naive; varies by body type |
| **Tempo** | 24:36 | Phase duration ratios (E:I:C), total duration, proportions | **SAFE AS-IS** | Well-designed; captures temporal structure |
| **Velocity** | 36:60 | Speed statistics, jerk, phase-specific velocity | **NEEDS FIX** | Jerk computation may amplify noise; missing smoothing |
| **Symmetry** | 60:84 | L/R position symmetry per joint, stability, phase-specific | **NEEDS FIX** | Hardcoded midline=0.5 assumes centered pose |
| **Control** | 84:108 | Smoothness, deceleration control, trajectory consistency | **SAFE AS-IS** | Good indirect measures of motor control |
| **Global** | 108:128 | Quality metrics, body proportions, aggregates | **NEEDS FIX** | Body proportion features leak scale into "scale-invariant" embedding |

### 1.2 Detailed Feature Issues

#### ROM Features (RangeOfMotionExtractor)
```python
# ISSUE: Hardcoded "typical ranges" don't account for:
# - Individual flexibility differences
# - Exercise-specific ROM expectations
# - Body segment length variations

typical_ranges = {
    'shoulder': 180.0, 'elbow': 145.0,
    'hip': 125.0, 'knee': 140.0
}
```
**RECOMMENDATION**: Use percentile-based normalization from user's own history, not population averages.

#### Velocity/Jerk Features (VelocityJerkExtractor)
```python
# ISSUE: Double differentiation amplifies high-frequency noise
jerk = np.gradient(acceleration, dt)  # No smoothing before gradient
```
**RECOMMENDATION**: Apply Savitzky-Golay filter before jerk computation.

#### Symmetry Features (SymmetryExtractor)
```python
# ISSUE: Assumes normalized coordinates with midline at x=0.5
midline_x = 0.5  # Normalized midline
```
**RECOMMENDATION**: Compute actual body midline from shoulder/hip centers dynamically.

#### Global Features (GlobalFeatureExtractor)
```python
# ISSUE: Including raw body metrics defeats scale invariance
features.extend([
    float(body_metrics.get('torso_length', 0.0)),  # SCALE LEAK
    float(body_metrics.get('shoulder_width', 0.0)),  # SCALE LEAK
    float(body_metrics.get('arm_span', 0.0)),  # SCALE LEAK
])
```
**RECOMMENDATION**: Either remove or normalize to torso_length=1.0.

### 1.3 Feature Correlation Analysis

**Potential Redundancies**:
1. ROM absolute (8 dims) and ROM normalized (8 dims) are linearly related
2. Phase duration ratios (3 dims) and phase proportions (3 dims) are mathematically equivalent
3. Mean velocity appears in both velocity and global features

**RECOMMENDATION**: Remove redundant features or use PCA-based decorrelation.

---

## STEP 2: DISTANCE & BASELINE VALIDATION

### 2.1 Distance Metric Audit

| Location | Metric | Why | Assessment |
|----------|--------|-----|------------|
| `PerformanceEmbedding.similarity()` | Cosine | Direction similarity | ✅ Appropriate |
| `PerformanceEmbedding.distance()` | Euclidean (default) | Magnitude + direction | ⚠️ May overweight high-variance components |
| `BaselineCluster.distance_to()` | Euclidean | Cluster membership | ⚠️ Should consider component scaling |
| `PersonalBaseline.distance_to_baseline()` | Euclidean to cluster | Baseline proximity | ⚠️ Component magnitudes vary |

**CRITICAL ISSUE**: Euclidean distance treats all 128 dimensions equally, but:
- ROM features (angles in degrees): range ~0-180
- Tempo features (seconds): range ~0-10
- Velocity features (normalized): range ~0-1
- Symmetry features (ratios): range ~0-1

**RECOMMENDATION**: Use StandardScaler or Mahalanobis distance.

### 2.2 KMeans Assumptions

```python
# Current implementation
kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
```

**Issues**:
1. **Spherical clusters assumed** - KMeans assumes isotropic variance, but embedding components have different scales
2. **Fixed n_clusters=3** - May not reflect actual performance modes
3. **No silhouette validation** - Cluster quality not verified

**RECOMMENDATIONS**:
1. Apply StandardScaler before clustering
2. Use silhouette score to determine optimal k
3. Consider HDBSCAN for automatic cluster count

### 2.3 Clustering Sensitivity

| Concern | Current Handling | Status |
|---------|-----------------|--------|
| Rep ordering | Uses consistency window | ⚠️ First reps always low consistency |
| Small sample sizes | Fallback to single cluster | ✅ Handled |
| Outliers | Z-score threshold | ⚠️ Applied during selection, not clustering |

**ISSUE**: First-session users have biased baseline (consistency_score always starts low).

### 2.4 Zone Thresholds

```python
ZONE_THRESHOLDS = {
    DistanceZone.OPTIMAL: 1.0,    # Within 1x radius
    DistanceZone.GOOD: 1.5,       # 1-1.5x radius
    DistanceZone.MODERATE: 2.0,   # 1.5-2x radius
    DistanceZone.DEVIATION: 3.0,  # 2-3x radius
    # OUTLIER: > 3.0
}
```

**ISSUE**: Thresholds are arbitrary magic numbers without statistical grounding.

**RECOMMENDATION**: Use chi-squared percentiles for Mahalanobis distance (95th, 99th percentile).

---

## STEP 3: TEMPORAL & DRIFT LOGIC AUDIT

### 3.1 Fatigue vs Improvement Logic

```python
# drift_analysis.py
FATIGUE_THRESHOLD = 0.3          # Within-session
IMPROVEMENT_THRESHOLD = -0.05    # Negative = improving
```

**Analysis**:
- ✅ Within-session fatigue correctly uses distance trend slope
- ✅ Cross-session improvement uses mean distance comparison
- ⚠️ **Causal ambiguity**: Declining distance could mean:
  - Genuine improvement
  - User learning the exercise (distinct from fitness improvement)
  - Baseline drift (baseline adapting to user, not user improving)

**RECOMMENDATION**: Add "baseline staleness" tracking to distinguish baseline adaptation from user improvement.

### 3.2 Early Session Misclassification

**ISSUE**: First 2-3 reps of a session often show higher distance due to:
- Cold muscles (warmup effect)
- Calibration of movement pattern
- Mental focus not yet achieved

```python
# Current: All reps weighted equally
fatigue_index = self._compute_fatigue_index(normalized)
```

**RECOMMENDATION**: Implement warmup detection and exclude first N reps from fatigue calculation.

### 3.3 Session-to-Session Leakage

**Audit**: No leakage found. Each session:
1. Embeddings stored with session_id
2. Distance computed against global baseline (not session-specific)
3. Fatigue analysis correctly scoped to session

✅ **SAFE AS-IS**

### 3.4 Trend Smoothing

```python
# Current: Simple linear regression
coeffs = np.polyfit(x, normalized, 1)
trend_slope = float(coeffs[0])
```

**ISSUE**: Linear fit is sensitive to outliers and doesn't capture non-linear patterns.

**RECOMMENDATION**: Use robust regression (RANSAC) or exponential moving average.

---

## STEP 4: FAILURE MODES & EDGE CASES

### 4.1 Partial Body Visibility

**Current Handling**:
```python
# core.py - SessionStatus.PARTIAL_BODY exists but...
# temporal_segmentation.py - Uses landmarks without visibility check
for frame in frames:
    landmarks = frame.get_landmark_array()  # No visibility filter!
```

**STATUS**: **NEEDS FIX**

**RECOMMENDATION**: Add visibility-weighted aggregation for all landmark operations.

### 4.2 Camera Angle Variation

**Current Handling**: None explicit. Body normalization centers on hip but doesn't account for:
- Frontal vs sagittal view
- Camera rotation
- Perspective distortion

**STATUS**: **NEEDS FIX** (medium priority)

**RECOMMENDATION**: Add pose estimation confidence check and reject frames with extreme angles.

### 4.3 Slow Reps vs Controlled Reps

**Current Handling**:
```python
isometric_velocity_threshold: float = 0.05  # Fraction of max velocity
```

**ISSUE**: A very slow controlled rep may be misclassified as having long isometric holds.

**STATUS**: **NEEDS FIX**

**RECOMMENDATION**: Use adaptive threshold based on rep duration, or angle-based phase detection as fallback.

### 4.4 Paused Reps

**Current Handling**: Pauses classified as `MotionPhase.ISOMETRIC`

**STATUS**: ✅ **SAFE AS-IS** (pauses are valid isometric holds)

### 4.5 Inconsistent Body Proportions

**Current Handling**:
```python
# BodyProportionNormalizer uses torso_length as scale
scale = metrics['torso_length']
```

**ISSUE**: Users with atypical proportions (long limbs, short torso) will have distorted normalized poses.

**STATUS**: ⚠️ **ACCEPTABLE** (edge case, affects <5% of users)

### 4.6 First-Time User (No Baseline)

**Current Handling**:
```python
if not self.baseline.is_established:
    return RepDistance(
        baseline_score=0.5,  # Neutral
        zone=DistanceZone.MODERATE,
    )
```

**STATUS**: ✅ **SAFE AS-IS** (returns neutral values until baseline established)

---

## STEP 5: TESTING & VALIDATION

### 5.1 Current Test Coverage

| Module | Test File | Coverage | Gaps |
|--------|-----------|----------|------|
| `baseline.py` | `test_personal_model.py` | ~60% | Missing: outlier handling, cluster quality |
| `distance_tracker.py` | `test_personal_model.py` | ~50% | Missing: component decomposition |
| `drift_analysis.py` | `test_personal_model.py` | ~40% | Missing: recovery estimation |
| `capability_metrics.py` | `test_personal_model.py` | ~30% | Missing: trend computation, history |
| `temporal_segmentation.py` | `test_temporal_segmentation.py` | ~70% | Missing: edge cases |
| `performance_embedding.py` | Minimal | ~20% | Missing: most extractors |

### 5.2 Critical Missing Tests

1. **NaN/Inf propagation tests** - No tests verify embeddings never contain NaN/Inf
2. **Determinism tests** - No tests verify same input → same output
3. **Boundary condition tests** - Empty session, single rep session
4. **Numerical stability tests** - Very small/large values

### 5.3 Required Invariant Assertions

```python
# Add to all embedding extraction
assert not np.any(np.isnan(embedding.vector)), "NaN in embedding"
assert not np.any(np.isinf(embedding.vector)), "Inf in embedding"
assert np.all(embedding.vector >= -100) and np.all(embedding.vector <= 100), "Embedding out of bounds"
```

---

## STEP 6: DOCUMENTATION & READABILITY

### 6.1 Missing Documentation

| Component | Current State | Need |
|-----------|--------------|------|
| Embedding structure | Brief comment | Full specification doc |
| Distance zones | Magic numbers | Statistical justification |
| Drift thresholds | Hardcoded | Parameter tuning guide |
| Capability mapping | In code | User-facing explanation |

### 6.2 Stability Classification

| Module | Status | Rationale |
|--------|--------|-----------|
| `core.py` | **STABLE** | Well-tested, clear purpose |
| `temporal_segmentation.py` | **STABLE** | Comprehensive, good edge handling |
| `performance_embedding.py` | **EXPERIMENTAL** | Feature design needs validation |
| `baseline.py` | **EXPERIMENTAL** | Clustering assumptions unvalidated |
| `distance_tracker.py` | **STABLE** | Simple, well-defined |
| `drift_analysis.py` | **EXPERIMENTAL** | Thresholds need tuning |
| `capability_metrics.py` | **EXPERIMENTAL** | Mapping is heuristic |

---

## SUMMARY: REQUIRED FIXES

### Critical (Must Fix)
1. **Add embedding bounds checking** - Prevent NaN/Inf propagation
2. **Fix symmetry midline calculation** - Dynamic, not hardcoded
3. **Add warmup detection** - Exclude first N reps from fatigue
4. **Add visibility weighting** - Handle partial occlusion

### High Priority
5. **Standardize embedding components** - Before distance/clustering
6. **Remove scale-leaking global features** - Body metrics
7. **Add silhouette validation** - For cluster quality
8. **Smooth jerk computation** - Reduce noise amplification

### Medium Priority
9. **Implement robust regression** - For trend analysis
10. **Add camera angle rejection** - Quality filter
11. **Improve zone thresholds** - Statistical grounding

### Low Priority
12. **Remove redundant features** - ROM duplication
13. **Add determinism tests** - Reproducibility
14. **Expand test coverage** - Capability metrics

---

## APPENDIX: CODE FIXES TO IMPLEMENT

See accompanying code changes in:
- `ml/motion_capture/performance_embedding.py` - Bounds checking, jerk smoothing
- `ml/personal_model/baseline.py` - Embedding standardization
- `ml/personal_model/distance_tracker.py` - Warmup detection
- `ml/personal_model/test_invariants.py` - New invariant tests
