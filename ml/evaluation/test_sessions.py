"""
Test Session Generation
=======================
Generate controlled test sessions with labeled repetitions for evaluation.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import random
import hashlib

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.core import PoseFrame, PoseLandmark, LandmarkIndex
from ml.motion_capture.temporal_segmentation import (
    MotionSegment,
    EffortUnit,
    MotionPhase,
    CycleQuality,
    CycleDetectionResult,
    SegmentationResult,
)
from ml.motion_capture.performance_embedding import (
    PerformanceEmbedding,
    EmbeddingType,
    PerformanceEmbeddingSystem,
)


# =============================================================================
# Data Structures
# =============================================================================

class RepLabel(Enum):
    """
    Simple 3-tier labeling system for test reps.
    
    GOOD: Proper form, full ROM, controlled tempo
    ACCEPTABLE: Minor form issues but functional
    BAD: Poor form, incomplete ROM, or dangerous execution
    """
    GOOD = "good"
    ACCEPTABLE = "acceptable"
    BAD = "bad"
    
    @property
    def quality_score(self) -> float:
        """Convert label to numeric score."""
        scores = {
            RepLabel.GOOD: 1.0,
            RepLabel.ACCEPTABLE: 0.6,
            RepLabel.BAD: 0.2
        }
        return scores[self]


@dataclass
class LabeledRep:
    """
    A single labeled repetition for evaluation.
    
    Attributes:
        rep_id: Unique identifier
        label: Quality label (good/acceptable/bad)
        embedding: The performance embedding
        effort_unit: Original effort unit
        metadata: Additional context
    """
    rep_id: str
    label: RepLabel
    embedding: PerformanceEmbedding
    effort_unit: EffortUnit
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def label_score(self) -> float:
        """Numeric quality score from label."""
        return self.label.quality_score


@dataclass
class TestSession:
    """
    A complete test session with labeled reps.
    
    Attributes:
        session_id: Unique session identifier
        user_id: User who performed the session
        exercise_id: Exercise type (push_up, bicep_curl)
        timestamp: When session was recorded
        labeled_reps: List of labeled repetitions
        segmentation_result: Full segmentation result
        metadata: Additional session context
    """
    session_id: str
    user_id: str
    exercise_id: str
    timestamp: datetime
    labeled_reps: List[LabeledRep]
    segmentation_result: SegmentationResult
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def total_reps(self) -> int:
        return len(self.labeled_reps)
    
    @property
    def good_reps(self) -> int:
        return sum(1 for r in self.labeled_reps if r.label == RepLabel.GOOD)
    
    @property
    def acceptable_reps(self) -> int:
        return sum(1 for r in self.labeled_reps if r.label == RepLabel.ACCEPTABLE)
    
    @property
    def bad_reps(self) -> int:
        return sum(1 for r in self.labeled_reps if r.label == RepLabel.BAD)
    
    @property
    def label_distribution(self) -> Dict[RepLabel, float]:
        """Distribution of labels as percentages."""
        total = self.total_reps
        if total == 0:
            return {label: 0.0 for label in RepLabel}
        return {label: sum(1 for r in self.labeled_reps if r.label == label) / total 
                for label in RepLabel}
    
    def get_embeddings_by_label(self, label: RepLabel) -> List[PerformanceEmbedding]:
        """Get all embeddings with a specific label."""
        return [r.embedding for r in self.labeled_reps if r.label == label]
    
    def get_all_embeddings(self) -> List[PerformanceEmbedding]:
        """Get all embeddings."""
        return [r.embedding for r in self.labeled_reps]


# =============================================================================
# Base Test Session Generator
# =============================================================================

class TestSessionGenerator:
    """
    Base class for generating synthetic test sessions.
    
    Generates realistic motion patterns with controlled quality variations
    for testing the embedding system.
    """
    
    # Default exercise parameters
    EXERCISE_ID = "generic"
    FPS = 30.0
    
    # Motion pattern templates
    GOOD_PATTERN = {
        'rom_factor': 1.0,
        'tempo_consistency': 0.95,
        'symmetry_factor': 0.95,
        'smoothness_factor': 0.9,
        'noise_level': 0.02,
    }
    
    ACCEPTABLE_PATTERN = {
        'rom_factor': 0.75,
        'tempo_consistency': 0.7,
        'symmetry_factor': 0.8,
        'smoothness_factor': 0.7,
        'noise_level': 0.05,
    }
    
    BAD_PATTERN = {
        'rom_factor': 0.5,
        'tempo_consistency': 0.4,
        'symmetry_factor': 0.5,
        'smoothness_factor': 0.4,
        'noise_level': 0.1,
    }
    
    def __init__(self, seed: Optional[int] = None):
        """Initialize generator with optional random seed."""
        self.seed = seed
        if seed is not None:
            np.random.seed(seed)
            random.seed(seed)
        
        self.embedding_system = PerformanceEmbeddingSystem()
    
    def generate_session(
        self,
        user_id: str,
        n_reps: int = 10,
        label_distribution: Optional[Dict[RepLabel, float]] = None,
        session_quality_drift: float = 0.0,
    ) -> TestSession:
        """
        Generate a complete test session.
        
        Args:
            user_id: User identifier
            n_reps: Number of repetitions
            label_distribution: Distribution of labels (default: 60% good, 30% acceptable, 10% bad)
            session_quality_drift: Amount of quality degradation over session (0.0-1.0)
            
        Returns:
            Complete TestSession with labeled reps
        """
        if label_distribution is None:
            label_distribution = {
                RepLabel.GOOD: 0.6,
                RepLabel.ACCEPTABLE: 0.3,
                RepLabel.BAD: 0.1,
            }
        
        # Generate session ID
        session_id = self._generate_session_id(user_id)
        timestamp = datetime.now()
        
        # Determine labels for each rep
        labels = self._assign_labels(n_reps, label_distribution)
        
        # Apply drift if specified
        if session_quality_drift > 0:
            labels = self._apply_quality_drift(labels, session_quality_drift)
        
        # Generate frames and segments for all reps
        all_frames = []
        all_segments = []
        effort_units = []
        
        current_frame = 0
        current_time = 0.0
        
        for rep_idx, label in enumerate(labels):
            # Get pattern for this label
            pattern = self._get_pattern_for_label(label)
            
            # Add user-specific variation
            pattern = self._add_user_variation(pattern, user_id)
            
            # Generate frames for this rep
            rep_frames, rep_duration = self._generate_rep_frames(
                pattern, 
                start_frame=current_frame,
                start_time=current_time
            )
            
            # Generate segments for this rep
            rep_segments = self._generate_rep_segments(
                pattern,
                start_frame=current_frame,
                start_time=current_time,
                rep_duration=rep_duration
            )
            
            # Create effort unit
            effort_unit = EffortUnit(
                unit_id=rep_idx + 1,
                start_time=current_time,
                end_time=current_time + rep_duration,
                segments=rep_segments,
                confidence=0.7 + 0.3 * pattern['tempo_consistency'],
                quality=self._label_to_cycle_quality(label),
                completeness=pattern['rom_factor'],
                symmetry_score=pattern['symmetry_factor'],
            )
            
            all_frames.extend(rep_frames)
            all_segments.extend(rep_segments)
            effort_units.append(effort_unit)
            
            current_frame += len(rep_frames)
            current_time += rep_duration
        
        # Generate signal data
        angle_signals = self._generate_angle_signals(all_frames)
        velocity_signal = self._generate_velocity_signal(all_frames, effort_units)
        
        # Create cycle detection result
        cycle_detection = CycleDetectionResult(
            cycles_detected=n_reps,
            cycle_boundaries=[(u.segments[0].start_frame, u.segments[-1].end_frame) 
                            for u in effort_units],
            cycle_confidences=[u.confidence for u in effort_units],
            dominant_frequency=1.0 / (current_time / n_reps) if n_reps > 0 else 0.5,
            signal_quality=0.85,
            noise_level=float(np.mean([self._get_pattern_for_label(l)['noise_level'] for l in labels]))
        )
        
        # Create segmentation result
        segmentation_result = SegmentationResult(
            frames=all_frames,
            fps=self.FPS,
            segments=all_segments,
            effort_units=effort_units,
            cycle_detection=cycle_detection,
            signal_quality=0.85,
            angle_signals=angle_signals,
            aggregate_velocity=velocity_signal
        )
        
        # Extract embeddings and create labeled reps
        labeled_reps = []
        for rep_idx, (label, effort_unit) in enumerate(zip(labels, effort_units)):
            embedding = self.embedding_system.extract_rep_embedding(
                effort_unit,
                segmentation_result,
                user_id=user_id,
                exercise_id=self.EXERCISE_ID
            )
            
            rep_id = f"{session_id}_rep{rep_idx + 1}"
            labeled_rep = LabeledRep(
                rep_id=rep_id,
                label=label,
                embedding=embedding,
                effort_unit=effort_unit,
                metadata={
                    'rep_index': rep_idx,
                    'pattern': self._get_pattern_for_label(label),
                }
            )
            labeled_reps.append(labeled_rep)
        
        return TestSession(
            session_id=session_id,
            user_id=user_id,
            exercise_id=self.EXERCISE_ID,
            timestamp=timestamp,
            labeled_reps=labeled_reps,
            segmentation_result=segmentation_result,
            metadata={
                'generator': self.__class__.__name__,
                'seed': self.seed,
                'n_reps': n_reps,
                'label_distribution': {k.value: v for k, v in label_distribution.items()},
                'quality_drift': session_quality_drift,
            }
        )
    
    def generate_multi_session(
        self,
        user_id: str,
        n_sessions: int = 5,
        reps_per_session: int = 10,
        session_interval_days: int = 1,
        progression_rate: float = 0.0,
    ) -> List[TestSession]:
        """
        Generate multiple sessions for a user over time.
        
        Args:
            user_id: User identifier
            n_sessions: Number of sessions to generate
            reps_per_session: Reps per session
            session_interval_days: Days between sessions
            progression_rate: Quality improvement rate per session (-1 to 1)
            
        Returns:
            List of TestSessions
        """
        sessions = []
        base_distribution = {
            RepLabel.GOOD: 0.5,
            RepLabel.ACCEPTABLE: 0.35,
            RepLabel.BAD: 0.15,
        }
        
        for session_idx in range(n_sessions):
            # Adjust distribution based on progression
            progress = session_idx * progression_rate
            adjusted_distribution = {
                RepLabel.GOOD: min(0.9, base_distribution[RepLabel.GOOD] + progress * 0.2),
                RepLabel.ACCEPTABLE: base_distribution[RepLabel.ACCEPTABLE],
                RepLabel.BAD: max(0.05, base_distribution[RepLabel.BAD] - progress * 0.15),
            }
            # Normalize
            total = sum(adjusted_distribution.values())
            adjusted_distribution = {k: v/total for k, v in adjusted_distribution.items()}
            
            session = self.generate_session(
                user_id=user_id,
                n_reps=reps_per_session,
                label_distribution=adjusted_distribution,
            )
            
            # Adjust timestamp
            session.timestamp = datetime.now() - timedelta(days=(n_sessions - session_idx - 1) * session_interval_days)
            session.metadata['session_number'] = session_idx + 1
            
            sessions.append(session)
        
        return sessions
    
    # -------------------------------------------------------------------------
    # Internal methods
    # -------------------------------------------------------------------------
    
    def _generate_session_id(self, user_id: str) -> str:
        """Generate unique session ID."""
        timestamp = datetime.now().isoformat()
        data = f"{user_id}_{self.EXERCISE_ID}_{timestamp}_{random.random()}"
        return hashlib.md5(data.encode()).hexdigest()[:12]
    
    def _assign_labels(
        self, 
        n_reps: int, 
        distribution: Dict[RepLabel, float]
    ) -> List[RepLabel]:
        """Assign labels to reps based on distribution."""
        labels = []
        for _ in range(n_reps):
            r = random.random()
            cumulative = 0.0
            for label, prob in distribution.items():
                cumulative += prob
                if r <= cumulative:
                    labels.append(label)
                    break
            else:
                labels.append(RepLabel.ACCEPTABLE)
        return labels
    
    def _apply_quality_drift(
        self, 
        labels: List[RepLabel], 
        drift: float
    ) -> List[RepLabel]:
        """Apply quality degradation over the session."""
        new_labels = []
        n = len(labels)
        
        for i, label in enumerate(labels):
            # Calculate drift factor (increases toward end of session)
            drift_factor = (i / max(1, n - 1)) * drift
            
            # Probability of downgrading quality
            if random.random() < drift_factor:
                if label == RepLabel.GOOD:
                    new_labels.append(RepLabel.ACCEPTABLE)
                elif label == RepLabel.ACCEPTABLE:
                    new_labels.append(RepLabel.BAD)
                else:
                    new_labels.append(label)
            else:
                new_labels.append(label)
        
        return new_labels
    
    def _get_pattern_for_label(self, label: RepLabel) -> Dict[str, float]:
        """Get motion pattern for a label."""
        patterns = {
            RepLabel.GOOD: self.GOOD_PATTERN.copy(),
            RepLabel.ACCEPTABLE: self.ACCEPTABLE_PATTERN.copy(),
            RepLabel.BAD: self.BAD_PATTERN.copy(),
        }
        return patterns[label]
    
    def _add_user_variation(
        self, 
        pattern: Dict[str, float], 
        user_id: str
    ) -> Dict[str, float]:
        """Add user-specific variation to pattern."""
        # Use user_id to seed consistent user characteristics
        user_hash = int(hashlib.md5(user_id.encode()).hexdigest()[:8], 16)
        user_rng = np.random.RandomState(user_hash)
        
        # Add small user-specific biases
        pattern = pattern.copy()
        pattern['rom_factor'] *= (0.95 + user_rng.random() * 0.1)
        pattern['tempo_consistency'] *= (0.95 + user_rng.random() * 0.1)
        pattern['symmetry_factor'] *= (0.95 + user_rng.random() * 0.1)
        
        # User-specific speed (some users faster/slower)
        pattern['speed_factor'] = 0.8 + user_rng.random() * 0.4
        
        return pattern
    
    def _label_to_cycle_quality(self, label: RepLabel) -> CycleQuality:
        """Convert rep label to cycle quality."""
        mapping = {
            RepLabel.GOOD: CycleQuality.EXCELLENT,
            RepLabel.ACCEPTABLE: CycleQuality.GOOD,
            RepLabel.BAD: CycleQuality.POOR,
        }
        return mapping[label]
    
    def _generate_rep_frames(
        self,
        pattern: Dict[str, float],
        start_frame: int,
        start_time: float,
    ) -> Tuple[List[PoseFrame], float]:
        """
        Generate pose frames for a single rep.
        Override in subclasses for exercise-specific motion.
        """
        # Default: generic up-down motion
        base_duration = 2.0 / pattern.get('speed_factor', 1.0)  # 2 seconds base
        n_frames = int(base_duration * self.FPS)
        
        frames = []
        rom = pattern['rom_factor']
        noise = pattern['noise_level']
        symmetry = pattern['symmetry_factor']
        
        for i in range(n_frames):
            t = i / n_frames
            # Sinusoidal motion pattern
            motion_phase = np.sin(t * np.pi * 2)
            
            landmarks = self._generate_landmarks(
                motion_phase=motion_phase,
                rom_factor=rom,
                noise_level=noise,
                symmetry_factor=symmetry,
            )
            
            frame = PoseFrame(
                landmarks=landmarks,
                timestamp=start_time + i / self.FPS,
                frame_id=start_frame + i
            )
            frames.append(frame)
        
        return frames, base_duration
    
    def _generate_landmarks(
        self,
        motion_phase: float,
        rom_factor: float,
        noise_level: float,
        symmetry_factor: float,
    ) -> List[PoseLandmark]:
        """Generate 33 MediaPipe pose landmarks."""
        landmarks = []
        
        # Base positions for T-pose (normalized 0-1)
        base_positions = self._get_base_landmark_positions()
        
        # Apply motion
        motion_offsets = self._get_motion_offsets(motion_phase, rom_factor)
        
        for i in range(33):
            base = base_positions[i]
            offset = motion_offsets.get(i, np.array([0.0, 0.0, 0.0]))
            
            # Apply asymmetry to left side landmarks
            if i in [11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31]:  # Left side
                asymmetry = (1.0 - symmetry_factor) * (np.random.randn(3) * 0.02)
                offset = offset + asymmetry
            
            # Add noise
            noise = np.random.randn(3) * noise_level
            
            position = base + offset + noise
            
            # Clamp to valid range
            position = np.clip(position, 0.0, 1.0)
            
            landmarks.append(PoseLandmark(
                x=float(position[0]),
                y=float(position[1]),
                z=float(position[2]),
                visibility=0.9 - noise_level * 2
            ))
        
        return landmarks
    
    def _get_base_landmark_positions(self) -> Dict[int, np.ndarray]:
        """Get base T-pose positions for all 33 landmarks."""
        # Simplified base positions (would be more detailed in practice)
        positions = {}
        
        # Head/face landmarks (0-10)
        positions[0] = np.array([0.5, 0.1, 0.0])  # Nose
        for i in range(1, 11):
            positions[i] = np.array([0.5 + (i % 2 - 0.5) * 0.05, 0.1 + i * 0.01, 0.0])
        
        # Shoulders (11, 12)
        positions[11] = np.array([0.35, 0.25, 0.0])  # Left shoulder
        positions[12] = np.array([0.65, 0.25, 0.0])  # Right shoulder
        
        # Elbows (13, 14)
        positions[13] = np.array([0.25, 0.35, 0.0])  # Left elbow
        positions[14] = np.array([0.75, 0.35, 0.0])  # Right elbow
        
        # Wrists (15, 16)
        positions[15] = np.array([0.15, 0.45, 0.0])  # Left wrist
        positions[16] = np.array([0.85, 0.45, 0.0])  # Right wrist
        
        # Hands (17-22)
        positions[17] = np.array([0.12, 0.48, 0.0])  # Left pinky
        positions[18] = np.array([0.88, 0.48, 0.0])  # Right pinky
        positions[19] = np.array([0.13, 0.50, 0.0])  # Left index
        positions[20] = np.array([0.87, 0.50, 0.0])  # Right index
        positions[21] = np.array([0.14, 0.49, 0.0])  # Left thumb
        positions[22] = np.array([0.86, 0.49, 0.0])  # Right thumb
        
        # Hips (23, 24)
        positions[23] = np.array([0.42, 0.55, 0.0])  # Left hip
        positions[24] = np.array([0.58, 0.55, 0.0])  # Right hip
        
        # Knees (25, 26)
        positions[25] = np.array([0.40, 0.72, 0.0])  # Left knee
        positions[26] = np.array([0.60, 0.72, 0.0])  # Right knee
        
        # Ankles (27, 28)
        positions[27] = np.array([0.38, 0.90, 0.0])  # Left ankle
        positions[28] = np.array([0.62, 0.90, 0.0])  # Right ankle
        
        # Feet (29-32)
        positions[29] = np.array([0.36, 0.93, 0.0])  # Left heel
        positions[30] = np.array([0.64, 0.93, 0.0])  # Right heel
        positions[31] = np.array([0.34, 0.95, 0.0])  # Left foot index
        positions[32] = np.array([0.66, 0.95, 0.0])  # Right foot index
        
        return positions
    
    def _get_motion_offsets(
        self, 
        motion_phase: float, 
        rom_factor: float
    ) -> Dict[int, np.ndarray]:
        """
        Get motion offsets for landmarks. 
        Override in subclasses for exercise-specific motion.
        """
        # Default: minimal motion
        return {}
    
    def _generate_rep_segments(
        self,
        pattern: Dict[str, float],
        start_frame: int,
        start_time: float,
        rep_duration: float,
    ) -> List[MotionSegment]:
        """Generate motion segments for a rep."""
        # Default: 3-phase pattern (eccentric, isometric, concentric)
        eccentric_ratio = 0.4
        isometric_ratio = 0.1
        concentric_ratio = 0.5
        
        eccentric_end = start_time + rep_duration * eccentric_ratio
        isometric_end = eccentric_end + rep_duration * isometric_ratio
        concentric_end = start_time + rep_duration
        
        segments = [
            MotionSegment(
                start_time=start_time,
                end_time=eccentric_end,
                start_frame=start_frame,
                end_frame=start_frame + int(rep_duration * eccentric_ratio * self.FPS),
                phase=MotionPhase.ECCENTRIC,
                confidence=0.7 + 0.3 * pattern['tempo_consistency'],
                avg_velocity=0.5 * pattern['smoothness_factor'],
                peak_velocity=0.8 * pattern['smoothness_factor'],
            ),
            MotionSegment(
                start_time=eccentric_end,
                end_time=isometric_end,
                start_frame=start_frame + int(rep_duration * eccentric_ratio * self.FPS),
                end_frame=start_frame + int(rep_duration * (eccentric_ratio + isometric_ratio) * self.FPS),
                phase=MotionPhase.ISOMETRIC,
                confidence=0.8 + 0.2 * pattern['tempo_consistency'],
                avg_velocity=0.05,
                peak_velocity=0.1,
            ),
            MotionSegment(
                start_time=isometric_end,
                end_time=concentric_end,
                start_frame=start_frame + int(rep_duration * (eccentric_ratio + isometric_ratio) * self.FPS),
                end_frame=start_frame + int(rep_duration * self.FPS) - 1,
                phase=MotionPhase.CONCENTRIC,
                confidence=0.7 + 0.3 * pattern['tempo_consistency'],
                avg_velocity=0.6 * pattern['smoothness_factor'],
                peak_velocity=0.9 * pattern['smoothness_factor'],
            ),
        ]
        
        return segments
    
    def _generate_angle_signals(
        self, 
        frames: List[PoseFrame]
    ) -> Dict[str, np.ndarray]:
        """Generate joint angle time series."""
        n_frames = len(frames)
        
        # Extract angles from frames
        signals = {}
        joints = [
            'left_shoulder', 'right_shoulder',
            'left_elbow', 'right_elbow',
            'left_hip', 'right_hip',
            'left_knee', 'right_knee',
        ]
        
        for joint in joints:
            angles = []
            for frame in frames:
                # Simplified angle calculation
                landmarks = frame.get_landmark_array()
                
                if 'shoulder' in joint:
                    # Shoulder angle approximation
                    idx = 11 if 'left' in joint else 12
                    elbow_idx = 13 if 'left' in joint else 14
                    hip_idx = 23 if 'left' in joint else 24
                    
                    v1 = landmarks[elbow_idx] - landmarks[idx]
                    v2 = landmarks[hip_idx] - landmarks[idx]
                    angle = self._angle_between(v1, v2)
                    
                elif 'elbow' in joint:
                    # Elbow angle
                    shoulder_idx = 11 if 'left' in joint else 12
                    elbow_idx = 13 if 'left' in joint else 14
                    wrist_idx = 15 if 'left' in joint else 16
                    
                    v1 = landmarks[shoulder_idx] - landmarks[elbow_idx]
                    v2 = landmarks[wrist_idx] - landmarks[elbow_idx]
                    angle = self._angle_between(v1, v2)
                    
                elif 'hip' in joint:
                    # Hip angle
                    shoulder_idx = 11 if 'left' in joint else 12
                    hip_idx = 23 if 'left' in joint else 24
                    knee_idx = 25 if 'left' in joint else 26
                    
                    v1 = landmarks[shoulder_idx] - landmarks[hip_idx]
                    v2 = landmarks[knee_idx] - landmarks[hip_idx]
                    angle = self._angle_between(v1, v2)
                    
                else:  # knee
                    hip_idx = 23 if 'left' in joint else 24
                    knee_idx = 25 if 'left' in joint else 26
                    ankle_idx = 27 if 'left' in joint else 28
                    
                    v1 = landmarks[hip_idx] - landmarks[knee_idx]
                    v2 = landmarks[ankle_idx] - landmarks[knee_idx]
                    angle = self._angle_between(v1, v2)
                
                angles.append(angle)
            
            signals[joint] = np.array(angles)
        
        return signals
    
    def _angle_between(self, v1: np.ndarray, v2: np.ndarray) -> float:
        """Calculate angle between two vectors in degrees."""
        v1_norm = np.linalg.norm(v1)
        v2_norm = np.linalg.norm(v2)
        if v1_norm < 1e-10 or v2_norm < 1e-10:
            return 0.0
        cos_angle = np.dot(v1, v2) / (v1_norm * v2_norm)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        return float(np.degrees(np.arccos(cos_angle)))
    
    def _generate_velocity_signal(
        self,
        frames: List[PoseFrame],
        effort_units: List[EffortUnit],
    ) -> np.ndarray:
        """Generate aggregate velocity signal."""
        n_frames = len(frames)
        velocity = np.zeros(n_frames)
        
        for i in range(1, n_frames):
            curr = frames[i].get_landmark_array()
            prev = frames[i-1].get_landmark_array()
            
            # Mean landmark displacement
            displacement = np.mean(np.linalg.norm(curr - prev, axis=1))
            velocity[i] = displacement * self.FPS
        
        return velocity


# =============================================================================
# Exercise-Specific Generators
# =============================================================================

class PushUpSessionGenerator(TestSessionGenerator):
    """
    Generate test sessions for push-up exercises.
    
    Push-up motion characteristics:
    - Body moves up/down as a unit (plank position)
    - Arms extend/flex
    - Core should remain stable
    """
    
    EXERCISE_ID = "push_up"
    
    # Push-up specific patterns
    GOOD_PATTERN = {
        'rom_factor': 1.0,  # Full depth
        'tempo_consistency': 0.95,
        'symmetry_factor': 0.95,
        'smoothness_factor': 0.9,
        'noise_level': 0.02,
        'core_stability': 0.95,  # No sagging
        'elbow_tuck': 0.8,  # Proper elbow position
    }
    
    ACCEPTABLE_PATTERN = {
        'rom_factor': 0.7,  # Partial depth
        'tempo_consistency': 0.7,
        'symmetry_factor': 0.8,
        'smoothness_factor': 0.7,
        'noise_level': 0.05,
        'core_stability': 0.7,  # Some sagging
        'elbow_tuck': 0.6,
    }
    
    BAD_PATTERN = {
        'rom_factor': 0.4,  # Barely moving
        'tempo_consistency': 0.4,
        'symmetry_factor': 0.5,
        'smoothness_factor': 0.4,
        'noise_level': 0.1,
        'core_stability': 0.3,  # Excessive sagging
        'elbow_tuck': 0.3,  # Elbows flaring
    }
    
    def _get_motion_offsets(
        self, 
        motion_phase: float, 
        rom_factor: float
    ) -> Dict[int, np.ndarray]:
        """Push-up specific motion offsets."""
        offsets = {}
        
        # Vertical displacement of body
        y_offset = -0.1 * rom_factor * (1 - motion_phase) / 2  # Down when motion_phase = -1
        
        # Shoulder height changes
        offsets[11] = np.array([0.0, y_offset, 0.0])  # Left shoulder
        offsets[12] = np.array([0.0, y_offset, 0.0])  # Right shoulder
        
        # Elbow flexion (elbows bend on descent)
        elbow_x = 0.05 * rom_factor * (1 - motion_phase) / 2
        offsets[13] = np.array([elbow_x, y_offset * 0.8, 0.0])  # Left elbow
        offsets[14] = np.array([-elbow_x, y_offset * 0.8, 0.0])  # Right elbow
        
        # Wrists stay relatively fixed (on ground)
        offsets[15] = np.array([0.0, 0.0, 0.0])
        offsets[16] = np.array([0.0, 0.0, 0.0])
        
        # Hip follows body (in plank)
        offsets[23] = np.array([0.0, y_offset * 0.9, 0.0])  # Left hip
        offsets[24] = np.array([0.0, y_offset * 0.9, 0.0])  # Right hip
        
        # Knees and ankles stay fixed
        offsets[25] = np.array([0.0, y_offset * 0.3, 0.0])
        offsets[26] = np.array([0.0, y_offset * 0.3, 0.0])
        
        return offsets


class BicepCurlSessionGenerator(TestSessionGenerator):
    """
    Generate test sessions for bicep curl exercises.
    
    Bicep curl characteristics:
    - Arms curl up (elbow flexion)
    - Upper arm should stay relatively stationary
    - Body should not swing
    """
    
    EXERCISE_ID = "bicep_curl"
    
    # Bicep curl specific patterns
    GOOD_PATTERN = {
        'rom_factor': 1.0,  # Full curl
        'tempo_consistency': 0.95,
        'symmetry_factor': 0.95,  # Both arms equal
        'smoothness_factor': 0.9,
        'noise_level': 0.02,
        'body_sway': 0.05,  # Minimal body movement
        'upper_arm_stability': 0.95,
    }
    
    ACCEPTABLE_PATTERN = {
        'rom_factor': 0.75,
        'tempo_consistency': 0.7,
        'symmetry_factor': 0.8,
        'smoothness_factor': 0.7,
        'noise_level': 0.05,
        'body_sway': 0.15,  # Some swinging
        'upper_arm_stability': 0.7,
    }
    
    BAD_PATTERN = {
        'rom_factor': 0.5,
        'tempo_consistency': 0.4,
        'symmetry_factor': 0.5,
        'smoothness_factor': 0.4,
        'noise_level': 0.1,
        'body_sway': 0.3,  # Excessive swinging/momentum
        'upper_arm_stability': 0.4,
    }
    
    def _get_base_landmark_positions(self) -> Dict[int, np.ndarray]:
        """Standing position for bicep curls."""
        positions = super()._get_base_landmark_positions()
        
        # Arms start at sides
        positions[11] = np.array([0.38, 0.25, 0.0])  # Left shoulder
        positions[12] = np.array([0.62, 0.25, 0.0])  # Right shoulder
        positions[13] = np.array([0.35, 0.40, 0.0])  # Left elbow
        positions[14] = np.array([0.65, 0.40, 0.0])  # Right elbow
        positions[15] = np.array([0.35, 0.55, 0.0])  # Left wrist (at thigh level)
        positions[16] = np.array([0.65, 0.55, 0.0])  # Right wrist
        
        return positions
    
    def _get_motion_offsets(
        self, 
        motion_phase: float, 
        rom_factor: float
    ) -> Dict[int, np.ndarray]:
        """Bicep curl specific motion offsets."""
        offsets = {}
        
        # Curl phase: wrists move up toward shoulders
        curl_amount = (1 + motion_phase) / 2 * rom_factor  # 0 to 1
        
        # Wrists curl up
        wrist_y = -0.25 * curl_amount  # Move up
        wrist_x = 0.05 * curl_amount  # Move slightly inward
        
        offsets[15] = np.array([wrist_x, wrist_y, 0.0])  # Left wrist
        offsets[16] = np.array([-wrist_x, wrist_y, 0.0])  # Right wrist
        
        # Elbows stay mostly fixed (good form) with slight movement
        elbow_movement = 0.02 * (1 - rom_factor)  # Bad form = more elbow drift
        offsets[13] = np.array([0.0, elbow_movement, 0.0])
        offsets[14] = np.array([0.0, elbow_movement, 0.0])
        
        # Shoulders should stay still
        offsets[11] = np.array([0.0, 0.0, 0.0])
        offsets[12] = np.array([0.0, 0.0, 0.0])
        
        return offsets


# =============================================================================
# Utility Functions
# =============================================================================

def generate_test_dataset(
    n_users: int = 5,
    sessions_per_user: int = 3,
    reps_per_session: int = 10,
    exercises: List[str] = ['push_up', 'bicep_curl'],
    seed: Optional[int] = None,
) -> Dict[str, List[TestSession]]:
    """
    Generate a complete test dataset with multiple users and exercises.
    
    Args:
        n_users: Number of users
        sessions_per_user: Sessions per user per exercise
        reps_per_session: Reps per session
        exercises: List of exercise types
        seed: Random seed
        
    Returns:
        Dictionary mapping exercise_id to list of TestSessions
    """
    if seed is not None:
        np.random.seed(seed)
        random.seed(seed)
    
    generators = {
        'push_up': PushUpSessionGenerator(seed),
        'bicep_curl': BicepCurlSessionGenerator(seed),
    }
    
    dataset = {ex: [] for ex in exercises}
    
    for user_idx in range(n_users):
        user_id = f"user_{user_idx + 1:03d}"
        
        for exercise in exercises:
            generator = generators.get(exercise, TestSessionGenerator(seed))
            
            sessions = generator.generate_multi_session(
                user_id=user_id,
                n_sessions=sessions_per_user,
                reps_per_session=reps_per_session,
            )
            
            dataset[exercise].extend(sessions)
    
    return dataset


def print_session_summary(session: TestSession) -> None:
    """Print summary of a test session."""
    print("=" * 60)
    print(f"TEST SESSION: {session.session_id}")
    print("=" * 60)
    print(f"User: {session.user_id}")
    print(f"Exercise: {session.exercise_id}")
    print(f"Timestamp: {session.timestamp}")
    print(f"Total Reps: {session.total_reps}")
    print()
    print("Label Distribution:")
    for label, pct in session.label_distribution.items():
        count = sum(1 for r in session.labeled_reps if r.label == label)
        print(f"  {label.value:12s}: {count:3d} ({pct:.1%})")
    print("=" * 60)
