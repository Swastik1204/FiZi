"""
FIZI Evaluation Framework
=========================
Internal validation tools for performance embedding system.
"""

from .test_sessions import (
    RepLabel,
    LabeledRep,
    TestSession,
    TestSessionGenerator,
    PushUpSessionGenerator,
    BicepCurlSessionGenerator,
)

from .distance_analysis import (
    DistanceMetrics,
    DistanceAnalyzer,
    CrossSessionAnalysis,
    CrossUserAnalysis,
)

from .visualization import (
    EmbeddingVisualizer,
    ClusterAnalysis,
)

from .outlier_detection import (
    OutlierDetector,
    DriftAnalyzer,
    AnomalyReport,
)

from .framework import (
    EvaluationConfig,
    EvaluationFramework,
    EvaluationReport,
)

__all__ = [
    # Test sessions
    'RepLabel',
    'LabeledRep',
    'TestSession',
    'TestSessionGenerator',
    'PushUpSessionGenerator',
    'BicepCurlSessionGenerator',
    
    # Distance analysis
    'DistanceMetrics',
    'DistanceAnalyzer',
    'CrossSessionAnalysis',
    'CrossUserAnalysis',
    
    # Visualization
    'EmbeddingVisualizer',
    'ClusterAnalysis',
    
    # Outlier detection
    'OutlierDetector',
    'DriftAnalyzer',
    'AnomalyReport',
    
    # Framework
    'EvaluationConfig',
    'EvaluationFramework',
    'EvaluationReport',
]

__version__ = '1.0.0'
