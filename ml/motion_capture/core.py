"""
FIZI Motion Capture System
==========================
Full-body motion capture using MediaPipe Pose with anti-spoofing measures.

Features:
- Full-body landmark detection (33 points)
- Body proportion normalization for user-consistent representation
- Velocity, acceleration, and joint symmetry tracking
- Partial-body and off-camera rejection
- Static and looped video spoofing detection
"""

import numpy as np
from typing import Optional, Tuple, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
import time


class SessionStatus(Enum):
    """Status of a motion capture session."""
    VALID = "valid"
    PARTIAL_BODY = "partial_body"
    OFF_CAMERA = "off_camera"
    STATIC_MOTION = "static_motion"
    LOOPED_MOTION = "looped_motion"
    INSUFFICIENT_DATA = "insufficient_data"
    LOW_CONFIDENCE = "low_confidence"


@dataclass
class PoseLandmark:
    """Individual pose landmark with confidence."""
    x: float
    y: float
    z: float
    visibility: float
    
    def to_array(self) -> np.ndarray:
        return np.array([self.x, self.y, self.z])
    
    def is_visible(self, threshold: float = 0.5) -> bool:
        return self.visibility >= threshold


@dataclass
class PoseFrame:
    """Single frame of pose data with all landmarks."""
    landmarks: List[PoseLandmark]
    timestamp: float
    frame_id: int
    
    def get_landmark_array(self) -> np.ndarray:
        """Get all landmarks as Nx3 array."""
        return np.array([lm.to_array() for lm in self.landmarks])
    
    def get_visibility_array(self) -> np.ndarray:
        """Get visibility scores for all landmarks."""
        return np.array([lm.visibility for lm in self.landmarks])
    
    def get_weighted_landmark_array(self, threshold: float = 0.3) -> Tuple[np.ndarray, np.ndarray]:
        """
        Get landmarks with visibility weights for robust processing.
        
        Args:
            threshold: Minimum visibility to include landmark
            
        Returns:
            Tuple of (landmarks Nx3, weights N)
        """
        positions = self.get_landmark_array()
        visibilities = self.get_visibility_array()
        
        # Apply threshold and create weights
        weights = np.where(visibilities >= threshold, visibilities, 0.0)
        
        return positions, weights
    
    def get_visible_landmarks_mask(self, threshold: float = 0.5) -> np.ndarray:
        """
        Get boolean mask of visible landmarks.
        
        Args:
            threshold: Minimum visibility score
            
        Returns:
            Boolean array of length N
        """
        return self.get_visibility_array() >= threshold
    
    def get_visibility_confidence(self) -> float:
        """
        Get overall frame visibility confidence.
        
        Returns:
            Float 0-1 representing overall landmark visibility quality
        """
        visibilities = self.get_visibility_array()
        # Weight essential landmarks more heavily
        essential_indices = [0, 11, 12, 23, 24, 25, 26, 27, 28]  # Nose, shoulders, hips, knees, ankles
        essential_vis = [visibilities[i] for i in essential_indices if i < len(visibilities)]
        
        if not essential_vis:
            return float(np.mean(visibilities))
        
        # Combine overall and essential visibility
        overall = float(np.mean(visibilities))
        essential = float(np.mean(essential_vis))
        
        return 0.4 * overall + 0.6 * essential


@dataclass
class MotionMetrics:
    """Computed motion metrics for a frame."""
    velocities: np.ndarray  # Per-landmark velocities
    accelerations: np.ndarray  # Per-landmark accelerations
    joint_angles: Dict[str, float]  # Named joint angles
    symmetry_scores: Dict[str, float]  # Left-right symmetry
    overall_motion_magnitude: float
    timestamp: float


@dataclass
class NormalizedPose:
    """Pose normalized by body proportions."""
    landmarks: np.ndarray  # Normalized landmark positions
    body_scale: float  # Scale factor used
    reference_point: Any  # Hip center used as origin (ndarray)
    torso_length: float
    arm_span: float
    leg_length: float


@dataclass
class SessionAnalysis:
    """Complete analysis of a motion capture session."""
    status: SessionStatus
    frames_processed: int
    valid_frames: int
    average_confidence: float
    motion_variance: float
    loop_score: float  # 0-1, higher = more likely looped
    static_score: float  # 0-1, higher = more static
    symmetry_consistency: float
    user_signature: Optional[np.ndarray] = None
    rejection_reason: Optional[str] = None


# MediaPipe Pose landmark indices
class LandmarkIndex:
    """MediaPipe Pose landmark indices."""
    NOSE = 0
    LEFT_EYE_INNER = 1
    LEFT_EYE = 2
    LEFT_EYE_OUTER = 3
    RIGHT_EYE_INNER = 4
    RIGHT_EYE = 5
    RIGHT_EYE_OUTER = 6
    LEFT_EAR = 7
    RIGHT_EAR = 8
    MOUTH_LEFT = 9
    MOUTH_RIGHT = 10
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_ELBOW = 13
    RIGHT_ELBOW = 14
    LEFT_WRIST = 15
    RIGHT_WRIST = 16
    LEFT_PINKY = 17
    RIGHT_PINKY = 18
    LEFT_INDEX = 19
    RIGHT_INDEX = 20
    LEFT_THUMB = 21
    RIGHT_THUMB = 22
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28
    LEFT_HEEL = 29
    RIGHT_HEEL = 30
    LEFT_FOOT_INDEX = 31
    RIGHT_FOOT_INDEX = 32
    
    # Essential landmarks that must be visible for full-body tracking
    ESSENTIAL = [
        NOSE, LEFT_SHOULDER, RIGHT_SHOULDER,
        LEFT_HIP, RIGHT_HIP, LEFT_KNEE, RIGHT_KNEE,
        LEFT_ANKLE, RIGHT_ANKLE
    ]
    
    # Pairs for symmetry analysis
    SYMMETRY_PAIRS = [
        (LEFT_SHOULDER, RIGHT_SHOULDER),
        (LEFT_ELBOW, RIGHT_ELBOW),
        (LEFT_WRIST, RIGHT_WRIST),
        (LEFT_HIP, RIGHT_HIP),
        (LEFT_KNEE, RIGHT_KNEE),
        (LEFT_ANKLE, RIGHT_ANKLE),
    ]


class BodyProportionNormalizer:
    """
    Normalizes pose landmarks using body proportions.
    Creates a consistent representation regardless of distance from camera.
    """
    
    def __init__(self):
        self.reference_torso_length = 1.0  # Normalized reference
    
    def compute_body_metrics(self, landmarks: np.ndarray) -> Dict[str, Any]:
        """Compute body proportion metrics from landmarks."""
        # Hip center as origin
        hip_center = (landmarks[LandmarkIndex.LEFT_HIP] + 
                      landmarks[LandmarkIndex.RIGHT_HIP]) / 2
        
        # Shoulder center
        shoulder_center = (landmarks[LandmarkIndex.LEFT_SHOULDER] + 
                          landmarks[LandmarkIndex.RIGHT_SHOULDER]) / 2
        
        # Torso length (hip center to shoulder center)
        torso_length = np.linalg.norm(shoulder_center - hip_center)
        
        # Shoulder width
        shoulder_width = np.linalg.norm(
            landmarks[LandmarkIndex.LEFT_SHOULDER] - 
            landmarks[LandmarkIndex.RIGHT_SHOULDER]
        )
        
        # Arm lengths
        left_upper_arm = np.linalg.norm(
            landmarks[LandmarkIndex.LEFT_ELBOW] - 
            landmarks[LandmarkIndex.LEFT_SHOULDER]
        )
        left_forearm = np.linalg.norm(
            landmarks[LandmarkIndex.LEFT_WRIST] - 
            landmarks[LandmarkIndex.LEFT_ELBOW]
        )
        right_upper_arm = np.linalg.norm(
            landmarks[LandmarkIndex.RIGHT_ELBOW] - 
            landmarks[LandmarkIndex.RIGHT_SHOULDER]
        )
        right_forearm = np.linalg.norm(
            landmarks[LandmarkIndex.RIGHT_WRIST] - 
            landmarks[LandmarkIndex.RIGHT_ELBOW]
        )
        
        # Leg lengths
        left_thigh = np.linalg.norm(
            landmarks[LandmarkIndex.LEFT_KNEE] - 
            landmarks[LandmarkIndex.LEFT_HIP]
        )
        left_shin = np.linalg.norm(
            landmarks[LandmarkIndex.LEFT_ANKLE] - 
            landmarks[LandmarkIndex.LEFT_KNEE]
        )
        right_thigh = np.linalg.norm(
            landmarks[LandmarkIndex.RIGHT_KNEE] - 
            landmarks[LandmarkIndex.RIGHT_HIP]
        )
        right_shin = np.linalg.norm(
            landmarks[LandmarkIndex.RIGHT_ANKLE] - 
            landmarks[LandmarkIndex.RIGHT_KNEE]
        )
        
        return {
            'torso_length': torso_length,
            'shoulder_width': shoulder_width,
            'left_arm_length': left_upper_arm + left_forearm,
            'right_arm_length': right_upper_arm + right_forearm,
            'left_leg_length': left_thigh + left_shin,
            'right_leg_length': right_thigh + right_shin,
            'arm_span': shoulder_width + left_upper_arm + left_forearm + 
                        right_upper_arm + right_forearm,
            'hip_center': hip_center,
            'shoulder_center': shoulder_center,
        }
    
    def normalize(self, landmarks: np.ndarray, 
                  visibility: Optional[np.ndarray] = None) -> NormalizedPose:
        """
        Normalize landmarks to body-proportion-invariant representation.
        
        Args:
            landmarks: Nx3 array of landmark positions
            visibility: Optional visibility scores
            
        Returns:
            NormalizedPose with normalized coordinates
        """
        metrics = self.compute_body_metrics(landmarks)
        
        # Use torso length as scale reference
        scale = metrics['torso_length']
        if scale < 0.01:  # Prevent division by near-zero
            scale = 1.0
        
        # Translate to hip center as origin
        hip_center = metrics['hip_center']
        centered = landmarks - hip_center
        
        # Scale to normalized torso length
        normalized = centered / scale
        
        return NormalizedPose(
            landmarks=normalized,
            body_scale=scale,
            reference_point=hip_center,
            torso_length=metrics['torso_length'] / scale,
            arm_span=metrics['arm_span'] / scale,
            leg_length=(metrics['left_leg_length'] + metrics['right_leg_length']) / (2 * scale)
        )


class MotionAnalyzer:
    """
    Analyzes motion patterns including velocity, acceleration, and symmetry.
    """
    
    def __init__(self, fps: float = 30.0):
        self.fps = fps
        self.dt = 1.0 / fps
        
        # Joint angle definitions (landmark triplets)
        self.joint_definitions = {
            'left_elbow': (LandmarkIndex.LEFT_SHOULDER, 
                          LandmarkIndex.LEFT_ELBOW, 
                          LandmarkIndex.LEFT_WRIST),
            'right_elbow': (LandmarkIndex.RIGHT_SHOULDER, 
                           LandmarkIndex.RIGHT_ELBOW, 
                           LandmarkIndex.RIGHT_WRIST),
            'left_shoulder': (LandmarkIndex.LEFT_ELBOW, 
                             LandmarkIndex.LEFT_SHOULDER, 
                             LandmarkIndex.LEFT_HIP),
            'right_shoulder': (LandmarkIndex.RIGHT_ELBOW, 
                              LandmarkIndex.RIGHT_SHOULDER, 
                              LandmarkIndex.RIGHT_HIP),
            'left_hip': (LandmarkIndex.LEFT_SHOULDER, 
                        LandmarkIndex.LEFT_HIP, 
                        LandmarkIndex.LEFT_KNEE),
            'right_hip': (LandmarkIndex.RIGHT_SHOULDER, 
                         LandmarkIndex.RIGHT_HIP, 
                         LandmarkIndex.RIGHT_KNEE),
            'left_knee': (LandmarkIndex.LEFT_HIP, 
                         LandmarkIndex.LEFT_KNEE, 
                         LandmarkIndex.LEFT_ANKLE),
            'right_knee': (LandmarkIndex.RIGHT_HIP, 
                          LandmarkIndex.RIGHT_KNEE, 
                          LandmarkIndex.RIGHT_ANKLE),
        }
    
    def compute_angle(self, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray) -> float:
        """Compute angle at p2 formed by p1-p2-p3 in degrees."""
        v1 = p1 - p2
        v2 = p3 - p2
        
        cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-8)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        
        return np.degrees(np.arccos(cos_angle))
    
    def compute_joint_angles(self, landmarks: np.ndarray) -> Dict[str, float]:
        """Compute all defined joint angles."""
        angles = {}
        for name, (i1, i2, i3) in self.joint_definitions.items():
            angles[name] = self.compute_angle(
                landmarks[i1], landmarks[i2], landmarks[i3]
            )
        return angles
    
    def compute_symmetry(self, landmarks: np.ndarray) -> Dict[str, float]:
        """
        Compute left-right symmetry scores.
        Returns scores where 1.0 = perfect symmetry, 0.0 = completely asymmetric.
        """
        symmetry = {}
        
        # Compute midline (average of hip and shoulder centers)
        hip_center = (landmarks[LandmarkIndex.LEFT_HIP] + 
                      landmarks[LandmarkIndex.RIGHT_HIP]) / 2
        shoulder_center = (landmarks[LandmarkIndex.LEFT_SHOULDER] + 
                          landmarks[LandmarkIndex.RIGHT_SHOULDER]) / 2
        
        for (left_idx, right_idx) in LandmarkIndex.SYMMETRY_PAIRS:
            left_pt = landmarks[left_idx]
            right_pt = landmarks[right_idx]
            
            # Distance from midline
            left_dist = np.linalg.norm(left_pt - hip_center)
            right_dist = np.linalg.norm(right_pt - hip_center)
            
            # Symmetry score based on distance ratio
            max_dist = max(left_dist, right_dist, 1e-8)
            min_dist = min(left_dist, right_dist)
            
            pair_name = f"idx_{left_idx}_{right_idx}"
            symmetry[pair_name] = min_dist / max_dist
        
        return symmetry
    
    def compute_velocities(self, current: np.ndarray, 
                          previous: np.ndarray) -> np.ndarray:
        """Compute per-landmark velocities."""
        return (current - previous) / self.dt
    
    def compute_accelerations(self, velocities_current: np.ndarray,
                             velocities_previous: np.ndarray) -> np.ndarray:
        """Compute per-landmark accelerations."""
        return (velocities_current - velocities_previous) / self.dt
    
    def analyze_frame(self, current_landmarks: np.ndarray,
                     previous_landmarks: Optional[np.ndarray] = None,
                     previous_velocities: Optional[np.ndarray] = None,
                     timestamp: float = 0.0) -> MotionMetrics:
        """
        Compute all motion metrics for a frame.
        """
        # Joint angles
        joint_angles = self.compute_joint_angles(current_landmarks)
        
        # Symmetry
        symmetry_scores = self.compute_symmetry(current_landmarks)
        
        # Velocities and accelerations
        if previous_landmarks is not None:
            velocities = self.compute_velocities(current_landmarks, previous_landmarks)
        else:
            velocities = np.zeros_like(current_landmarks)
        
        if previous_velocities is not None:
            accelerations = self.compute_accelerations(velocities, previous_velocities)
        else:
            accelerations = np.zeros_like(current_landmarks)
        
        # Overall motion magnitude
        motion_magnitude = np.mean(np.linalg.norm(velocities, axis=1))
        
        return MotionMetrics(
            velocities=velocities,
            accelerations=accelerations,
            joint_angles=joint_angles,
            symmetry_scores=symmetry_scores,
            overall_motion_magnitude=motion_magnitude,
            timestamp=timestamp
        )


class AntiSpoofingDetector:
    """
    Detects static images and looped video spoofing attempts.
    """
    
    def __init__(self, 
                 static_threshold: float = 0.001,
                 loop_detection_window: int = 60,
                 loop_similarity_threshold: float = 0.95,
                 min_motion_variance: float = 0.0005):
        self.static_threshold = static_threshold
        self.loop_detection_window = loop_detection_window
        self.loop_similarity_threshold = loop_similarity_threshold
        self.min_motion_variance = min_motion_variance
        
        # History for loop detection
        self.motion_history: List[np.ndarray] = []
        self.velocity_history: List[float] = []
    
    def reset(self):
        """Reset detection state."""
        self.motion_history = []
        self.velocity_history = []
    
    def add_frame(self, landmarks: np.ndarray, motion_magnitude: float):
        """Add frame data for analysis."""
        # Store flattened landmarks for comparison
        self.motion_history.append(landmarks.flatten())
        self.velocity_history.append(motion_magnitude)
        
        # Keep bounded history
        if len(self.motion_history) > self.loop_detection_window * 2:
            self.motion_history.pop(0)
            self.velocity_history.pop(0)
    
    def compute_static_score(self) -> float:
        """
        Compute how static the motion is.
        Returns 0-1 where 1 = completely static (likely spoofed).
        """
        if len(self.velocity_history) < 10:
            return 0.0
        
        recent_velocities = self.velocity_history[-30:]
        avg_velocity = np.mean(recent_velocities)
        
        # Normalize to 0-1 score (higher = more static)
        # Using sigmoid-like transformation
        static_score = 1.0 / (1.0 + avg_velocity / self.static_threshold)
        
        return float(static_score)
    
    def compute_loop_score(self) -> float:
        """
        Detect if motion appears to be looped/repeated.
        Returns 0-1 where 1 = definitely looped.
        """
        if len(self.motion_history) < self.loop_detection_window:
            return 0.0
        
        history_array = np.array(self.motion_history)
        n_frames = len(history_array)
        
        # Check for repeating patterns at various loop lengths
        max_similarity = 0.0
        
        for loop_length in range(15, min(n_frames // 2, 90)):
            # Compare recent frames with frames from loop_length ago
            recent = history_array[-loop_length:]
            earlier = history_array[-2*loop_length:-loop_length]
            
            if len(recent) != len(earlier):
                continue
            
            # Compute normalized correlation
            recent_norm = recent - np.mean(recent, axis=0)
            earlier_norm = earlier - np.mean(earlier, axis=0)
            
            # Frame-by-frame similarity
            similarities = []
            for r, e in zip(recent_norm, earlier_norm):
                r_mag = np.linalg.norm(r)
                e_mag = np.linalg.norm(e)
                if r_mag > 1e-8 and e_mag > 1e-8:
                    sim = np.dot(r, e) / (r_mag * e_mag)
                    similarities.append(sim)
            
            if similarities:
                avg_similarity = np.mean(similarities)
                max_similarity = max(max_similarity, avg_similarity)
        
        return float(max(0.0, max_similarity))
    
    def compute_motion_variance(self) -> float:
        """Compute variance in motion patterns."""
        if len(self.velocity_history) < 10:
            return 0.0
        
        return float(np.var(self.velocity_history[-30:]))
    
    def is_likely_spoofed(self) -> Tuple[bool, str]:
        """
        Determine if the session appears to be spoofed.
        
        Returns:
            Tuple of (is_spoofed, reason)
        """
        static_score = self.compute_static_score()
        loop_score = self.compute_loop_score()
        motion_variance = self.compute_motion_variance()
        
        # Check for static image spoofing
        if static_score > 0.9:
            return True, "Motion is too static - possible image spoofing"
        
        # Check for looped video spoofing
        if loop_score > self.loop_similarity_threshold:
            return True, "Repeating motion pattern detected - possible video loop"
        
        # Check for unnaturally consistent motion
        if motion_variance < self.min_motion_variance and len(self.velocity_history) > 30:
            return True, "Unnatural motion consistency - possible synthetic input"
        
        return False, ""


class VisibilityValidator:
    """
    Validates that full body is visible and properly tracked.
    """
    
    def __init__(self, 
                 min_visibility: float = 0.5,
                 min_essential_visible: int = 7,
                 boundary_margin: float = 0.05):
        self.min_visibility = min_visibility
        self.min_essential_visible = min_essential_visible
        self.boundary_margin = boundary_margin
    
    def check_visibility(self, pose_frame: PoseFrame) -> Tuple[bool, SessionStatus, str]:
        """
        Check if full body is properly visible.
        
        Returns:
            Tuple of (is_valid, status, message)
        """
        visibility = pose_frame.get_visibility_array()
        landmarks = pose_frame.get_landmark_array()
        
        # Check essential landmarks
        essential_visible = sum(
            1 for idx in LandmarkIndex.ESSENTIAL 
            if visibility[idx] >= self.min_visibility
        )
        
        if essential_visible < self.min_essential_visible:
            return False, SessionStatus.PARTIAL_BODY, \
                   f"Only {essential_visible}/{len(LandmarkIndex.ESSENTIAL)} essential landmarks visible"
        
        # Check if landmarks are within frame boundaries
        x_coords = landmarks[:, 0]
        y_coords = landmarks[:, 1]
        
        # Check for off-camera (normalized coords should be in [0, 1])
        off_camera_count = np.sum(
            (x_coords < self.boundary_margin) | 
            (x_coords > 1 - self.boundary_margin) |
            (y_coords < self.boundary_margin) | 
            (y_coords > 1 - self.boundary_margin)
        )
        
        # Allow some landmarks to be at edges, but not too many
        if off_camera_count > 10:
            return False, SessionStatus.OFF_CAMERA, \
                   f"{off_camera_count} landmarks near or outside frame boundaries"
        
        # Check overall confidence
        avg_visibility = np.mean(visibility)
        if avg_visibility < self.min_visibility:
            return False, SessionStatus.LOW_CONFIDENCE, \
                   f"Average landmark confidence {avg_visibility:.2f} below threshold"
        
        return True, SessionStatus.VALID, "Full body properly visible"


class UserMotionSignature:
    """
    Creates a consistent motion representation/signature for a user.
    Used for user identification and consistency checking.
    """
    
    def __init__(self):
        self.body_proportions: List[Dict[str, float]] = []
        self.motion_patterns: List[np.ndarray] = []
        self.joint_angle_ranges: Dict[str, Tuple[float, float]] = {}
        self.symmetry_baseline: Dict[str, List[float]] = {}
    
    def add_sample(self, normalized_pose: NormalizedPose, 
                   motion_metrics: MotionMetrics,
                   body_metrics: Dict[str, float]):
        """Add a sample to build the signature."""
        # Store body proportions
        self.body_proportions.append({
            'torso_length': normalized_pose.torso_length,
            'arm_span': normalized_pose.arm_span,
            'leg_length': normalized_pose.leg_length,
        })
        
        # Store motion pattern (velocities + accelerations as feature)
        motion_feature = np.concatenate([
            motion_metrics.velocities.flatten(),
            motion_metrics.accelerations.flatten()
        ])
        self.motion_patterns.append(motion_feature)
        
        # Update joint angle ranges
        for joint, angle in motion_metrics.joint_angles.items():
            if joint not in self.joint_angle_ranges:
                self.joint_angle_ranges[joint] = (angle, angle)
            else:
                current_min, current_max = self.joint_angle_ranges[joint]
                self.joint_angle_ranges[joint] = (
                    min(current_min, angle),
                    max(current_max, angle)
                )
        
        # Update symmetry baseline
        for key, score in motion_metrics.symmetry_scores.items():
            if key not in self.symmetry_baseline:
                self.symmetry_baseline[key] = []
            self.symmetry_baseline[key].append(score)
    
    def compute_signature(self) -> Optional[np.ndarray]:
        """
        Compute a fixed-size signature vector for the user.
        Returns None if insufficient data.
        """
        if len(self.body_proportions) < 10:
            return None
        
        # Body proportion features (averaged)
        prop_features = []
        for key in ['torso_length', 'arm_span', 'leg_length']:
            values = [p[key] for p in self.body_proportions]
            prop_features.extend([np.mean(values), np.std(values)])
        
        # Joint range of motion features
        rom_features = []
        for joint in sorted(self.joint_angle_ranges.keys()):
            min_angle, max_angle = self.joint_angle_ranges[joint]
            rom_features.extend([min_angle, max_angle, max_angle - min_angle])
        
        # Symmetry features
        sym_features = []
        for key in sorted(self.symmetry_baseline.keys()):
            values = self.symmetry_baseline[key]
            sym_features.extend([np.mean(values), np.std(values)])
        
        # Motion pattern features (statistical summary)
        if self.motion_patterns:
            motion_array = np.array(self.motion_patterns)
            motion_features = [
                np.mean(motion_array),
                np.std(motion_array),
                np.percentile(motion_array, 25),
                np.percentile(motion_array, 75),
            ]
        else:
            motion_features = [0.0] * 4
        
        # Combine all features
        signature = np.array(prop_features + rom_features + sym_features + motion_features)
        
        return signature
    
    def get_body_proportion_stats(self) -> Dict[str, Tuple[float, float]]:
        """Get mean and std of body proportions."""
        stats = {}
        for key in ['torso_length', 'arm_span', 'leg_length']:
            values = [p[key] for p in self.body_proportions]
            if values:
                stats[key] = (np.mean(values), np.std(values))
        return stats
