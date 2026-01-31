"""
Personal Performance Model
==========================
Unsupervised personal performance modeling for fitness tracking.

This module provides:
- PersonalBaseline: Build and maintain user baselines from embeddings
- DistanceTracker: Compute distance-to-baseline metrics
- DriftAnalyzer: Distinguish fatigue from improvement
- CapabilityMetrics: Extract interpretable performance metrics
- PersonalPerformanceModel: Main unified interface
"""

from .baseline import (
    PersonalBaseline,
    BaselineCluster,
    BaselineConfig,
)
from .distance_tracker import (
    DistanceTracker,
    RepDistance,
    SessionDistances,
)
from .drift_analysis import (
    DriftAnalyzer,
    DriftPattern,
    FatigueSignal,
    ImprovementSignal,
)
from .capability_metrics import (
    CapabilityMetrics,
    CapabilityProfile,
    CapabilityTrend,
)
from .personal_model import (
    PersonalPerformanceModel,
    PerformanceSnapshot,
    SessionAnalysis,
    UserProfile,
)

__all__ = [
    # Baseline
    'PersonalBaseline',
    'BaselineCluster',
    'BaselineConfig',
    # Distance
    'DistanceTracker',
    'RepDistance',
    'SessionDistances',
    # Drift
    'DriftAnalyzer',
    'DriftPattern',
    'FatigueSignal',
    'ImprovementSignal',
    # Capabilities
    'CapabilityMetrics',
    'CapabilityProfile',
    'CapabilityTrend',
    # Main model
    'PersonalPerformanceModel',
    'PerformanceSnapshot',
    'SessionAnalysis',
    'UserProfile',
]
