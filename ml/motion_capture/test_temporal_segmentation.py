#!/usr/bin/env python
"""
Temporal Segmentation Tests
===========================
Unit tests for the temporal segmentation module.
"""

import sys
import numpy as np
import unittest
from typing import List
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.temporal_segmentation import (
    MotionPhase,
    CycleQuality,
    MotionSegment,
    EffortUnit,
    SegmentationConfig,
    SignalProcessor,
    JointAngleCalculator,
    VelocityAnalyzer,
    CycleDetector,
    PhaseClassifier,
    EffortUnitAssembler,
    TemporalSegmenter,
    SegmentationResult,
)

from ml.motion_capture.core import PoseFrame, PoseLandmark, LandmarkIndex


def create_mock_landmark(x: float, y: float, z: float, visibility: float = 0.9) -> PoseLandmark:
    """Create a mock landmark."""
    return PoseLandmark(x=x, y=y, z=z, visibility=visibility)


def create_standing_pose_frame(
    frame_id: int,
    timestamp: float,
    arm_angle: float = 0.0,  # Degrees from vertical
    leg_angle: float = 0.0,
    visibility: float = 0.9
) -> PoseFrame:
    """
    Create a pose frame with configurable arm and leg positions.
    Used to simulate exercise movements.
    """
    # Convert angles to radians
    arm_rad = np.radians(arm_angle)
    leg_rad = np.radians(leg_angle)
    
    landmarks = []
    
    # Head landmarks (0-10)
    head_y = 0.15
    for i in range(11):
        landmarks.append(create_mock_landmark(0.5 + (i - 5) * 0.01, head_y, 0.0, visibility))
    
    # Shoulders (11-12)
    shoulder_y = 0.25
    landmarks.append(create_mock_landmark(0.35, shoulder_y, 0.0, visibility))  # left
    landmarks.append(create_mock_landmark(0.65, shoulder_y, 0.0, visibility))  # right
    
    # Arms - elbow position based on arm_angle
    elbow_offset = 0.15 * np.sin(arm_rad)
    elbow_y = shoulder_y + 0.15 * np.cos(arm_rad)
    landmarks.append(create_mock_landmark(0.35 - elbow_offset, elbow_y, 0.0, visibility))  # 13: left_elbow
    landmarks.append(create_mock_landmark(0.65 + elbow_offset, elbow_y, 0.0, visibility))  # 14: right_elbow
    
    # Wrists
    wrist_offset = 0.25 * np.sin(arm_rad)
    wrist_y = shoulder_y + 0.25 * np.cos(arm_rad)
    landmarks.append(create_mock_landmark(0.35 - wrist_offset, wrist_y, 0.0, visibility))  # 15: left_wrist
    landmarks.append(create_mock_landmark(0.65 + wrist_offset, wrist_y, 0.0, visibility))  # 16: right_wrist
    
    # Hand landmarks (17-22)
    for i in range(6):
        landmarks.append(create_mock_landmark(0.5 + (i - 3) * 0.05, wrist_y + 0.02, 0.0, visibility))
    
    # Hips (23-24)
    hip_y = 0.5
    landmarks.append(create_mock_landmark(0.42, hip_y, 0.0, visibility))  # left
    landmarks.append(create_mock_landmark(0.58, hip_y, 0.0, visibility))  # right
    
    # Legs - knee position based on leg_angle (for squats)
    knee_offset = 0.15 * np.sin(leg_rad)
    knee_y = hip_y + 0.2 * np.cos(leg_rad) + 0.1
    landmarks.append(create_mock_landmark(0.4 - knee_offset, knee_y, 0.0, visibility))  # 25: left_knee
    landmarks.append(create_mock_landmark(0.6 + knee_offset, knee_y, 0.0, visibility))  # 26: right_knee
    
    # Ankles
    ankle_y = 0.85
    landmarks.append(create_mock_landmark(0.4, ankle_y, 0.0, visibility))  # 27: left_ankle
    landmarks.append(create_mock_landmark(0.6, ankle_y, 0.0, visibility))  # 28: right_ankle
    
    # Feet (29-32)
    for i in range(4):
        landmarks.append(create_mock_landmark(0.5 + (i - 2) * 0.05, 0.9, 0.0, visibility))
    
    bbox = (0.2, 0.1, 0.8, 0.95)
    
    return PoseFrame(
        frame_id=frame_id,
        timestamp=timestamp,
        landmarks=landmarks
    )


def create_exercise_sequence(
    n_reps: int = 3,
    frames_per_rep: int = 60,
    fps: float = 30.0,
    exercise_type: str = 'bicep_curl'
) -> List[PoseFrame]:
    """
    Create a sequence of frames simulating an exercise.
    
    Args:
        n_reps: Number of repetitions
        frames_per_rep: Frames per complete rep
        fps: Frames per second
        exercise_type: 'bicep_curl' or 'squat'
        
    Returns:
        List of pose frames
    """
    frames = []
    frame_id = 0
    
    for rep in range(n_reps):
        # Each rep: concentric (up) -> isometric (hold) -> eccentric (down)
        concentric_frames = frames_per_rep // 3
        isometric_frames = frames_per_rep // 6
        eccentric_frames = frames_per_rep - concentric_frames - isometric_frames
        
        # Concentric phase
        for i in range(concentric_frames):
            progress = i / concentric_frames
            if exercise_type == 'bicep_curl':
                arm_angle = progress * 120  # 0 to 120 degrees
                leg_angle = 0
            else:  # squat
                arm_angle = 0
                leg_angle = progress * 90  # 0 to 90 degrees
            
            timestamp = frame_id / fps
            frames.append(create_standing_pose_frame(
                frame_id, timestamp, arm_angle, leg_angle
            ))
            frame_id += 1
        
        # Isometric hold at top
        for i in range(isometric_frames):
            if exercise_type == 'bicep_curl':
                arm_angle = 120
                leg_angle = 0
            else:
                arm_angle = 0
                leg_angle = 90
            
            timestamp = frame_id / fps
            frames.append(create_standing_pose_frame(
                frame_id, timestamp, arm_angle, leg_angle
            ))
            frame_id += 1
        
        # Eccentric phase
        for i in range(eccentric_frames):
            progress = 1 - (i / eccentric_frames)
            if exercise_type == 'bicep_curl':
                arm_angle = progress * 120
                leg_angle = 0
            else:
                arm_angle = 0
                leg_angle = progress * 90
            
            timestamp = frame_id / fps
            frames.append(create_standing_pose_frame(
                frame_id, timestamp, arm_angle, leg_angle
            ))
            frame_id += 1
    
    return frames


class TestSignalProcessor(unittest.TestCase):
    """Tests for SignalProcessor."""
    
    def setUp(self):
        self.config = SegmentationConfig()
        self.processor = SignalProcessor(self.config)
    
    def test_smooth_gaussian(self):
        """Test Gaussian smoothing."""
        # Create noisy signal
        t = np.linspace(0, 2 * np.pi, 100)
        clean = np.sin(t)
        noisy = clean + np.random.normal(0, 0.1, len(t))
        
        smoothed = self.processor.smooth(noisy, method='gaussian')
        
        # Smoothed should be closer to clean signal
        noisy_error = np.mean((noisy - clean) ** 2)
        smoothed_error = np.mean((smoothed - clean) ** 2)
        
        self.assertLess(smoothed_error, noisy_error)
    
    def test_find_peaks_and_valleys(self):
        """Test peak and valley detection."""
        # Create sinusoidal signal
        t = np.linspace(0, 4 * np.pi, 200)
        signal_data = np.sin(t)
        
        peaks, valleys = self.processor.find_peaks_and_valleys(signal_data)
        
        # Should find approximately 2 peaks and 2 valleys
        self.assertGreaterEqual(len(peaks), 1)
        self.assertGreaterEqual(len(valleys), 1)
    
    def test_remove_outliers(self):
        """Test outlier removal."""
        signal_data = np.array([1.0, 1.1, 0.9, 1.0, 10.0, 1.0, 0.95, 1.05])
        
        cleaned = self.processor.remove_outliers(signal_data)
        
        # The outlier (10.0) should be replaced
        self.assertLess(cleaned[4], 5.0)
    
    def test_compute_derivative(self):
        """Test derivative computation."""
        t = np.linspace(0, 2 * np.pi, 100)
        signal_data = np.sin(t)
        
        derivative = self.processor.compute_derivative(signal_data, dt=t[1] - t[0])
        
        # Derivative of sin should be approximately cos
        expected = np.cos(t)
        correlation = np.corrcoef(derivative, expected)[0, 1]
        
        self.assertGreater(correlation, 0.9)


class TestJointAngleCalculator(unittest.TestCase):
    """Tests for JointAngleCalculator."""
    
    def setUp(self):
        self.calculator = JointAngleCalculator()
    
    def test_calculate_angle_straight(self):
        """Test angle calculation for straight arm."""
        # Three points in a line
        p1 = create_mock_landmark(0.0, 0.0, 0.0)
        p2 = create_mock_landmark(0.5, 0.0, 0.0)
        p3 = create_mock_landmark(1.0, 0.0, 0.0)
        
        angle = JointAngleCalculator.calculate_angle(p1, p2, p3)
        
        self.assertAlmostEqual(angle, 180.0, places=1)
    
    def test_calculate_angle_90_degrees(self):
        """Test angle calculation for 90-degree bend."""
        p1 = create_mock_landmark(0.0, 0.0, 0.0)
        p2 = create_mock_landmark(0.0, 0.5, 0.0)
        p3 = create_mock_landmark(0.5, 0.5, 0.0)
        
        angle = JointAngleCalculator.calculate_angle(p1, p2, p3)
        
        self.assertAlmostEqual(angle, 90.0, places=1)
    
    def test_calculate_all_angles(self):
        """Test calculating all joint angles."""
        frame = create_standing_pose_frame(0, 0.0)
        
        angles = self.calculator.calculate_all_angles(frame.landmarks)
        
        # Should have angles for all defined joints
        self.assertIn('left_elbow', angles)
        self.assertIn('right_elbow', angles)
        self.assertIn('left_knee', angles)
        self.assertIn('right_knee', angles)


class TestCycleDetector(unittest.TestCase):
    """Tests for CycleDetector."""
    
    def setUp(self):
        self.config = SegmentationConfig()
        self.detector = CycleDetector(self.config)
    
    def test_detect_cycles_sinusoidal(self):
        """Test cycle detection on clean sinusoidal signal."""
        # 3 cycles at 1 Hz, sampled at 30 fps
        fps = 30.0
        duration = 3.0
        t = np.linspace(0, duration, int(duration * fps))
        signal_data = np.sin(2 * np.pi * 1.0 * t)  # 1 Hz
        
        result = self.detector.detect_cycles(signal_data, fps)
        
        self.assertGreaterEqual(result.cycles_detected, 2)
        self.assertAlmostEqual(result.dominant_frequency, 1.0, places=0)
    
    def test_detect_cycles_noisy(self):
        """Test cycle detection with noise."""
        fps = 30.0
        duration = 5.0
        t = np.linspace(0, duration, int(duration * fps))
        clean = np.sin(2 * np.pi * 0.5 * t)  # 0.5 Hz (2 second cycles)
        noisy = clean + np.random.normal(0, 0.2, len(t))
        
        result = self.detector.detect_cycles(noisy, fps)
        
        # Should still detect cycles despite noise
        self.assertGreater(result.cycles_detected, 0)
        self.assertGreater(result.signal_quality, 0.0)


class TestPhaseClassifier(unittest.TestCase):
    """Tests for PhaseClassifier."""
    
    def setUp(self):
        self.config = SegmentationConfig()
        self.classifier = PhaseClassifier(self.config)
    
    def test_classify_isometric(self):
        """Test classification of isometric phase."""
        # Very low velocity signal
        velocity = np.ones(30) * 0.01
        angles = {'left_elbow': np.ones(30) * 90}
        
        phases = self.classifier.classify_phases(velocity, angles, fps=30.0)
        
        # Should classify as isometric
        self.assertTrue(any(p[2] == MotionPhase.ISOMETRIC for p in phases))
    
    def test_classify_phases_movement(self):
        """Test classification of moving phases."""
        # Create velocity signal with movement
        n = 90  # 3 seconds at 30 fps
        t = np.linspace(0, 3, n)
        velocity = np.abs(np.sin(2 * np.pi * 0.5 * t))  # Oscillating velocity
        
        # Angle signal that increases then decreases
        angle = 90 + 45 * np.sin(2 * np.pi * 0.5 * t)
        angles = {'left_elbow': angle}
        
        phases = self.classifier.classify_phases(velocity, angles, fps=30.0)
        
        # Should have multiple phases
        self.assertGreater(len(phases), 1)


class TestTemporalSegmenter(unittest.TestCase):
    """Tests for TemporalSegmenter."""
    
    def setUp(self):
        self.config = SegmentationConfig()
        self.segmenter = TemporalSegmenter(self.config)
    
    def test_segment_bicep_curls(self):
        """Test segmentation of bicep curl exercise."""
        frames = create_exercise_sequence(
            n_reps=3,
            frames_per_rep=60,
            fps=30.0,
            exercise_type='bicep_curl'
        )
        
        result = self.segmenter.segment(frames, fps=30.0)
        
        self.assertIsInstance(result, SegmentationResult)
        self.assertGreater(len(result.segments), 0)
        # Should detect approximately 3 effort units
        self.assertGreaterEqual(result.total_reps, 1)
    
    def test_segment_squats(self):
        """Test segmentation of squat exercise."""
        frames = create_exercise_sequence(
            n_reps=3,
            frames_per_rep=90,
            fps=30.0,
            exercise_type='squat'
        )
        
        result = self.segmenter.segment(frames, fps=30.0)
        
        self.assertIsInstance(result, SegmentationResult)
        self.assertGreater(len(result.segments), 0)
    
    def test_segment_result_properties(self):
        """Test SegmentationResult properties."""
        frames = create_exercise_sequence(n_reps=2, frames_per_rep=60, fps=30.0)
        
        result = self.segmenter.segment(frames, fps=30.0)
        
        # Test properties
        self.assertIsInstance(result.total_reps, int)
        self.assertIsInstance(result.avg_rep_duration, float)
        self.assertIsInstance(result.phase_distribution, dict)
        
        # Test to_dict
        result_dict = result.to_dict()
        self.assertIn('total_reps', result_dict)
        self.assertIn('segments', result_dict)
        self.assertIn('effort_units', result_dict)
    
    def test_segment_insufficient_frames(self):
        """Test handling of insufficient frames."""
        frames = [create_standing_pose_frame(i, i / 30.0) for i in range(5)]
        
        result = self.segmenter.segment(frames, fps=30.0)
        
        self.assertEqual(len(result.segments), 0)
        self.assertEqual(len(result.effort_units), 0)


class TestMotionSegment(unittest.TestCase):
    """Tests for MotionSegment dataclass."""
    
    def test_segment_properties(self):
        """Test MotionSegment properties."""
        segment = MotionSegment(
            start_time=0.0,
            end_time=1.5,
            start_frame=0,
            end_frame=44,
            phase=MotionPhase.CONCENTRIC,
            confidence=0.85,
            avg_velocity=0.5,
            peak_velocity=1.2
        )
        
        self.assertEqual(segment.duration, 1.5)
        self.assertEqual(segment.frame_count, 45)


class TestEffortUnit(unittest.TestCase):
    """Tests for EffortUnit dataclass."""
    
    def test_effort_unit_properties(self):
        """Test EffortUnit properties."""
        segments = [
            MotionSegment(0.0, 0.5, 0, 14, MotionPhase.CONCENTRIC, 0.9),
            MotionSegment(0.5, 0.7, 15, 20, MotionPhase.ISOMETRIC, 0.8),
            MotionSegment(0.7, 1.2, 21, 35, MotionPhase.ECCENTRIC, 0.85),
        ]
        
        unit = EffortUnit(
            unit_id=0,
            start_time=0.0,
            end_time=1.2,
            segments=segments,
            confidence=0.85
        )
        
        self.assertEqual(unit.duration, 1.2)
        
        phase_durations = unit.phase_durations
        self.assertIn(MotionPhase.CONCENTRIC, phase_durations)
        self.assertIn(MotionPhase.ECCENTRIC, phase_durations)
        
        concentric_segs = unit.get_phase_segments(MotionPhase.CONCENTRIC)
        self.assertEqual(len(concentric_segs), 1)


def run_tests():
    """Run all tests."""
    print("=" * 60)
    print("TEMPORAL SEGMENTATION - Unit Tests")
    print("=" * 60)
    print()
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestSignalProcessor,
        TestJointAngleCalculator,
        TestCycleDetector,
        TestPhaseClassifier,
        TestTemporalSegmenter,
        TestMotionSegment,
        TestEffortUnit,
    ]
    
    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print()
    print("=" * 60)
    if result.wasSuccessful():
        print("✅ All tests passed!")
    else:
        print(f"❌ {len(result.failures)} failures, {len(result.errors)} errors")
    print("=" * 60)
    
    return result


if __name__ == '__main__':
    run_tests()
