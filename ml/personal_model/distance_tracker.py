"""
Distance Tracker
================
Track distance-to-baseline metrics per rep and across sessions.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict
from enum import Enum

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .baseline import PersonalBaseline


# =============================================================================
# Data Structures
# =============================================================================

class DistanceZone(Enum):
    """Zones based on distance to baseline."""
    OPTIMAL = 'optimal'       # Within baseline cluster
    GOOD = 'good'             # Close to baseline (1-1.5x radius)
    MODERATE = 'moderate'     # Moderate deviation (1.5-2x radius)
    DEVIATION = 'deviation'   # Significant deviation (2-3x radius)
    OUTLIER = 'outlier'       # Far from baseline (>3x radius)


@dataclass
class RepDistance:
    """
    Distance metrics for a single rep.
    
    Attributes:
        rep_index: Index within session
        timestamp: When rep occurred
        distance_to_baseline: Raw distance to baseline
        normalized_distance: Distance normalized by baseline radius
        baseline_score: Score from 0-1 (higher = better)
        zone: Distance zone classification
        cluster_id: Nearest baseline cluster
        decomposition: Distance broken down by embedding components
    """
    rep_index: int
    timestamp: datetime
    distance_to_baseline: float
    normalized_distance: float
    baseline_score: float
    zone: DistanceZone
    cluster_id: int = -1
    decomposition: Dict[str, float] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'rep_index': self.rep_index,
            'timestamp': self.timestamp.isoformat(),
            'distance_to_baseline': self.distance_to_baseline,
            'normalized_distance': self.normalized_distance,
            'baseline_score': self.baseline_score,
            'zone': self.zone.value,
            'cluster_id': self.cluster_id,
            'decomposition': self.decomposition,
        }


@dataclass
class SessionDistances:
    """
    Distance analysis for an entire session.
    
    Attributes:
        session_id: Session identifier
        rep_distances: Per-rep distance metrics
        mean_distance: Average distance to baseline
        std_distance: Std deviation of distances
        trend_slope: Slope of distance over reps (+ = getting worse)
        best_rep_idx: Index of best rep
        worst_rep_idx: Index of worst rep
        zone_distribution: Counts per zone
        fatigue_index: Measure of fatigue (0-1)
    """
    session_id: str
    rep_distances: List[RepDistance]
    mean_distance: float
    std_distance: float
    trend_slope: float
    best_rep_idx: int
    worst_rep_idx: int
    zone_distribution: Dict[DistanceZone, int]
    fatigue_index: float = 0.0
    
    @property
    def n_reps(self) -> int:
        return len(self.rep_distances)
    
    @property
    def optimal_ratio(self) -> float:
        """Ratio of reps in optimal zone."""
        if self.n_reps == 0:
            return 0.0
        return self.zone_distribution.get(DistanceZone.OPTIMAL, 0) / self.n_reps
    
    @property
    def deviation_ratio(self) -> float:
        """Ratio of reps in deviation/outlier zones."""
        if self.n_reps == 0:
            return 0.0
        deviations = (
            self.zone_distribution.get(DistanceZone.DEVIATION, 0) +
            self.zone_distribution.get(DistanceZone.OUTLIER, 0)
        )
        return deviations / self.n_reps
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'session_id': self.session_id,
            'n_reps': self.n_reps,
            'mean_distance': self.mean_distance,
            'std_distance': self.std_distance,
            'trend_slope': self.trend_slope,
            'best_rep_idx': self.best_rep_idx,
            'worst_rep_idx': self.worst_rep_idx,
            'zone_distribution': {k.value: v for k, v in self.zone_distribution.items()},
            'fatigue_index': self.fatigue_index,
            'optimal_ratio': self.optimal_ratio,
            'deviation_ratio': self.deviation_ratio,
        }


# =============================================================================
# Distance Tracker
# =============================================================================

class DistanceTracker:
    """
    Track distance-to-baseline metrics over time.
    
    Provides:
    - Per-rep distance computation
    - Zone classification
    - Distance decomposition by embedding component
    - Session-level aggregation
    - Historical distance tracking
    
    Usage:
        tracker = DistanceTracker(baseline)
        
        for embedding in session_embeddings:
            rep_distance = tracker.track_rep(embedding, session_id='sess_1')
        
        session_analysis = tracker.analyze_session('sess_1')
    """
    
    # Zone thresholds (in terms of baseline radius multiplier)
    ZONE_THRESHOLDS = {
        DistanceZone.OPTIMAL: 1.0,
        DistanceZone.GOOD: 1.5,
        DistanceZone.MODERATE: 2.0,
        DistanceZone.DEVIATION: 3.0,
        # OUTLIER: > 3.0
    }
    
    # Embedding component ranges for decomposition
    # Based on PerformanceEmbedding: ROM[0:24], Tempo[24:36], Velocity[36:60], 
    # Symmetry[60:84], Control[84:108], Global[108:128]
    EMBEDDING_COMPONENTS = {
        'rom': (0, 24),
        'tempo': (24, 36),
        'velocity': (36, 60),
        'symmetry': (60, 84),
        'control': (84, 108),
        'global': (108, 128),
    }
    
    def __init__(self, baseline: PersonalBaseline):
        """
        Initialize distance tracker.
        
        Args:
            baseline: Personal baseline to track distance against
        """
        self.baseline = baseline
        
        # Session tracking
        self._current_session: Optional[str] = None
        self._session_reps: Dict[str, List[RepDistance]] = defaultdict(list)
        
        # Historical tracking
        self._all_distances: List[float] = []
        self._distance_history: List[Tuple[datetime, float]] = []
    
    def track_rep(
        self,
        embedding: PerformanceEmbedding,
        session_id: str,
        timestamp: Optional[datetime] = None
    ) -> RepDistance:
        """
        Track distance for a single rep.
        
        Args:
            embedding: Performance embedding for rep
            session_id: Session identifier
            timestamp: When rep occurred
            
        Returns:
            RepDistance with all metrics
        """
        timestamp = timestamp or datetime.now()
        
        # Compute raw distance
        if not self.baseline.is_established:
            # No baseline yet - return neutral metrics but still track
            rep_distance = RepDistance(
                rep_index=len(self._session_reps[session_id]),
                timestamp=timestamp,
                distance_to_baseline=0.0,
                normalized_distance=0.0,
                baseline_score=0.5,
                zone=DistanceZone.MODERATE,
            )
            # Track even without baseline
            self._session_reps[session_id].append(rep_distance)
            self._all_distances.append(0.0)
            self._distance_history.append((timestamp, 0.0))
            self._current_session = session_id
            return rep_distance
        
        distance = self.baseline.distance_to_baseline(embedding)
        
        # Normalize by average baseline radius
        avg_radius = np.mean([c.radius for c in self.baseline._clusters])
        normalized_distance = float(distance / (avg_radius + 1e-6))
        
        # Compute baseline score
        baseline_score = self.baseline.get_baseline_score(embedding)
        
        # Determine zone
        zone = self._classify_zone(normalized_distance)
        
        # Get cluster membership
        membership = self.baseline.get_cluster_membership(embedding)
        cluster_id = membership.get('cluster_id', -1)
        
        # Decompose distance by component
        decomposition = self._decompose_distance(embedding)
        
        # Create record
        rep_distance = RepDistance(
            rep_index=len(self._session_reps[session_id]),
            timestamp=timestamp,
            distance_to_baseline=distance,
            normalized_distance=normalized_distance,
            baseline_score=baseline_score,
            zone=zone,
            cluster_id=cluster_id,
            decomposition=decomposition,
        )
        
        # Track
        self._session_reps[session_id].append(rep_distance)
        self._all_distances.append(distance)
        self._distance_history.append((timestamp, distance))
        self._current_session = session_id
        
        return rep_distance
    
    def _classify_zone(self, normalized_distance: float) -> DistanceZone:
        """Classify distance into zone."""
        for zone, threshold in sorted(
            self.ZONE_THRESHOLDS.items(), 
            key=lambda x: x[1]
        ):
            if normalized_distance <= threshold:
                return zone
        return DistanceZone.OUTLIER
    
    def _decompose_distance(self, embedding: PerformanceEmbedding) -> Dict[str, float]:
        """
        Decompose total distance into component contributions.
        
        Returns contribution of each embedding component to total distance.
        """
        if not self.baseline.is_established:
            return {}
        
        vector = embedding.vector
        centroid = self.baseline._global_centroid
        
        if centroid is None:
            return {}
        
        # Compute component-wise squared differences
        diff_squared = (vector - centroid) ** 2
        total_sq_dist = np.sum(diff_squared) + 1e-6
        
        decomposition = {}
        for component, (start, end) in self.EMBEDDING_COMPONENTS.items():
            component_sq_dist = np.sum(diff_squared[start:end])
            decomposition[component] = float(component_sq_dist / total_sq_dist)
        
        return decomposition
    
    def analyze_session(self, session_id: str) -> Optional[SessionDistances]:
        """
        Analyze distances for entire session.
        
        Args:
            session_id: Session to analyze
            
        Returns:
            SessionDistances with aggregated metrics
        """
        reps = self._session_reps.get(session_id, [])
        
        if not reps:
            return None
        
        distances = [r.distance_to_baseline for r in reps]
        normalized = [r.normalized_distance for r in reps]
        
        # Compute trend
        if len(distances) >= 3:
            x = np.arange(len(distances))
            coeffs = np.polyfit(x, normalized, 1)
            trend_slope = float(coeffs[0])
        else:
            trend_slope = 0.0
        
        # Zone distribution
        zone_dist = defaultdict(int)
        for r in reps:
            zone_dist[r.zone] += 1
        
        # Best/worst reps
        best_idx = int(np.argmin(distances))
        worst_idx = int(np.argmax(distances))
        
        # Fatigue index: compare first third vs last third
        fatigue_index = self._compute_fatigue_index(normalized)
        
        return SessionDistances(
            session_id=session_id,
            rep_distances=reps,
            mean_distance=float(np.mean(distances)),
            std_distance=float(np.std(distances)),
            trend_slope=trend_slope,
            best_rep_idx=best_idx,
            worst_rep_idx=worst_idx,
            zone_distribution=dict(zone_dist),
            fatigue_index=fatigue_index,
        )
    
    def _compute_fatigue_index(self, distances: List[float]) -> float:
        """
        Compute fatigue index comparing early vs late session performance.
        
        Excludes warmup period (first few reps) which typically show higher
        distance due to cold muscles and movement calibration.
        
        Returns:
            0-1 value where higher = more fatigue
        """
        n = len(distances)
        if n < 6:
            return 0.0
        
        # Exclude warmup period (first 2 reps or 10% of session, whichever is larger)
        warmup_reps = max(2, n // 10)
        
        # Work with post-warmup data
        post_warmup = distances[warmup_reps:]
        n_post = len(post_warmup)
        
        if n_post < 4:
            return 0.0
        
        # Compare early post-warmup vs late session
        third = n_post // 3
        early_phase = np.mean(post_warmup[:third])
        late_phase = np.mean(post_warmup[-third:])
        
        # Fatigue = how much worse late phase is vs early phase
        if early_phase < 1e-6:
            return 0.0
        
        fatigue_ratio = (late_phase - early_phase) / early_phase
        
        # Normalize to 0-1 (cap at 100% increase)
        return float(np.clip(fatigue_ratio, 0, 1))
    
    def detect_warmup_period(self, session_id: str) -> Tuple[int, bool]:
        """
        Detect the warmup period in a session.
        
        Warmup is detected when initial reps show higher-than-typical distance
        that stabilizes after a few reps.
        
        Args:
            session_id: Session to analyze
            
        Returns:
            Tuple of (warmup_end_index, warmup_detected)
        """
        reps = self._session_reps.get(session_id, [])
        
        if len(reps) < 5:
            return (0, False)
        
        distances = [r.normalized_distance for r in reps]
        
        # Use change point detection: find where variance stabilizes
        min_warmup = 2
        max_warmup = min(len(distances) // 3, 5)
        
        best_split = min_warmup
        best_score = float('inf')
        
        for split in range(min_warmup, max_warmup + 1):
            early_var = np.var(distances[:split]) if split > 1 else 0
            late_var = np.var(distances[split:]) if len(distances) - split > 1 else 0
            
            # Score: weighted combination (favor stable late phase)
            score = early_var * 0.3 + late_var * 0.7
            
            if score < best_score:
                best_score = score
                best_split = split
        
        # Check if warmup pattern exists (early reps have higher distance)
        early_mean = np.mean(distances[:best_split])
        late_mean = np.mean(distances[best_split:])
        
        warmup_detected = early_mean > late_mean * 1.2  # 20% higher
        
        return (best_split if warmup_detected else 0, bool(warmup_detected))
    
    def get_session_ids(self) -> List[str]:
        """Get all tracked session IDs."""
        return list(self._session_reps.keys())
    
    def get_historical_trend(
        self,
        window: int = 50
    ) -> Dict[str, Any]:
        """
        Analyze historical distance trend across sessions.
        
        Args:
            window: Number of recent reps to consider
            
        Returns:
            Trend analysis dictionary
        """
        if len(self._all_distances) < 5:
            return {'trend': 'insufficient_data', 'slope': 0.0}
        
        # Use recent window
        recent = self._all_distances[-window:]
        x = np.arange(len(recent))
        
        coeffs = np.polyfit(x, recent, 1)
        slope = float(coeffs[0])
        
        # Classify trend
        if abs(slope) < 0.01:
            trend = 'stable'
        elif slope > 0:
            trend = 'declining'  # Distance increasing = performance declining
        else:
            trend = 'improving'  # Distance decreasing = performance improving
        
        return {
            'trend': trend,
            'slope': slope,
            'mean_recent': float(np.mean(recent)),
            'std_recent': float(np.std(recent)),
            'n_samples': len(recent),
        }
    
    def get_component_breakdown(self) -> Dict[str, Dict[str, float]]:
        """
        Get breakdown of distance contributions by component across all sessions.
        """
        all_decomps = [
            r.decomposition 
            for reps in self._session_reps.values() 
            for r in reps
            if r.decomposition
        ]
        
        if not all_decomps:
            return {}
        
        # Average contribution per component
        breakdown = {}
        for component in self.EMBEDDING_COMPONENTS.keys():
            values = [d.get(component, 0) for d in all_decomps]
            breakdown[component] = {
                'mean': float(np.mean(values)),
                'std': float(np.std(values)),
                'max': float(np.max(values)),
            }
        
        return breakdown
    
    def compare_sessions(
        self,
        session_a: str,
        session_b: str
    ) -> Dict[str, Any]:
        """
        Compare distance metrics between two sessions.
        """
        analysis_a = self.analyze_session(session_a)
        analysis_b = self.analyze_session(session_b)
        
        if analysis_a is None or analysis_b is None:
            return {'error': 'One or both sessions not found'}
        
        return {
            'session_a': session_a,
            'session_b': session_b,
            'mean_distance_diff': analysis_b.mean_distance - analysis_a.mean_distance,
            'fatigue_diff': analysis_b.fatigue_index - analysis_a.fatigue_index,
            'optimal_ratio_diff': analysis_b.optimal_ratio - analysis_a.optimal_ratio,
            'improved': analysis_b.mean_distance < analysis_a.mean_distance,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """Get overall tracking summary."""
        return {
            'n_sessions': len(self._session_reps),
            'n_total_reps': len(self._all_distances),
            'baseline_established': self.baseline.is_established,
            'mean_distance': float(np.mean(self._all_distances)) if self._all_distances else 0.0,
            'historical_trend': self.get_historical_trend(),
            'component_breakdown': self.get_component_breakdown(),
        }
