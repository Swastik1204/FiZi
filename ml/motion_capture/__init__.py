"""
FIZI Motion Capture System
==========================
Full-body motion capture with anti-spoofing for fitness applications.
"""

from .core import (
    # Enums and data classes
    SessionStatus,
    PoseLandmark,
    PoseFrame,
    MotionMetrics,
    NormalizedPose,
    SessionAnalysis,
    
    # Landmark indices
    LandmarkIndex,
    
    # Core components
    BodyProportionNormalizer,
    MotionAnalyzer,
    AntiSpoofingDetector,
    VisibilityValidator,
    UserMotionSignature,
)

from .session import (
    # Configuration
    SessionConfig,
    
    # Session management
    MediaPipePoseExtractor,
    MotionCaptureSession,
    
    # Convenience functions
    capture_from_webcam,
    capture_from_video,
    process_frame_array,
)

from .utils import (
    PoseVisualizer,
    print_session_summary,
    validate_session_for_exercise,
)

from .temporal_segmentation import (
    # Enums
    MotionPhase,
    CycleQuality,
    
    # Data classes
    MotionSegment,
    EffortUnit,
    CycleDetectionResult,
    SegmentationConfig,
    SegmentationResult,
    
    # Processing components
    SignalProcessor,
    JointAngleCalculator,
    VelocityAnalyzer,
    CycleDetector,
    PhaseClassifier,
    EffortUnitAssembler,
    TemporalSegmenter,
    
    # Utilities
    print_segmentation_summary,
)

from .performance_embedding import (
    # Configuration
    EmbeddingConfig,
    EmbeddingType,
    
    # Data classes
    PerformanceEmbedding,
    FeatureBreakdown,
    
    # Feature extractors
    RangeOfMotionExtractor,
    TempoExtractor,
    VelocityJerkExtractor,
    SymmetryExtractor,
    ControlConsistencyExtractor,
    GlobalFeatureExtractor,
    
    # Main system
    PerformanceEmbeddingSystem,
    
    # Utilities
    extract_embeddings_from_session,
    print_embedding_summary,
)

__all__ = [
    # Enums
    'SessionStatus',
    
    # Data classes
    'PoseLandmark',
    'PoseFrame',
    'MotionMetrics',
    'NormalizedPose',
    'SessionAnalysis',
    'SessionConfig',
    
    # Landmark indices
    'LandmarkIndex',
    
    # Core components
    'BodyProportionNormalizer',
    'MotionAnalyzer',
    'AntiSpoofingDetector',
    'VisibilityValidator',
    'UserMotionSignature',
    
    # Session components
    'MediaPipePoseExtractor',
    'MotionCaptureSession',
    
    # Convenience functions
    'capture_from_webcam',
    'capture_from_video',
    'process_frame_array',
    
    # Utils
    'PoseVisualizer',
    'print_session_summary',
    'validate_session_for_exercise',
    
    # Temporal Segmentation Enums
    'MotionPhase',
    'CycleQuality',
    
    # Temporal Segmentation Data Classes
    'MotionSegment',
    'EffortUnit',
    'CycleDetectionResult',
    'SegmentationConfig',
    'SegmentationResult',
    
    # Temporal Segmentation Components
    'SignalProcessor',
    'JointAngleCalculator',
    'VelocityAnalyzer',
    'CycleDetector',
    'PhaseClassifier',
    'EffortUnitAssembler',
    'TemporalSegmenter',
    
    # Temporal Segmentation Utilities
    'print_segmentation_summary',
    
    # Performance Embedding Configuration
    'EmbeddingConfig',
    'EmbeddingType',
    
    # Performance Embedding Data Classes
    'PerformanceEmbedding',
    'FeatureBreakdown',
    
    # Feature Extractors
    'RangeOfMotionExtractor',
    'TempoExtractor',
    'VelocityJerkExtractor',
    'SymmetryExtractor',
    'ControlConsistencyExtractor',
    'GlobalFeatureExtractor',
    
    # Performance Embedding System
    'PerformanceEmbeddingSystem',
    
    # Performance Embedding Utilities
    'extract_embeddings_from_session',
    'print_embedding_summary',
]

__version__ = '1.0.0'
