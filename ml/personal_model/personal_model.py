"""
Personal Performance Model
==========================
Unified interface for personal performance modeling.

Combines:
- Baseline building and tracking
- Distance-to-baseline computation
- Drift analysis (fatigue vs improvement)
- Capability metrics extraction
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .baseline import PersonalBaseline, BaselineConfig, BaselineCluster
from .distance_tracker import DistanceTracker, RepDistance, SessionDistances, DistanceZone
from .drift_analysis import DriftAnalyzer, DriftPattern, DriftType, FatigueSignal, ImprovementSignal
from .capability_metrics import CapabilityMetrics, CapabilityProfile, CapabilityType, CapabilityTrend


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class PerformanceSnapshot:
    """
    Snapshot of performance for a single rep.
    
    Attributes:
        rep_index: Index within session
        timestamp: When rep occurred
        distance: Distance metrics
        capabilities: Capability profile
        zone: Performance zone
        baseline_score: Score vs baseline (0-1)
        feedback: Generated feedback messages
    """
    rep_index: int
    timestamp: datetime
    distance: RepDistance
    capabilities: CapabilityProfile
    zone: DistanceZone
    baseline_score: float
    feedback: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'rep_index': self.rep_index,
            'timestamp': self.timestamp.isoformat(),
            'distance': self.distance.to_dict(),
            'capabilities': self.capabilities.to_dict(),
            'zone': self.zone.value,
            'baseline_score': self.baseline_score,
            'feedback': self.feedback,
        }


@dataclass
class SessionAnalysis:
    """
    Complete analysis for a workout session.
    
    Attributes:
        session_id: Session identifier
        start_time: When session started
        end_time: When session ended
        n_reps: Number of reps
        snapshots: Per-rep snapshots
        distances: Session distance analysis
        drift: Drift analysis
        avg_capability_profile: Average capabilities
        performance_summary: Summary metrics
    """
    session_id: str
    start_time: datetime
    end_time: datetime
    n_reps: int
    snapshots: List[PerformanceSnapshot]
    distances: SessionDistances
    drift: Optional[DriftPattern]
    avg_capability_profile: CapabilityProfile
    performance_summary: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'session_id': self.session_id,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'n_reps': self.n_reps,
            'distances': self.distances.to_dict(),
            'drift': self.drift.to_dict() if self.drift else None,
            'avg_capability_profile': self.avg_capability_profile.to_dict(),
            'performance_summary': self.performance_summary,
        }


@dataclass
class UserProfile:
    """
    Complete user profile for an exercise.
    
    Attributes:
        user_id: User identifier
        exercise_id: Exercise identifier
        baseline_summary: Baseline state summary
        capability_summary: Capability metrics summary
        recent_trend: Recent performance trend
        total_reps: Total reps tracked
        total_sessions: Total sessions tracked
        created_at: When profile was created
        updated_at: Last update time
    """
    user_id: str
    exercise_id: str
    baseline_summary: Dict[str, Any]
    capability_summary: Dict[str, Any]
    recent_trend: str
    total_reps: int
    total_sessions: int
    created_at: datetime
    updated_at: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'baseline_summary': self.baseline_summary,
            'capability_summary': self.capability_summary,
            'recent_trend': self.recent_trend,
            'total_reps': self.total_reps,
            'total_sessions': self.total_sessions,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }


# =============================================================================
# Personal Performance Model
# =============================================================================

class PersonalPerformanceModel:
    """
    Unified personal performance model.
    
    Provides a complete interface for:
    1. Building and maintaining personal baselines (unsupervised)
    2. Computing distance-to-baseline per rep
    3. Tracking drift patterns across sessions
    4. Distinguishing fatigue from improvement
    5. Extracting interpretable capability metrics
    
    Usage:
        # Initialize
        model = PersonalPerformanceModel(user_id='user_123', exercise_id='push_up')
        
        # Process reps during a session
        model.start_session('session_1')
        for embedding in session_embeddings:
            snapshot = model.process_rep(embedding)
            print(f"Score: {snapshot.baseline_score:.2f}")
        analysis = model.end_session()
        
        # Get user profile
        profile = model.get_user_profile()
    """
    
    def __init__(
        self,
        user_id: str,
        exercise_id: str,
        config: Optional[BaselineConfig] = None
    ):
        """
        Initialize personal performance model.
        
        Args:
            user_id: Unique user identifier
            exercise_id: Exercise type identifier
            config: Baseline configuration
        """
        self.user_id = user_id
        self.exercise_id = exercise_id
        self.config = config or BaselineConfig()
        
        # Core components
        self.baseline = PersonalBaseline(user_id, exercise_id, self.config)
        self.distance_tracker = DistanceTracker(self.baseline)
        self.drift_analyzer = DriftAnalyzer(self.baseline, self.distance_tracker)
        self.capability_metrics = CapabilityMetrics(self.baseline)
        
        # Session tracking
        self._current_session_id: Optional[str] = None
        self._current_session_embeddings: List[PerformanceEmbedding] = []
        self._current_session_snapshots: List[PerformanceSnapshot] = []
        self._session_start_time: Optional[datetime] = None
        
        # Global tracking
        self._total_reps: int = 0
        self._total_sessions: int = 0
        self._created_at: datetime = datetime.now()
        self._updated_at: datetime = datetime.now()
    
    @property
    def is_baseline_established(self) -> bool:
        """Check if baseline has been established."""
        return self.baseline.is_established
    
    @property
    def reps_until_baseline(self) -> int:
        """Number of reps needed to establish baseline."""
        if self.is_baseline_established:
            return 0
        return max(0, self.config.min_reps_for_baseline - self.baseline.n_reps)
    
    def start_session(self, session_id: str) -> Dict[str, Any]:
        """
        Start a new workout session.
        
        Args:
            session_id: Unique session identifier
            
        Returns:
            Session start information
        """
        if self._current_session_id is not None:
            # Auto-end previous session
            self.end_session()
        
        self._current_session_id = session_id
        self._current_session_embeddings = []
        self._current_session_snapshots = []
        self._session_start_time = datetime.now()
        
        return {
            'session_id': session_id,
            'started_at': self._session_start_time.isoformat(),
            'baseline_established': self.is_baseline_established,
            'reps_until_baseline': self.reps_until_baseline,
        }
    
    def process_rep(
        self,
        embedding: PerformanceEmbedding,
        timestamp: Optional[datetime] = None
    ) -> PerformanceSnapshot:
        """
        Process a single rep and get performance snapshot.
        
        Args:
            embedding: Performance embedding for the rep
            timestamp: When rep occurred
            
        Returns:
            PerformanceSnapshot with all metrics
        """
        if self._current_session_id is None:
            # Auto-start session
            self.start_session(f'auto_session_{datetime.now().timestamp()}')
        
        # Assert session is now started (for type checker)
        assert self._current_session_id is not None
        session_id = self._current_session_id
        
        timestamp = timestamp or datetime.now()
        
        # Update baseline
        baseline_result = self.baseline.add_embedding(
            embedding, 
            session_id,
            timestamp
        )
        
        # Track distance
        rep_distance = self.distance_tracker.track_rep(
            embedding,
            session_id,
            timestamp
        )
        
        # Store embedding for session analysis
        self._current_session_embeddings.append(embedding)
        
        # Compute capability profile
        capability_profile = self.capability_metrics.compute_profile(
            embedding,
            session_embeddings=self._current_session_embeddings,
            timestamp=timestamp
        )
        
        # Generate feedback
        feedback = self._generate_rep_feedback(
            rep_distance, 
            capability_profile,
            baseline_result
        )
        
        # Create snapshot
        snapshot = PerformanceSnapshot(
            rep_index=len(self._current_session_snapshots),
            timestamp=timestamp,
            distance=rep_distance,
            capabilities=capability_profile,
            zone=rep_distance.zone,
            baseline_score=baseline_result.get('baseline_score', 0.5) if 'baseline_score' not in baseline_result else self.baseline.get_baseline_score(embedding),
            feedback=feedback,
        )
        
        self._current_session_snapshots.append(snapshot)
        self._total_reps += 1
        self._updated_at = timestamp
        
        return snapshot
    
    def _generate_rep_feedback(
        self,
        distance: RepDistance,
        capabilities: CapabilityProfile,
        baseline_result: Dict[str, Any]
    ) -> List[str]:
        """Generate feedback for a single rep."""
        feedback = []
        
        # Baseline status
        if baseline_result.get('event') == 'baseline_established':
            feedback.append("🎯 Personal baseline established! Now tracking your performance.")
        
        # Zone-based feedback
        if distance.zone == DistanceZone.OPTIMAL:
            feedback.append("✅ Excellent rep! Right in your performance zone.")
        elif distance.zone == DistanceZone.GOOD:
            feedback.append("👍 Good rep, close to your best.")
        elif distance.zone == DistanceZone.DEVIATION:
            feedback.append("⚠️ This rep deviated from your baseline.")
        elif distance.zone == DistanceZone.OUTLIER:
            feedback.append("🔴 Significant deviation detected. Check your form.")
        
        # Component-specific feedback
        if distance.decomposition:
            worst_component = max(distance.decomposition.items(), key=lambda x: x[1])
            if worst_component[1] > 0.4:  # Component contributes >40% of deviation
                component_map = {
                    'rom': 'range of motion',
                    'tempo': 'timing',
                    'velocity': 'speed',
                    'symmetry': 'balance',
                    'control': 'stability',
                }
                comp_name = component_map.get(worst_component[0], worst_component[0])
                feedback.append(f"Focus on {comp_name} for improvement.")
        
        # Capability feedback (if significant changes)
        for cap, score in capabilities.scores.items():
            if score.trend < -10:  # Declining capability
                feedback.append(f"📉 {cap.value.capitalize()} declining in this session.")
        
        return feedback
    
    def end_session(self) -> Optional[SessionAnalysis]:
        """
        End current session and get analysis.
        
        Returns:
            SessionAnalysis with complete session metrics
        """
        if self._current_session_id is None:
            return None
        
        session_id = self._current_session_id
        end_time = datetime.now()
        
        # Get session distance analysis
        session_distances = self.distance_tracker.analyze_session(session_id)
        
        if session_distances is None:
            # No data
            self._current_session_id = None
            return None
        
        # Add session to drift analyzer
        self.drift_analyzer.add_session(session_id, end_time)
        
        # Get drift analysis
        drift_pattern = self.drift_analyzer.analyze()
        
        # Compute average capability profile
        avg_profile = self._compute_average_capabilities()
        
        # Generate performance summary
        summary = self._generate_session_summary(
            session_distances,
            drift_pattern,
            avg_profile
        )
        
        # Create session analysis
        analysis = SessionAnalysis(
            session_id=session_id,
            start_time=self._session_start_time or end_time,
            end_time=end_time,
            n_reps=len(self._current_session_snapshots),
            snapshots=self._current_session_snapshots.copy(),
            distances=session_distances,
            drift=drift_pattern,
            avg_capability_profile=avg_profile,
            performance_summary=summary,
        )
        
        # Update counters
        self._total_sessions += 1
        self._updated_at = end_time
        
        # Clear session state
        self._current_session_id = None
        self._current_session_embeddings = []
        self._current_session_snapshots = []
        self._session_start_time = None
        
        return analysis
    
    def _compute_average_capabilities(self) -> CapabilityProfile:
        """Compute average capability profile for session."""
        if not self._current_session_snapshots:
            # Return default profile
            return CapabilityProfile(
                scores={},
                overall_score=50.0,
                strengths=[],
                weaknesses=[],
            )
        
        # Average the capability scores
        avg_scores = {}
        for cap in CapabilityType:
            scores = [
                s.capabilities.scores[cap].normalized_score
                for s in self._current_session_snapshots
                if cap in s.capabilities.scores
            ]
            if scores:
                from .capability_metrics import CapabilityScore
                avg_scores[cap] = CapabilityScore(
                    capability=cap,
                    raw_score=float(np.mean(scores)),
                    normalized_score=float(np.mean(scores)),
                    percentile=50.0,
                    trend=0.0,
                    confidence=1.0,
                )
        
        overall = np.mean([s.normalized_score for s in avg_scores.values()]) if avg_scores else 50.0
        
        sorted_caps = sorted(avg_scores.keys(), key=lambda c: avg_scores[c].normalized_score, reverse=True)
        strengths = [c for c in sorted_caps[:2] if avg_scores[c].normalized_score >= 60]
        weaknesses = [c for c in sorted_caps[-2:] if avg_scores[c].normalized_score <= 40]
        
        return CapabilityProfile(
            scores=avg_scores,
            overall_score=float(overall),
            strengths=strengths,
            weaknesses=weaknesses,
        )
    
    def _generate_session_summary(
        self,
        distances: SessionDistances,
        drift: Optional[DriftPattern],
        capabilities: CapabilityProfile
    ) -> Dict[str, Any]:
        """Generate session performance summary."""
        summary = {
            'n_reps': distances.n_reps,
            'optimal_reps': distances.zone_distribution.get(DistanceZone.OPTIMAL, 0),
            'optimal_ratio': distances.optimal_ratio,
            'deviation_ratio': distances.deviation_ratio,
            'mean_baseline_distance': distances.mean_distance,
            'fatigue_index': distances.fatigue_index,
            'trend_slope': distances.trend_slope,
            'best_rep': distances.best_rep_idx,
            'overall_score': capabilities.overall_score,
            'strengths': [s.value for s in capabilities.strengths],
            'weaknesses': [w.value for w in capabilities.weaknesses],
        }
        
        if drift:
            summary['drift_type'] = drift.drift_type.value
            summary['recommendations'] = drift.recommendations
        
        # Grade the session
        if distances.optimal_ratio >= 0.8:
            summary['grade'] = 'A'
        elif distances.optimal_ratio >= 0.6:
            summary['grade'] = 'B'
        elif distances.optimal_ratio >= 0.4:
            summary['grade'] = 'C'
        elif distances.optimal_ratio >= 0.2:
            summary['grade'] = 'D'
        else:
            summary['grade'] = 'F'
        
        return summary
    
    def get_user_profile(self) -> UserProfile:
        """
        Get complete user profile.
        
        Returns:
            UserProfile with all metrics
        """
        return UserProfile(
            user_id=self.user_id,
            exercise_id=self.exercise_id,
            baseline_summary=self.baseline.get_baseline_summary(),
            capability_summary=self.capability_metrics.get_summary(),
            recent_trend=self.distance_tracker.get_historical_trend().get('trend', 'unknown'),
            total_reps=self._total_reps,
            total_sessions=self._total_sessions,
            created_at=self._created_at,
            updated_at=self._updated_at,
        )
    
    def get_capability_radar(self) -> Dict[str, float]:
        """Get capability scores for radar chart visualization."""
        return self.capability_metrics.get_radar_data()
    
    def get_fatigue_status(self) -> FatigueSignal:
        """Get current fatigue status."""
        if self._current_session_id:
            return self.drift_analyzer.analyze_current_session(self._current_session_id)
        elif self.drift_analyzer._session_order:
            return self.drift_analyzer.analyze_current_session(
                self.drift_analyzer._session_order[-1]
            )
        else:
            return FatigueSignal(
                within_session_index=0.0,
                accumulated_fatigue=0.0,
                recovery_estimate=0,
                affected_components=[],
                confidence=0.0
            )
    
    def get_improvement_status(self) -> ImprovementSignal:
        """Get long-term improvement status."""
        return self.drift_analyzer.analyze_improvement()
    
    def compare_to_baseline(
        self,
        embedding: PerformanceEmbedding
    ) -> Dict[str, Any]:
        """
        Compare an embedding to user's baseline.
        
        Args:
            embedding: Embedding to compare
            
        Returns:
            Comparison results
        """
        if not self.is_baseline_established:
            return {
                'baseline_established': False,
                'message': f'Need {self.reps_until_baseline} more reps for baseline',
            }
        
        distance = self.baseline.distance_to_baseline(embedding)
        score = self.baseline.get_baseline_score(embedding)
        within = self.baseline.is_within_baseline(embedding)
        membership = self.baseline.get_cluster_membership(embedding)
        
        return {
            'baseline_established': True,
            'distance': distance,
            'score': score,
            'within_baseline': within,
            'cluster_id': membership.get('cluster_id', -1),
            'percentile': self._estimate_percentile(distance),
        }
    
    def _estimate_percentile(self, distance: float) -> float:
        """Estimate percentile for a distance value."""
        all_distances = self.distance_tracker._all_distances
        
        if len(all_distances) < 5:
            return 50.0
        
        # Lower distance = better, so invert percentile
        percentile = np.sum(np.array(all_distances) >= distance) / len(all_distances) * 100
        return float(percentile)
    
    def export_state(self) -> Dict[str, Any]:
        """Export model state for persistence."""
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'baseline': self.baseline.export_state(),
            'total_reps': self._total_reps,
            'total_sessions': self._total_sessions,
            'created_at': self._created_at.isoformat(),
            'updated_at': self._updated_at.isoformat(),
        }
    
    @classmethod
    def from_state(cls, state: Dict[str, Any]) -> 'PersonalPerformanceModel':
        """Restore model from exported state."""
        model = cls(
            user_id=state['user_id'],
            exercise_id=state['exercise_id'],
        )
        
        # Restore baseline
        model.baseline = PersonalBaseline.from_state(state['baseline'])
        
        # Reinitialize dependent components
        model.distance_tracker = DistanceTracker(model.baseline)
        model.drift_analyzer = DriftAnalyzer(model.baseline, model.distance_tracker)
        model.capability_metrics = CapabilityMetrics(model.baseline)
        
        # Restore counters
        model._total_reps = state.get('total_reps', 0)
        model._total_sessions = state.get('total_sessions', 0)
        
        if state.get('created_at'):
            model._created_at = datetime.fromisoformat(state['created_at'])
        if state.get('updated_at'):
            model._updated_at = datetime.fromisoformat(state['updated_at'])
        
        return model
    
    def save(self, path: str) -> None:
        """Save model to file."""
        with open(path, 'w') as f:
            json.dump(self.export_state(), f, indent=2)
    
    @classmethod
    def load(cls, path: str) -> 'PersonalPerformanceModel':
        """Load model from file."""
        with open(path) as f:
            state = json.load(f)
        return cls.from_state(state)


# =============================================================================
# Convenience Functions
# =============================================================================

def create_model(
    user_id: str,
    exercise_id: str,
    **config_kwargs
) -> PersonalPerformanceModel:
    """
    Create a new personal performance model.
    
    Args:
        user_id: User identifier
        exercise_id: Exercise identifier
        **config_kwargs: BaselineConfig parameters
        
    Returns:
        Configured PersonalPerformanceModel
    """
    config = BaselineConfig(**config_kwargs)
    return PersonalPerformanceModel(user_id, exercise_id, config)


def analyze_session_offline(
    model: PersonalPerformanceModel,
    embeddings: List[PerformanceEmbedding],
    session_id: str = 'offline_session'
) -> Optional[SessionAnalysis]:
    """
    Analyze a complete session offline.
    
    Args:
        model: Personal performance model
        embeddings: List of session embeddings
        session_id: Session identifier
        
    Returns:
        SessionAnalysis or None
    """
    model.start_session(session_id)
    
    for embedding in embeddings:
        model.process_rep(embedding)
    
    return model.end_session()
