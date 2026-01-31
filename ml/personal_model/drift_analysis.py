"""
Drift Analysis
==============
Distinguish long-term improvement from short-term fatigue.

Analyzes patterns across sessions to separate:
- Within-session fatigue (temporary)
- Cross-session fatigue (accumulated)
- Long-term improvement (positive adaptation)
- Regression (negative long-term trend)
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
from enum import Enum

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .baseline import PersonalBaseline
from .distance_tracker import DistanceTracker, SessionDistances, DistanceZone


# =============================================================================
# Enums and Data Structures
# =============================================================================

class DriftType(Enum):
    """Types of performance drift."""
    IMPROVING = 'improving'           # Getting better over time
    STABLE = 'stable'                 # Maintaining performance
    FATIGUED = 'fatigued'             # Temporary decline (recoverable)
    REGRESSING = 'regressing'         # Long-term decline
    ADAPTING = 'adapting'             # Learning/adapting to exercise


class TimeScale(Enum):
    """Time scales for analysis."""
    WITHIN_SESSION = 'within_session'  # During a single session
    SHORT_TERM = 'short_term'          # Across few sessions (days)
    MEDIUM_TERM = 'medium_term'        # Across weeks
    LONG_TERM = 'long_term'            # Across months


@dataclass
class FatigueSignal:
    """
    Indicators of fatigue.
    
    Attributes:
        within_session_index: Fatigue within current session (0-1)
        accumulated_fatigue: Fatigue built up across sessions
        recovery_estimate: Estimated sessions to recover
        affected_components: Which capabilities are most affected
        confidence: Confidence in fatigue assessment
    """
    within_session_index: float
    accumulated_fatigue: float
    recovery_estimate: int
    affected_components: List[str]
    confidence: float
    
    @property
    def is_fatigued(self) -> bool:
        return self.within_session_index > 0.3 or self.accumulated_fatigue > 0.2
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'within_session_index': self.within_session_index,
            'accumulated_fatigue': self.accumulated_fatigue,
            'recovery_estimate': self.recovery_estimate,
            'affected_components': self.affected_components,
            'confidence': self.confidence,
            'is_fatigued': self.is_fatigued,
        }


@dataclass
class ImprovementSignal:
    """
    Indicators of improvement.
    
    Attributes:
        short_term_delta: Change over recent sessions
        long_term_delta: Change over extended period
        improvement_rate: Rate of improvement per session
        improving_components: Which capabilities are improving
        confidence: Confidence in improvement assessment
    """
    short_term_delta: float  # Negative = improving (distance decreasing)
    long_term_delta: float
    improvement_rate: float
    improving_components: List[str]
    confidence: float
    
    @property
    def is_improving(self) -> bool:
        return self.long_term_delta < -0.05 and self.improvement_rate < 0
    
    @property
    def is_regressing(self) -> bool:
        return self.long_term_delta > 0.1 and self.improvement_rate > 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'short_term_delta': self.short_term_delta,
            'long_term_delta': self.long_term_delta,
            'improvement_rate': self.improvement_rate,
            'improving_components': self.improving_components,
            'confidence': self.confidence,
            'is_improving': self.is_improving,
            'is_regressing': self.is_regressing,
        }


@dataclass
class DriftPattern:
    """
    Complete drift analysis for a user.
    
    Attributes:
        user_id: User identifier
        exercise_id: Exercise identifier
        drift_type: Overall drift classification
        fatigue_signal: Fatigue indicators
        improvement_signal: Improvement indicators
        session_trends: Per-session trend data
        recommendations: Suggested actions
        analysis_time: When analysis was performed
    """
    user_id: str
    exercise_id: str
    drift_type: DriftType
    fatigue_signal: FatigueSignal
    improvement_signal: ImprovementSignal
    session_trends: List[Dict[str, Any]]
    recommendations: List[str]
    analysis_time: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'drift_type': self.drift_type.value,
            'fatigue_signal': self.fatigue_signal.to_dict(),
            'improvement_signal': self.improvement_signal.to_dict(),
            'session_trends': self.session_trends,
            'recommendations': self.recommendations,
            'analysis_time': self.analysis_time.isoformat(),
        }


# =============================================================================
# Drift Analyzer
# =============================================================================

class DriftAnalyzer:
    """
    Analyze performance drift patterns over time.
    
    Distinguishes between:
    1. Short-term fatigue (within session)
    2. Accumulated fatigue (needs rest)
    3. Long-term improvement (adaptation)
    4. Regression (negative trend)
    
    Key principles:
    - Fatigue is temporary and recovers with rest
    - Improvement shows consistent trend across sessions
    - Uses multiple signals to distinguish causes
    """
    
    # Thresholds
    FATIGUE_THRESHOLD = 0.3          # Within-session fatigue index
    ACCUMULATED_FATIGUE_THRESHOLD = 0.2
    IMPROVEMENT_THRESHOLD = -0.05    # Negative = improving
    REGRESSION_THRESHOLD = 0.1
    MIN_SESSIONS_FOR_TREND = 3
    
    # Time windows (in sessions)
    SHORT_TERM_WINDOW = 3
    MEDIUM_TERM_WINDOW = 10
    LONG_TERM_WINDOW = 30
    
    def __init__(
        self,
        baseline: PersonalBaseline,
        distance_tracker: DistanceTracker
    ):
        """
        Initialize drift analyzer.
        
        Args:
            baseline: User's personal baseline
            distance_tracker: Distance tracking instance
        """
        self.baseline = baseline
        self.distance_tracker = distance_tracker
        
        # Session history
        self._session_analyses: Dict[str, SessionDistances] = {}
        self._session_timestamps: Dict[str, datetime] = {}
        self._session_order: List[str] = []
    
    def add_session(
        self,
        session_id: str,
        timestamp: Optional[datetime] = None
    ) -> None:
        """
        Add completed session to analysis.
        
        Args:
            session_id: Session identifier
            timestamp: When session occurred
        """
        analysis = self.distance_tracker.analyze_session(session_id)
        if analysis is None:
            return
        
        self._session_analyses[session_id] = analysis
        self._session_timestamps[session_id] = timestamp or datetime.now()
        
        if session_id not in self._session_order:
            self._session_order.append(session_id)
    
    def analyze_current_session(
        self,
        session_id: str
    ) -> FatigueSignal:
        """
        Analyze fatigue in current session.
        
        Args:
            session_id: Current session identifier
            
        Returns:
            FatigueSignal for current session
        """
        analysis = self.distance_tracker.analyze_session(session_id)
        
        if analysis is None:
            return FatigueSignal(
                within_session_index=0.0,
                accumulated_fatigue=0.0,
                recovery_estimate=0,
                affected_components=[],
                confidence=0.0
            )
        
        # Within-session fatigue from distance trend
        within_session = analysis.fatigue_index
        
        # Check which components are degrading
        affected_components = self._identify_affected_components(analysis)
        
        # Estimate accumulated fatigue from recent sessions
        accumulated = self._estimate_accumulated_fatigue()
        
        # Estimate recovery needed
        recovery_sessions = self._estimate_recovery(within_session, accumulated)
        
        # Confidence based on data quality
        confidence = min(1.0, analysis.n_reps / 10.0)
        
        return FatigueSignal(
            within_session_index=within_session,
            accumulated_fatigue=accumulated,
            recovery_estimate=recovery_sessions,
            affected_components=affected_components,
            confidence=confidence
        )
    
    def _identify_affected_components(
        self,
        analysis: SessionDistances
    ) -> List[str]:
        """Identify which components are most affected by fatigue."""
        if not analysis.rep_distances:
            return []
        
        # Compare first half vs second half decomposition
        n = len(analysis.rep_distances)
        if n < 4:
            return []
        
        mid = n // 2
        first_half = analysis.rep_distances[:mid]
        second_half = analysis.rep_distances[mid:]
        
        # Average decomposition per half
        components = ['rom', 'tempo', 'velocity', 'symmetry', 'control', 'global']
        affected = []
        
        for comp in components:
            first_avg = np.mean([r.decomposition.get(comp, 0) for r in first_half])
            second_avg = np.mean([r.decomposition.get(comp, 0) for r in second_half])
            
            # If component contribution increased significantly
            if second_avg > first_avg * 1.3:
                affected.append(comp)
        
        return affected
    
    def _estimate_accumulated_fatigue(self) -> float:
        """Estimate accumulated fatigue from recent sessions."""
        if len(self._session_order) < 2:
            return 0.0
        
        # Look at recent sessions
        recent = self._session_order[-self.SHORT_TERM_WINDOW:]
        
        fatigue_values = []
        for sess_id in recent:
            if sess_id in self._session_analyses:
                fatigue_values.append(self._session_analyses[sess_id].fatigue_index)
        
        if not fatigue_values:
            return 0.0
        
        # Accumulated fatigue increases if consecutive sessions show fatigue
        # and there's not enough recovery time
        accumulated = np.mean(fatigue_values)
        
        # Check for recovery patterns (days between sessions)
        if len(recent) >= 2:
            for i in range(1, len(recent)):
                prev = self._session_timestamps.get(recent[i-1])
                curr = self._session_timestamps.get(recent[i])
                
                if prev and curr:
                    days_between = (curr - prev).days
                    if days_between < 1:  # Same day sessions
                        accumulated *= 1.2  # Increase accumulated fatigue
                    elif days_between >= 2:  # Rest day
                        accumulated *= 0.8  # Decrease
        
        return float(np.clip(accumulated, 0, 1))
    
    def _estimate_recovery(
        self,
        within_session: float,
        accumulated: float
    ) -> int:
        """Estimate sessions of rest needed for recovery."""
        total_fatigue = within_session * 0.3 + accumulated * 0.7
        
        if total_fatigue < 0.2:
            return 0
        elif total_fatigue < 0.4:
            return 1
        elif total_fatigue < 0.6:
            return 2
        else:
            return 3
    
    def analyze_improvement(self) -> ImprovementSignal:
        """
        Analyze long-term improvement trends.
        
        Returns:
            ImprovementSignal with trend analysis
        """
        if len(self._session_order) < self.MIN_SESSIONS_FOR_TREND:
            return ImprovementSignal(
                short_term_delta=0.0,
                long_term_delta=0.0,
                improvement_rate=0.0,
                improving_components=[],
                confidence=0.0
            )
        
        # Gather mean distances per session
        distances = []
        for sess_id in self._session_order:
            if sess_id in self._session_analyses:
                distances.append(self._session_analyses[sess_id].mean_distance)
        
        if len(distances) < 3:
            return ImprovementSignal(
                short_term_delta=0.0,
                long_term_delta=0.0,
                improvement_rate=0.0,
                improving_components=[],
                confidence=0.0
            )
        
        # Short-term: last few sessions
        short_window = min(self.SHORT_TERM_WINDOW, len(distances))
        short_term_delta = distances[-1] - distances[-short_window]
        
        # Long-term: all sessions
        long_term_delta = distances[-1] - distances[0]
        
        # Improvement rate (slope per session)
        x = np.arange(len(distances))
        coeffs = np.polyfit(x, distances, 1)
        improvement_rate = float(coeffs[0])  # Negative = improving
        
        # Identify improving components
        improving_components = self._identify_improving_components()
        
        # Confidence based on data quantity
        confidence = min(1.0, len(distances) / 10.0)
        
        return ImprovementSignal(
            short_term_delta=short_term_delta,
            long_term_delta=long_term_delta,
            improvement_rate=improvement_rate,
            improving_components=improving_components,
            confidence=confidence
        )
    
    def _identify_improving_components(self) -> List[str]:
        """Identify components showing improvement over time."""
        if len(self._session_order) < 3:
            return []
        
        # Get decomposition trends
        components = ['rom', 'tempo', 'velocity', 'symmetry', 'control', 'global']
        improving = []
        
        for comp in components:
            comp_values = []
            
            for sess_id in self._session_order:
                analysis = self._session_analyses.get(sess_id)
                if analysis and analysis.rep_distances:
                    # Average component contribution in session
                    comp_avg = np.mean([
                        r.decomposition.get(comp, 0) 
                        for r in analysis.rep_distances
                    ])
                    comp_values.append(comp_avg)
            
            if len(comp_values) >= 3:
                # Check if contribution is decreasing (improving)
                x = np.arange(len(comp_values))
                coeffs = np.polyfit(x, comp_values, 1)
                if coeffs[0] < -0.01:  # Negative slope = improving
                    improving.append(comp)
        
        return improving
    
    def classify_drift(self) -> DriftType:
        """
        Classify overall drift pattern.
        
        Returns:
            DriftType classification
        """
        fatigue = self.analyze_current_session(
            self._session_order[-1] if self._session_order else ''
        )
        improvement = self.analyze_improvement()
        
        # Decision logic
        if improvement.is_improving:
            return DriftType.IMPROVING
        
        if improvement.is_regressing:
            if fatigue.is_fatigued:
                return DriftType.FATIGUED  # Might just be fatigue, not regression
            return DriftType.REGRESSING
        
        if fatigue.is_fatigued:
            return DriftType.FATIGUED
        
        # Check for adaptation (improving some components, stable overall)
        if improvement.improving_components and abs(improvement.long_term_delta) < 0.1:
            return DriftType.ADAPTING
        
        return DriftType.STABLE
    
    def get_recommendations(
        self,
        drift_type: DriftType,
        fatigue: FatigueSignal,
        improvement: ImprovementSignal
    ) -> List[str]:
        """Generate actionable recommendations based on analysis."""
        recommendations = []
        
        if drift_type == DriftType.FATIGUED:
            recommendations.append(
                f"Consider taking {fatigue.recovery_estimate} rest day(s) to recover."
            )
            if fatigue.affected_components:
                recommendations.append(
                    f"Focus on recovering: {', '.join(fatigue.affected_components)}"
                )
        
        elif drift_type == DriftType.REGRESSING:
            recommendations.append(
                "Performance trending down. Consider reviewing form or reducing intensity."
            )
            if not improvement.improving_components:
                recommendations.append(
                    "No components showing improvement. May need technique work."
                )
        
        elif drift_type == DriftType.IMPROVING:
            recommendations.append(
                "Great progress! Performance is consistently improving."
            )
            if improvement.improving_components:
                recommendations.append(
                    f"Best gains in: {', '.join(improvement.improving_components)}"
                )
        
        elif drift_type == DriftType.ADAPTING:
            recommendations.append(
                "Adapting well to the exercise. Some capabilities improving."
            )
        
        else:  # STABLE
            recommendations.append(
                "Performance is stable. Consider progressive overload to improve."
            )
        
        return recommendations
    
    def analyze(self) -> DriftPattern:
        """
        Perform complete drift analysis.
        
        Returns:
            DriftPattern with full analysis
        """
        current_session = self._session_order[-1] if self._session_order else ''
        
        fatigue = self.analyze_current_session(current_session)
        improvement = self.analyze_improvement()
        drift_type = self.classify_drift()
        
        # Per-session trends
        session_trends = []
        for sess_id in self._session_order[-10:]:  # Last 10 sessions
            analysis = self._session_analyses.get(sess_id)
            if analysis:
                session_trends.append({
                    'session_id': sess_id,
                    'mean_distance': analysis.mean_distance,
                    'fatigue_index': analysis.fatigue_index,
                    'optimal_ratio': analysis.optimal_ratio,
                    'timestamp': self._session_timestamps.get(sess_id, datetime.now()).isoformat(),
                })
        
        recommendations = self.get_recommendations(drift_type, fatigue, improvement)
        
        return DriftPattern(
            user_id=self.baseline.user_id,
            exercise_id=self.baseline.exercise_id,
            drift_type=drift_type,
            fatigue_signal=fatigue,
            improvement_signal=improvement,
            session_trends=session_trends,
            recommendations=recommendations,
        )
    
    def get_session_comparison(
        self,
        n_sessions: int = 5
    ) -> Dict[str, Any]:
        """
        Get comparison of recent sessions.
        
        Args:
            n_sessions: Number of recent sessions to compare
            
        Returns:
            Comparison data
        """
        recent = self._session_order[-n_sessions:]
        
        comparisons = []
        for sess_id in recent:
            analysis = self._session_analyses.get(sess_id)
            if analysis:
                comparisons.append({
                    'session_id': sess_id,
                    'mean_distance': analysis.mean_distance,
                    'std_distance': analysis.std_distance,
                    'n_reps': analysis.n_reps,
                    'optimal_ratio': analysis.optimal_ratio,
                    'fatigue_index': analysis.fatigue_index,
                })
        
        if len(comparisons) < 2:
            return {'sessions': comparisons, 'trend': 'insufficient_data'}
        
        # Overall trend
        distances = [c['mean_distance'] for c in comparisons]
        trend = 'stable'
        if distances[-1] < distances[0] * 0.9:
            trend = 'improving'
        elif distances[-1] > distances[0] * 1.1:
            trend = 'declining'
        
        return {
            'sessions': comparisons,
            'trend': trend,
            'first_session_distance': distances[0],
            'last_session_distance': distances[-1],
            'change_percent': (distances[-1] - distances[0]) / distances[0] * 100 if distances[0] > 0 else 0,
        }
