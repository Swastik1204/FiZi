#!/usr/bin/env python
"""
Motion Capture System Tests
===========================
Unit tests for the FIZI motion capture system.
"""

import sys
import numpy as np
import unittest
from typing import List

sys.path.insert(0, '..')

from motion_capture import (
    PoseLandmark,
    PoseFrame,
    MotionMetrics,
    NormalizedPose,
    SessionAnalysis,
    SessionStatus,
    SessionConfig,
    LandmarkIndex,
    BodyProportionNormalizer,
    MotionAnalyzer,
    AntiSpoofingDetector,
    VisibilityValidator,
    UserMotionSignature,
    MotionCaptureSession,
)


def create_mock_landmark(x: float, y: float, z: float, visibility: float = 0.9) -> PoseLandmark:
    """Create a mock landmark for testing."""
    return PoseLandmark(x=x, y=y, z=z, visibility=visibility)


def create_mock_pose_frame(
    frame_id: int,
    timestamp: float,
    base_offset: float = 0.0,
    visibility: float = 0.9
) -> PoseFrame:
    """
    Create a mock pose frame with realistic landmark positions.
    The base_offset parameter can be used to simulate movement.
    """
    landmarks = []
    
    # Head landmarks (0-10)
    head_y = 0.15 + base_offset * 0.01
    for i in range(11):
        landmarks.append(create_mock_landmark(0.5 + (i - 5) * 0.01, head_y + (i % 3) * 0.01, 0.0, visibility))
    
    # Shoulders (11-12)
    shoulder_y = 0.25 + base_offset * 0.01
    landmarks.append(create_mock_landmark(0.35, shoulder_y, 0.0, visibility))  # left_shoulder
    landmarks.append(create_mock_landmark(0.65, shoulder_y, 0.0, visibility))  # right_shoulder
    
    # Arms (13-22)
    elbow_y = 0.35 + base_offset * 0.01
    wrist_y = 0.45 + base_offset * 0.01
    landmarks.append(create_mock_landmark(0.28, elbow_y, 0.0, visibility))  # left_elbow
    landmarks.append(create_mock_landmark(0.72, elbow_y, 0.0, visibility))  # right_elbow
    landmarks.append(create_mock_landmark(0.25, wrist_y, 0.0, visibility))  # left_wrist
    landmarks.append(create_mock_landmark(0.75, wrist_y, 0.0, visibility))  # right_wrist
    landmarks.append(create_mock_landmark(0.24, wrist_y + 0.02, 0.0, visibility))  # left_pinky
    landmarks.append(create_mock_landmark(0.76, wrist_y + 0.02, 0.0, visibility))  # right_pinky
    landmarks.append(create_mock_landmark(0.23, wrist_y + 0.01, 0.0, visibility))  # left_index
    landmarks.append(create_mock_landmark(0.77, wrist_y + 0.01, 0.0, visibility))  # right_index
    landmarks.append(create_mock_landmark(0.25, wrist_y + 0.015, 0.0, visibility))  # left_thumb
    landmarks.append(create_mock_landmark(0.75, wrist_y + 0.015, 0.0, visibility))  # right_thumb
    
    # Hips (23-24)
    hip_y = 0.5 + base_offset * 0.01
    landmarks.append(create_mock_landmark(0.42, hip_y, 0.0, visibility))  # left_hip
    landmarks.append(create_mock_landmark(0.58, hip_y, 0.0, visibility))  # right_hip
    
    # Legs (25-32)
    knee_y = 0.65 + base_offset * 0.01
    ankle_y = 0.85 + base_offset * 0.01
    foot_y = 0.9 + base_offset * 0.01
    landmarks.append(create_mock_landmark(0.4, knee_y, 0.0, visibility))  # left_knee
    landmarks.append(create_mock_landmark(0.6, knee_y, 0.0, visibility))  # right_knee
    landmarks.append(create_mock_landmark(0.4, ankle_y, 0.0, visibility))  # left_ankle
    landmarks.append(create_mock_landmark(0.6, ankle_y, 0.0, visibility))  # right_ankle
    landmarks.append(create_mock_landmark(0.38, foot_y, 0.0, visibility))  # left_heel
    landmarks.append(create_mock_landmark(0.62, foot_y, 0.0, visibility))  # right_heel
    landmarks.append(create_mock_landmark(0.42, foot_y + 0.02, 0.0, visibility))  # left_foot_index
    landmarks.append(create_mock_landmark(0.58, foot_y + 0.02, 0.0, visibility))  # right_foot_index
    
    return PoseFrame(
        landmarks=landmarks,
        timestamp=timestamp,
        frame_id=frame_id
    )


class TestLandmarkIndex(unittest.TestCase):
    """Tests for LandmarkIndex constants."""
    
    def test_landmark_indices(self):
        """Verify key landmark indices."""
        self.assertEqual(LandmarkIndex.NOSE, 0)
        self.assertEqual(LandmarkIndex.LEFT_SHOULDER, 11)
        self.assertEqual(LandmarkIndex.RIGHT_SHOULDER, 12)
        self.assertEqual(LandmarkIndex.LEFT_HIP, 23)
        self.assertEqual(LandmarkIndex.RIGHT_HIP, 24)
        self.assertEqual(LandmarkIndex.LEFT_ANKLE, 27)
        self.assertEqual(LandmarkIndex.RIGHT_ANKLE, 28)
    
    def test_essential_landmarks(self):
        """Verify essential landmarks are defined."""
        self.assertIn(LandmarkIndex.NOSE, LandmarkIndex.ESSENTIAL)
        self.assertIn(LandmarkIndex.LEFT_SHOULDER, LandmarkIndex.ESSENTIAL)
        self.assertIn(LandmarkIndex.RIGHT_HIP, LandmarkIndex.ESSENTIAL)


class TestPoseFrame(unittest.TestCase):
    """Tests for PoseFrame dataclass."""
    
    def test_pose_frame_creation(self):
        """Test PoseFrame creation and attributes."""
        frame = create_mock_pose_frame(0, 0.0)
        
        self.assertEqual(frame.frame_id, 0)
        self.assertEqual(frame.timestamp, 0.0)
        self.assertEqual(len(frame.landmarks), 33)
    
    def test_get_landmark_array(self):
        """Test landmark array extraction."""
        frame = create_mock_pose_frame(0, 0.0)
        
        arr = frame.get_landmark_array()
        
        self.assertEqual(arr.shape, (33, 3))
        self.assertIsInstance(arr, np.ndarray)
    
    def test_get_visibility_array(self):
        """Test visibility array extraction."""
        frame = create_mock_pose_frame(0, 0.0, visibility=0.8)
        
        vis = frame.get_visibility_array()
        
        self.assertEqual(len(vis), 33)
        self.assertTrue(all(v == 0.8 for v in vis))


class TestBodyProportionNormalizer(unittest.TestCase):
    """Tests for BodyProportionNormalizer."""
    
    def setUp(self):
        self.normalizer = BodyProportionNormalizer()
    
    def test_compute_body_metrics(self):
        """Test body metrics computation."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        metrics = self.normalizer.compute_body_metrics(landmarks)
        
        self.assertIn('torso_length', metrics)
        self.assertIn('shoulder_width', metrics)
        self.assertIn('left_arm_length', metrics)
        self.assertIn('right_arm_length', metrics)
        self.assertIn('arm_span', metrics)
        self.assertIn('hip_center', metrics)
    
    def test_normalize(self):
        """Test pose normalization."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        result = self.normalizer.normalize(landmarks)
        
        self.assertIsInstance(result, NormalizedPose)
        self.assertEqual(result.landmarks.shape, (33, 3))
        self.assertIsNotNone(result.body_scale)
        self.assertIsNotNone(result.torso_length)
    
    def test_normalize_scale_invariance(self):
        """Test that normalization is scale-invariant."""
        frame1 = create_mock_pose_frame(0, 0.0)
        landmarks1 = frame1.get_landmark_array()
        
        # Scale up by 2x
        landmarks2 = landmarks1 * 2.0
        
        norm1 = self.normalizer.normalize(landmarks1)
        norm2 = self.normalizer.normalize(landmarks2)
        
        # Normalized landmarks should be similar
        np.testing.assert_array_almost_equal(
            norm1.landmarks, norm2.landmarks, decimal=4
        )


class TestMotionAnalyzer(unittest.TestCase):
    """Tests for MotionAnalyzer."""
    
    def setUp(self):
        self.analyzer = MotionAnalyzer(fps=30.0)
    
    def test_compute_angle(self):
        """Test angle computation."""
        p1 = np.array([0.0, 0.0, 0.0])
        p2 = np.array([1.0, 0.0, 0.0])
        p3 = np.array([1.0, 1.0, 0.0])
        
        angle = self.analyzer.compute_angle(p1, p2, p3)
        
        self.assertAlmostEqual(angle, 90.0, places=1)
    
    def test_compute_joint_angles(self):
        """Test joint angles computation."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        angles = self.analyzer.compute_joint_angles(landmarks)
        
        self.assertIn('left_elbow', angles)
        self.assertIn('right_elbow', angles)
        self.assertIn('left_knee', angles)
        self.assertIn('right_knee', angles)
    
    def test_compute_symmetry(self):
        """Test symmetry computation."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        symmetry = self.analyzer.compute_symmetry(landmarks)
        
        # Symmetric pose should have high symmetry scores
        for key, score in symmetry.items():
            self.assertGreater(score, 0.5)
    
    def test_analyze_frame(self):
        """Test full frame analysis."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        metrics = self.analyzer.analyze_frame(landmarks, timestamp=0.0)
        
        self.assertIsInstance(metrics, MotionMetrics)
        self.assertIsNotNone(metrics.joint_angles)
        self.assertIsNotNone(metrics.symmetry_scores)
    
    def test_velocity_computation(self):
        """Test velocity computation with two frames."""
        frame1 = create_mock_pose_frame(0, 0.0)
        frame2 = create_mock_pose_frame(1, 0.033, base_offset=1.0)
        
        landmarks1 = frame1.get_landmark_array()
        landmarks2 = frame2.get_landmark_array()
        
        velocities = self.analyzer.compute_velocities(landmarks2, landmarks1)
        
        # Should have velocities for all landmarks
        self.assertEqual(velocities.shape, (33, 3))


class TestAntiSpoofingDetector(unittest.TestCase):
    """Tests for AntiSpoofingDetector."""
    
    def setUp(self):
        self.detector = AntiSpoofingDetector()
    
    def test_reset(self):
        """Test detector reset."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        self.detector.add_frame(landmarks, 0.1)
        self.detector.reset()
        
        self.assertEqual(len(self.detector.motion_history), 0)
        self.assertEqual(len(self.detector.velocity_history), 0)
    
    def test_add_frame(self):
        """Test adding frames to detector."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        self.detector.add_frame(landmarks, 0.1)
        
        self.assertEqual(len(self.detector.motion_history), 1)
        self.assertEqual(len(self.detector.velocity_history), 1)
    
    def test_detect_static(self):
        """Test static image detection."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        # Add many frames with zero motion
        for i in range(50):
            self.detector.add_frame(landmarks, 0.0001)
        
        static_score = self.detector.compute_static_score()
        
        # High static score indicates likely spoofing
        self.assertGreater(static_score, 0.5)
    
    def test_detect_natural_motion(self):
        """Test that natural motion is not flagged."""
        # Add frames with varying motion
        for i in range(50):
            frame = create_mock_pose_frame(i, i * 0.033, base_offset=i * 0.5)
            landmarks = frame.get_landmark_array()
            motion_mag = 0.1 + np.random.random() * 0.2
            self.detector.add_frame(landmarks, motion_mag)
        
        is_spoofed, reason = self.detector.is_likely_spoofed()
        
        self.assertFalse(is_spoofed)


class TestVisibilityValidator(unittest.TestCase):
    """Tests for VisibilityValidator."""
    
    def setUp(self):
        self.validator = VisibilityValidator()
    
    def test_full_body_visible(self):
        """Test validation passes when full body is visible."""
        frame = create_mock_pose_frame(0, 0.0, visibility=0.9)
        
        is_valid, status, reason = self.validator.check_visibility(frame)
        
        self.assertTrue(is_valid)
        self.assertEqual(status, SessionStatus.VALID)
    
    def test_partial_body_rejected(self):
        """Test validation fails when body is partially visible."""
        frame = create_mock_pose_frame(0, 0.0, visibility=0.2)
        
        is_valid, status, reason = self.validator.check_visibility(frame)
        
        self.assertFalse(is_valid)
        self.assertIn(status, [SessionStatus.PARTIAL_BODY, SessionStatus.LOW_CONFIDENCE])


class TestUserMotionSignature(unittest.TestCase):
    """Tests for UserMotionSignature."""
    
    def setUp(self):
        self.signature = UserMotionSignature()
        self.normalizer = BodyProportionNormalizer()
        self.analyzer = MotionAnalyzer()
    
    def test_add_sample(self):
        """Test adding samples to signature."""
        frame = create_mock_pose_frame(0, 0.0)
        landmarks = frame.get_landmark_array()
        
        normalized = self.normalizer.normalize(landmarks)
        metrics = self.analyzer.analyze_frame(landmarks)
        body_metrics = self.normalizer.compute_body_metrics(landmarks)
        
        self.signature.add_sample(normalized, metrics, body_metrics)
        
        self.assertEqual(len(self.signature.body_proportions), 1)
    
    def test_compute_signature_insufficient_data(self):
        """Test signature computation with insufficient data."""
        result = self.signature.compute_signature()
        
        self.assertIsNone(result)
    
    def test_compute_signature_sufficient_data(self):
        """Test signature computation with sufficient data."""
        for i in range(15):
            frame = create_mock_pose_frame(i, i * 0.033, base_offset=i * 0.1)
            landmarks = frame.get_landmark_array()
            
            normalized = self.normalizer.normalize(landmarks)
            metrics = self.analyzer.analyze_frame(landmarks)
            body_metrics = self.normalizer.compute_body_metrics(landmarks)
            
            self.signature.add_sample(normalized, metrics, body_metrics)
        
        result = self.signature.compute_signature()
        
        self.assertIsNotNone(result)
        self.assertIsInstance(result, np.ndarray)


class TestSessionAnalysis(unittest.TestCase):
    """Tests for SessionAnalysis dataclass."""
    
    def test_session_analysis_creation(self):
        """Test SessionAnalysis creation."""
        analysis = SessionAnalysis(
            status=SessionStatus.VALID,
            frames_processed=100,
            valid_frames=95,
            average_confidence=0.88,
            motion_variance=0.05,
            loop_score=0.1,
            static_score=0.05,
            symmetry_consistency=0.92,
        )
        
        self.assertEqual(analysis.status, SessionStatus.VALID)
        self.assertEqual(analysis.frames_processed, 100)
        self.assertEqual(analysis.valid_frames, 95)


class TestMotionCaptureSession(unittest.TestCase):
    """Tests for MotionCaptureSession."""
    
    def setUp(self):
        self.config = SessionConfig(
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.session = MotionCaptureSession(self.config)
    
    def test_session_start_stop(self):
        """Test session start and stop."""
        self.session.start()
        
        # Process some frames
        for i in range(10):
            frame = create_mock_pose_frame(i, i * 0.033, base_offset=i * 0.1)
            self.session.process_frame(frame)
        
        analysis = self.session.stop()
        
        self.assertIsInstance(analysis, SessionAnalysis)
    
    def test_process_frame(self):
        """Test frame processing."""
        self.session.start()
        
        frame = create_mock_pose_frame(0, 0.0)
        result = self.session.process_frame(frame)
        
        self.assertIsNotNone(result)


class TestDataclasses(unittest.TestCase):
    """Tests for dataclass structures."""
    
    def test_pose_landmark_creation(self):
        """Test PoseLandmark creation and attributes."""
        lm = PoseLandmark(x=0.5, y=0.5, z=0.0, visibility=0.9)
        
        self.assertEqual(lm.x, 0.5)
        self.assertEqual(lm.y, 0.5)
        self.assertEqual(lm.z, 0.0)
        self.assertEqual(lm.visibility, 0.9)
    
    def test_pose_landmark_to_array(self):
        """Test PoseLandmark to_array method."""
        lm = PoseLandmark(x=0.5, y=0.6, z=0.1, visibility=0.9)
        
        arr = lm.to_array()
        
        np.testing.assert_array_equal(arr, [0.5, 0.6, 0.1])
    
    def test_pose_landmark_is_visible(self):
        """Test PoseLandmark visibility check."""
        lm_visible = PoseLandmark(x=0.5, y=0.5, z=0.0, visibility=0.9)
        lm_hidden = PoseLandmark(x=0.5, y=0.5, z=0.0, visibility=0.3)
        
        self.assertTrue(lm_visible.is_visible(threshold=0.5))
        self.assertFalse(lm_hidden.is_visible(threshold=0.5))


def run_tests():
    """Run all tests and return results."""
    print("=" * 60)
    print("FIZI Motion Capture System - Unit Tests")
    print("=" * 60)
    print()
    
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    test_classes = [
        TestLandmarkIndex,
        TestPoseFrame,
        TestBodyProportionNormalizer,
        TestMotionAnalyzer,
        TestAntiSpoofingDetector,
        TestVisibilityValidator,
        TestUserMotionSignature,
        TestSessionAnalysis,
        TestMotionCaptureSession,
        TestDataclasses,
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
