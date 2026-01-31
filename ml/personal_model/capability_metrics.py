"""
Capability Metrics
==================
Extract interpretable performance metrics from embeddings.

Maps embedding dimensions to human-readable capabilities:
- Mobility: Range of motion, flexibility
- Control: Stability, smoothness, consistency
- Endurance: Fatigue resistance, rep-over-rep consistency
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .baseline import PersonalBaseline


# =============================================================================
# Capability Definitions
# =============================================================================

class CapabilityType(Enum):
    """Types of capabilities tracked."""
    MOBILITY = 'mobility'         # Range of motion, flexibility
    CONTROL = 'control'           # Stability, smoothness
    POWER = 'power'               # Force, velocity
    SYMMETRY = 'symmetry'         # Balance, bilateral consistency
    ENDURANCE = 'endurance'       # Fatigue resistance
    TEMPO = 'tempo'               # Timing, rhythm


# Mapping from embedding components to capabilities
CAPABILITY_MAPPING = {
    CapabilityType.MOBILITY: {
        'embedding_ranges': [(0, 24)],  # ROM features
        'weight': 1.0,
        'description': 'Range of motion and flexibility',
    },
    CapabilityType.CONTROL: {
        'embedding_ranges': [(84, 108)],  # Control features
        'weight': 1.0,
        'description': 'Movement stability and smoothness',
    },
    CapabilityType.POWER: {
        'embedding_ranges': [(36, 60)],  # Velocity features
        'weight': 1.0,
        'description': 'Force production and speed',
    },
    CapabilityType.SYMMETRY: {
        'embedding_ranges': [(60, 84)],  # Symmetry features
        'weight': 1.0,
        'description': 'Bilateral balance and consistency',
    },
    CapabilityType.TEMPO: {
        'embedding_ranges': [(24, 36)],  # Tempo features
        'weight': 1.0,
        'description': 'Movement timing and rhythm',
    },
    CapabilityType.ENDURANCE: {
        'embedding_ranges': [(108, 128)],  # Global features (indirect)
        'weight': 0.5,  # Endurance is computed differently
        'description': 'Fatigue resistance over reps',
    },
}


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class CapabilityScore:
    """
    Score for a single capability.
    
    Attributes:
        capability: Type of capability
        raw_score: Raw computed score
        normalized_score: Score normalized to 0-100 scale
        percentile: Percentile vs user's history
        trend: Short-term trend (+/- change)
        confidence: Confidence in the score
    """
    capability: CapabilityType
    raw_score: float
    normalized_score: float  # 0-100
    percentile: float  # 0-100
    trend: float  # Change from previous
    confidence: float  # 0-1
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'capability': self.capability.value,
            'raw_score': self.raw_score,
            'normalized_score': self.normalized_score,
            'percentile': self.percentile,
            'trend': self.trend,
            'confidence': self.confidence,
        }


@dataclass
class CapabilityProfile:
    """
    Complete capability profile for a rep or session.
    
    Attributes:
        scores: Individual capability scores
        overall_score: Aggregate performance score
        strengths: Top performing capabilities
        weaknesses: Areas needing improvement
        timestamp: When profile was computed
    """
    scores: Dict[CapabilityType, CapabilityScore]
    overall_score: float  # 0-100
    strengths: List[CapabilityType]
    weaknesses: List[CapabilityType]
    timestamp: datetime = field(default_factory=datetime.now)
    
    def get_score(self, capability: CapabilityType) -> float:
        """Get normalized score for a capability."""
        if capability in self.scores:
            return self.scores[capability].normalized_score
        return 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'scores': {k.value: v.to_dict() for k, v in self.scores.items()},
            'overall_score': self.overall_score,
            'strengths': [s.value for s in self.strengths],
            'weaknesses': [w.value for w in self.weaknesses],
            'timestamp': self.timestamp.isoformat(),
        }


@dataclass
class CapabilityTrend:
    """
    Trend analysis for capabilities over time.
    
    Attributes:
        capability: Type of capability
        values: Historical values
        timestamps: Corresponding timestamps
        slope: Trend slope (+ improving, - declining)
        volatility: How much it varies
        improving: Whether showing clear improvement
    """
    capability: CapabilityType
    values: List[float]
    timestamps: List[datetime]
    slope: float
    volatility: float
    improving: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'capability': self.capability.value,
            'n_points': len(self.values),
            'current_value': self.values[-1] if self.values else 0,
            'slope': self.slope,
            'volatility': self.volatility,
            'improving': self.improving,
        }


# =============================================================================
# Capability Metrics Extractor
# =============================================================================

class CapabilityMetrics:
    """
    Extract interpretable capability metrics from embeddings.
    
    Converts embedding dimensions into human-readable capabilities:
    - Mobility: How well user achieves full range of motion
    - Control: How stable and smooth movements are
    - Power: Force/velocity characteristics
    - Symmetry: Balance between sides
    - Tempo: Timing and rhythm consistency
    - Endurance: Resistance to fatigue
    
    Usage:
        metrics = CapabilityMetrics(baseline)
        
        profile = metrics.compute_profile(embedding)
        print(f"Overall: {profile.overall_score}")
        print(f"Mobility: {profile.get_score(CapabilityType.MOBILITY)}")
    """
    
    def __init__(
        self,
        baseline: PersonalBaseline,
        history_window: int = 50
    ):
        """
        Initialize capability metrics.
        
        Args:
            baseline: User's personal baseline for normalization
            history_window: Number of reps to keep in history
        """
        self.baseline = baseline
        self.history_window = history_window
        
        # History for each capability
        self._capability_history: Dict[CapabilityType, List[Tuple[datetime, float]]] = {
            cap: [] for cap in CapabilityType
        }
        
        # Running statistics for normalization
        self._running_means: Dict[CapabilityType, float] = {}
        self._running_stds: Dict[CapabilityType, float] = {}
        
        # Overall score history
        self._overall_history: List[Tuple[datetime, float]] = []
    
    def _extract_capability_raw(
        self,
        embedding: PerformanceEmbedding,
        capability: CapabilityType
    ) -> float:
        """
        Extract raw capability value from embedding.
        
        Args:
            embedding: Performance embedding
            capability: Capability to extract
            
        Returns:
            Raw capability score
        """
        vector = embedding.vector
        mapping = CAPABILITY_MAPPING.get(capability, {})
        ranges = mapping.get('embedding_ranges', [])
        
        if not ranges:
            return 0.0
        
        # Extract and aggregate relevant embedding dimensions
        values = []
        for start, end in ranges:
            segment = vector[start:end]
            # Use mean absolute value as raw score
            values.append(np.mean(np.abs(segment)))
        
        return float(np.mean(values))
    
    def _extract_endurance_score(
        self,
        session_embeddings: List[PerformanceEmbedding]
    ) -> float:
        """
        Compute endurance score from session embeddings.
        
        Endurance is measured by consistency across reps.
        """
        if len(session_embeddings) < 3:
            return 0.5
        
        # Compare first half vs second half consistency
        mid = len(session_embeddings) // 2
        first_half = [e.vector for e in session_embeddings[:mid]]
        second_half = [e.vector for e in session_embeddings[mid:]]
        
        # Variance in first half
        first_var = np.mean(np.var(first_half, axis=0))
        # Variance in second half
        second_var = np.mean(np.var(second_half, axis=0))
        
        # Good endurance = second half not much worse than first
        if first_var < 1e-6:
            return 0.5
        
        degradation = (second_var - first_var) / first_var
        
        # Convert to 0-1 score (lower degradation = higher endurance)
        endurance = 1.0 / (1.0 + np.exp(degradation * 5))  # Sigmoid
        
        return float(endurance)
    
    def _normalize_score(
        self,
        raw_score: float,
        capability: CapabilityType
    ) -> float:
        """
        Normalize raw score to 0-100 scale.
        
        Uses baseline and history for context.
        """
        # Get baseline reference if available
        if self.baseline.is_established and self.baseline._global_centroid is not None:
            mapping = CAPABILITY_MAPPING.get(capability, {})
            ranges = mapping.get('embedding_ranges', [])
            
            baseline_values = []
            for start, end in ranges:
                segment = self.baseline._global_centroid[start:end]
                baseline_values.append(np.mean(np.abs(segment)))
            
            baseline_ref = np.mean(baseline_values) if baseline_values else 1.0
            
            # Score relative to baseline
            if baseline_ref > 1e-6:
                relative = raw_score / baseline_ref
                # Map to 0-100 centered around 50
                normalized = 50 + (relative - 1) * 50
            else:
                normalized = 50
        else:
            # No baseline - use running statistics
            mean = self._running_means.get(capability, raw_score)
            std = self._running_stds.get(capability, 0.1)
            
            z_score = (raw_score - mean) / (std + 1e-6)
            normalized = 50 + z_score * 15  # ~15 points per std
        
        return float(np.clip(normalized, 0, 100))
    
    def _compute_percentile(
        self,
        score: float,
        capability: CapabilityType
    ) -> float:
        """Compute percentile vs user's history."""
        history = self._capability_history.get(capability, [])
        
        if len(history) < 5:
            return 50.0  # Not enough data
        
        values = [v for _, v in history]
        percentile = np.sum(np.array(values) <= score) / len(values) * 100
        
        return float(percentile)
    
    def _compute_trend(
        self,
        capability: CapabilityType,
        window: int = 10
    ) -> float:
        """Compute recent trend for capability."""
        history = self._capability_history.get(capability, [])
        
        if len(history) < 3:
            return 0.0
        
        recent = [v for _, v in history[-window:]]
        
        if len(recent) < 2:
            return 0.0
        
        # Simple trend: last vs first
        return recent[-1] - recent[0]
    
    def _update_history(
        self,
        capability: CapabilityType,
        score: float,
        timestamp: datetime
    ) -> None:
        """Update history with new score."""
        history = self._capability_history[capability]
        history.append((timestamp, score))
        
        # Trim to window
        if len(history) > self.history_window:
            history.pop(0)
        
        # Update running statistics
        values = [v for _, v in history]
        self._running_means[capability] = float(np.mean(values))
        self._running_stds[capability] = float(np.std(values))
    
    def compute_profile(
        self,
        embedding: PerformanceEmbedding,
        session_embeddings: Optional[List[PerformanceEmbedding]] = None,
        timestamp: Optional[datetime] = None
    ) -> CapabilityProfile:
        """
        Compute complete capability profile for an embedding.
        
        Args:
            embedding: Performance embedding to analyze
            session_embeddings: Full session for endurance calculation
            timestamp: When this rep occurred
            
        Returns:
            CapabilityProfile with all metrics
        """
        timestamp = timestamp or datetime.now()
        scores: Dict[CapabilityType, CapabilityScore] = {}
        
        for capability in CapabilityType:
            if capability == CapabilityType.ENDURANCE and session_embeddings:
                raw = self._extract_endurance_score(session_embeddings)
            else:
                raw = self._extract_capability_raw(embedding, capability)
            
            normalized = self._normalize_score(raw, capability)
            percentile = self._compute_percentile(normalized, capability)
            trend = self._compute_trend(capability)
            
            # Confidence based on history length
            history_len = len(self._capability_history.get(capability, []))
            confidence = min(1.0, history_len / 20.0)
            
            scores[capability] = CapabilityScore(
                capability=capability,
                raw_score=raw,
                normalized_score=normalized,
                percentile=percentile,
                trend=trend,
                confidence=confidence,
            )
            
            # Update history
            self._update_history(capability, normalized, timestamp)
        
        # Overall score (weighted average)
        weights = {cap: CAPABILITY_MAPPING.get(cap, {}).get('weight', 1.0) for cap in CapabilityType}
        total_weight = sum(weights.values())
        
        overall = sum(
            scores[cap].normalized_score * weights[cap]
            for cap in CapabilityType
        ) / total_weight
        
        # Track overall history
        self._overall_history.append((timestamp, overall))
        if len(self._overall_history) > self.history_window:
            self._overall_history.pop(0)
        
        # Identify strengths and weaknesses
        sorted_caps = sorted(
            scores.keys(),
            key=lambda c: scores[c].normalized_score,
            reverse=True
        )
        
        strengths = [c for c in sorted_caps[:2] if scores[c].normalized_score >= 60]
        weaknesses = [c for c in sorted_caps[-2:] if scores[c].normalized_score <= 40]
        
        return CapabilityProfile(
            scores=scores,
            overall_score=overall,
            strengths=strengths,
            weaknesses=weaknesses,
            timestamp=timestamp,
        )
    
    def get_capability_trend(
        self,
        capability: CapabilityType,
        min_points: int = 5
    ) -> Optional[CapabilityTrend]:
        """
        Get trend analysis for a capability.
        
        Args:
            capability: Capability to analyze
            min_points: Minimum data points required
            
        Returns:
            CapabilityTrend or None if insufficient data
        """
        history = self._capability_history.get(capability, [])
        
        if len(history) < min_points:
            return None
        
        timestamps = [t for t, _ in history]
        values = [v for _, v in history]
        
        # Compute slope
        x = np.arange(len(values))
        coeffs = np.polyfit(x, values, 1)
        slope = float(coeffs[0])
        
        # Volatility (coefficient of variation)
        mean_val = np.mean(values)
        std_val = np.std(values)
        volatility = std_val / mean_val if mean_val > 0 else 0
        
        # Is it improving? (positive slope with low volatility)
        improving = slope > 0.5 and volatility < 0.3
        
        return CapabilityTrend(
            capability=capability,
            values=values,
            timestamps=timestamps,
            slope=slope,
            volatility=float(volatility),
            improving=bool(improving),
        )
    
    def get_all_trends(self) -> Dict[CapabilityType, CapabilityTrend]:
        """Get trends for all capabilities."""
        trends = {}
        for cap in CapabilityType:
            trend = self.get_capability_trend(cap)
            if trend:
                trends[cap] = trend
        return trends
    
    def get_radar_data(self) -> Dict[str, float]:
        """
        Get data suitable for radar/spider chart visualization.
        
        Returns:
            Dict mapping capability names to current scores
        """
        radar = {}
        for cap in CapabilityType:
            history = self._capability_history.get(cap, [])
            if history:
                radar[cap.value] = history[-1][1]  # Most recent score
            else:
                radar[cap.value] = 50.0  # Default
        return radar
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of capability metrics."""
        radar = self.get_radar_data()
        trends = self.get_all_trends()
        
        # Find strongest/weakest
        sorted_caps = sorted(radar.items(), key=lambda x: x[1], reverse=True)
        
        return {
            'current_scores': radar,
            'strongest': sorted_caps[0][0] if sorted_caps else None,
            'weakest': sorted_caps[-1][0] if sorted_caps else None,
            'overall_trend': 'improving' if any(t.improving for t in trends.values()) else 'stable',
            'trends': {k.value: v.to_dict() for k, v in trends.items()},
        }
    
    def generate_feedback(
        self,
        profile: CapabilityProfile
    ) -> List[str]:
        """
        Generate human-readable feedback from capability profile.
        
        Args:
            profile: Capability profile to interpret
            
        Returns:
            List of feedback strings
        """
        feedback = []
        
        # Overall assessment
        if profile.overall_score >= 80:
            feedback.append("Excellent performance! Maintaining high quality across capabilities.")
        elif profile.overall_score >= 60:
            feedback.append("Good performance overall with room for improvement.")
        elif profile.overall_score >= 40:
            feedback.append("Average performance. Focus on weak areas to improve.")
        else:
            feedback.append("Performance below baseline. Consider form review.")
        
        # Strengths
        if profile.strengths:
            strength_names = [CAPABILITY_MAPPING[s]['description'] for s in profile.strengths]
            feedback.append(f"Strengths: {', '.join(strength_names)}")
        
        # Weaknesses with specific advice
        for weakness in profile.weaknesses:
            score = profile.scores[weakness]
            desc = CAPABILITY_MAPPING[weakness]['description']
            
            if weakness == CapabilityType.MOBILITY:
                feedback.append(f"Work on {desc}: Focus on achieving full range of motion.")
            elif weakness == CapabilityType.CONTROL:
                feedback.append(f"Improve {desc}: Slow down and focus on smooth movements.")
            elif weakness == CapabilityType.POWER:
                feedback.append(f"Build {desc}: Focus on explosive concentric phase.")
            elif weakness == CapabilityType.SYMMETRY:
                feedback.append(f"Address {desc}: Ensure equal effort on both sides.")
            elif weakness == CapabilityType.TEMPO:
                feedback.append(f"Refine {desc}: Maintain consistent timing between reps.")
            elif weakness == CapabilityType.ENDURANCE:
                feedback.append(f"Develop {desc}: Build capacity with lower rep sets.")
        
        # Trend-based feedback
        for cap, score in profile.scores.items():
            if score.trend > 5:  # Improving
                feedback.append(f"📈 {cap.value.capitalize()} is improving!")
            elif score.trend < -5:  # Declining
                feedback.append(f"📉 {cap.value.capitalize()} showing decline.")
        
        return feedback
