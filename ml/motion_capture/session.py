"""
Motion Capture Session Manager
==============================
Manages complete motion capture sessions with MediaPipe integration.
"""

import cv2
import numpy as np
import mediapipe as mp
from typing import Optional, Tuple, List, Generator, Callable
from dataclasses import dataclass
import time
from collections import deque

from .core import (
    PoseLandmark, PoseFrame, MotionMetrics, NormalizedPose,
    SessionStatus, SessionAnalysis, LandmarkIndex,
    BodyProportionNormalizer, MotionAnalyzer,
    AntiSpoofingDetector, VisibilityValidator, UserMotionSignature
)


@dataclass
class SessionConfig:
    """Configuration for motion capture session."""
    # MediaPipe settings
    model_complexity: int = 2  # 0, 1, or 2 (higher = more accurate)
    min_detection_confidence: float = 0.7
    min_tracking_confidence: float = 0.7
    enable_segmentation: bool = False
    
    # Session settings
    target_fps: float = 30.0
    min_session_frames: int = 90  # Minimum 3 seconds at 30fps
    max_session_frames: int = 1800  # Maximum 60 seconds
    
    # Validation settings
    min_visibility_threshold: float = 0.5
    min_essential_landmarks: int = 7
    boundary_margin: float = 0.05
    
    # Anti-spoofing settings
    static_threshold: float = 0.001
    loop_detection_window: int = 60
    loop_similarity_threshold: float = 0.95
    min_motion_variance: float = 0.0005
    
    # Quality settings
    min_average_confidence: float = 0.6
    max_rejection_rate: float = 0.3  # Max 30% frames can be rejected


class MediaPipePoseExtractor:
    """
    Extracts pose landmarks using MediaPipe Pose.
    """
    
    def __init__(self, config: SessionConfig):
        self.config = config
        self.mp_pose = mp.solutions.pose  # type: ignore
        self.pose = None
    
    def __enter__(self):
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=self.config.model_complexity,
            enable_segmentation=self.config.enable_segmentation,
            min_detection_confidence=self.config.min_detection_confidence,
            min_tracking_confidence=self.config.min_tracking_confidence,
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.pose:
            self.pose.close()
    
    def extract(self, frame: np.ndarray, 
                frame_id: int, 
                timestamp: float) -> Optional[PoseFrame]:
        """
        Extract pose landmarks from a frame.
        
        Args:
            frame: BGR image from OpenCV
            frame_id: Frame sequence number
            timestamp: Frame timestamp in seconds
            
        Returns:
            PoseFrame if pose detected, None otherwise
        """
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Process with MediaPipe
        if self.pose is None:
            return None
        results = self.pose.process(rgb_frame)
        
        if not results.pose_landmarks:
            return None
        
        # Extract landmarks
        landmarks = []
        for lm in results.pose_landmarks.landmark:
            landmarks.append(PoseLandmark(
                x=lm.x,
                y=lm.y,
                z=lm.z,
                visibility=lm.visibility
            ))
        
        return PoseFrame(
            landmarks=landmarks,
            timestamp=timestamp,
            frame_id=frame_id
        )


class MotionCaptureSession:
    """
    Complete motion capture session manager.
    Handles pose extraction, validation, anti-spoofing, and analysis.
    """
    
    def __init__(self, config: Optional[SessionConfig] = None):
        self.config = config or SessionConfig()
        
        # Components
        self.normalizer = BodyProportionNormalizer()
        self.motion_analyzer = MotionAnalyzer(fps=self.config.target_fps)
        self.anti_spoof = AntiSpoofingDetector(
            static_threshold=self.config.static_threshold,
            loop_detection_window=self.config.loop_detection_window,
            loop_similarity_threshold=self.config.loop_similarity_threshold,
            min_motion_variance=self.config.min_motion_variance
        )
        self.visibility_validator = VisibilityValidator(
            min_visibility=self.config.min_visibility_threshold,
            min_essential_visible=self.config.min_essential_landmarks,
            boundary_margin=self.config.boundary_margin
        )
        self.user_signature = UserMotionSignature()
        
        # Session state
        self.frames: List[PoseFrame] = []
        self.normalized_poses: List[NormalizedPose] = []
        self.motion_metrics: List[MotionMetrics] = []
        self.valid_frame_count = 0
        self.rejected_frame_count = 0
        self.rejection_reasons: List[str] = []
        
        # Previous frame data for motion analysis
        self._prev_landmarks: Optional[np.ndarray] = None
        self._prev_velocities: Optional[np.ndarray] = None
        
        # Session status
        self.is_active = False
        self.start_time: Optional[float] = None
    
    def reset(self):
        """Reset session state for new capture."""
        self.frames = []
        self.normalized_poses = []
        self.motion_metrics = []
        self.valid_frame_count = 0
        self.rejected_frame_count = 0
        self.rejection_reasons = []
        self._prev_landmarks = None
        self._prev_velocities = None
        self.anti_spoof.reset()
        self.user_signature = UserMotionSignature()
        self.is_active = False
        self.start_time = None
    
    def start(self):
        """Start a new capture session."""
        self.reset()
        self.is_active = True
        self.start_time = time.time()
    
    def stop(self) -> SessionAnalysis:
        """Stop the session and return analysis."""
        self.is_active = False
        return self.analyze()
    
    def process_frame(self, pose_frame: PoseFrame) -> Tuple[bool, Optional[str]]:
        """
        Process a single pose frame.
        
        Args:
            pose_frame: Extracted pose frame
            
        Returns:
            Tuple of (is_valid, rejection_reason)
        """
        if not self.is_active:
            return False, "Session not active"
        
        # Validate visibility
        is_visible, status, message = self.visibility_validator.check_visibility(pose_frame)
        if not is_visible:
            self.rejected_frame_count += 1
            self.rejection_reasons.append(message)
            return False, message
        
        # Get landmark arrays
        landmarks = pose_frame.get_landmark_array()
        visibility = pose_frame.get_visibility_array()
        
        # Normalize pose
        normalized = self.normalizer.normalize(landmarks, visibility)
        
        # Compute motion metrics
        metrics = self.motion_analyzer.analyze_frame(
            current_landmarks=landmarks,
            previous_landmarks=self._prev_landmarks,
            previous_velocities=self._prev_velocities,
            timestamp=pose_frame.timestamp
        )
        
        # Update anti-spoofing detector
        self.anti_spoof.add_frame(normalized.landmarks, metrics.overall_motion_magnitude)
        
        # Check for spoofing (only after enough frames)
        if len(self.frames) > 30:
            is_spoofed, spoof_reason = self.anti_spoof.is_likely_spoofed()
            if is_spoofed:
                self.rejected_frame_count += 1
                self.rejection_reasons.append(spoof_reason)
                return False, spoof_reason
        
        # Update user signature
        body_metrics = self.normalizer.compute_body_metrics(landmarks)
        self.user_signature.add_sample(normalized, metrics, body_metrics)
        
        # Store valid frame data
        self.frames.append(pose_frame)
        self.normalized_poses.append(normalized)
        self.motion_metrics.append(metrics)
        self.valid_frame_count += 1
        
        # Update previous frame data
        self._prev_landmarks = landmarks
        self._prev_velocities = metrics.velocities
        
        return True, None
    
    def get_current_metrics(self) -> Optional[MotionMetrics]:
        """Get the most recent motion metrics."""
        if self.motion_metrics:
            return self.motion_metrics[-1]
        return None
    
    def get_current_normalized_pose(self) -> Optional[NormalizedPose]:
        """Get the most recent normalized pose."""
        if self.normalized_poses:
            return self.normalized_poses[-1]
        return None
    
    def analyze(self) -> SessionAnalysis:
        """
        Analyze the complete session.
        
        Returns:
            SessionAnalysis with status and metrics
        """
        total_frames = self.valid_frame_count + self.rejected_frame_count
        
        # Check minimum frames
        if self.valid_frame_count < self.config.min_session_frames:
            return SessionAnalysis(
                status=SessionStatus.INSUFFICIENT_DATA,
                frames_processed=total_frames,
                valid_frames=self.valid_frame_count,
                average_confidence=0.0,
                motion_variance=0.0,
                loop_score=0.0,
                static_score=0.0,
                symmetry_consistency=0.0,
                rejection_reason=f"Only {self.valid_frame_count} valid frames, need {self.config.min_session_frames}"
            )
        
        # Check rejection rate
        rejection_rate = self.rejected_frame_count / max(total_frames, 1)
        if rejection_rate > self.config.max_rejection_rate:
            # Determine most common rejection reason
            most_common_reason = max(set(self.rejection_reasons), 
                                     key=self.rejection_reasons.count) if self.rejection_reasons else "Unknown"
            
            status = SessionStatus.PARTIAL_BODY
            if "off" in most_common_reason.lower() or "camera" in most_common_reason.lower():
                status = SessionStatus.OFF_CAMERA
            
            return SessionAnalysis(
                status=status,
                frames_processed=total_frames,
                valid_frames=self.valid_frame_count,
                average_confidence=self._compute_average_confidence(),
                motion_variance=self.anti_spoof.compute_motion_variance(),
                loop_score=self.anti_spoof.compute_loop_score(),
                static_score=self.anti_spoof.compute_static_score(),
                symmetry_consistency=self._compute_symmetry_consistency(),
                rejection_reason=f"High rejection rate ({rejection_rate:.1%}): {most_common_reason}"
            )
        
        # Check for spoofing
        static_score = self.anti_spoof.compute_static_score()
        loop_score = self.anti_spoof.compute_loop_score()
        
        if static_score > 0.85:
            return SessionAnalysis(
                status=SessionStatus.STATIC_MOTION,
                frames_processed=total_frames,
                valid_frames=self.valid_frame_count,
                average_confidence=self._compute_average_confidence(),
                motion_variance=self.anti_spoof.compute_motion_variance(),
                loop_score=loop_score,
                static_score=static_score,
                symmetry_consistency=self._compute_symmetry_consistency(),
                rejection_reason="Motion too static - possible image spoofing"
            )
        
        if loop_score > self.config.loop_similarity_threshold:
            return SessionAnalysis(
                status=SessionStatus.LOOPED_MOTION,
                frames_processed=total_frames,
                valid_frames=self.valid_frame_count,
                average_confidence=self._compute_average_confidence(),
                motion_variance=self.anti_spoof.compute_motion_variance(),
                loop_score=loop_score,
                static_score=static_score,
                symmetry_consistency=self._compute_symmetry_consistency(),
                rejection_reason="Repeating motion pattern - possible video loop spoofing"
            )
        
        # Valid session
        return SessionAnalysis(
            status=SessionStatus.VALID,
            frames_processed=total_frames,
            valid_frames=self.valid_frame_count,
            average_confidence=self._compute_average_confidence(),
            motion_variance=self.anti_spoof.compute_motion_variance(),
            loop_score=loop_score,
            static_score=static_score,
            symmetry_consistency=self._compute_symmetry_consistency(),
            user_signature=self.user_signature.compute_signature()
        )
    
    def _compute_average_confidence(self) -> float:
        """Compute average landmark confidence across all frames."""
        if not self.frames:
            return 0.0
        
        confidences = []
        for frame in self.frames:
            confidences.append(np.mean(frame.get_visibility_array()))
        
        return float(np.mean(confidences))
    
    def _compute_symmetry_consistency(self) -> float:
        """Compute how consistent symmetry is across the session."""
        if not self.motion_metrics:
            return 0.0
        
        # Get all symmetry scores
        all_symmetry = {}
        for metrics in self.motion_metrics:
            for key, score in metrics.symmetry_scores.items():
                if key not in all_symmetry:
                    all_symmetry[key] = []
                all_symmetry[key].append(score)
        
        # Compute consistency (inverse of variance)
        consistencies = []
        for key, scores in all_symmetry.items():
            if len(scores) > 1:
                variance = np.var(scores)
                consistency = 1.0 / (1.0 + variance * 10)  # Scale factor
                consistencies.append(consistency)
        
        return float(np.mean(consistencies)) if consistencies else 0.0


def capture_from_webcam(config: Optional[SessionConfig] = None,
                       callback: Optional[Callable[[PoseFrame, MotionMetrics], None]] = None,
                       duration_seconds: float = 10.0) -> SessionAnalysis:
    """
    Capture motion from webcam.
    
    Args:
        config: Session configuration
        callback: Optional callback for each valid frame
        duration_seconds: Maximum capture duration
        
    Returns:
        SessionAnalysis with results
    """
    config = config or SessionConfig()
    session = MotionCaptureSession(config)
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam")
    
    # Set camera properties
    cap.set(cv2.CAP_PROP_FPS, config.target_fps)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    session.start()
    frame_id = 0
    
    try:
        with MediaPipePoseExtractor(config) as extractor:
            start_time = time.time()
            
            while session.is_active:
                ret, frame = cap.read()
                if not ret:
                    break
                
                current_time = time.time() - start_time
                
                # Check duration
                if current_time > duration_seconds:
                    break
                
                # Extract pose
                pose_frame = extractor.extract(frame, frame_id, current_time)
                
                if pose_frame:
                    is_valid, reason = session.process_frame(pose_frame)
                    
                    if is_valid and callback:
                        metrics = session.get_current_metrics()
                        if metrics:
                            callback(pose_frame, metrics)
                
                frame_id += 1
                
                # Check for quit key
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
    
    finally:
        cap.release()
    
    return session.stop()


def capture_from_video(video_path: str,
                      config: Optional[SessionConfig] = None,
                      callback: Optional[Callable[[PoseFrame, MotionMetrics], None]] = None) -> SessionAnalysis:
    """
    Capture motion from video file.
    
    Args:
        video_path: Path to video file
        config: Session configuration
        callback: Optional callback for each valid frame
        
    Returns:
        SessionAnalysis with results
    """
    config = config or SessionConfig()
    session = MotionCaptureSession(config)
    
    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    
    # Get video properties
    fps = cap.get(cv2.CAP_PROP_FPS) or config.target_fps
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    session.start()
    frame_id = 0
    
    try:
        with MediaPipePoseExtractor(config) as extractor:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                timestamp = frame_id / fps
                
                # Extract pose
                pose_frame = extractor.extract(frame, frame_id, timestamp)
                
                if pose_frame:
                    is_valid, reason = session.process_frame(pose_frame)
                    
                    if is_valid and callback:
                        metrics = session.get_current_metrics()
                        if metrics:
                            callback(pose_frame, metrics)
                
                frame_id += 1
                
                # Limit to max frames
                if frame_id >= config.max_session_frames:
                    break
    
    finally:
        cap.release()
    
    return session.stop()


def process_frame_array(frames: List[np.ndarray],
                       fps: float = 30.0,
                       config: Optional[SessionConfig] = None) -> SessionAnalysis:
    """
    Process an array of frames (BGR images).
    
    Args:
        frames: List of BGR image arrays
        fps: Frames per second
        config: Session configuration
        
    Returns:
        SessionAnalysis with results
    """
    config = config or SessionConfig()
    config.target_fps = fps
    session = MotionCaptureSession(config)
    
    session.start()
    
    with MediaPipePoseExtractor(config) as extractor:
        for frame_id, frame in enumerate(frames):
            timestamp = frame_id / fps
            pose_frame = extractor.extract(frame, frame_id, timestamp)
            
            if pose_frame:
                session.process_frame(pose_frame)
    
    return session.stop()
