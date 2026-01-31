"""
Performance Embedding System
============================
Extracts fixed-length, ML-ready feature vectors from exercise repetitions.

Features:
- Scale-invariant embeddings (normalized to body proportions)
- Comprehensive biomechanical features
- User and exercise-specific storage
- Session-comparable embeddings

Embedding Structure (128-dimensional by default):
- Range of Motion features (24 dims)
- Tempo features (12 dims)  
- Velocity/Jerk features (24 dims)
- Symmetry features (24 dims)
- Control/Consistency features (24 dims)
- Global statistics (20 dims)
"""

import numpy as np
from typing import Optional, List, Dict, Any, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import hashlib
import json
from pathlib import Path
import pickle

from .temporal_segmentation import (
    EffortUnit,
    MotionSegment,
    MotionPhase,
    CycleQuality,
    SegmentationResult,
)
from .core import (
    PoseFrame,
    NormalizedPose,
    MotionMetrics,
    LandmarkIndex,
    BodyProportionNormalizer,
    MotionAnalyzer,
)


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class EmbeddingConfig:
    """Configuration for embedding extraction."""
    # Embedding dimensions
    rom_dims: int = 24
    tempo_dims: int = 12
    velocity_dims: int = 24
    symmetry_dims: int = 24
    control_dims: int = 24
    global_dims: int = 20
    
    # Normalization settings
    normalize_to_body: bool = True
    normalize_to_range: bool = True
    
    # Statistical settings
    use_percentiles: bool = True
    percentiles: List[int] = field(default_factory=lambda: [10, 25, 50, 75, 90])
    
    # Smoothing for jerk calculation
    jerk_smoothing_window: int = 3
    
    # Storage settings
    storage_path: Optional[str] = None
    
    @property
    def total_dims(self) -> int:
        """Total embedding dimensionality."""
        return (self.rom_dims + self.tempo_dims + self.velocity_dims + 
                self.symmetry_dims + self.control_dims + self.global_dims)


class EmbeddingType(Enum):
    """Types of embeddings."""
    REP = "rep"  # Single repetition embedding
    SET = "set"  # Aggregated set embedding
    SESSION = "session"  # Full session embedding
    USER_PROFILE = "user_profile"  # Long-term user profile


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class PerformanceEmbedding:
    """
    Fixed-length embedding representing exercise performance.
    
    Attributes:
        vector: The embedding vector (numpy array)
        embedding_type: Type of embedding (rep, set, session, user_profile)
        metadata: Additional context about the embedding
        user_id: Associated user identifier
        exercise_id: Associated exercise identifier
        timestamp: When the embedding was created
        confidence: Confidence score for the embedding
        version: Embedding schema version for compatibility
    """
    vector: np.ndarray
    embedding_type: EmbeddingType
    metadata: Dict[str, Any]
    user_id: Optional[str] = None
    exercise_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    confidence: float = 1.0
    version: str = "1.0.0"
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()
        
        # Validate embedding vector - critical for system stability
        self._validate_vector()
    
    def _validate_vector(self) -> None:
        """
        Validate embedding vector for numerical stability.
        
        Raises:
            ValueError: If vector contains NaN, Inf, or extreme values
        """
        if self.vector is None:
            raise ValueError("Embedding vector cannot be None")
        
        if np.any(np.isnan(self.vector)):
            # Replace NaN with 0 and log warning
            import warnings
            nan_count = np.sum(np.isnan(self.vector))
            warnings.warn(f"Embedding contains {nan_count} NaN values, replacing with 0")
            self.vector = np.nan_to_num(self.vector, nan=0.0)
        
        if np.any(np.isinf(self.vector)):
            # Clip infinite values
            import warnings
            inf_count = np.sum(np.isinf(self.vector))
            warnings.warn(f"Embedding contains {inf_count} Inf values, clipping")
            self.vector = np.clip(self.vector, -1e6, 1e6)
        
        # Clip extreme values that could destabilize distance computations
        # Embeddings should be roughly in [-100, 100] range for normalized features
        extreme_mask = np.abs(self.vector) > 1000
        if np.any(extreme_mask):
            import warnings
            warnings.warn(f"Embedding contains {np.sum(extreme_mask)} extreme values, clipping to [-1000, 1000]")
            self.vector = np.clip(self.vector, -1000, 1000)
    
    @property
    def is_valid(self) -> bool:
        """Check if embedding is numerically valid."""
        return bool(
            not np.any(np.isnan(self.vector)) and 
            not np.any(np.isinf(self.vector)) and
            np.all(np.abs(self.vector) <= 1000)
        )
    
    @property
    def dims(self) -> int:
        """Dimensionality of the embedding."""
        return len(self.vector)
    
    @property
    def norm(self) -> float:
        """L2 norm of the embedding."""
        return float(np.linalg.norm(self.vector))
    
    def normalize(self) -> 'PerformanceEmbedding':
        """Return L2-normalized version of embedding."""
        norm = self.norm
        if norm < 1e-10:
            return self
        return PerformanceEmbedding(
            vector=self.vector / norm,
            embedding_type=self.embedding_type,
            metadata={**self.metadata, 'normalized': True},
            user_id=self.user_id,
            exercise_id=self.exercise_id,
            timestamp=self.timestamp,
            confidence=self.confidence,
            version=self.version
        )
    
    def similarity(self, other: 'PerformanceEmbedding') -> float:
        """Compute cosine similarity with another embedding."""
        norm_self = self.norm
        norm_other = other.norm
        if norm_self < 1e-10 or norm_other < 1e-10:
            return 0.0
        return float(np.dot(self.vector, other.vector) / (norm_self * norm_other))
    
    def distance(self, other: 'PerformanceEmbedding', metric: str = 'euclidean') -> float:
        """Compute distance to another embedding."""
        if metric == 'euclidean':
            return float(np.linalg.norm(self.vector - other.vector))
        elif metric == 'cosine':
            return 1.0 - self.similarity(other)
        elif metric == 'manhattan':
            return float(np.sum(np.abs(self.vector - other.vector)))
        else:
            raise ValueError(f"Unknown metric: {metric}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'vector': self.vector.tolist(),
            'embedding_type': self.embedding_type.value,
            'metadata': self.metadata,
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'confidence': self.confidence,
            'version': self.version,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PerformanceEmbedding':
        """Create from dictionary."""
        return cls(
            vector=np.array(data['vector']),
            embedding_type=EmbeddingType(data['embedding_type']),
            metadata=data['metadata'],
            user_id=data.get('user_id'),
            exercise_id=data.get('exercise_id'),
            timestamp=datetime.fromisoformat(data['timestamp']) if data.get('timestamp') else None,
            confidence=data.get('confidence', 1.0),
            version=data.get('version', '1.0.0'),
        )


@dataclass
class FeatureBreakdown:
    """Detailed breakdown of extracted features before concatenation."""
    rom_features: np.ndarray
    tempo_features: np.ndarray
    velocity_features: np.ndarray
    symmetry_features: np.ndarray
    control_features: np.ndarray
    global_features: np.ndarray
    
    def to_dict(self) -> Dict[str, List[float]]:
        """Convert to dictionary."""
        return {
            'rom': self.rom_features.tolist(),
            'tempo': self.tempo_features.tolist(),
            'velocity': self.velocity_features.tolist(),
            'symmetry': self.symmetry_features.tolist(),
            'control': self.control_features.tolist(),
            'global': self.global_features.tolist(),
        }


# =============================================================================
# Feature Extractors
# =============================================================================

class RangeOfMotionExtractor:
    """
    Extracts range of motion features from effort units.
    
    Features include:
    - Absolute ROM for each tracked joint
    - ROM normalized to body proportions
    - ROM consistency across phases
    - ROM symmetry (left vs right)
    """
    
    # Key joints for ROM analysis
    TRACKED_JOINTS = [
        'left_shoulder', 'right_shoulder',
        'left_elbow', 'right_elbow',
        'left_hip', 'right_hip',
        'left_knee', 'right_knee',
    ]
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self.normalizer = BodyProportionNormalizer()
    
    def extract(
        self,
        effort_unit: EffortUnit,
        frames: List[PoseFrame],
        angle_signals: Dict[str, np.ndarray]
    ) -> np.ndarray:
        """
        Extract ROM features.
        
        Args:
            effort_unit: The effort unit to analyze
            frames: Pose frames for this rep
            angle_signals: Pre-computed joint angle time series
            
        Returns:
            Feature vector of length config.rom_dims
        """
        features = []
        
        # Get frame range for this unit
        start_idx = effort_unit.segments[0].start_frame if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame if effort_unit.segments else len(frames) - 1
        
        # 1. Absolute ROM for each joint
        absolute_roms = []
        for joint in self.TRACKED_JOINTS:
            if joint in angle_signals:
                angles = angle_signals[joint]
                if len(angles) > end_idx:
                    segment_angles = angles[start_idx:end_idx+1]
                    rom = np.ptp(segment_angles)  # Peak-to-peak range
                    absolute_roms.append(rom)
                else:
                    absolute_roms.append(0.0)
            else:
                absolute_roms.append(0.0)
        
        features.extend(absolute_roms[:8])  # 8 features
        
        # 2. Normalized ROM (relative to typical joint ranges)
        typical_ranges = {
            'shoulder': 180.0, 'elbow': 145.0,
            'hip': 125.0, 'knee': 140.0
        }
        
        normalized_roms = []
        for i, joint in enumerate(self.TRACKED_JOINTS):
            joint_type = joint.split('_')[1]  # e.g., 'shoulder', 'elbow'
            typical = typical_ranges.get(joint_type, 180.0)
            normalized_roms.append(absolute_roms[i] / typical)
        
        features.extend(normalized_roms[:8])  # 8 features
        
        # 3. Left-right ROM symmetry
        symmetry_features = []
        for i in range(0, len(self.TRACKED_JOINTS), 2):
            left_rom = absolute_roms[i]
            right_rom = absolute_roms[i + 1] if i + 1 < len(absolute_roms) else 0.0
            max_rom = max(left_rom, right_rom, 1e-10)
            symmetry = min(left_rom, right_rom) / max_rom
            symmetry_features.append(symmetry)
        
        features.extend(symmetry_features[:4])  # 4 features
        
        # 4. ROM statistics
        if absolute_roms:
            features.extend([
                np.mean(absolute_roms),
                np.std(absolute_roms),
                np.max(absolute_roms),
                np.min(absolute_roms),
            ])
        else:
            features.extend([0.0, 0.0, 0.0, 0.0])
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.rom_dims])
        if len(features) < self.config.rom_dims:
            features = np.pad(features, (0, self.config.rom_dims - len(features)))
        
        return features.astype(np.float32)


class TempoExtractor:
    """
    Extracts tempo and timing features from effort units.
    
    Features include:
    - Phase duration ratios (E:I:C)
    - Total rep duration
    - Phase transition smoothness
    - Tempo consistency
    """
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
    
    def extract(self, effort_unit: EffortUnit) -> np.ndarray:
        """
        Extract tempo features.
        
        Args:
            effort_unit: The effort unit to analyze
            
        Returns:
            Feature vector of length config.tempo_dims
        """
        features = []
        
        # 1. Phase duration ratios (from effort unit's tempo)
        tempo = effort_unit.tempo  # (E, I, C) ratio
        features.extend([tempo[0], tempo[1], tempo[2]])  # 3 features
        
        # 2. Total duration
        total_duration = effort_unit.duration
        features.append(total_duration)  # 1 feature
        
        # 3. Individual phase durations
        phase_durations = effort_unit.phase_durations
        eccentric_duration = phase_durations.get(MotionPhase.ECCENTRIC, 0.0)
        isometric_duration = phase_durations.get(MotionPhase.ISOMETRIC, 0.0)
        concentric_duration = phase_durations.get(MotionPhase.CONCENTRIC, 0.0)
        
        features.extend([
            eccentric_duration,
            isometric_duration,
            concentric_duration,
        ])  # 3 features
        
        # 4. Phase duration proportions
        if total_duration > 0:
            features.extend([
                eccentric_duration / total_duration,
                isometric_duration / total_duration,
                concentric_duration / total_duration,
            ])
        else:
            features.extend([0.33, 0.0, 0.33])  # 3 features
        
        # 5. Transition count and average duration
        transition_duration = phase_durations.get(MotionPhase.TRANSITION, 0.0)
        transition_segments = effort_unit.get_phase_segments(MotionPhase.TRANSITION)
        n_transitions = len(transition_segments)
        avg_transition = transition_duration / max(n_transitions, 1)
        
        features.extend([
            float(n_transitions),
            avg_transition,
        ])  # 2 features
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.tempo_dims])
        if len(features) < self.config.tempo_dims:
            features = np.pad(features, (0, self.config.tempo_dims - len(features)))
        
        return features.astype(np.float32)


class VelocityJerkExtractor:
    """
    Extracts velocity smoothness and jerk features.
    
    Features include:
    - Mean/max velocity per phase
    - Velocity variability (smoothness)
    - Jerk (rate of acceleration change)
    - Velocity profiles (percentiles)
    """
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
    
    def extract(
        self,
        effort_unit: EffortUnit,
        velocity_signal: np.ndarray,
        fps: float = 30.0
    ) -> np.ndarray:
        """
        Extract velocity and jerk features.
        
        Args:
            effort_unit: The effort unit to analyze
            velocity_signal: Aggregate velocity time series
            fps: Frames per second
            
        Returns:
            Feature vector of length config.velocity_dims
        """
        features = []
        
        # Get frame range for this unit
        start_idx = effort_unit.segments[0].start_frame if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame if effort_unit.segments else len(velocity_signal) - 1
        
        # Ensure valid range
        start_idx = max(0, start_idx)
        end_idx = min(end_idx, len(velocity_signal) - 1)
        
        if end_idx <= start_idx:
            return np.zeros(self.config.velocity_dims, dtype=np.float32)
        
        unit_velocity = velocity_signal[start_idx:end_idx+1]
        
        # 1. Global velocity statistics
        features.extend([
            float(np.mean(unit_velocity)),
            float(np.std(unit_velocity)),
            float(np.max(unit_velocity)),
            float(np.min(unit_velocity)),
        ])  # 4 features
        
        # 2. Velocity percentiles
        if self.config.use_percentiles:
            for p in self.config.percentiles:
                features.append(float(np.percentile(unit_velocity, p)))
        else:
            features.extend([0.0] * 5)  # 5 features
        
        # 3. Compute jerk (derivative of acceleration) with smoothing to reduce noise
        dt = 1.0 / fps
        if len(unit_velocity) >= 4:
            # Apply Savitzky-Golay filter before differentiation to reduce noise amplification
            from scipy.signal import savgol_filter
            window_length = min(self.config.jerk_smoothing_window * 2 + 1, len(unit_velocity))
            if window_length % 2 == 0:
                window_length -= 1
            window_length = max(3, window_length)
            
            try:
                smoothed_velocity = savgol_filter(unit_velocity, window_length, 2)
                acceleration = np.gradient(smoothed_velocity, dt)
                jerk = np.gradient(acceleration, dt)
                
                # Clip extreme values to prevent outlier influence
                jerk_clipped = np.clip(jerk, np.percentile(jerk, 1), np.percentile(jerk, 99))
                
                features.extend([
                    float(np.mean(np.abs(jerk_clipped))),
                    float(np.std(jerk_clipped)),
                    float(np.max(np.abs(jerk_clipped))),
                ])
            except Exception:
                # Fallback if smoothing fails
                acceleration = np.gradient(unit_velocity, dt)
                jerk = np.gradient(acceleration, dt)
                features.extend([
                    float(np.mean(np.abs(jerk))),
                    float(np.std(jerk)),
                    float(np.max(np.abs(jerk))),
                ])
        else:
            features.extend([0.0, 0.0, 0.0])  # 3 features
        
        # 4. Phase-specific velocity statistics
        for phase in [MotionPhase.ECCENTRIC, MotionPhase.CONCENTRIC]:
            phase_segments = effort_unit.get_phase_segments(phase)
            phase_velocities = []
            
            for seg in phase_segments:
                seg_start = max(0, seg.start_frame - start_idx)
                seg_end = min(len(unit_velocity), seg.end_frame - start_idx + 1)
                if seg_end > seg_start:
                    phase_velocities.extend(unit_velocity[seg_start:seg_end].tolist())
            
            if phase_velocities:
                features.extend([
                    float(np.mean(phase_velocities)),
                    float(np.max(phase_velocities)),
                    float(np.std(phase_velocities)),
                ])
            else:
                features.extend([0.0, 0.0, 0.0])  # 3 features per phase = 6 total
        
        # 5. Velocity smoothness (inverse of variance)
        velocity_smoothness = 1.0 / (1.0 + float(np.var(unit_velocity)))
        features.append(velocity_smoothness)  # 1 feature
        
        # 6. Acceleration features
        if len(unit_velocity) >= 2:
            acceleration = np.diff(unit_velocity) * fps
            features.extend([
                float(np.mean(np.abs(acceleration))),
                float(np.max(acceleration)),
                float(np.min(acceleration)),
            ])
        else:
            features.extend([0.0, 0.0, 0.0])  # 3 features
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.velocity_dims])
        if len(features) < self.config.velocity_dims:
            features = np.pad(features, (0, self.config.velocity_dims - len(features)))
        
        return features.astype(np.float32)


class SymmetryExtractor:
    """
    Extracts left-right symmetry features.
    
    Features include:
    - Per-joint symmetry scores
    - Symmetry stability over time
    - Phase-specific symmetry
    - Overall bilateral balance
    """
    
    # Bilateral joint pairs (left_index, right_index)
    BILATERAL_PAIRS = [
        (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.RIGHT_SHOULDER),
        (LandmarkIndex.LEFT_ELBOW, LandmarkIndex.RIGHT_ELBOW),
        (LandmarkIndex.LEFT_WRIST, LandmarkIndex.RIGHT_WRIST),
        (LandmarkIndex.LEFT_HIP, LandmarkIndex.RIGHT_HIP),
        (LandmarkIndex.LEFT_KNEE, LandmarkIndex.RIGHT_KNEE),
        (LandmarkIndex.LEFT_ANKLE, LandmarkIndex.RIGHT_ANKLE),
    ]
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self.motion_analyzer = MotionAnalyzer()
    
    def extract(
        self,
        effort_unit: EffortUnit,
        frames: List[PoseFrame]
    ) -> np.ndarray:
        """
        Extract symmetry features.
        
        Args:
            effort_unit: The effort unit to analyze
            frames: Pose frames for this rep
            
        Returns:
            Feature vector of length config.symmetry_dims
        """
        features = []
        
        # Get frame range for this unit
        start_idx = effort_unit.segments[0].start_frame if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame if effort_unit.segments else len(frames) - 1
        
        # Ensure valid range
        start_idx = max(0, start_idx)
        end_idx = min(end_idx, len(frames) - 1)
        
        if end_idx <= start_idx or not frames:
            return np.zeros(self.config.symmetry_dims, dtype=np.float32)
        
        unit_frames = frames[start_idx:end_idx+1]
        
        # 1. Compute per-frame symmetry scores for each pair
        pair_symmetries = {i: [] for i in range(len(self.BILATERAL_PAIRS))}
        
        for frame in unit_frames:
            landmarks = frame.get_landmark_array()
            
            # Compute dynamic midline from shoulder and hip centers
            # This is more robust than hardcoded 0.5
            if (LandmarkIndex.LEFT_SHOULDER < len(landmarks) and 
                LandmarkIndex.RIGHT_SHOULDER < len(landmarks) and
                LandmarkIndex.LEFT_HIP < len(landmarks) and
                LandmarkIndex.RIGHT_HIP < len(landmarks)):
                shoulder_midline = (landmarks[LandmarkIndex.LEFT_SHOULDER][0] + 
                                   landmarks[LandmarkIndex.RIGHT_SHOULDER][0]) / 2
                hip_midline = (landmarks[LandmarkIndex.LEFT_HIP][0] + 
                              landmarks[LandmarkIndex.RIGHT_HIP][0]) / 2
                midline_x = (shoulder_midline + hip_midline) / 2
            else:
                midline_x = 0.5  # Fallback to normalized center
            
            for pair_idx, (left_idx, right_idx) in enumerate(self.BILATERAL_PAIRS):
                if max(left_idx, right_idx) < len(landmarks):
                    left_pos = landmarks[left_idx]
                    right_pos = landmarks[right_idx]
                    
                    # Compute symmetry based on position relative to dynamic midline
                    left_dist = abs(left_pos[0] - midline_x)
                    right_dist = abs(right_pos[0] - midline_x)
                    
                    max_dist = max(left_dist, right_dist, 1e-10)
                    min_dist = min(left_dist, right_dist)
                    symmetry_score = min_dist / max_dist
                    
                    pair_symmetries[pair_idx].append(symmetry_score)
        
        # 2. Mean symmetry per pair
        for pair_idx in range(len(self.BILATERAL_PAIRS)):
            scores = pair_symmetries[pair_idx]
            if scores:
                features.append(float(np.mean(scores)))
            else:
                features.append(0.0)
        # 6 features
        
        # 3. Symmetry stability (inverse variance) per pair
        for pair_idx in range(len(self.BILATERAL_PAIRS)):
            scores = pair_symmetries[pair_idx]
            if len(scores) > 1:
                stability = 1.0 / (1.0 + np.var(scores) * 100)
                features.append(float(stability))
            else:
                features.append(1.0)
        # 6 features
        
        # 4. Global symmetry statistics
        all_symmetry_scores = []
        for scores in pair_symmetries.values():
            all_symmetry_scores.extend(scores)
        
        if all_symmetry_scores:
            features.extend([
                float(np.mean(all_symmetry_scores)),
                float(np.std(all_symmetry_scores)),
                float(np.min(all_symmetry_scores)),
                float(np.percentile(all_symmetry_scores, 25)),
            ])
        else:
            features.extend([0.0, 0.0, 0.0, 0.0])
        # 4 features
        
        # 5. Phase-specific symmetry
        for phase in [MotionPhase.ECCENTRIC, MotionPhase.CONCENTRIC]:
            phase_segments = effort_unit.get_phase_segments(phase)
            phase_symmetries = []
            
            for seg in phase_segments:
                seg_start = max(0, seg.start_frame - start_idx)
                seg_end = min(len(unit_frames), seg.end_frame - start_idx + 1)
                
                for frame in unit_frames[seg_start:seg_end]:
                    landmarks = frame.get_landmark_array()
                    
                    # Quick overall symmetry check
                    total_sym = 0.0
                    count = 0
                    for left_idx, right_idx in self.BILATERAL_PAIRS:
                        if max(left_idx, right_idx) < len(landmarks):
                            left_x = landmarks[left_idx][0]
                            right_x = landmarks[right_idx][0]
                            sym = 1.0 - abs(abs(left_x - 0.5) - abs(right_x - 0.5)) * 2
                            total_sym += max(0, sym)
                            count += 1
                    
                    if count > 0:
                        phase_symmetries.append(total_sym / count)
            
            if phase_symmetries:
                features.extend([
                    float(np.mean(phase_symmetries)),
                    float(np.std(phase_symmetries)),
                    float(np.min(phase_symmetries)),
                ])
            else:
                features.extend([0.0, 0.0, 0.0])
        # 6 features (3 per phase)
        
        # 6. Bilateral balance (difference between left and right side activity)
        left_activity = 0.0
        right_activity = 0.0
        
        for frame_idx, frame in enumerate(unit_frames[:-1]):
            if frame_idx + 1 < len(unit_frames):
                curr_landmarks = frame.get_landmark_array()
                next_landmarks = unit_frames[frame_idx + 1].get_landmark_array()
                
                for left_idx, right_idx in self.BILATERAL_PAIRS[:3]:  # Upper body
                    if max(left_idx, right_idx) < min(len(curr_landmarks), len(next_landmarks)):
                        left_motion = np.linalg.norm(next_landmarks[left_idx] - curr_landmarks[left_idx])
                        right_motion = np.linalg.norm(next_landmarks[right_idx] - curr_landmarks[right_idx])
                        left_activity += left_motion
                        right_activity += right_motion
        
        total_activity = left_activity + right_activity + 1e-10
        features.extend([
            left_activity / total_activity,
            right_activity / total_activity,
        ])
        # 2 features
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.symmetry_dims])
        if len(features) < self.config.symmetry_dims:
            features = np.pad(features, (0, self.config.symmetry_dims - len(features)))
        
        return features.astype(np.float32)


class ControlConsistencyExtractor:
    """
    Extracts control and consistency features across phases.
    
    Features include:
    - Motion smoothness per phase
    - Trajectory consistency
    - Deceleration control
    - Hold stability (for isometric phases)
    """
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
    
    def extract(
        self,
        effort_unit: EffortUnit,
        frames: List[PoseFrame],
        velocity_signal: np.ndarray,
        fps: float = 30.0
    ) -> np.ndarray:
        """
        Extract control and consistency features.
        
        Args:
            effort_unit: The effort unit to analyze
            frames: Pose frames for this rep
            velocity_signal: Aggregate velocity time series
            fps: Frames per second
            
        Returns:
            Feature vector of length config.control_dims
        """
        features = []
        
        # Get frame range for this unit
        start_idx = effort_unit.segments[0].start_frame if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame if effort_unit.segments else len(frames) - 1
        
        start_idx = max(0, start_idx)
        end_idx = min(end_idx, len(velocity_signal) - 1)
        
        if end_idx <= start_idx:
            return np.zeros(self.config.control_dims, dtype=np.float32)
        
        unit_velocity = velocity_signal[start_idx:end_idx+1]
        dt = 1.0 / fps
        
        # 1. Phase-specific smoothness
        for phase in [MotionPhase.ECCENTRIC, MotionPhase.CONCENTRIC, MotionPhase.ISOMETRIC]:
            phase_segments = effort_unit.get_phase_segments(phase)
            phase_smoothness_scores = []
            
            for seg in phase_segments:
                seg_start = max(0, seg.start_frame - start_idx)
                seg_end = min(len(unit_velocity), seg.end_frame - start_idx + 1)
                
                if seg_end - seg_start >= 3:
                    seg_velocity = unit_velocity[seg_start:seg_end]
                    # Smoothness = inverse of velocity variance
                    smoothness = 1.0 / (1.0 + np.var(seg_velocity) * 10)
                    phase_smoothness_scores.append(smoothness)
            
            if phase_smoothness_scores:
                features.extend([
                    float(np.mean(phase_smoothness_scores)),
                    float(np.std(phase_smoothness_scores)) if len(phase_smoothness_scores) > 1 else 0.0,
                ])
            else:
                features.extend([0.5, 0.0])
        # 6 features (2 per phase)
        
        # 2. Deceleration control (smoothness of velocity decrease)
        if len(unit_velocity) >= 5:
            # Find velocity peaks and measure deceleration after each
            from scipy import signal as sp_signal
            peaks, _ = sp_signal.find_peaks(unit_velocity, distance=5)
            
            decel_smoothness_scores = []
            for peak_idx in peaks:
                if peak_idx < len(unit_velocity) - 3:
                    # Get velocity after peak
                    post_peak = unit_velocity[peak_idx:min(peak_idx + 10, len(unit_velocity))]
                    if len(post_peak) >= 3:
                        decel_curve = np.diff(post_peak)
                        # Smooth deceleration = low variance in deceleration rate
                        smoothness = 1.0 / (1.0 + np.var(decel_curve) * 100)
                        decel_smoothness_scores.append(smoothness)
            
            if decel_smoothness_scores:
                features.extend([
                    float(np.mean(decel_smoothness_scores)),
                    float(np.min(decel_smoothness_scores)),
                ])
            else:
                features.extend([0.5, 0.5])
        else:
            features.extend([0.5, 0.5])
        # 2 features
        
        # 3. Trajectory consistency (how similar is the path on each phase)
        # Compare landmark positions at equivalent phases
        trajectory_consistency = self._compute_trajectory_consistency(
            effort_unit, frames, start_idx
        )
        features.extend(trajectory_consistency[:4])  # 4 features
        
        # 4. Hold stability (for isometric phases)
        isometric_segments = effort_unit.get_phase_segments(MotionPhase.ISOMETRIC)
        hold_stabilities = []
        
        for seg in isometric_segments:
            seg_start = max(0, seg.start_frame - start_idx)
            seg_end = min(len(unit_velocity), seg.end_frame - start_idx + 1)
            
            if seg_end - seg_start >= 2:
                hold_velocity = unit_velocity[seg_start:seg_end]
                # Stability = inverse of motion during hold
                stability = 1.0 / (1.0 + np.mean(hold_velocity) * 10)
                hold_stabilities.append(stability)
        
        if hold_stabilities:
            features.extend([
                float(np.mean(hold_stabilities)),
                float(np.min(hold_stabilities)),
            ])
        else:
            features.extend([1.0, 1.0])
        # 2 features
        
        # 5. Segment confidence aggregation
        segment_confidences = [seg.confidence for seg in effort_unit.segments]
        if segment_confidences:
            features.extend([
                float(np.mean(segment_confidences)),
                float(np.std(segment_confidences)),
                float(np.min(segment_confidences)),
            ])
        else:
            features.extend([0.5, 0.0, 0.5])
        # 3 features
        
        # 6. Motion continuity (penalize abrupt changes)
        if len(unit_velocity) >= 3:
            acceleration = np.diff(unit_velocity) * fps
            jerk = np.diff(acceleration) * fps
            
            # Continuity score = inverse of jerk magnitude
            continuity = 1.0 / (1.0 + np.mean(np.abs(jerk)))
            features.append(float(continuity))
        else:
            features.append(0.5)
        # 1 feature
        
        # 7. Quality score from effort unit
        quality_scores = {
            CycleQuality.EXCELLENT: 1.0,
            CycleQuality.GOOD: 0.75,
            CycleQuality.FAIR: 0.5,
            CycleQuality.POOR: 0.25
        }
        features.append(quality_scores.get(effort_unit.quality, 0.5))
        # 1 feature
        
        # 8. Completeness
        features.append(effort_unit.completeness)
        # 1 feature
        
        # 9. Overall confidence
        features.append(effort_unit.confidence)
        # 1 feature
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.control_dims])
        if len(features) < self.config.control_dims:
            features = np.pad(features, (0, self.config.control_dims - len(features)))
        
        return features.astype(np.float32)
    
    def _compute_trajectory_consistency(
        self,
        effort_unit: EffortUnit,
        frames: List[PoseFrame],
        offset: int
    ) -> List[float]:
        """Compute trajectory consistency features."""
        # Compare start and end positions to expected
        if not frames or len(frames) < 2:
            return [0.5, 0.5, 0.5, 0.5]
        
        start_idx = effort_unit.segments[0].start_frame - offset if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame - offset if effort_unit.segments else len(frames) - 1
        
        start_idx = max(0, min(start_idx, len(frames) - 1))
        end_idx = max(0, min(end_idx, len(frames) - 1))
        
        start_frame = frames[start_idx]
        end_frame = frames[end_idx]
        
        start_landmarks = start_frame.get_landmark_array()
        end_landmarks = end_frame.get_landmark_array()
        
        # 1. Return-to-start consistency
        position_diff = np.mean(np.linalg.norm(end_landmarks - start_landmarks, axis=1))
        return_consistency = 1.0 / (1.0 + position_diff * 5)
        
        # 2. Path smoothness (variance of landmark positions over time)
        if end_idx - start_idx >= 3:
            trajectory_variance = []
            for frame in frames[start_idx:end_idx+1:max(1, (end_idx - start_idx) // 5)]:
                landmarks = frame.get_landmark_array()
                trajectory_variance.append(landmarks)
            
            if len(trajectory_variance) >= 2:
                trajectory_array = np.array(trajectory_variance)
                path_var = np.mean(np.var(trajectory_array, axis=0))
                path_smoothness = 1.0 / (1.0 + path_var * 10)
            else:
                path_smoothness = 0.5
        else:
            path_smoothness = 0.5
        
        # 3. Landmark visibility consistency
        visibility_scores = []
        for frame in frames[start_idx:end_idx+1]:
            visibility_scores.append(np.mean(frame.get_visibility_array()))
        
        visibility_consistency = 1.0 / (1.0 + np.var(visibility_scores) * 100) if visibility_scores else 0.5
        
        # 4. Overall trajectory score
        overall = (return_consistency + path_smoothness + visibility_consistency) / 3
        
        return [
            float(return_consistency),
            float(path_smoothness),
            float(visibility_consistency),
            float(overall)
        ]


class GlobalFeatureExtractor:
    """
    Extracts global/summary features for the embedding.
    
    Features include:
    - Rep quality metrics
    - Body proportion normalization factors
    - Session context features
    """
    
    def __init__(self, config: EmbeddingConfig):
        self.config = config
        self.normalizer = BodyProportionNormalizer()
    
    def extract(
        self,
        effort_unit: EffortUnit,
        frames: List[PoseFrame],
        angle_signals: Dict[str, np.ndarray],
        velocity_signal: np.ndarray
    ) -> np.ndarray:
        """
        Extract global features.
        
        Args:
            effort_unit: The effort unit to analyze
            frames: Pose frames
            angle_signals: Joint angle time series
            velocity_signal: Velocity time series
            
        Returns:
            Feature vector of length config.global_dims
        """
        features = []
        
        # Get frame range
        start_idx = effort_unit.segments[0].start_frame if effort_unit.segments else 0
        end_idx = effort_unit.segments[-1].end_frame if effort_unit.segments else len(frames) - 1
        
        start_idx = max(0, start_idx)
        end_idx = min(end_idx, len(frames) - 1)
        
        # 1. Rep quality metrics
        features.extend([
            effort_unit.confidence,
            effort_unit.completeness,
            float(len(effort_unit.segments)),
            effort_unit.duration,
        ])  # 4 features
        
        # 2. Body proportion RATIOS (scale-invariant, not raw values)
        # IMPORTANT: We use ratios to torso_length to maintain scale invariance
        # Raw body metrics would leak absolute scale into the embedding
        if frames and end_idx > start_idx:
            mid_frame = frames[(start_idx + end_idx) // 2]
            landmarks = mid_frame.get_landmark_array()
            
            try:
                body_metrics = self.normalizer.compute_body_metrics(landmarks)
                torso = body_metrics.get('torso_length', 1.0)
                torso = max(torso, 0.01)  # Prevent division by zero
                
                # Store RATIOS, not absolute values
                features.extend([
                    float(body_metrics.get('shoulder_width', 0.0) / torso),  # ~1.0-1.5 typical
                    float(body_metrics.get('arm_span', 0.0) / torso),        # ~3.0-4.0 typical
                    float((body_metrics.get('left_leg_length', 0.0) + 
                           body_metrics.get('right_leg_length', 0.0)) / (2 * torso)),  # ~2.0-2.5 typical
                ])
            except Exception:
                features.extend([1.0, 3.5, 2.2])  # Typical human proportions
        else:
            features.extend([1.0, 3.5, 2.2])  # Typical human proportions
        # 3 features
        
        # 3. Angle signal statistics
        angle_means = []
        angle_ranges = []
        for joint, angles in angle_signals.items():
            if len(angles) > end_idx:
                segment_angles = angles[start_idx:end_idx+1]
                angle_means.append(np.mean(segment_angles))
                angle_ranges.append(np.ptp(segment_angles))
        
        if angle_means:
            features.extend([
                float(np.mean(angle_means)),
                float(np.std(angle_means)),
                float(np.mean(angle_ranges)),
                float(np.max(angle_ranges)),
            ])
        else:
            features.extend([0.0, 0.0, 0.0, 0.0])
        # 4 features
        
        # 4. Velocity signal statistics
        if len(velocity_signal) > end_idx:
            unit_velocity = velocity_signal[start_idx:end_idx+1]
            features.extend([
                float(np.mean(unit_velocity)),
                float(np.std(unit_velocity)),
                float(np.max(unit_velocity)),
                float(np.sum(unit_velocity)),  # Total motion
            ])
        else:
            features.extend([0.0, 0.0, 0.0, 0.0])
        # 4 features
        
        # 5. Frame count and timing
        frame_count = end_idx - start_idx + 1
        features.extend([
            float(frame_count),
            float(frame_count / 30.0),  # Duration at 30fps
        ])
        # 2 features
        
        # 6. Segment statistics
        segment_durations = [seg.duration for seg in effort_unit.segments]
        if segment_durations:
            features.extend([
                float(np.mean(segment_durations)),
                float(np.std(segment_durations)),
                float(len(segment_durations)),
            ])
        else:
            features.extend([0.0, 0.0, 0.0])
        # 3 features
        
        # Pad or truncate to target dims
        features = np.array(features[:self.config.global_dims])
        if len(features) < self.config.global_dims:
            features = np.pad(features, (0, self.config.global_dims - len(features)))
        
        return features.astype(np.float32)


# =============================================================================
# Main Embedding System
# =============================================================================

class PerformanceEmbeddingSystem:
    """
    Main system for extracting and managing performance embeddings.
    
    Usage:
        system = PerformanceEmbeddingSystem()
        
        # Extract embedding from effort unit
        embedding = system.extract_rep_embedding(
            effort_unit, 
            segmentation_result,
            user_id="user123",
            exercise_id="squat"
        )
        
        # Compare embeddings
        similarity = embedding1.similarity(embedding2)
        
        # Store embedding
        system.store_embedding(embedding)
        
        # Retrieve user embeddings
        user_embeddings = system.get_user_embeddings("user123", "squat")
    """
    
    def __init__(self, config: Optional[EmbeddingConfig] = None):
        self.config = config or EmbeddingConfig()
        
        # Initialize extractors
        self.rom_extractor = RangeOfMotionExtractor(self.config)
        self.tempo_extractor = TempoExtractor(self.config)
        self.velocity_extractor = VelocityJerkExtractor(self.config)
        self.symmetry_extractor = SymmetryExtractor(self.config)
        self.control_extractor = ControlConsistencyExtractor(self.config)
        self.global_extractor = GlobalFeatureExtractor(self.config)
        
        # Storage
        self._embeddings: Dict[str, Dict[str, List[PerformanceEmbedding]]] = {}
        self._storage_path = Path(self.config.storage_path) if self.config.storage_path else None
    
    def extract_rep_embedding(
        self,
        effort_unit: EffortUnit,
        segmentation_result: SegmentationResult,
        user_id: Optional[str] = None,
        exercise_id: Optional[str] = None,
    ) -> PerformanceEmbedding:
        """
        Extract embedding for a single repetition.
        
        Args:
            effort_unit: The effort unit (rep) to embed
            segmentation_result: Full segmentation result for context
            user_id: Optional user identifier
            exercise_id: Optional exercise identifier
            
        Returns:
            PerformanceEmbedding for this rep
        """
        frames = segmentation_result.frames
        angle_signals = segmentation_result.angle_signals
        velocity_signal = segmentation_result.aggregate_velocity
        
        if velocity_signal is None:
            velocity_signal = np.zeros(len(frames))
        
        # Extract all feature groups
        rom_features = self.rom_extractor.extract(effort_unit, frames, angle_signals)
        tempo_features = self.tempo_extractor.extract(effort_unit)
        velocity_features = self.velocity_extractor.extract(
            effort_unit, velocity_signal, segmentation_result.fps
        )
        symmetry_features = self.symmetry_extractor.extract(effort_unit, frames)
        control_features = self.control_extractor.extract(
            effort_unit, frames, velocity_signal, segmentation_result.fps
        )
        global_features = self.global_extractor.extract(
            effort_unit, frames, angle_signals, velocity_signal
        )
        
        # Concatenate all features
        embedding_vector = np.concatenate([
            rom_features,
            tempo_features,
            velocity_features,
            symmetry_features,
            control_features,
            global_features,
        ])
        
        # Create feature breakdown for metadata
        feature_breakdown = FeatureBreakdown(
            rom_features=rom_features,
            tempo_features=tempo_features,
            velocity_features=velocity_features,
            symmetry_features=symmetry_features,
            control_features=control_features,
            global_features=global_features,
        )
        
        # Calculate confidence
        confidence = effort_unit.confidence * segmentation_result.signal_quality
        
        # Create embedding
        embedding = PerformanceEmbedding(
            vector=embedding_vector,
            embedding_type=EmbeddingType.REP,
            metadata={
                'rep_id': effort_unit.unit_id,
                'duration': effort_unit.duration,
                'quality': effort_unit.quality.name,
                'feature_breakdown': feature_breakdown.to_dict(),
                'fps': segmentation_result.fps,
            },
            user_id=user_id,
            exercise_id=exercise_id,
            confidence=confidence,
        )
        
        return embedding
    
    def extract_set_embedding(
        self,
        segmentation_result: SegmentationResult,
        user_id: Optional[str] = None,
        exercise_id: Optional[str] = None,
        aggregation: str = 'mean'
    ) -> PerformanceEmbedding:
        """
        Extract aggregated embedding for a full set of reps.
        
        Args:
            segmentation_result: Segmentation result containing multiple reps
            user_id: Optional user identifier
            exercise_id: Optional exercise identifier
            aggregation: How to aggregate rep embeddings ('mean', 'median', 'weighted')
            
        Returns:
            Aggregated PerformanceEmbedding for the set
        """
        # Extract embeddings for all reps
        rep_embeddings = []
        for effort_unit in segmentation_result.effort_units:
            rep_embedding = self.extract_rep_embedding(
                effort_unit, segmentation_result, user_id, exercise_id
            )
            rep_embeddings.append(rep_embedding)
        
        if not rep_embeddings:
            # Return zero embedding if no reps
            return PerformanceEmbedding(
                vector=np.zeros(self.config.total_dims, dtype=np.float32),
                embedding_type=EmbeddingType.SET,
                metadata={'rep_count': 0, 'aggregation': aggregation},
                user_id=user_id,
                exercise_id=exercise_id,
                confidence=0.0,
            )
        
        # Stack embedding vectors
        vectors = np.array([e.vector for e in rep_embeddings])
        
        # Aggregate
        if aggregation == 'mean':
            aggregated_vector = np.mean(vectors, axis=0)
        elif aggregation == 'median':
            aggregated_vector = np.median(vectors, axis=0)
        elif aggregation == 'weighted':
            # Weight by confidence
            weights = np.array([e.confidence for e in rep_embeddings])
            weights = weights / (np.sum(weights) + 1e-10)
            aggregated_vector = np.sum(vectors * weights[:, np.newaxis], axis=0)
        else:
            aggregated_vector = np.mean(vectors, axis=0)
        
        # Calculate aggregated confidence
        confidences = [e.confidence for e in rep_embeddings]
        avg_confidence = float(np.mean(confidences))
        
        return PerformanceEmbedding(
            vector=aggregated_vector.astype(np.float32),
            embedding_type=EmbeddingType.SET,
            metadata={
                'rep_count': len(rep_embeddings),
                'aggregation': aggregation,
                'rep_confidences': confidences,
                'signal_quality': segmentation_result.signal_quality,
            },
            user_id=user_id,
            exercise_id=exercise_id,
            confidence=avg_confidence,
        )
    
    def compute_rep_similarity(
        self,
        embedding1: PerformanceEmbedding,
        embedding2: PerformanceEmbedding
    ) -> Dict[str, float]:
        """
        Compute detailed similarity between two rep embeddings.
        
        Returns:
            Dictionary with overall and per-feature-group similarities
        """
        # Overall similarity
        overall = embedding1.similarity(embedding2)
        
        # Per-feature-group similarities
        config = self.config
        
        def slice_similarity(start: int, end: int) -> float:
            v1 = embedding1.vector[start:end]
            v2 = embedding2.vector[start:end]
            norm1 = np.linalg.norm(v1)
            norm2 = np.linalg.norm(v2)
            if norm1 < 1e-10 or norm2 < 1e-10:
                return 0.0
            return float(np.dot(v1, v2) / (norm1 * norm2))
        
        idx = 0
        rom_sim = slice_similarity(idx, idx + config.rom_dims)
        idx += config.rom_dims
        
        tempo_sim = slice_similarity(idx, idx + config.tempo_dims)
        idx += config.tempo_dims
        
        velocity_sim = slice_similarity(idx, idx + config.velocity_dims)
        idx += config.velocity_dims
        
        symmetry_sim = slice_similarity(idx, idx + config.symmetry_dims)
        idx += config.symmetry_dims
        
        control_sim = slice_similarity(idx, idx + config.control_dims)
        idx += config.control_dims
        
        global_sim = slice_similarity(idx, idx + config.global_dims)
        
        return {
            'overall': overall,
            'rom': rom_sim,
            'tempo': tempo_sim,
            'velocity': velocity_sim,
            'symmetry': symmetry_sim,
            'control': control_sim,
            'global': global_sim,
        }
    
    def store_embedding(self, embedding: PerformanceEmbedding) -> str:
        """
        Store an embedding for later retrieval.
        
        Args:
            embedding: The embedding to store
            
        Returns:
            Unique ID for the stored embedding
        """
        user_id = embedding.user_id or '_anonymous'
        exercise_id = embedding.exercise_id or '_unknown'
        
        if user_id not in self._embeddings:
            self._embeddings[user_id] = {}
        
        if exercise_id not in self._embeddings[user_id]:
            self._embeddings[user_id][exercise_id] = []
        
        self._embeddings[user_id][exercise_id].append(embedding)
        
        # Generate unique ID
        timestamp_str = embedding.timestamp.isoformat() if embedding.timestamp else ''
        unique_str = f"{user_id}_{exercise_id}_{timestamp_str}_{len(self._embeddings[user_id][exercise_id])}"
        embedding_id = hashlib.md5(unique_str.encode()).hexdigest()[:16]
        
        # Persist if storage path is set
        if self._storage_path:
            self._save_to_disk()
        
        return embedding_id
    
    def get_user_embeddings(
        self,
        user_id: str,
        exercise_id: Optional[str] = None,
        embedding_type: Optional[EmbeddingType] = None,
        limit: Optional[int] = None
    ) -> List[PerformanceEmbedding]:
        """
        Retrieve embeddings for a user.
        
        Args:
            user_id: User identifier
            exercise_id: Optional exercise filter
            embedding_type: Optional type filter
            limit: Maximum number of embeddings to return
            
        Returns:
            List of matching embeddings
        """
        if user_id not in self._embeddings:
            return []
        
        user_data = self._embeddings[user_id]
        
        if exercise_id:
            embeddings = user_data.get(exercise_id, [])
        else:
            embeddings = []
            for ex_embeddings in user_data.values():
                embeddings.extend(ex_embeddings)
        
        # Filter by type
        if embedding_type:
            embeddings = [e for e in embeddings if e.embedding_type == embedding_type]
        
        # Sort by timestamp (newest first)
        embeddings.sort(key=lambda e: e.timestamp or datetime.min, reverse=True)
        
        # Apply limit
        if limit:
            embeddings = embeddings[:limit]
        
        return embeddings
    
    def compute_user_profile(
        self,
        user_id: str,
        exercise_id: str,
        n_recent: int = 20
    ) -> Optional[PerformanceEmbedding]:
        """
        Compute a user profile embedding from recent performance.
        
        Args:
            user_id: User identifier
            exercise_id: Exercise identifier
            n_recent: Number of recent embeddings to aggregate
            
        Returns:
            User profile embedding or None if insufficient data
        """
        recent_embeddings = self.get_user_embeddings(
            user_id, exercise_id, 
            embedding_type=EmbeddingType.REP,
            limit=n_recent
        )
        
        if len(recent_embeddings) < 3:
            return None
        
        # Weighted aggregation (more recent = higher weight)
        n = len(recent_embeddings)
        weights = np.array([1.0 / (i + 1) for i in range(n)])
        weights = weights / np.sum(weights)
        
        vectors = np.array([e.vector for e in recent_embeddings])
        profile_vector = np.sum(vectors * weights[:, np.newaxis], axis=0)
        
        # Compute confidence and variance stats
        confidences = [e.confidence for e in recent_embeddings]
        
        return PerformanceEmbedding(
            vector=profile_vector.astype(np.float32),
            embedding_type=EmbeddingType.USER_PROFILE,
            metadata={
                'n_samples': n,
                'sample_confidences': confidences,
                'mean_confidence': float(np.mean(confidences)),
                'date_range': {
                    'start': recent_embeddings[-1].timestamp.isoformat() if recent_embeddings[-1].timestamp else None,
                    'end': recent_embeddings[0].timestamp.isoformat() if recent_embeddings[0].timestamp else None,
                }
            },
            user_id=user_id,
            exercise_id=exercise_id,
            confidence=float(np.mean(confidences)),
        )
    
    def compare_to_baseline(
        self,
        embedding: PerformanceEmbedding,
        baseline: PerformanceEmbedding
    ) -> Dict[str, Any]:
        """
        Compare an embedding to a baseline (user profile or ideal form).
        
        Args:
            embedding: The embedding to evaluate
            baseline: The baseline to compare against
            
        Returns:
            Detailed comparison results
        """
        similarities = self.compute_rep_similarity(embedding, baseline)
        
        # Compute per-dimension differences
        diff = embedding.vector - baseline.vector
        
        config = self.config
        idx = 0
        
        def get_diff_stats(start: int, end: int) -> Dict[str, float]:
            segment_diff = diff[start:end]
            return {
                'mean_diff': float(np.mean(segment_diff)),
                'max_deviation': float(np.max(np.abs(segment_diff))),
                'improved_dims': int(np.sum(segment_diff > 0)),
                'declined_dims': int(np.sum(segment_diff < 0)),
            }
        
        rom_diff = get_diff_stats(idx, idx + config.rom_dims)
        idx += config.rom_dims
        
        tempo_diff = get_diff_stats(idx, idx + config.tempo_dims)
        idx += config.tempo_dims
        
        velocity_diff = get_diff_stats(idx, idx + config.velocity_dims)
        idx += config.velocity_dims
        
        symmetry_diff = get_diff_stats(idx, idx + config.symmetry_dims)
        idx += config.symmetry_dims
        
        control_diff = get_diff_stats(idx, idx + config.control_dims)
        
        return {
            'similarities': similarities,
            'differences': {
                'rom': rom_diff,
                'tempo': tempo_diff,
                'velocity': velocity_diff,
                'symmetry': symmetry_diff,
                'control': control_diff,
            },
            'overall_distance': embedding.distance(baseline),
            'confidence_ratio': embedding.confidence / (baseline.confidence + 1e-10),
        }
    
    def _save_to_disk(self):
        """Save embeddings to disk."""
        if not self._storage_path:
            return
        
        self._storage_path.mkdir(parents=True, exist_ok=True)
        
        for user_id, exercises in self._embeddings.items():
            user_path = self._storage_path / user_id
            user_path.mkdir(exist_ok=True)
            
            for exercise_id, embeddings in exercises.items():
                exercise_file = user_path / f"{exercise_id}.pkl"
                with open(exercise_file, 'wb') as f:
                    pickle.dump([e.to_dict() for e in embeddings], f)
    
    def _load_from_disk(self):
        """Load embeddings from disk."""
        if not self._storage_path or not self._storage_path.exists():
            return
        
        for user_path in self._storage_path.iterdir():
            if not user_path.is_dir():
                continue
            
            user_id = user_path.name
            self._embeddings[user_id] = {}
            
            for exercise_file in user_path.glob("*.pkl"):
                exercise_id = exercise_file.stem
                
                with open(exercise_file, 'rb') as f:
                    embedding_dicts = pickle.load(f)
                
                self._embeddings[user_id][exercise_id] = [
                    PerformanceEmbedding.from_dict(d) for d in embedding_dicts
                ]


# =============================================================================
# Utility Functions
# =============================================================================

def extract_embeddings_from_session(
    segmentation_result: SegmentationResult,
    user_id: Optional[str] = None,
    exercise_id: Optional[str] = None,
    config: Optional[EmbeddingConfig] = None
) -> Tuple[List[PerformanceEmbedding], PerformanceEmbedding]:
    """
    Convenience function to extract all embeddings from a session.
    
    Args:
        segmentation_result: Segmentation result from temporal segmentation
        user_id: Optional user identifier
        exercise_id: Optional exercise identifier
        config: Optional embedding configuration
        
    Returns:
        Tuple of (list of rep embeddings, set embedding)
    """
    system = PerformanceEmbeddingSystem(config)
    
    rep_embeddings = []
    for effort_unit in segmentation_result.effort_units:
        rep_embedding = system.extract_rep_embedding(
            effort_unit, segmentation_result, user_id, exercise_id
        )
        rep_embeddings.append(rep_embedding)
    
    set_embedding = system.extract_set_embedding(
        segmentation_result, user_id, exercise_id
    )
    
    return rep_embeddings, set_embedding


def print_embedding_summary(embedding: PerformanceEmbedding) -> None:
    """Print a human-readable summary of an embedding."""
    print("=" * 60)
    print("PERFORMANCE EMBEDDING SUMMARY")
    print("=" * 60)
    print(f"Type: {embedding.embedding_type.value}")
    print(f"Dimensions: {embedding.dims}")
    print(f"L2 Norm: {embedding.norm:.4f}")
    print(f"Confidence: {embedding.confidence:.2%}")
    print(f"User: {embedding.user_id or 'N/A'}")
    print(f"Exercise: {embedding.exercise_id or 'N/A'}")
    print(f"Timestamp: {embedding.timestamp}")
    print()
    
    if 'feature_breakdown' in embedding.metadata:
        breakdown = embedding.metadata['feature_breakdown']
        print("Feature Breakdown:")
        for name, values in breakdown.items():
            if isinstance(values, list):
                arr = np.array(values)
                print(f"  {name}: mean={np.mean(arr):.4f}, std={np.std(arr):.4f}, "
                      f"range=[{np.min(arr):.4f}, {np.max(arr):.4f}]")
    print()
    
    if embedding.embedding_type == EmbeddingType.SET:
        print(f"Rep Count: {embedding.metadata.get('rep_count', 'N/A')}")
        print(f"Aggregation: {embedding.metadata.get('aggregation', 'N/A')}")
    
    print("=" * 60)
