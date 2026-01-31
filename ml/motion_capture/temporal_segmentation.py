"""
Temporal Segmentation Module
============================
Segments continuous motion into effort units and detects phase transitions.

This module is exercise-agnostic and noise-tolerant, using adaptive
thresholds and signal processing techniques.

Features:
- Motion cycle identification using velocity and joint angle extrema
- Phase transition detection (eccentric, concentric, isometric)
- Effort unit segmentation with confidence scoring
- Adaptive noise filtering and smoothing
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Tuple, Dict, Any, Callable
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import interp1d

from .core import (
    PoseFrame,
    NormalizedPose,
    MotionMetrics,
    PoseLandmark,
    LandmarkIndex,
    BodyProportionNormalizer,
    MotionAnalyzer,
)


# =============================================================================
# Enums and Data Structures
# =============================================================================

class MotionPhase(Enum):
    """Types of motion phases in an exercise."""
    ECCENTRIC = auto()      # Lengthening/lowering phase (negative work)
    CONCENTRIC = auto()     # Shortening/lifting phase (positive work)
    ISOMETRIC = auto()      # Static hold (no movement)
    TRANSITION = auto()     # Brief transition between phases
    UNKNOWN = auto()        # Unclassified motion


class CycleQuality(Enum):
    """Quality rating for detected motion cycles."""
    EXCELLENT = auto()      # Clear, well-defined cycle
    GOOD = auto()           # Minor noise but identifiable
    FAIR = auto()           # Some ambiguity in boundaries
    POOR = auto()           # Questionable cycle detection


@dataclass
class MotionSegment:
    """
    A time-bounded segment of motion with phase classification.
    
    Attributes:
        start_time: Segment start timestamp (seconds)
        end_time: Segment end timestamp (seconds)
        start_frame: Starting frame index
        end_frame: Ending frame index
        phase: Detected motion phase
        confidence: Confidence score [0, 1]
        primary_joints: Joints most active in this segment
        avg_velocity: Average velocity during segment
        peak_velocity: Peak velocity during segment
        range_of_motion: Estimated ROM for primary joints
        metadata: Additional segment-specific data
    """
    start_time: float
    end_time: float
    start_frame: int
    end_frame: int
    phase: MotionPhase
    confidence: float
    primary_joints: List[str] = field(default_factory=list)
    avg_velocity: float = 0.0
    peak_velocity: float = 0.0
    range_of_motion: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration(self) -> float:
        """Duration of segment in seconds."""
        return self.end_time - self.start_time
    
    @property
    def frame_count(self) -> int:
        """Number of frames in segment."""
        return self.end_frame - self.start_frame + 1


@dataclass
class EffortUnit:
    """
    A complete effort unit (one repetition) consisting of multiple phases.
    
    An effort unit typically contains:
    - Concentric phase (lifting/pushing)
    - Eccentric phase (lowering/returning)
    - Optional isometric holds
    
    Attributes:
        unit_id: Unique identifier for this effort unit
        start_time: Unit start timestamp
        end_time: Unit end timestamp
        segments: List of motion segments comprising this unit
        confidence: Overall confidence score
        quality: Quality rating of the detection
        tempo: Timing ratios (eccentric:isometric:concentric)
        symmetry_score: Bilateral symmetry measure
        completeness: How complete the rep appears [0, 1]
    """
    unit_id: int
    start_time: float
    end_time: float
    segments: List[MotionSegment]
    confidence: float
    quality: CycleQuality = CycleQuality.GOOD
    tempo: Tuple[float, float, float] = (1.0, 0.0, 1.0)  # E:I:C ratio
    symmetry_score: float = 1.0
    completeness: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration(self) -> float:
        """Total duration in seconds."""
        return self.end_time - self.start_time
    
    @property
    def phase_durations(self) -> Dict[MotionPhase, float]:
        """Duration of each phase type."""
        durations = {}
        for seg in self.segments:
            if seg.phase not in durations:
                durations[seg.phase] = 0.0
            durations[seg.phase] += seg.duration
        return durations
    
    def get_phase_segments(self, phase: MotionPhase) -> List[MotionSegment]:
        """Get all segments of a specific phase."""
        return [s for s in self.segments if s.phase == phase]


@dataclass 
class CycleDetectionResult:
    """Result from cycle detection algorithm."""
    cycles_detected: int
    cycle_boundaries: List[Tuple[int, int]]  # (start_frame, end_frame) pairs
    cycle_confidences: List[float]
    dominant_frequency: float  # Hz
    signal_quality: float  # Overall signal quality score
    noise_level: float  # Estimated noise level


@dataclass
class SegmentationConfig:
    """Configuration for temporal segmentation."""
    # Smoothing parameters
    smoothing_window: int = 5
    smoothing_sigma: float = 1.5
    
    # Velocity thresholds (adaptive multipliers)
    isometric_velocity_threshold: float = 0.05  # Fraction of max velocity
    phase_transition_min_duration: float = 0.05  # Minimum phase duration (seconds)
    
    # Cycle detection
    min_cycle_duration: float = 0.3  # Minimum cycle duration (seconds)
    max_cycle_duration: float = 10.0  # Maximum cycle duration (seconds)
    min_cycles_for_pattern: int = 2  # Minimum cycles to establish pattern
    
    # Confidence thresholds
    min_segment_confidence: float = 0.3
    min_effort_unit_confidence: float = 0.4
    
    # Peak detection
    peak_prominence_factor: float = 0.2  # Fraction of signal range
    peak_distance_frames: int = 5  # Minimum frames between peaks
    
    # Noise tolerance
    noise_filter_order: int = 3
    noise_filter_cutoff: float = 10.0  # Hz
    outlier_std_threshold: float = 3.0
    
    # Joint weighting for different body regions
    joint_weights: Dict[str, float] = field(default_factory=lambda: {
        'shoulder': 1.0,
        'elbow': 1.0,
        'wrist': 0.8,
        'hip': 1.0,
        'knee': 1.0,
        'ankle': 0.8,
    })


# =============================================================================
# Signal Processing Utilities
# =============================================================================

class SignalProcessor:
    """
    Signal processing utilities for motion data.
    Provides noise-tolerant filtering and analysis.
    """
    
    def __init__(self, config: SegmentationConfig):
        self.config = config
    
    def smooth(self, signal_data: np.ndarray, method: str = 'gaussian') -> np.ndarray:
        """
        Apply smoothing to reduce noise.
        
        Args:
            signal_data: Input signal array
            method: 'gaussian', 'savgol', or 'median'
            
        Returns:
            Smoothed signal
        """
        if len(signal_data) < 3:
            return signal_data
            
        if method == 'gaussian':
            return gaussian_filter1d(signal_data, sigma=self.config.smoothing_sigma)
        elif method == 'savgol':
            window = min(self.config.smoothing_window, len(signal_data))
            if window % 2 == 0:
                window -= 1
            if window < 3:
                return signal_data
            return signal.savgol_filter(signal_data, window, 2)
        elif method == 'median':
            window = min(self.config.smoothing_window, len(signal_data))
            if window % 2 == 0:
                window -= 1
            return signal.medfilt(signal_data, window)
        else:
            return signal_data
    
    def lowpass_filter(
        self, 
        signal_data: np.ndarray, 
        fps: float,
        cutoff: Optional[float] = None
    ) -> np.ndarray:
        """
        Apply low-pass Butterworth filter.
        
        Args:
            signal_data: Input signal
            fps: Sampling rate (frames per second)
            cutoff: Cutoff frequency (Hz), uses config default if None
            
        Returns:
            Filtered signal
        """
        if len(signal_data) < 12:
            return self.smooth(signal_data)
        
        cutoff = cutoff or self.config.noise_filter_cutoff
        nyquist = fps / 2
        
        if cutoff >= nyquist:
            cutoff = nyquist * 0.9
        
        normalized_cutoff = cutoff / nyquist
        
        try:
            b, a = signal.butter(  # type: ignore
                self.config.noise_filter_order, 
                normalized_cutoff, 
                btype='low'
            )
            # Use filtfilt for zero-phase filtering
            return signal.filtfilt(b, a, signal_data)
        except Exception:
            return self.smooth(signal_data)
    
    def remove_outliers(
        self, 
        signal_data: np.ndarray,
        threshold: Optional[float] = None
    ) -> np.ndarray:
        """
        Remove outliers using z-score method.
        
        Args:
            signal_data: Input signal
            threshold: Z-score threshold for outlier detection
            
        Returns:
            Signal with outliers interpolated
        """
        threshold = threshold or self.config.outlier_std_threshold
        
        mean = np.mean(signal_data)
        std = np.std(signal_data)
        
        if std < 1e-10:
            return signal_data
        
        z_scores = np.abs((signal_data - mean) / std)
        outlier_mask = z_scores > threshold
        
        if not np.any(outlier_mask):
            return signal_data
        
        # Interpolate outliers
        result = signal_data.copy()
        valid_indices = np.where(~outlier_mask)[0]
        
        if len(valid_indices) < 2:
            return signal_data
        
        outlier_indices = np.where(outlier_mask)[0]
        
        interp_func = interp1d(
            valid_indices, 
            signal_data[valid_indices],
            kind='linear',
            fill_value='extrapolate',  # type: ignore
            bounds_error=False
        )
        result[outlier_indices] = interp_func(outlier_indices)
        
        return result
    
    def compute_derivative(
        self, 
        signal_data: np.ndarray, 
        dt: float = 1.0
    ) -> np.ndarray:
        """
        Compute numerical derivative with smoothing.
        
        Args:
            signal_data: Input signal
            dt: Time step between samples
            
        Returns:
            Derivative signal
        """
        if len(signal_data) < 2:
            return np.zeros_like(signal_data)
        
        # Central difference with edge handling
        derivative = np.gradient(signal_data, dt)
        return self.smooth(derivative)
    
    def find_peaks_and_valleys(
        self,
        signal_data: np.ndarray,
        prominence_factor: Optional[float] = None
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Find peaks and valleys in signal.
        
        Args:
            signal_data: Input signal
            prominence_factor: Minimum prominence as fraction of range
            
        Returns:
            Tuple of (peak_indices, valley_indices)
        """
        prominence_factor = prominence_factor or self.config.peak_prominence_factor
        
        signal_range = np.ptp(signal_data)
        if signal_range < 1e-10:
            return np.array([]), np.array([])
        
        min_prominence = signal_range * prominence_factor
        
        # Find peaks
        peaks, _ = signal.find_peaks(
            signal_data,
            prominence=min_prominence,
            distance=self.config.peak_distance_frames
        )
        
        # Find valleys (peaks of inverted signal)
        valleys, _ = signal.find_peaks(
            -signal_data,
            prominence=min_prominence,
            distance=self.config.peak_distance_frames
        )
        
        return peaks, valleys
    
    def detect_zero_crossings(
        self,
        signal_data: np.ndarray,
        direction: str = 'both'
    ) -> np.ndarray:
        """
        Detect zero crossings in signal.
        
        Args:
            signal_data: Input signal
            direction: 'positive', 'negative', or 'both'
            
        Returns:
            Indices of zero crossings
        """
        signs = np.sign(signal_data)
        sign_changes = np.diff(signs)
        
        if direction == 'positive':
            crossings = np.where(sign_changes > 0)[0]
        elif direction == 'negative':
            crossings = np.where(sign_changes < 0)[0]
        else:
            crossings = np.where(sign_changes != 0)[0]
        
        return crossings


# =============================================================================
# Joint Angle Calculator
# =============================================================================

class JointAngleCalculator:
    """
    Calculates joint angles from pose landmarks.
    """
    
    # Joint definitions: (proximal, joint, distal) landmark indices
    JOINT_DEFINITIONS = {
        'left_elbow': (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.LEFT_ELBOW, LandmarkIndex.LEFT_WRIST),
        'right_elbow': (LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.RIGHT_ELBOW, LandmarkIndex.RIGHT_WRIST),
        'left_shoulder': (LandmarkIndex.LEFT_HIP, LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.LEFT_ELBOW),
        'right_shoulder': (LandmarkIndex.RIGHT_HIP, LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.RIGHT_ELBOW),
        'left_hip': (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.LEFT_HIP, LandmarkIndex.LEFT_KNEE),
        'right_hip': (LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.RIGHT_HIP, LandmarkIndex.RIGHT_KNEE),
        'left_knee': (LandmarkIndex.LEFT_HIP, LandmarkIndex.LEFT_KNEE, LandmarkIndex.LEFT_ANKLE),
        'right_knee': (LandmarkIndex.RIGHT_HIP, LandmarkIndex.RIGHT_KNEE, LandmarkIndex.RIGHT_ANKLE),
    }
    
    @staticmethod
    def calculate_angle(
        p1: PoseLandmark,
        p2: PoseLandmark,  # Joint vertex
        p3: PoseLandmark
    ) -> float:
        """
        Calculate angle at p2 formed by p1-p2-p3.
        
        Returns:
            Angle in degrees [0, 180]
        """
        v1 = np.array([p1.x - p2.x, p1.y - p2.y, p1.z - p2.z])
        v2 = np.array([p3.x - p2.x, p3.y - p2.y, p3.z - p2.z])
        
        v1_norm = np.linalg.norm(v1)
        v2_norm = np.linalg.norm(v2)
        
        if v1_norm < 1e-10 or v2_norm < 1e-10:
            return 0.0
        
        cos_angle = np.dot(v1, v2) / (v1_norm * v2_norm)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        
        return np.degrees(np.arccos(cos_angle))
    
    def calculate_all_angles(
        self,
        landmarks: List[PoseLandmark]
    ) -> Dict[str, float]:
        """
        Calculate all joint angles from landmarks.
        
        Args:
            landmarks: List of 33 pose landmarks
            
        Returns:
            Dictionary of joint name to angle (degrees)
        """
        angles = {}
        
        for joint_name, (i1, i2, i3) in self.JOINT_DEFINITIONS.items():
            if max(i1, i2, i3) < len(landmarks):
                angles[joint_name] = self.calculate_angle(
                    landmarks[i1],
                    landmarks[i2],
                    landmarks[i3]
                )
        
        return angles
    
    def calculate_angle_series(
        self,
        frames: List[PoseFrame],
        joint_name: str
    ) -> np.ndarray:
        """
        Calculate angle time series for a specific joint.
        
        Args:
            frames: List of pose frames
            joint_name: Name of joint to track
            
        Returns:
            Array of angles over time
        """
        if joint_name not in self.JOINT_DEFINITIONS:
            raise ValueError(f"Unknown joint: {joint_name}")
        
        i1, i2, i3 = self.JOINT_DEFINITIONS[joint_name]
        angles = []
        
        for frame in frames:
            if max(i1, i2, i3) < len(frame.landmarks):
                angle = self.calculate_angle(
                    frame.landmarks[i1],
                    frame.landmarks[i2],
                    frame.landmarks[i3]
                )
                angles.append(angle)
            else:
                angles.append(np.nan)
        
        return np.array(angles)


# =============================================================================
# Velocity Analyzer
# =============================================================================

class VelocityAnalyzer:
    """
    Analyzes velocity patterns for cycle and phase detection.
    """
    
    def __init__(self, config: SegmentationConfig):
        self.config = config
        self.signal_processor = SignalProcessor(config)
    
    def compute_landmark_velocities(
        self,
        frames: List[PoseFrame],
        fps: float = 30.0
    ) -> Dict[str, np.ndarray]:
        """
        Compute velocity time series for key landmarks.
        
        Args:
            frames: List of pose frames
            fps: Frames per second
            
        Returns:
            Dictionary of landmark name to velocity array
        """
        dt = 1.0 / fps
        velocities = {}
        
        # Key landmarks to track
        key_landmarks = {
            'left_wrist': LandmarkIndex.LEFT_WRIST,
            'right_wrist': LandmarkIndex.RIGHT_WRIST,
            'left_elbow': LandmarkIndex.LEFT_ELBOW,
            'right_elbow': LandmarkIndex.RIGHT_ELBOW,
            'left_ankle': LandmarkIndex.LEFT_ANKLE,
            'right_ankle': LandmarkIndex.RIGHT_ANKLE,
            'left_knee': LandmarkIndex.LEFT_KNEE,
            'right_knee': LandmarkIndex.RIGHT_KNEE,
            'nose': LandmarkIndex.NOSE,
        }
        
        for name, idx in key_landmarks.items():
            # Extract position time series
            positions = np.array([
                [f.landmarks[idx].x, f.landmarks[idx].y, f.landmarks[idx].z]
                for f in frames if idx < len(f.landmarks)
            ])
            
            if len(positions) < 2:
                velocities[name] = np.array([])
                continue
            
            # Compute velocity magnitude
            vel = np.diff(positions, axis=0) / dt
            vel_magnitude = np.linalg.norm(vel, axis=1)
            
            # Smooth and filter
            vel_magnitude = self.signal_processor.remove_outliers(vel_magnitude)
            vel_magnitude = self.signal_processor.lowpass_filter(vel_magnitude, fps)
            
            # Pad to match frame count
            vel_magnitude = np.concatenate([[vel_magnitude[0]], vel_magnitude])
            
            velocities[name] = vel_magnitude
        
        return velocities
    
    def compute_aggregate_velocity(
        self,
        landmark_velocities: Dict[str, np.ndarray],
        weights: Optional[Dict[str, float]] = None
    ) -> np.ndarray:
        """
        Compute weighted aggregate velocity across landmarks.
        
        Args:
            landmark_velocities: Dictionary of landmark velocities
            weights: Optional weight for each landmark
            
        Returns:
            Aggregate velocity array
        """
        if not landmark_velocities:
            return np.array([])
        
        # Default equal weights
        if weights is None:
            weights = {k: 1.0 for k in landmark_velocities}
        
        # Find common length
        lengths = [len(v) for v in landmark_velocities.values() if len(v) > 0]
        if not lengths:
            return np.array([])
        
        n_frames = min(lengths)
        
        # Weighted sum
        aggregate = np.zeros(n_frames)
        total_weight = 0.0
        
        for name, vel in landmark_velocities.items():
            if len(vel) >= n_frames:
                w = weights.get(name, 1.0)
                aggregate += vel[:n_frames] * w
                total_weight += w
        
        if total_weight > 0:
            aggregate /= total_weight
        
        return aggregate
    
    def classify_velocity_state(
        self,
        velocity: float,
        max_velocity: float,
        direction: float  # positive = up/forward, negative = down/backward
    ) -> MotionPhase:
        """
        Classify motion phase based on velocity.
        
        Args:
            velocity: Current velocity magnitude
            max_velocity: Maximum observed velocity
            direction: Velocity direction indicator
            
        Returns:
            Classified motion phase
        """
        if max_velocity < 1e-10:
            return MotionPhase.ISOMETRIC
        
        normalized_vel = velocity / max_velocity
        
        if normalized_vel < self.config.isometric_velocity_threshold:
            return MotionPhase.ISOMETRIC
        elif direction > 0:
            return MotionPhase.CONCENTRIC  # Moving against gravity/resistance
        else:
            return MotionPhase.ECCENTRIC  # Moving with gravity/resistance


# =============================================================================
# Cycle Detector
# =============================================================================

class CycleDetector:
    """
    Detects motion cycles using velocity and angle extrema.
    Exercise-agnostic approach using signal analysis.
    """
    
    def __init__(self, config: SegmentationConfig):
        self.config = config
        self.signal_processor = SignalProcessor(config)
    
    def detect_cycles(
        self,
        signal_data: np.ndarray,
        fps: float = 30.0
    ) -> CycleDetectionResult:
        """
        Detect cycles in a motion signal.
        
        Args:
            signal_data: Time series signal (velocity or angle)
            fps: Frames per second
            
        Returns:
            CycleDetectionResult with detected cycles
        """
        if len(signal_data) < 10:
            return CycleDetectionResult(
                cycles_detected=0,
                cycle_boundaries=[],
                cycle_confidences=[],
                dominant_frequency=0.0,
                signal_quality=0.0,
                noise_level=1.0
            )
        
        # Preprocess signal
        processed = self.signal_processor.remove_outliers(signal_data)
        processed = self.signal_processor.lowpass_filter(processed, fps)
        
        # Estimate noise level
        noise_level = self._estimate_noise(signal_data, processed)
        
        # Find dominant frequency using FFT
        dominant_freq = self._find_dominant_frequency(processed, fps)
        
        # Find peaks and valleys
        peaks, valleys = self.signal_processor.find_peaks_and_valleys(processed)
        
        # Identify cycle boundaries
        boundaries, confidences = self._find_cycle_boundaries(
            processed, peaks, valleys, fps, dominant_freq
        )
        
        # Calculate signal quality
        signal_quality = self._calculate_signal_quality(
            processed, boundaries, confidences, noise_level
        )
        
        return CycleDetectionResult(
            cycles_detected=len(boundaries),
            cycle_boundaries=boundaries,
            cycle_confidences=confidences,
            dominant_frequency=dominant_freq,
            signal_quality=signal_quality,
            noise_level=noise_level
        )
    
    def _estimate_noise(
        self,
        original: np.ndarray,
        filtered: np.ndarray
    ) -> float:
        """Estimate noise level as ratio of residual to signal."""
        residual = original - filtered
        signal_power = np.var(filtered)
        noise_power = np.var(residual)
        
        if signal_power < 1e-10:
            return 1.0
        
        return np.sqrt(noise_power / signal_power)
    
    def _find_dominant_frequency(
        self,
        signal_data: np.ndarray,
        fps: float
    ) -> float:
        """Find dominant frequency using FFT."""
        n = len(signal_data)
        if n < 4:
            return 0.0
        
        # Remove DC component
        detrended = signal_data - np.mean(signal_data)
        
        # Apply window to reduce spectral leakage
        window = np.hanning(n)
        windowed = detrended * window
        
        # FFT
        fft_result = np.fft.rfft(windowed)
        frequencies = np.fft.rfftfreq(n, 1.0 / fps)
        
        # Find peak in valid frequency range
        min_freq = 1.0 / self.config.max_cycle_duration
        max_freq = 1.0 / self.config.min_cycle_duration
        
        valid_mask = (frequencies >= min_freq) & (frequencies <= max_freq)
        
        if not np.any(valid_mask):
            return 0.0
        
        magnitudes = np.abs(fft_result)
        valid_magnitudes = magnitudes.copy()
        valid_magnitudes[~valid_mask] = 0
        
        peak_idx = np.argmax(valid_magnitudes)
        
        return frequencies[peak_idx]
    
    def _find_cycle_boundaries(
        self,
        signal_data: np.ndarray,
        peaks: np.ndarray,
        valleys: np.ndarray,
        fps: float,
        dominant_freq: float
    ) -> Tuple[List[Tuple[int, int]], List[float]]:
        """
        Find cycle boundaries using peaks and valleys.
        
        Returns:
            Tuple of (boundaries, confidences)
        """
        boundaries = []
        confidences = []
        
        if len(peaks) < 2 and len(valleys) < 2:
            return boundaries, confidences
        
        # Merge and sort extrema
        extrema = []
        for p in peaks:
            extrema.append((p, 'peak', signal_data[p]))
        for v in valleys:
            extrema.append((v, 'valley', signal_data[v]))
        
        extrema.sort(key=lambda x: x[0])
        
        if len(extrema) < 2:
            return boundaries, confidences
        
        # Expected cycle duration from dominant frequency
        if dominant_freq > 0:
            expected_duration = 1.0 / dominant_freq
            expected_frames = int(expected_duration * fps)
        else:
            expected_frames = int(fps * 2)  # Default 2 second cycles
        
        # Find cycles starting from each peak or valley
        # A cycle is valley-to-valley or peak-to-peak
        for i, (idx1, type1, val1) in enumerate(extrema[:-1]):
            for j in range(i + 1, len(extrema)):
                idx2, type2, val2 = extrema[j]
                
                # Cycle should be same-type extrema
                if type1 != type2:
                    continue
                
                duration_frames = idx2 - idx1
                duration_sec = duration_frames / fps
                
                # Check duration constraints
                if duration_sec < self.config.min_cycle_duration:
                    continue
                if duration_sec > self.config.max_cycle_duration:
                    break
                
                # Calculate confidence based on:
                # 1. Duration consistency with dominant frequency
                # 2. Amplitude consistency
                # 3. Shape regularity
                
                confidence = 1.0
                
                # Duration consistency
                if expected_frames > 0:
                    duration_ratio = duration_frames / expected_frames
                    confidence *= np.exp(-0.5 * (duration_ratio - 1) ** 2)
                
                # Amplitude consistency
                if type1 == 'peak':
                    # Check for valley between peaks
                    mid_valleys = [e for e in extrema[i:j] if e[1] == 'valley']
                    if mid_valleys:
                        amplitude = (val1 + val2) / 2 - mid_valleys[0][2]
                        if amplitude > 0:
                            confidence *= min(1.0, amplitude / np.ptp(signal_data))
                
                if confidence >= self.config.min_segment_confidence:
                    boundaries.append((idx1, idx2))
                    confidences.append(confidence)
                    break  # Found cycle starting at this extremum
        
        return boundaries, confidences
    
    def _calculate_signal_quality(
        self,
        signal_data: np.ndarray,
        boundaries: List[Tuple[int, int]],
        confidences: List[float],
        noise_level: float
    ) -> float:
        """Calculate overall signal quality score."""
        if not boundaries:
            return 0.0
        
        # Factors:
        # 1. Average cycle confidence
        avg_confidence = np.mean(confidences) if confidences else 0.0
        
        # 2. Noise level (lower is better)
        noise_factor = 1.0 / (1.0 + noise_level)
        
        # 3. Cycle consistency
        if len(boundaries) >= 2:
            durations = [b[1] - b[0] for b in boundaries]
            duration_cv = np.std(durations) / (np.mean(durations) + 1e-10)
            consistency_factor = 1.0 / (1.0 + duration_cv)
        else:
            consistency_factor = 0.5
        
        return float(avg_confidence * 0.4 + noise_factor * 0.3 + consistency_factor * 0.3)


# =============================================================================
# Phase Classifier
# =============================================================================

class PhaseClassifier:
    """
    Classifies motion phases (eccentric, concentric, isometric).
    Uses velocity direction and magnitude analysis.
    """
    
    def __init__(self, config: SegmentationConfig):
        self.config = config
        self.signal_processor = SignalProcessor(config)
    
    def classify_phases(
        self,
        velocity_signal: np.ndarray,
        angle_signals: Dict[str, np.ndarray],
        fps: float = 30.0
    ) -> List[Tuple[int, int, MotionPhase, float]]:
        """
        Classify motion phases from velocity and angle data.
        
        Args:
            velocity_signal: Aggregate velocity time series
            angle_signals: Dictionary of joint angle time series
            fps: Frames per second
            
        Returns:
            List of (start_frame, end_frame, phase, confidence) tuples
        """
        if len(velocity_signal) < 5:
            return []
        
        # Compute velocity direction from angle changes
        # Positive = angle increasing (extension), Negative = angle decreasing (flexion)
        direction_signal = self._compute_direction_signal(angle_signals)
        
        if len(direction_signal) != len(velocity_signal):
            # Fallback to velocity-only classification
            direction_signal = np.zeros(len(velocity_signal))
        
        # Classify each frame
        max_velocity = np.max(velocity_signal) if len(velocity_signal) > 0 else 1.0
        frame_phases = []
        
        for i in range(len(velocity_signal)):
            phase = self._classify_frame(
                velocity_signal[i],
                max_velocity,
                direction_signal[i] if i < len(direction_signal) else 0.0
            )
            frame_phases.append(phase)
        
        # Merge consecutive same-phase frames into segments
        segments = self._merge_phases(frame_phases, fps)
        
        # Calculate confidence for each segment
        result = []
        for start, end, phase in segments:
            confidence = self._calculate_phase_confidence(
                velocity_signal[start:end+1],
                max_velocity,
                phase
            )
            result.append((start, end, phase, confidence))
        
        return result
    
    def _compute_direction_signal(
        self,
        angle_signals: Dict[str, np.ndarray]
    ) -> np.ndarray:
        """Compute motion direction from angle changes."""
        if not angle_signals:
            return np.array([])
        
        # Use the most active joint's angle change as direction indicator
        max_range = 0.0
        primary_signal = None
        
        for name, angles in angle_signals.items():
            if len(angles) > 0:
                angle_range = np.ptp(angles)
                if angle_range > max_range:
                    max_range = angle_range
                    primary_signal = angles
        
        if primary_signal is None or len(primary_signal) < 2:
            return np.array([])
        
        # Direction is derivative of angle
        direction = self.signal_processor.compute_derivative(primary_signal)
        
        return direction
    
    def _classify_frame(
        self,
        velocity: float,
        max_velocity: float,
        direction: float
    ) -> MotionPhase:
        """Classify a single frame's phase."""
        if max_velocity < 1e-10:
            return MotionPhase.ISOMETRIC
        
        normalized_vel = velocity / max_velocity
        
        if normalized_vel < self.config.isometric_velocity_threshold:
            return MotionPhase.ISOMETRIC
        
        # Direction determines phase type
        # Positive direction (angle increasing) = typically concentric
        # Negative direction (angle decreasing) = typically eccentric
        # This is exercise-agnostic - the actual meaning depends on the exercise
        
        if abs(direction) < 0.01:
            return MotionPhase.TRANSITION
        elif direction > 0:
            return MotionPhase.CONCENTRIC
        else:
            return MotionPhase.ECCENTRIC
    
    def _merge_phases(
        self,
        frame_phases: List[MotionPhase],
        fps: float
    ) -> List[Tuple[int, int, MotionPhase]]:
        """Merge consecutive same-phase frames."""
        if not frame_phases:
            return []
        
        min_frames = max(1, int(self.config.phase_transition_min_duration * fps))
        
        segments = []
        current_phase = frame_phases[0]
        start_frame = 0
        
        for i, phase in enumerate(frame_phases[1:], 1):
            if phase != current_phase:
                segments.append((start_frame, i - 1, current_phase))
                current_phase = phase
                start_frame = i
        
        # Add last segment
        segments.append((start_frame, len(frame_phases) - 1, current_phase))
        
        # Filter out very short segments (merge with neighbors)
        merged = []
        for seg in segments:
            duration = seg[1] - seg[0] + 1
            if duration >= min_frames:
                merged.append(seg)
            elif merged:
                # Extend previous segment
                prev = merged[-1]
                merged[-1] = (prev[0], seg[1], prev[2])
        
        return merged
    
    def _calculate_phase_confidence(
        self,
        velocities: np.ndarray,
        max_velocity: float,
        phase: MotionPhase
    ) -> float:
        """Calculate confidence for a phase classification."""
        if len(velocities) == 0:
            return 0.0
        
        if phase == MotionPhase.ISOMETRIC:
            # Confidence based on how low the velocity is
            avg_vel = np.mean(velocities)
            normalized = avg_vel / (max_velocity + 1e-10)
            return float(1.0 - min(1.0, normalized / self.config.isometric_velocity_threshold))
        
        elif phase in (MotionPhase.CONCENTRIC, MotionPhase.ECCENTRIC):
            # Confidence based on velocity consistency
            vel_std = np.std(velocities)
            vel_mean = np.mean(velocities)
            if vel_mean < 1e-10:
                return 0.5
            cv = vel_std / vel_mean
            return float(1.0 / (1.0 + cv))
        
        else:
            return 0.5


# =============================================================================
# Effort Unit Assembler
# =============================================================================

class EffortUnitAssembler:
    """
    Assembles motion segments into complete effort units (reps).
    """
    
    def __init__(self, config: SegmentationConfig):
        self.config = config
    
    def assemble_effort_units(
        self,
        segments: List[MotionSegment],
        cycle_boundaries: List[Tuple[int, int]],
        fps: float = 30.0
    ) -> List[EffortUnit]:
        """
        Assemble segments into effort units.
        
        Args:
            segments: List of classified motion segments
            cycle_boundaries: Detected cycle boundaries
            fps: Frames per second
            
        Returns:
            List of assembled effort units
        """
        if not segments:
            return []
        
        effort_units = []
        
        if cycle_boundaries:
            # Use cycle boundaries to group segments
            for unit_id, (start_frame, end_frame) in enumerate(cycle_boundaries):
                unit_segments = self._get_segments_in_range(
                    segments, start_frame, end_frame
                )
                
                if unit_segments:
                    effort_unit = self._create_effort_unit(
                        unit_id, unit_segments, fps
                    )
                    effort_units.append(effort_unit)
        else:
            # No cycles detected - try to infer units from phase patterns
            effort_units = self._infer_units_from_phases(segments, fps)
        
        return effort_units
    
    def _get_segments_in_range(
        self,
        segments: List[MotionSegment],
        start_frame: int,
        end_frame: int
    ) -> List[MotionSegment]:
        """Get segments that overlap with frame range."""
        result = []
        for seg in segments:
            # Check for overlap
            if seg.end_frame >= start_frame and seg.start_frame <= end_frame:
                result.append(seg)
        return result
    
    def _create_effort_unit(
        self,
        unit_id: int,
        segments: List[MotionSegment],
        fps: float
    ) -> EffortUnit:
        """Create an effort unit from segments."""
        start_time = min(s.start_time for s in segments)
        end_time = max(s.end_time for s in segments)
        
        # Calculate confidence
        confidences = [s.confidence for s in segments]
        avg_confidence = float(np.mean(confidences)) if confidences else 0.5
        
        # Calculate tempo (E:I:C ratio)
        tempo = self._calculate_tempo(segments)
        
        # Assess quality
        quality = self._assess_quality(segments, avg_confidence)
        
        # Calculate completeness
        completeness = self._calculate_completeness(segments)
        
        return EffortUnit(
            unit_id=unit_id,
            start_time=start_time,
            end_time=end_time,
            segments=segments,
            confidence=avg_confidence,
            quality=quality,
            tempo=tempo,
            completeness=completeness
        )
    
    def _calculate_tempo(
        self,
        segments: List[MotionSegment]
    ) -> Tuple[float, float, float]:
        """Calculate E:I:C tempo ratio."""
        eccentric_time = sum(
            s.duration for s in segments if s.phase == MotionPhase.ECCENTRIC
        )
        isometric_time = sum(
            s.duration for s in segments if s.phase == MotionPhase.ISOMETRIC
        )
        concentric_time = sum(
            s.duration for s in segments if s.phase == MotionPhase.CONCENTRIC
        )
        
        total = eccentric_time + isometric_time + concentric_time
        if total < 1e-10:
            return (1.0, 0.0, 1.0)
        
        return (
            eccentric_time / total * 2,
            isometric_time / total * 2,
            concentric_time / total * 2
        )
    
    def _assess_quality(
        self,
        segments: List[MotionSegment],
        avg_confidence: float
    ) -> CycleQuality:
        """Assess quality of effort unit detection."""
        # Check for required phases
        phases = {s.phase for s in segments}
        has_concentric = MotionPhase.CONCENTRIC in phases
        has_eccentric = MotionPhase.ECCENTRIC in phases
        
        if avg_confidence >= 0.8 and has_concentric and has_eccentric:
            return CycleQuality.EXCELLENT
        elif avg_confidence >= 0.6 and (has_concentric or has_eccentric):
            return CycleQuality.GOOD
        elif avg_confidence >= 0.4:
            return CycleQuality.FAIR
        else:
            return CycleQuality.POOR
    
    def _calculate_completeness(
        self,
        segments: List[MotionSegment]
    ) -> float:
        """Calculate how complete the rep appears."""
        phases = {s.phase for s in segments}
        
        # A complete rep should have both concentric and eccentric phases
        score = 0.0
        if MotionPhase.CONCENTRIC in phases:
            score += 0.5
        if MotionPhase.ECCENTRIC in phases:
            score += 0.5
        
        return score
    
    def _infer_units_from_phases(
        self,
        segments: List[MotionSegment],
        fps: float
    ) -> List[EffortUnit]:
        """Infer effort units from phase sequence patterns."""
        if not segments:
            return []
        
        effort_units = []
        current_unit_segments = []
        unit_id = 0
        
        # Look for concentric-eccentric or eccentric-concentric pairs
        prev_primary_phase = None
        
        for seg in segments:
            if seg.phase in (MotionPhase.CONCENTRIC, MotionPhase.ECCENTRIC):
                if prev_primary_phase is None:
                    current_unit_segments.append(seg)
                    prev_primary_phase = seg.phase
                elif seg.phase != prev_primary_phase:
                    # Phase change - this completes a half-rep
                    current_unit_segments.append(seg)
                    # Check if we have a complete unit
                    phases = {s.phase for s in current_unit_segments}
                    if MotionPhase.CONCENTRIC in phases and MotionPhase.ECCENTRIC in phases:
                        effort_unit = self._create_effort_unit(
                            unit_id, current_unit_segments, fps
                        )
                        effort_units.append(effort_unit)
                        unit_id += 1
                        current_unit_segments = []
                        prev_primary_phase = None
                    else:
                        prev_primary_phase = seg.phase
                else:
                    # Same phase - might be starting new unit
                    if current_unit_segments:
                        effort_unit = self._create_effort_unit(
                            unit_id, current_unit_segments, fps
                        )
                        effort_units.append(effort_unit)
                        unit_id += 1
                    current_unit_segments = [seg]
                    prev_primary_phase = seg.phase
            else:
                # Isometric or transition - add to current unit
                if current_unit_segments:
                    current_unit_segments.append(seg)
        
        # Handle remaining segments
        if current_unit_segments:
            effort_unit = self._create_effort_unit(
                unit_id, current_unit_segments, fps
            )
            effort_units.append(effort_unit)
        
        return effort_units


# =============================================================================
# Main Temporal Segmenter
# =============================================================================

class TemporalSegmenter:
    """
    Main class for temporal segmentation of motion data.
    
    Consumes normalized pose and kinematics streams and outputs
    time-bounded motion segments with confidence scores.
    
    Example usage:
        segmenter = TemporalSegmenter()
        result = segmenter.segment(frames, fps=30.0)
        
        for unit in result.effort_units:
            print(f"Rep {unit.unit_id}: {unit.duration:.2f}s, confidence={unit.confidence:.2f}")
            for seg in unit.segments:
                print(f"  {seg.phase.name}: {seg.start_time:.2f}-{seg.end_time:.2f}s")
    """
    
    def __init__(self, config: Optional[SegmentationConfig] = None):
        self.config = config or SegmentationConfig()
        
        # Initialize components
        self.signal_processor = SignalProcessor(self.config)
        self.joint_angle_calculator = JointAngleCalculator()
        self.velocity_analyzer = VelocityAnalyzer(self.config)
        self.cycle_detector = CycleDetector(self.config)
        self.phase_classifier = PhaseClassifier(self.config)
        self.effort_unit_assembler = EffortUnitAssembler(self.config)
        
        # Optional: Body proportion normalizer
        self.normalizer = BodyProportionNormalizer()
    
    def segment(
        self,
        frames: List[PoseFrame],
        fps: float = 30.0,
        normalize: bool = True
    ) -> 'SegmentationResult':
        """
        Segment motion data into effort units and phases.
        
        Args:
            frames: List of pose frames
            fps: Frames per second
            normalize: Whether to normalize poses
            
        Returns:
            SegmentationResult containing all analysis
        """
        if len(frames) < 10:
            return SegmentationResult(
                frames=frames,
                fps=fps,
                segments=[],
                effort_units=[],
                cycle_detection=None,
                signal_quality=0.0
            )
        
        # Step 1: Normalize poses if requested
        if normalize:
            normalized_poses = [self.normalizer.normalize(f.get_landmark_array()) for f in frames]
        else:
            normalized_poses = None
        
        # Step 2: Compute velocities
        landmark_velocities = self.velocity_analyzer.compute_landmark_velocities(
            frames, fps
        )
        aggregate_velocity = self.velocity_analyzer.compute_aggregate_velocity(
            landmark_velocities
        )
        
        # Step 3: Compute joint angles
        angle_signals = {}
        for joint_name in JointAngleCalculator.JOINT_DEFINITIONS.keys():
            angles = self.joint_angle_calculator.calculate_angle_series(
                frames, joint_name
            )
            if len(angles) > 0 and not np.all(np.isnan(angles)):
                # Clean and smooth
                nan_fill = float(np.nanmean(angles))
                angles = np.nan_to_num(angles, nan=nan_fill)
                angles = self.signal_processor.smooth(angles)
                angle_signals[joint_name] = angles
        
        # Step 4: Detect cycles
        # Use aggregate velocity for cycle detection
        cycle_result = self.cycle_detector.detect_cycles(aggregate_velocity, fps)
        
        # Step 5: Classify phases
        phase_segments = self.phase_classifier.classify_phases(
            aggregate_velocity, angle_signals, fps
        )
        
        # Step 6: Create MotionSegment objects
        segments = self._create_motion_segments(
            frames, phase_segments, landmark_velocities, angle_signals, fps
        )
        
        # Step 7: Assemble effort units
        effort_units = self.effort_unit_assembler.assemble_effort_units(
            segments, cycle_result.cycle_boundaries, fps
        )
        
        # Calculate overall signal quality
        signal_quality = self._calculate_overall_quality(
            cycle_result, segments, effort_units
        )
        
        return SegmentationResult(
            frames=frames,
            fps=fps,
            segments=segments,
            effort_units=effort_units,
            cycle_detection=cycle_result,
            signal_quality=signal_quality,
            normalized_poses=normalized_poses,
            velocity_signals=landmark_velocities,
            angle_signals=angle_signals,
            aggregate_velocity=aggregate_velocity
        )
    
    def _create_motion_segments(
        self,
        frames: List[PoseFrame],
        phase_segments: List[Tuple[int, int, MotionPhase, float]],
        landmark_velocities: Dict[str, np.ndarray],
        angle_signals: Dict[str, np.ndarray],
        fps: float
    ) -> List[MotionSegment]:
        """Create MotionSegment objects from phase classification."""
        segments = []
        
        aggregate_velocity = self.velocity_analyzer.compute_aggregate_velocity(
            landmark_velocities
        )
        
        for start_frame, end_frame, phase, confidence in phase_segments:
            # Calculate times
            start_time = frames[start_frame].timestamp if start_frame < len(frames) else start_frame / fps
            end_time = frames[end_frame].timestamp if end_frame < len(frames) else end_frame / fps
            
            # Find primary joints (most active in this segment)
            primary_joints = self._find_primary_joints(
                angle_signals, start_frame, end_frame
            )
            
            # Calculate velocity stats
            seg_velocities = aggregate_velocity[start_frame:end_frame+1] if len(aggregate_velocity) > end_frame else []
            avg_velocity = float(np.mean(seg_velocities)) if len(seg_velocities) > 0 else 0.0
            peak_velocity = float(np.max(seg_velocities)) if len(seg_velocities) > 0 else 0.0
            
            # Calculate ROM for primary joints
            rom = {}
            for joint in primary_joints[:3]:  # Top 3 joints
                if joint in angle_signals:
                    joint_angles = angle_signals[joint][start_frame:end_frame+1]
                    if len(joint_angles) > 0:
                        rom[joint] = float(np.ptp(joint_angles))
            
            segment = MotionSegment(
                start_time=start_time,
                end_time=end_time,
                start_frame=start_frame,
                end_frame=end_frame,
                phase=phase,
                confidence=confidence,
                primary_joints=primary_joints,
                avg_velocity=avg_velocity,
                peak_velocity=peak_velocity,
                range_of_motion=rom
            )
            segments.append(segment)
        
        return segments
    
    def _find_primary_joints(
        self,
        angle_signals: Dict[str, np.ndarray],
        start_frame: int,
        end_frame: int
    ) -> List[str]:
        """Find joints with most activity in a segment."""
        joint_activity = []
        
        for joint_name, angles in angle_signals.items():
            if len(angles) > end_frame:
                segment_angles = angles[start_frame:end_frame+1]
                activity = np.ptp(segment_angles)  # Range of motion
                joint_activity.append((joint_name, activity))
        
        # Sort by activity descending
        joint_activity.sort(key=lambda x: x[1], reverse=True)
        
        return [j[0] for j in joint_activity]
    
    def _calculate_overall_quality(
        self,
        cycle_result: CycleDetectionResult,
        segments: List[MotionSegment],
        effort_units: List[EffortUnit]
    ) -> float:
        """Calculate overall segmentation quality."""
        factors = []
        
        # Cycle detection quality
        if cycle_result:
            factors.append(cycle_result.signal_quality)
        
        # Segment confidence
        if segments:
            avg_seg_confidence = np.mean([s.confidence for s in segments])
            factors.append(avg_seg_confidence)
        
        # Effort unit quality
        if effort_units:
            quality_scores = {
                CycleQuality.EXCELLENT: 1.0,
                CycleQuality.GOOD: 0.75,
                CycleQuality.FAIR: 0.5,
                CycleQuality.POOR: 0.25
            }
            avg_unit_quality = np.mean([
                quality_scores.get(u.quality, 0.5) for u in effort_units
            ])
            factors.append(avg_unit_quality)
        
        return float(np.mean(factors)) if factors else 0.0


@dataclass
class SegmentationResult:
    """
    Complete result from temporal segmentation.
    
    Attributes:
        frames: Original pose frames
        fps: Frames per second
        segments: List of detected motion segments
        effort_units: List of assembled effort units (reps)
        cycle_detection: Cycle detection analysis
        signal_quality: Overall signal quality score [0, 1]
        normalized_poses: Optional normalized poses
        velocity_signals: Landmark velocity time series
        angle_signals: Joint angle time series
        aggregate_velocity: Aggregate velocity signal
    """
    frames: List[PoseFrame]
    fps: float
    segments: List[MotionSegment]
    effort_units: List[EffortUnit]
    cycle_detection: Optional[CycleDetectionResult]
    signal_quality: float
    normalized_poses: Optional[List[NormalizedPose]] = None
    velocity_signals: Dict[str, np.ndarray] = field(default_factory=dict)
    angle_signals: Dict[str, np.ndarray] = field(default_factory=dict)
    aggregate_velocity: Optional[np.ndarray] = None
    
    @property
    def total_reps(self) -> int:
        """Total number of detected reps."""
        return len(self.effort_units)
    
    @property
    def avg_rep_duration(self) -> float:
        """Average rep duration in seconds."""
        if not self.effort_units:
            return 0.0
        return float(np.mean([u.duration for u in self.effort_units]))
    
    @property
    def phase_distribution(self) -> Dict[MotionPhase, float]:
        """Distribution of time spent in each phase."""
        total_time = sum(s.duration for s in self.segments)
        if total_time < 1e-10:
            return {}
        
        distribution = {}
        for phase in MotionPhase:
            phase_time = sum(s.duration for s in self.segments if s.phase == phase)
            distribution[phase] = phase_time / total_time
        
        return distribution
    
    def get_effort_unit(self, unit_id: int) -> Optional[EffortUnit]:
        """Get effort unit by ID."""
        for unit in self.effort_units:
            if unit.unit_id == unit_id:
                return unit
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'fps': self.fps,
            'total_frames': len(self.frames),
            'total_reps': self.total_reps,
            'avg_rep_duration': self.avg_rep_duration,
            'signal_quality': self.signal_quality,
            'segments': [
                {
                    'start_time': s.start_time,
                    'end_time': s.end_time,
                    'phase': s.phase.name,
                    'confidence': s.confidence,
                    'primary_joints': s.primary_joints,
                }
                for s in self.segments
            ],
            'effort_units': [
                {
                    'unit_id': u.unit_id,
                    'start_time': u.start_time,
                    'end_time': u.end_time,
                    'duration': u.duration,
                    'confidence': u.confidence,
                    'quality': u.quality.name,
                    'tempo': u.tempo,
                    'completeness': u.completeness,
                }
                for u in self.effort_units
            ],
            'phase_distribution': {
                k.name: v for k, v in self.phase_distribution.items()
            }
        }


# =============================================================================
# Utility Functions
# =============================================================================

def print_segmentation_summary(result: SegmentationResult) -> None:
    """Print a human-readable summary of segmentation results."""
    print("=" * 60)
    print("TEMPORAL SEGMENTATION SUMMARY")
    print("=" * 60)
    print(f"Total frames: {len(result.frames)}")
    print(f"FPS: {result.fps}")
    print(f"Signal quality: {result.signal_quality:.2%}")
    print()
    
    print(f"Detected {result.total_reps} effort units (reps)")
    print(f"Average rep duration: {result.avg_rep_duration:.2f}s")
    print()
    
    if result.cycle_detection:
        print("Cycle Detection:")
        print(f"  Dominant frequency: {result.cycle_detection.dominant_frequency:.2f} Hz")
        print(f"  Noise level: {result.cycle_detection.noise_level:.2%}")
    print()
    
    print("Phase Distribution:")
    for phase, fraction in result.phase_distribution.items():
        if fraction > 0.01:
            print(f"  {phase.name}: {fraction:.1%}")
    print()
    
    print("Effort Units:")
    for unit in result.effort_units:
        print(f"  Rep {unit.unit_id + 1}: {unit.start_time:.2f}s - {unit.end_time:.2f}s")
        print(f"    Duration: {unit.duration:.2f}s | Confidence: {unit.confidence:.2%}")
        print(f"    Quality: {unit.quality.name} | Completeness: {unit.completeness:.0%}")
        print(f"    Tempo (E:I:C): {unit.tempo[0]:.1f}:{unit.tempo[1]:.1f}:{unit.tempo[2]:.1f}")
    print()
    print("=" * 60)
