"""
Motion Capture Utilities
========================
Visualization and debugging utilities for motion capture.
"""

import cv2
import numpy as np
import mediapipe as mp
from typing import Optional, Tuple, Dict, List
from .core import PoseFrame, MotionMetrics, NormalizedPose, LandmarkIndex, SessionStatus, SessionAnalysis


class PoseVisualizer:
    """
    Visualization utilities for pose data.
    """
    
    def __init__(self):
        self.mp_drawing = mp.solutions.drawing_utils  # type: ignore
        self.mp_pose = mp.solutions.pose  # type: ignore
        
        # Custom drawing specs
        self.landmark_spec = self.mp_drawing.DrawingSpec(
            color=(0, 255, 0), thickness=2, circle_radius=3
        )
        self.connection_spec = self.mp_drawing.DrawingSpec(
            color=(255, 255, 255), thickness=2
        )
        
        # Colors for different body parts
        self.colors = {
            'head': (255, 200, 0),
            'torso': (0, 255, 255),
            'left_arm': (255, 0, 0),
            'right_arm': (0, 255, 0),
            'left_leg': (255, 0, 255),
            'right_leg': (0, 255, 255),
        }
    
    def draw_pose(self, frame: np.ndarray, 
                  pose_frame: PoseFrame,
                  show_indices: bool = False) -> np.ndarray:
        """
        Draw pose landmarks on frame.
        
        Args:
            frame: BGR image
            pose_frame: Pose frame with landmarks
            show_indices: Whether to show landmark indices
            
        Returns:
            Frame with pose drawn
        """
        output = frame.copy()
        h, w = output.shape[:2]
        
        landmarks = pose_frame.landmarks
        
        # Draw connections
        connections = self.mp_pose.POSE_CONNECTIONS
        for connection in connections:
            start_idx, end_idx = connection
            start = landmarks[start_idx]
            end = landmarks[end_idx]
            
            if start.visibility > 0.5 and end.visibility > 0.5:
                start_point = (int(start.x * w), int(start.y * h))
                end_point = (int(end.x * w), int(end.y * h))
                cv2.line(output, start_point, end_point, (255, 255, 255), 2)
        
        # Draw landmarks
        for i, lm in enumerate(landmarks):
            if lm.visibility > 0.5:
                x, y = int(lm.x * w), int(lm.y * h)
                
                # Color based on visibility
                color_intensity = int(lm.visibility * 255)
                color = (0, color_intensity, 0)
                
                cv2.circle(output, (x, y), 5, color, -1)
                cv2.circle(output, (x, y), 5, (255, 255, 255), 1)
                
                if show_indices:
                    cv2.putText(output, str(i), (x + 5, y - 5),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
        
        return output
    
    def draw_metrics_overlay(self, frame: np.ndarray,
                            metrics: MotionMetrics,
                            position: Tuple[int, int] = (10, 30)) -> np.ndarray:
        """
        Draw motion metrics as overlay text.
        """
        output = frame.copy()
        x, y = position
        line_height = 25
        
        texts = [
            f"Motion: {metrics.overall_motion_magnitude:.4f}",
            f"Symmetry: {np.mean(list(metrics.symmetry_scores.values())):.2f}",
        ]
        
        # Add joint angles
        for joint, angle in list(metrics.joint_angles.items())[:4]:
            texts.append(f"{joint}: {angle:.1f}°")
        
        for i, text in enumerate(texts):
            cv2.putText(output, text, (x, y + i * line_height),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        
        return output
    
    def draw_status_overlay(self, frame: np.ndarray,
                           status: SessionStatus,
                           valid_frames: int,
                           rejected_frames: int,
                           position: Tuple[int, int] = (10, 30)) -> np.ndarray:
        """
        Draw session status overlay.
        """
        output = frame.copy()
        x, y = position
        
        # Status color
        status_colors = {
            SessionStatus.VALID: (0, 255, 0),
            SessionStatus.PARTIAL_BODY: (0, 165, 255),
            SessionStatus.OFF_CAMERA: (0, 0, 255),
            SessionStatus.STATIC_MOTION: (0, 0, 255),
            SessionStatus.LOOPED_MOTION: (0, 0, 255),
            SessionStatus.INSUFFICIENT_DATA: (0, 165, 255),
            SessionStatus.LOW_CONFIDENCE: (0, 165, 255),
        }
        color = status_colors.get(status, (255, 255, 255))
        
        texts = [
            f"Status: {status.value}",
            f"Valid: {valid_frames} | Rejected: {rejected_frames}",
        ]
        
        for i, text in enumerate(texts):
            cv2.putText(output, text, (x, y + i * 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        return output
    
    def draw_velocity_vectors(self, frame: np.ndarray,
                             pose_frame: PoseFrame,
                             metrics: MotionMetrics,
                             scale: float = 50.0) -> np.ndarray:
        """
        Draw velocity vectors for each landmark.
        """
        output = frame.copy()
        h, w = output.shape[:2]
        
        for i, (lm, vel) in enumerate(zip(pose_frame.landmarks, metrics.velocities)):
            if lm.visibility > 0.5:
                start = (int(lm.x * w), int(lm.y * h))
                
                # Scale and draw velocity vector
                vel_2d = vel[:2] * scale
                end = (int(start[0] + vel_2d[0]), int(start[1] + vel_2d[1]))
                
                vel_mag = np.linalg.norm(vel)
                color = (0, int(min(vel_mag * 1000, 255)), 255)
                
                cv2.arrowedLine(output, start, end, color, 2, tipLength=0.3)
        
        return output
    
    def create_skeleton_diagram(self, normalized_pose: NormalizedPose,
                               size: Tuple[int, int] = (400, 600)) -> np.ndarray:
        """
        Create a normalized skeleton diagram (front view).
        """
        w, h = size
        diagram = np.zeros((h, w, 3), dtype=np.uint8)
        
        landmarks = normalized_pose.landmarks
        
        # Scale and center
        center_x, center_y = w // 2, h // 2
        scale = min(w, h) * 0.3
        
        def to_pixel(lm_idx):
            lm = landmarks[lm_idx]
            x = int(center_x + lm[0] * scale)
            y = int(center_y + lm[1] * scale)
            return (x, y)
        
        # Draw connections
        connections = [
            # Torso
            (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.RIGHT_SHOULDER),
            (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.LEFT_HIP),
            (LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.RIGHT_HIP),
            (LandmarkIndex.LEFT_HIP, LandmarkIndex.RIGHT_HIP),
            # Left arm
            (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.LEFT_ELBOW),
            (LandmarkIndex.LEFT_ELBOW, LandmarkIndex.LEFT_WRIST),
            # Right arm
            (LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.RIGHT_ELBOW),
            (LandmarkIndex.RIGHT_ELBOW, LandmarkIndex.RIGHT_WRIST),
            # Left leg
            (LandmarkIndex.LEFT_HIP, LandmarkIndex.LEFT_KNEE),
            (LandmarkIndex.LEFT_KNEE, LandmarkIndex.LEFT_ANKLE),
            # Right leg
            (LandmarkIndex.RIGHT_HIP, LandmarkIndex.RIGHT_KNEE),
            (LandmarkIndex.RIGHT_KNEE, LandmarkIndex.RIGHT_ANKLE),
            # Head
            (LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.NOSE),
            (LandmarkIndex.RIGHT_SHOULDER, LandmarkIndex.NOSE),
        ]
        
        for start_idx, end_idx in connections:
            start = to_pixel(start_idx)
            end = to_pixel(end_idx)
            cv2.line(diagram, start, end, (255, 255, 255), 2)
        
        # Draw joints
        for i in LandmarkIndex.ESSENTIAL:
            point = to_pixel(i)
            cv2.circle(diagram, point, 5, (0, 255, 0), -1)
        
        return diagram


def print_session_summary(analysis: 'SessionAnalysis'):
    """Print a formatted session summary."""
    print("\n" + "=" * 50)
    print("MOTION CAPTURE SESSION SUMMARY")
    print("=" * 50)
    
    status_emoji = {
        SessionStatus.VALID: "✅",
        SessionStatus.PARTIAL_BODY: "⚠️",
        SessionStatus.OFF_CAMERA: "📷",
        SessionStatus.STATIC_MOTION: "🚫",
        SessionStatus.LOOPED_MOTION: "🔄",
        SessionStatus.INSUFFICIENT_DATA: "📉",
        SessionStatus.LOW_CONFIDENCE: "❓",
    }
    
    emoji = status_emoji.get(analysis.status, "❓")
    print(f"\nStatus: {emoji} {analysis.status.value.upper()}")
    print(f"Frames Processed: {analysis.frames_processed}")
    print(f"Valid Frames: {analysis.valid_frames}")
    print(f"Average Confidence: {analysis.average_confidence:.2%}")
    print(f"\nAnti-Spoofing Metrics:")
    print(f"  Static Score: {analysis.static_score:.3f} (< 0.85 is good)")
    print(f"  Loop Score: {analysis.loop_score:.3f} (< 0.95 is good)")
    print(f"  Motion Variance: {analysis.motion_variance:.6f}")
    print(f"\nSymmetry Consistency: {analysis.symmetry_consistency:.2%}")
    
    if analysis.rejection_reason:
        print(f"\n⚠️  Rejection Reason: {analysis.rejection_reason}")
    
    if analysis.user_signature is not None:
        print(f"\n✅ User signature generated ({len(analysis.user_signature)} features)")
    
    print("=" * 50 + "\n")


def validate_session_for_exercise(analysis: 'SessionAnalysis',
                                 min_duration_frames: int = 90,
                                 min_confidence: float = 0.6) -> Tuple[bool, str]:
    """
    Validate if session is suitable for exercise tracking.
    
    Returns:
        Tuple of (is_valid, message)
    """
    if analysis.status != SessionStatus.VALID:
        return False, f"Session rejected: {analysis.status.value}"
    
    if analysis.valid_frames < min_duration_frames:
        return False, f"Session too short: {analysis.valid_frames} frames (need {min_duration_frames})"
    
    if analysis.average_confidence < min_confidence:
        return False, f"Low confidence: {analysis.average_confidence:.1%} (need {min_confidence:.1%})"
    
    if analysis.static_score > 0.8:
        return False, "Motion too static - ensure natural movement"
    
    if analysis.loop_score > 0.9:
        return False, "Motion appears looped - use live capture"
    
    return True, "Session validated for exercise tracking"
