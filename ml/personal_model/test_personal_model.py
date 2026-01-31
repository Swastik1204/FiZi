"""
Test Personal Performance Model
===============================
Unit tests for the personal performance model.
"""

import unittest
import numpy as np
import tempfile
import os
from datetime import datetime, timedelta

import sys
from pathlib import Path
from typing import Optional
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import (
    PerformanceEmbedding, 
    PerformanceEmbeddingSystem,
    EmbeddingType,
)
from ml.personal_model.baseline import PersonalBaseline, BaselineConfig, BaselineCluster
from ml.personal_model.distance_tracker import DistanceTracker, DistanceZone
from ml.personal_model.drift_analysis import DriftAnalyzer, DriftType
from ml.personal_model.capability_metrics import CapabilityMetrics, CapabilityType
from ml.personal_model.personal_model import (
    PersonalPerformanceModel,
    create_model,
    analyze_session_offline,
)


def generate_mock_embedding(quality: float = 0.8, seed: Optional[int] = None) -> PerformanceEmbedding:
    """Generate a mock embedding with controlled quality."""
    if seed is not None:
        np.random.seed(seed)
    
    # Base embedding
    vector = np.random.randn(128) * 0.5
    
    # Modulate by quality (higher quality = smaller values, closer to baseline)
    vector *= (1.0 - quality * 0.5)
    
    return PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={'quality': quality, 'mock': True}
    )


def generate_session_embeddings(
    n_reps: int = 10,
    base_quality: float = 0.8,
    fatigue_factor: float = 0.1,
    seed: int = 42
) -> list:
    """Generate a session of embeddings with fatigue simulation."""
    np.random.seed(seed)
    embeddings = []
    
    for i in range(n_reps):
        # Quality degrades with fatigue
        quality = base_quality - (fatigue_factor * i / n_reps)
        quality = max(0.3, quality)
        
        embeddings.append(generate_mock_embedding(quality, seed=seed + i))
    
    return embeddings


class TestBaselineCluster(unittest.TestCase):
    """Test BaselineCluster class."""
    
    def test_distance_to(self):
        """Test distance computation."""
        cluster = BaselineCluster(
            centroid=np.zeros(128),
            n_samples=10,
            radius=1.0,
            weight=1.0
        )
        
        # Point at origin should have 0 distance
        self.assertEqual(cluster.distance_to(np.zeros(128)), 0.0)
        
        # Point away should have positive distance
        point = np.ones(128)
        self.assertGreater(cluster.distance_to(point), 0)
    
    def test_is_within_baseline(self):
        """Test within-baseline check."""
        cluster = BaselineCluster(
            centroid=np.zeros(128),
            n_samples=10,
            radius=10.0,
            weight=1.0
        )
        
        # Close point should be within
        self.assertTrue(cluster.is_within_baseline(np.ones(128) * 0.1))


class TestPersonalBaseline(unittest.TestCase):
    """Test PersonalBaseline class."""
    
    def setUp(self):
        self.config = BaselineConfig(min_reps_for_baseline=10)
        self.baseline = PersonalBaseline('user_1', 'push_up', self.config)
    
    def test_initial_state(self):
        """Test initial baseline state."""
        self.assertFalse(self.baseline.is_established)
        self.assertEqual(self.baseline.n_reps, 0)
    
    def test_add_embeddings(self):
        """Test adding embeddings."""
        for i in range(5):
            embedding = generate_mock_embedding(seed=i)
            self.baseline.add_embedding(embedding, 'session_1')
        
        self.assertEqual(self.baseline.n_reps, 5)
        self.assertFalse(self.baseline.is_established)
    
    def test_baseline_establishment(self):
        """Test baseline gets established after min reps."""
        result = None
        for i in range(15):
            embedding = generate_mock_embedding(seed=i)
            result = self.baseline.add_embedding(embedding, 'session_1')
        
        self.assertTrue(self.baseline.is_established)
        self.assertIsNotNone(result)
        assert result is not None
        self.assertTrue('baseline_established' in result)
    
    def test_distance_to_baseline(self):
        """Test distance computation after baseline established."""
        # Build baseline
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            self.baseline.add_embedding(embedding, 'session_1')
        
        # Measure distance
        new_embedding = generate_mock_embedding(quality=0.5, seed=100)
        distance = self.baseline.distance_to_baseline(new_embedding)
        
        self.assertGreater(distance, 0)
    
    def test_export_import_state(self):
        """Test state export and import."""
        # Build baseline
        for i in range(15):
            embedding = generate_mock_embedding(seed=i)
            self.baseline.add_embedding(embedding, 'session_1')
        
        # Export
        state = self.baseline.export_state()
        
        # Import
        restored = PersonalBaseline.from_state(state)
        
        self.assertEqual(restored.user_id, self.baseline.user_id)
        self.assertEqual(restored.is_established, self.baseline.is_established)


class TestDistanceTracker(unittest.TestCase):
    """Test DistanceTracker class."""
    
    def setUp(self):
        self.baseline = PersonalBaseline('user_1', 'push_up')
        
        # Build baseline
        for i in range(20):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            self.baseline.add_embedding(embedding, 'baseline_session')
        
        self.tracker = DistanceTracker(self.baseline)
    
    def test_track_rep(self):
        """Test tracking a single rep."""
        embedding = generate_mock_embedding(quality=0.8, seed=100)
        rep_distance = self.tracker.track_rep(embedding, 'session_1')
        
        self.assertEqual(rep_distance.rep_index, 0)
        self.assertIsInstance(rep_distance.zone, DistanceZone)
        self.assertGreaterEqual(rep_distance.baseline_score, 0)
        self.assertLessEqual(rep_distance.baseline_score, 1)
    
    def test_analyze_session(self):
        """Test session analysis."""
        # Track multiple reps
        for i in range(10):
            embedding = generate_mock_embedding(quality=0.8 - i*0.03, seed=i+100)
            self.tracker.track_rep(embedding, 'session_1')
        
        analysis = self.tracker.analyze_session('session_1')
        
        self.assertIsNotNone(analysis)
        assert analysis is not None
        self.assertEqual(analysis.n_reps, 10)
        self.assertGreater(analysis.mean_distance, 0)
    
    def test_zone_classification(self):
        """Test zone classification."""
        # Good rep (low distance)
        good_embedding = generate_mock_embedding(quality=0.95, seed=200)
        rep1 = self.tracker.track_rep(good_embedding, 'session_2')
        
        # Bad rep (high distance)
        bad_embedding = generate_mock_embedding(quality=0.2, seed=201)
        rep2 = self.tracker.track_rep(bad_embedding, 'session_2')
        
        # Bad rep should have worse zone
        zone_order = [DistanceZone.OPTIMAL, DistanceZone.GOOD, 
                     DistanceZone.MODERATE, DistanceZone.DEVIATION, DistanceZone.OUTLIER]
        
        self.assertLessEqual(zone_order.index(rep1.zone), zone_order.index(rep2.zone))


class TestDriftAnalyzer(unittest.TestCase):
    """Test DriftAnalyzer class."""
    
    def setUp(self):
        self.baseline = PersonalBaseline('user_1', 'push_up')
        
        # Build baseline
        for i in range(20):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            self.baseline.add_embedding(embedding, 'baseline_session')
        
        self.tracker = DistanceTracker(self.baseline)
        self.drift_analyzer = DriftAnalyzer(self.baseline, self.tracker)
    
    def test_analyze_fatigue(self):
        """Test fatigue detection within session."""
        # Simulate fatiguing session
        for i in range(15):
            quality = 0.9 - (i * 0.04)  # Quality degrades
            embedding = generate_mock_embedding(quality=quality, seed=i+100)
            self.tracker.track_rep(embedding, 'fatigue_session')
        
        fatigue = self.drift_analyzer.analyze_current_session('fatigue_session')
        
        self.assertGreaterEqual(fatigue.within_session_index, 0)
        self.assertLessEqual(fatigue.within_session_index, 1)
    
    def test_classify_drift(self):
        """Test drift classification."""
        # Add multiple sessions
        for sess in range(3):
            for i in range(10):
                embedding = generate_mock_embedding(quality=0.8, seed=sess*100+i)
                self.tracker.track_rep(embedding, f'session_{sess}')
            self.drift_analyzer.add_session(f'session_{sess}')
        
        drift_type = self.drift_analyzer.classify_drift()
        
        self.assertIsInstance(drift_type, DriftType)


class TestCapabilityMetrics(unittest.TestCase):
    """Test CapabilityMetrics class."""
    
    def setUp(self):
        self.baseline = PersonalBaseline('user_1', 'push_up')
        
        # Build baseline
        for i in range(20):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            self.baseline.add_embedding(embedding, 'baseline_session')
        
        self.metrics = CapabilityMetrics(self.baseline)
    
    def test_compute_profile(self):
        """Test capability profile computation."""
        embedding = generate_mock_embedding(quality=0.8, seed=100)
        profile = self.metrics.compute_profile(embedding)
        
        self.assertIn(CapabilityType.MOBILITY, profile.scores)
        self.assertIn(CapabilityType.CONTROL, profile.scores)
        self.assertGreaterEqual(profile.overall_score, 0)
        self.assertLessEqual(profile.overall_score, 100)
    
    def test_get_radar_data(self):
        """Test radar chart data generation."""
        # Add some profiles
        for i in range(5):
            embedding = generate_mock_embedding(quality=0.8, seed=i+100)
            self.metrics.compute_profile(embedding)
        
        radar = self.metrics.get_radar_data()
        
        self.assertIn('mobility', radar)
        self.assertIn('control', radar)
        self.assertIn('endurance', radar)


class TestPersonalPerformanceModel(unittest.TestCase):
    """Test main PersonalPerformanceModel class."""
    
    def setUp(self):
        self.model = PersonalPerformanceModel('user_1', 'push_up')
    
    def test_initial_state(self):
        """Test initial model state."""
        self.assertFalse(self.model.is_baseline_established)
        self.assertEqual(self.model.reps_until_baseline, 20)
    
    def test_session_workflow(self):
        """Test complete session workflow."""
        # Start session
        start_info = self.model.start_session('session_1')
        self.assertEqual(start_info['session_id'], 'session_1')
        
        # Process reps
        for i in range(10):
            embedding = generate_mock_embedding(quality=0.8, seed=i)
            snapshot = self.model.process_rep(embedding)
            
            self.assertEqual(snapshot.rep_index, i)
        
        # End session
        analysis = self.model.end_session()
        
        self.assertIsNotNone(analysis)
        assert analysis is not None
        self.assertEqual(analysis.n_reps, 10)
    
    def test_baseline_establishment_through_model(self):
        """Test baseline gets established through model."""
        self.model.start_session('session_1')
        
        for i in range(25):
            embedding = generate_mock_embedding(quality=0.8, seed=i)
            self.model.process_rep(embedding)
        
        self.model.end_session()
        
        self.assertTrue(self.model.is_baseline_established)
    
    def test_get_user_profile(self):
        """Test user profile generation."""
        # Process some reps
        self.model.start_session('session_1')
        for i in range(10):
            embedding = generate_mock_embedding(seed=i)
            self.model.process_rep(embedding)
        self.model.end_session()
        
        profile = self.model.get_user_profile()
        
        self.assertEqual(profile.user_id, 'user_1')
        self.assertEqual(profile.exercise_id, 'push_up')
        self.assertEqual(profile.total_reps, 10)
        self.assertEqual(profile.total_sessions, 1)
    
    def test_capability_radar(self):
        """Test capability radar data."""
        self.model.start_session('session_1')
        for i in range(5):
            embedding = generate_mock_embedding(seed=i)
            self.model.process_rep(embedding)
        self.model.end_session()
        
        radar = self.model.get_capability_radar()
        
        self.assertIsInstance(radar, dict)
        self.assertIn('mobility', radar)
    
    def test_save_load(self):
        """Test model persistence."""
        # Process some data
        self.model.start_session('session_1')
        for i in range(25):
            embedding = generate_mock_embedding(seed=i)
            self.model.process_rep(embedding)
        self.model.end_session()
        
        # Save
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = f.name
        
        try:
            self.model.save(temp_path)
            
            # Load
            loaded_model = PersonalPerformanceModel.load(temp_path)
            
            self.assertEqual(loaded_model.user_id, self.model.user_id)
            self.assertEqual(loaded_model.is_baseline_established, self.model.is_baseline_established)
        finally:
            os.unlink(temp_path)
    
    def test_compare_to_baseline(self):
        """Test baseline comparison."""
        # Build baseline
        self.model.start_session('session_1')
        for i in range(25):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            self.model.process_rep(embedding)
        self.model.end_session()
        
        # Compare new embedding
        new_embedding = generate_mock_embedding(quality=0.7, seed=100)
        comparison = self.model.compare_to_baseline(new_embedding)
        
        self.assertTrue(comparison['baseline_established'])
        self.assertIn('distance', comparison)
        self.assertIn('score', comparison)


class TestHelperFunctions(unittest.TestCase):
    """Test module helper functions."""
    
    def test_create_model(self):
        """Test create_model helper."""
        model = create_model('user_1', 'push_up', min_reps_for_baseline=15)
        
        self.assertEqual(model.user_id, 'user_1')
        self.assertEqual(model.config.min_reps_for_baseline, 15)
    
    def test_analyze_session_offline(self):
        """Test offline session analysis."""
        model = create_model('user_1', 'push_up', min_reps_for_baseline=10)
        
        # Pre-build baseline
        model.start_session('baseline')
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            model.process_rep(embedding)
        model.end_session()
        
        # Analyze new session offline
        embeddings = generate_session_embeddings(n_reps=10, seed=100)
        analysis = analyze_session_offline(model, embeddings, 'test_session')
        
        self.assertIsNotNone(analysis)
        assert analysis is not None
        self.assertEqual(analysis.n_reps, 10)


class TestMultiSessionScenarios(unittest.TestCase):
    """Test multi-session scenarios."""
    
    def test_improvement_detection(self):
        """Test detection of improvement across sessions."""
        model = create_model('user_1', 'push_up', min_reps_for_baseline=10)
        
        # Session 1: Build baseline with moderate quality
        model.start_session('session_1')
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.7, seed=i)
            model.process_rep(embedding)
        model.end_session()
        
        # Session 2: Better quality
        model.start_session('session_2')
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.8, seed=i+100)
            model.process_rep(embedding)
        model.end_session()
        
        # Session 3: Even better
        model.start_session('session_3')
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.9, seed=i+200)
            model.process_rep(embedding)
        model.end_session()
        
        improvement = model.get_improvement_status()
        
        # Should show some indication of trends
        self.assertIsNotNone(improvement)
    
    def test_fatigue_detection(self):
        """Test fatigue detection within session."""
        model = create_model('user_1', 'push_up', min_reps_for_baseline=10)
        
        # Build baseline
        model.start_session('baseline')
        for i in range(15):
            embedding = generate_mock_embedding(quality=0.9, seed=i)
            model.process_rep(embedding)
        model.end_session()
        
        # Fatiguing session
        model.start_session('fatigue_session')
        for i in range(20):
            quality = 0.9 - (i * 0.03)  # Quality degrades
            embedding = generate_mock_embedding(quality=max(0.3, quality), seed=i+100)
            model.process_rep(embedding)
        
        fatigue = model.get_fatigue_status()
        
        # Should detect some fatigue
        self.assertIsNotNone(fatigue)
        assert fatigue is not None
        self.assertGreaterEqual(fatigue.within_session_index, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
