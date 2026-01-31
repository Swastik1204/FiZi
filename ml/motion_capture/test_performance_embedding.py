"""
Tests for Performance Embedding System
"""

import numpy as np
from datetime import datetime, timedelta
from typing import List

import sys
from pathlib import Path

# Handle relative imports for both module and direct execution
if __name__ == '__main__':
    # Add parent directory to path for direct execution
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from ml.motion_capture.performance_embedding import (
        EmbeddingConfig,
        EmbeddingType,
        PerformanceEmbedding,
        FeatureBreakdown,
        RangeOfMotionExtractor,
        TempoExtractor,
        VelocityJerkExtractor,
        SymmetryExtractor,
        ControlConsistencyExtractor,
        GlobalFeatureExtractor,
        PerformanceEmbeddingSystem,
        extract_embeddings_from_session,
    )
    from ml.motion_capture.temporal_segmentation import (
        EffortUnit,
        MotionSegment,
        MotionPhase,
        CycleQuality,
        CycleDetectionResult,
        SegmentationResult,
    )
    from ml.motion_capture.core import PoseFrame, PoseLandmark
else:
    from .performance_embedding import (
        EmbeddingConfig,
        EmbeddingType,
        PerformanceEmbedding,
        FeatureBreakdown,
        RangeOfMotionExtractor,
        TempoExtractor,
        VelocityJerkExtractor,
        SymmetryExtractor,
        ControlConsistencyExtractor,
        GlobalFeatureExtractor,
        PerformanceEmbeddingSystem,
        extract_embeddings_from_session,
    )
    from .temporal_segmentation import (
        EffortUnit,
        MotionSegment,
        MotionPhase,
        CycleQuality,
        CycleDetectionResult,
        SegmentationResult,
    )
    from .core import PoseFrame, PoseLandmark


# =============================================================================
# Helper Functions
# =============================================================================

def create_sample_landmarks() -> List[PoseLandmark]:
    """Generate sample landmark data."""
    landmarks = []
    for i in range(33):
        landmarks.append(PoseLandmark(
            x=0.5 + np.random.randn() * 0.1,
            y=0.5 + np.random.randn() * 0.1,
            z=np.random.randn() * 0.1,
            visibility=0.9
        ))
    return landmarks


def create_sample_frames(n_frames: int = 90) -> List[PoseFrame]:
    """Generate sample pose frames."""
    base_landmarks = create_sample_landmarks()
    frames = []
    for i in range(n_frames):
        # Add some motion
        modified_landmarks = []
        for j, lm in enumerate(base_landmarks):
            modified_landmarks.append(PoseLandmark(
                x=lm.x + 0.1 * np.sin(i * 0.1 + j * 0.1),
                y=lm.y + 0.1 * np.cos(i * 0.1 + j * 0.05),
                z=lm.z,
                visibility=lm.visibility
            ))
        frames.append(PoseFrame(
            landmarks=modified_landmarks,
            timestamp=i / 30.0,
            frame_id=i
        ))
    return frames


def create_motion_segment(
    start_frame: int, 
    end_frame: int, 
    phase: MotionPhase,
    confidence: float = 0.85,
    fps: float = 30.0
) -> MotionSegment:
    """Create a motion segment with correct parameters."""
    return MotionSegment(
        start_time=start_frame / fps,
        end_time=end_frame / fps,
        start_frame=start_frame,
        end_frame=end_frame,
        phase=phase,
        confidence=confidence,
        avg_velocity=0.5,
        peak_velocity=0.8
    )


def create_effort_unit(
    unit_id: int,
    segments: List[MotionSegment],
    quality: CycleQuality = CycleQuality.GOOD,
    confidence: float = 0.87,
    completeness: float = 1.0,
    fps: float = 30.0
) -> EffortUnit:
    """Create an effort unit with correct parameters."""
    start_frame = segments[0].start_frame if segments else 0
    end_frame = segments[-1].end_frame if segments else 30
    
    return EffortUnit(
        unit_id=unit_id,
        start_time=start_frame / fps,
        end_time=end_frame / fps,
        segments=segments,
        confidence=confidence,
        quality=quality,
        completeness=completeness
    )


def create_sample_angle_signals(n_frames: int = 90) -> dict:
    """Generate sample joint angle signals."""
    return {
        'left_shoulder': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 45 + 90,
        'right_shoulder': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 45 + 90,
        'left_elbow': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 60 + 90,
        'right_elbow': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 60 + 90,
        'left_hip': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 30 + 90,
        'right_hip': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 30 + 90,
        'left_knee': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 50 + 90,
        'right_knee': np.sin(np.linspace(0, 2*np.pi, n_frames)) * 50 + 90,
    }


def create_sample_velocity_signal(n_frames: int = 90) -> np.ndarray:
    """Generate sample velocity signal."""
    velocity = np.zeros(n_frames)
    
    # Scale indices based on n_frames
    if n_frames >= 90:
        velocity[0:20] = np.linspace(0, 0.8, 20)  # Eccentric
        velocity[20:30] = 0.1  # Isometric
        velocity[30:50] = np.linspace(0.1, 0.9, 20)  # Concentric
        velocity[50:60] = np.linspace(0.9, 0.8, 10)  # Next eccentric start
        velocity[60:70] = 0.1  # Isometric
        velocity[70:90] = np.linspace(0.1, 0.7, 20)  # Concentric
    else:
        # Simplified pattern for shorter signals
        half = n_frames // 2
        velocity[0:half] = np.linspace(0, 0.8, half)  # Eccentric/Concentric
        velocity[half:] = np.linspace(0.8, 0.3, n_frames - half)  # Eccentric/Concentric
    
    return velocity


def create_sample_segmentation_result() -> SegmentationResult:
    """Create a sample segmentation result."""
    frames = create_sample_frames(90)
    
    # Create effort units with proper segments
    segments1 = [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC, 0.9),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC, 0.88),
    ]
    
    segments2 = [
        create_motion_segment(50, 60, MotionPhase.ECCENTRIC, 0.82),
        create_motion_segment(60, 70, MotionPhase.ISOMETRIC, 0.88),
        create_motion_segment(70, 90, MotionPhase.CONCENTRIC, 0.85),
    ]
    
    effort_units = [
        create_effort_unit(1, segments1),
        create_effort_unit(2, segments2, confidence=0.85),
    ]
    
    all_segments = segments1 + segments2
    
    cycle_detection = CycleDetectionResult(
        cycles_detected=2,
        cycle_boundaries=[(0, 50), (50, 90)],
        cycle_confidences=[0.87, 0.85],
        dominant_frequency=0.5,
        signal_quality=0.9,
        noise_level=0.1
    )
    
    return SegmentationResult(
        frames=frames,
        fps=30.0,
        segments=all_segments,
        effort_units=effort_units,
        cycle_detection=cycle_detection,
        signal_quality=0.9,
        angle_signals=create_sample_angle_signals(90),
        aggregate_velocity=create_sample_velocity_signal(90)
    )


# =============================================================================
# Test EmbeddingConfig
# =============================================================================

def test_default_config():
    config = EmbeddingConfig()
    assert config.rom_dims == 24
    assert config.tempo_dims == 12
    assert config.velocity_dims == 24
    assert config.symmetry_dims == 24
    assert config.control_dims == 24
    assert config.global_dims == 20


def test_total_dims():
    config = EmbeddingConfig()
    expected = 24 + 12 + 24 + 24 + 24 + 20  # 128
    assert config.total_dims == expected


def test_custom_config():
    config = EmbeddingConfig(rom_dims=32, tempo_dims=16)
    assert config.rom_dims == 32
    assert config.tempo_dims == 16


# =============================================================================
# Test PerformanceEmbedding
# =============================================================================

def test_embedding_creation():
    vector = np.random.randn(128).astype(np.float32)
    embedding = PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={'test': True},
        user_id='user1',
        exercise_id='squat'
    )
    
    assert embedding.dims == 128
    assert embedding.embedding_type == EmbeddingType.REP
    assert embedding.user_id == 'user1'
    assert embedding.exercise_id == 'squat'


def test_embedding_norm():
    vector = np.array([3.0, 4.0], dtype=np.float32)
    embedding = PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={}
    )
    assert np.isclose(embedding.norm, 5.0)


def test_embedding_normalize():
    vector = np.array([3.0, 4.0], dtype=np.float32)
    embedding = PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={}
    )
    normalized = embedding.normalize()
    
    assert np.isclose(normalized.norm, 1.0)
    assert np.isclose(normalized.vector[0], 0.6, atol=1e-5)
    assert np.isclose(normalized.vector[1], 0.8, atol=1e-5)


def test_embedding_similarity():
    v1 = np.array([1.0, 0.0], dtype=np.float32)
    v2 = np.array([1.0, 0.0], dtype=np.float32)
    v3 = np.array([0.0, 1.0], dtype=np.float32)
    
    e1 = PerformanceEmbedding(v1, EmbeddingType.REP, {})
    e2 = PerformanceEmbedding(v2, EmbeddingType.REP, {})
    e3 = PerformanceEmbedding(v3, EmbeddingType.REP, {})
    
    assert np.isclose(e1.similarity(e2), 1.0)
    assert np.isclose(e1.similarity(e3), 0.0)


def test_embedding_distance_euclidean():
    v1 = np.array([0.0, 0.0], dtype=np.float32)
    v2 = np.array([3.0, 4.0], dtype=np.float32)
    
    e1 = PerformanceEmbedding(v1, EmbeddingType.REP, {})
    e2 = PerformanceEmbedding(v2, EmbeddingType.REP, {})
    
    assert np.isclose(e1.distance(e2, 'euclidean'), 5.0)


def test_embedding_to_dict_from_dict():
    vector = np.random.randn(128).astype(np.float32)
    embedding = PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={'key': 'value'},
        user_id='user1',
        exercise_id='squat',
        confidence=0.85
    )
    
    data = embedding.to_dict()
    restored = PerformanceEmbedding.from_dict(data)
    
    assert np.allclose(restored.vector, embedding.vector)
    assert restored.embedding_type == embedding.embedding_type
    assert restored.metadata == embedding.metadata
    assert restored.user_id == embedding.user_id
    assert restored.confidence == embedding.confidence


# =============================================================================
# Test Feature Extractors
# =============================================================================

def test_rom_extractor():
    config = EmbeddingConfig()
    extractor = RangeOfMotionExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    frames = create_sample_frames(60)
    angle_signals = create_sample_angle_signals(60)
    
    features = extractor.extract(effort_unit, frames, angle_signals)
    
    assert len(features) == config.rom_dims
    assert features.dtype == np.float32
    assert not np.any(np.isnan(features))


def test_rom_extractor_empty_signals():
    config = EmbeddingConfig()
    extractor = RangeOfMotionExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
    ])
    frames = create_sample_frames(30)
    
    features = extractor.extract(effort_unit, frames, {})
    assert len(features) == config.rom_dims


def test_tempo_extractor():
    config = EmbeddingConfig()
    extractor = TempoExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    
    features = extractor.extract(effort_unit)
    
    assert len(features) == config.tempo_dims
    assert features.dtype == np.float32
    
    # Check tempo ratios are present (first 3 features)
    tempo = effort_unit.tempo
    assert features[0] == tempo[0]
    assert features[1] == tempo[1]
    assert features[2] == tempo[2]


def test_velocity_jerk_extractor():
    config = EmbeddingConfig()
    extractor = VelocityJerkExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    velocity_signal = create_sample_velocity_signal(60)
    
    features = extractor.extract(effort_unit, velocity_signal, fps=30.0)
    
    assert len(features) == config.velocity_dims
    assert features.dtype == np.float32
    assert not np.any(np.isnan(features))


def test_velocity_jerk_extractor_short_signal():
    config = EmbeddingConfig()
    extractor = VelocityJerkExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 1, MotionPhase.ECCENTRIC),
    ])
    short_signal = np.array([0.5, 0.6])
    
    features = extractor.extract(effort_unit, short_signal, fps=30.0)
    assert len(features) == config.velocity_dims


def test_symmetry_extractor():
    config = EmbeddingConfig()
    extractor = SymmetryExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    frames = create_sample_frames(60)
    
    features = extractor.extract(effort_unit, frames)
    
    assert len(features) == config.symmetry_dims
    assert features.dtype == np.float32


def test_symmetry_extractor_empty_frames():
    config = EmbeddingConfig()
    extractor = SymmetryExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 10, MotionPhase.ECCENTRIC),
    ])
    
    features = extractor.extract(effort_unit, [])
    
    assert len(features) == config.symmetry_dims
    assert np.all(features == 0)


def test_control_consistency_extractor():
    config = EmbeddingConfig()
    extractor = ControlConsistencyExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    frames = create_sample_frames(60)
    velocity_signal = create_sample_velocity_signal(60)
    
    features = extractor.extract(effort_unit, frames, velocity_signal, fps=30.0)
    
    assert len(features) == config.control_dims
    assert features.dtype == np.float32
    assert not np.any(np.isnan(features))


def test_global_feature_extractor():
    config = EmbeddingConfig()
    extractor = GlobalFeatureExtractor(config)
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 20, MotionPhase.ECCENTRIC),
        create_motion_segment(20, 30, MotionPhase.ISOMETRIC),
        create_motion_segment(30, 50, MotionPhase.CONCENTRIC),
    ])
    frames = create_sample_frames(60)
    angle_signals = create_sample_angle_signals(60)
    velocity_signal = create_sample_velocity_signal(60)
    
    features = extractor.extract(effort_unit, frames, angle_signals, velocity_signal)
    
    assert len(features) == config.global_dims
    assert features.dtype == np.float32


# =============================================================================
# Test PerformanceEmbeddingSystem
# =============================================================================

def test_system_initialization():
    config = EmbeddingConfig()
    system = PerformanceEmbeddingSystem(config)
    assert system.config == config


def test_extract_rep_embedding():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    effort_unit = result.effort_units[0]
    
    embedding = system.extract_rep_embedding(
        effort_unit,
        result,
        user_id='user1',
        exercise_id='squat'
    )
    
    assert embedding.dims == system.config.total_dims
    assert embedding.embedding_type == EmbeddingType.REP
    assert embedding.user_id == 'user1'
    assert embedding.exercise_id == 'squat'
    assert 'feature_breakdown' in embedding.metadata


def test_extract_set_embedding():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    embedding = system.extract_set_embedding(
        result,
        user_id='user1',
        exercise_id='squat',
        aggregation='mean'
    )
    
    assert embedding.dims == system.config.total_dims
    assert embedding.embedding_type == EmbeddingType.SET
    assert embedding.metadata['rep_count'] == 2
    assert embedding.metadata['aggregation'] == 'mean'


def test_weighted_aggregation():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    embedding = system.extract_set_embedding(result, aggregation='weighted')
    
    assert embedding.metadata['aggregation'] == 'weighted'


def test_compute_rep_similarity():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    e1 = system.extract_rep_embedding(result.effort_units[0], result)
    e2 = system.extract_rep_embedding(result.effort_units[1], result)
    
    similarities = system.compute_rep_similarity(e1, e2)
    
    assert 'overall' in similarities
    assert 'rom' in similarities
    assert 'tempo' in similarities
    assert 'velocity' in similarities
    assert 'symmetry' in similarities
    assert 'control' in similarities
    
    # Similar reps should have positive similarity
    assert similarities['overall'] > 0


def test_store_and_retrieve_embedding():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    embedding = system.extract_rep_embedding(
        result.effort_units[0],
        result,
        user_id='user1',
        exercise_id='squat'
    )
    
    # Store
    embedding_id = system.store_embedding(embedding)
    assert embedding_id is not None
    
    # Retrieve
    retrieved = system.get_user_embeddings('user1', 'squat')
    assert len(retrieved) == 1
    assert np.allclose(retrieved[0].vector, embedding.vector)


def test_get_user_embeddings_filtering():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    # Store multiple embeddings
    for unit in result.effort_units:
        embedding = system.extract_rep_embedding(
            unit, result, user_id='user1', exercise_id='squat'
        )
        system.store_embedding(embedding)
    
    set_embedding = system.extract_set_embedding(
        result, user_id='user1', exercise_id='squat'
    )
    system.store_embedding(set_embedding)
    
    # Filter by type
    rep_embeddings = system.get_user_embeddings(
        'user1', 'squat', embedding_type=EmbeddingType.REP
    )
    assert len(rep_embeddings) == 2
    
    set_embeddings = system.get_user_embeddings(
        'user1', 'squat', embedding_type=EmbeddingType.SET
    )
    assert len(set_embeddings) == 1


def test_compute_user_profile():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    # Need at least 3 embeddings for profile
    for i in range(5):
        for unit in result.effort_units:
            embedding = system.extract_rep_embedding(
                unit, result, user_id='user1', exercise_id='squat'
            )
            system.store_embedding(embedding)
    
    profile = system.compute_user_profile('user1', 'squat', n_recent=5)
    
    assert profile is not None
    assert profile.embedding_type == EmbeddingType.USER_PROFILE
    assert profile.metadata['n_samples'] == 5


def test_compare_to_baseline():
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    e1 = system.extract_rep_embedding(result.effort_units[0], result)
    e2 = system.extract_rep_embedding(result.effort_units[1], result)
    
    comparison = system.compare_to_baseline(e1, e2)
    
    assert 'similarities' in comparison
    assert 'differences' in comparison
    assert 'overall_distance' in comparison
    assert 'confidence_ratio' in comparison


# =============================================================================
# Test Utility Functions
# =============================================================================

def test_extract_embeddings_from_session():
    result = create_sample_segmentation_result()
    
    rep_embeddings, set_embedding = extract_embeddings_from_session(
        result, user_id='user1', exercise_id='squat'
    )
    
    assert len(rep_embeddings) == 2
    assert all(e.embedding_type == EmbeddingType.REP for e in rep_embeddings)
    assert set_embedding.embedding_type == EmbeddingType.SET


# =============================================================================
# Test Scale Invariance
# =============================================================================

def test_normalized_rom_scale_invariant():
    """Test that normalized ROM is scale-invariant."""
    config = EmbeddingConfig()
    extractor = RangeOfMotionExtractor(config)
    
    # Create two sets of frames with different scales but same relative motion
    np.random.seed(42)
    
    # Frame set 1: Small scale
    frames1 = []
    for i in range(30):
        landmarks = [PoseLandmark(
            x=0.5 + np.sin(i * 0.1 + j * 0.1) * 0.1,
            y=0.5 + np.cos(i * 0.1 + j * 0.05) * 0.1,
            z=0.0,
            visibility=0.9
        ) for j in range(33)]
        frames1.append(PoseFrame(landmarks=landmarks, timestamp=i/30.0, frame_id=i))
    
    # Frame set 2: Large scale (2x)
    frames2 = []
    for i in range(30):
        landmarks = [PoseLandmark(
            x=0.5 + np.sin(i * 0.1 + j * 0.1) * 0.2,
            y=0.5 + np.cos(i * 0.1 + j * 0.05) * 0.2,
            z=0.0,
            visibility=0.9
        ) for j in range(33)]
        frames2.append(PoseFrame(landmarks=landmarks, timestamp=i/30.0, frame_id=i))
    
    effort_unit = create_effort_unit(1, [
        create_motion_segment(0, 29, MotionPhase.ECCENTRIC)
    ])
    
    # With same angle signals, normalized ROM should be similar
    angle_signals = {
        'left_shoulder': np.sin(np.linspace(0, np.pi, 30)) * 45 + 90,
        'right_shoulder': np.sin(np.linspace(0, np.pi, 30)) * 45 + 90,
    }
    
    features1 = extractor.extract(effort_unit, frames1, angle_signals)
    features2 = extractor.extract(effort_unit, frames2, angle_signals)
    
    # Normalized features (indices 8-15) should be similar
    # since they're normalized to typical joint ranges
    np.testing.assert_allclose(features1[8:16], features2[8:16], atol=0.01)


# =============================================================================
# Test ML Readiness
# =============================================================================

def test_embedding_dimensions_consistent():
    """All embeddings should have consistent dimensions."""
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    embeddings = []
    for unit in result.effort_units:
        embedding = system.extract_rep_embedding(unit, result)
        embeddings.append(embedding)
    
    dims = [e.dims for e in embeddings]
    assert len(set(dims)) == 1, "All embeddings should have same dimensions"


def test_no_nan_values():
    """Embeddings should not contain NaN values."""
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    for unit in result.effort_units:
        embedding = system.extract_rep_embedding(unit, result)
        assert not np.any(np.isnan(embedding.vector)), "Embedding contains NaN"


def test_bounded_values():
    """Embedding values should be bounded (not inf)."""
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    for unit in result.effort_units:
        embedding = system.extract_rep_embedding(unit, result)
        assert not np.any(np.isinf(embedding.vector)), "Embedding contains inf"


def test_can_create_batch_matrix():
    """Should be able to stack embeddings into a batch matrix."""
    system = PerformanceEmbeddingSystem()
    result = create_sample_segmentation_result()
    
    embeddings = []
    for unit in result.effort_units:
        embedding = system.extract_rep_embedding(unit, result)
        embeddings.append(embedding)
    
    # Stack into batch
    batch = np.stack([e.vector for e in embeddings])
    
    assert batch.shape == (2, system.config.total_dims)
    assert batch.dtype == np.float32


if __name__ == '__main__':
    # Run tests manually
    test_default_config()
    test_total_dims()
    test_custom_config()
    test_embedding_creation()
    test_embedding_norm()
    test_embedding_normalize()
    test_embedding_similarity()
    test_embedding_distance_euclidean()
    test_embedding_to_dict_from_dict()
    test_rom_extractor()
    test_rom_extractor_empty_signals()
    test_tempo_extractor()
    test_velocity_jerk_extractor()
    test_velocity_jerk_extractor_short_signal()
    test_symmetry_extractor()
    test_symmetry_extractor_empty_frames()
    test_control_consistency_extractor()
    test_global_feature_extractor()
    test_system_initialization()
    test_extract_rep_embedding()
    test_extract_set_embedding()
    test_weighted_aggregation()
    test_compute_rep_similarity()
    test_store_and_retrieve_embedding()
    test_get_user_embeddings_filtering()
    test_compute_user_profile()
    test_compare_to_baseline()
    test_extract_embeddings_from_session()
    test_normalized_rom_scale_invariant()
    test_embedding_dimensions_consistent()
    test_no_nan_values()
    test_bounded_values()
    test_can_create_batch_matrix()
    print("All tests passed!")
