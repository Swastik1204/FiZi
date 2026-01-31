"""
Test Invariants
===============
Critical invariant tests for the motion intelligence system.

These tests verify fundamental properties that must ALWAYS hold:
- No NaN/Inf in embeddings
- Bounded values
- Deterministic behavior
- Edge case handling
"""

import unittest
import numpy as np
from datetime import datetime
import warnings

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import (
    PerformanceEmbedding,
    EmbeddingType,
    EmbeddingConfig,
)
from ml.personal_model.baseline import PersonalBaseline, BaselineConfig
from ml.personal_model.distance_tracker import DistanceTracker, DistanceZone


def generate_embedding(vector: np.ndarray) -> PerformanceEmbedding:
    """Generate embedding from vector."""
    return PerformanceEmbedding(
        vector=vector,
        embedding_type=EmbeddingType.REP,
        metadata={'test': True}
    )


class TestEmbeddingInvariants(unittest.TestCase):
    """Test embedding numerical invariants."""
    
    def test_no_nan_in_valid_embedding(self):
        """Valid embeddings should never contain NaN."""
        vector = np.random.randn(128).astype(np.float32)
        embedding = generate_embedding(vector)
        
        self.assertFalse(np.any(np.isnan(embedding.vector)))
    
    def test_nan_handling(self):
        """NaN values should be replaced with 0."""
        vector = np.random.randn(128).astype(np.float32)
        vector[10] = np.nan
        vector[50] = np.nan
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            embedding = generate_embedding(vector)
            
            # Should have warned about NaN
            self.assertTrue(any("NaN" in str(warning.message) for warning in w))
        
        # NaN should be replaced
        self.assertFalse(np.any(np.isnan(embedding.vector)))
        self.assertEqual(embedding.vector[10], 0.0)
        self.assertEqual(embedding.vector[50], 0.0)
    
    def test_inf_handling(self):
        """Inf values should be clipped."""
        vector = np.random.randn(128).astype(np.float32)
        vector[20] = np.inf
        vector[30] = -np.inf
        
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            embedding = generate_embedding(vector)
            
            # Should have warned about Inf
            self.assertTrue(any("Inf" in str(warning.message) for warning in w))
        
        # Inf should be clipped
        self.assertFalse(np.any(np.isinf(embedding.vector)))
    
    def test_extreme_value_clipping(self):
        """Extreme values should be clipped to [-1000, 1000]."""
        vector = np.random.randn(128).astype(np.float32)
        vector[5] = 5000.0
        vector[15] = -5000.0
        
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            embedding = generate_embedding(vector)
        
        self.assertTrue(np.all(embedding.vector >= -1000))
        self.assertTrue(np.all(embedding.vector <= 1000))
    
    def test_is_valid_property(self):
        """is_valid property should correctly identify valid embeddings."""
        valid_vector = np.random.randn(128).astype(np.float32) * 10
        embedding = generate_embedding(valid_vector)
        self.assertTrue(embedding.is_valid)


class TestBaselineInvariants(unittest.TestCase):
    """Test baseline numerical invariants."""
    
    def setUp(self):
        self.config = BaselineConfig(min_reps_for_baseline=10)
        self.baseline = PersonalBaseline('test_user', 'test_exercise', self.config)
    
    def test_empty_baseline_returns_zero_distance(self):
        """Unestablished baseline should return 0 distance."""
        embedding = generate_embedding(np.random.randn(128).astype(np.float32))
        distance = self.baseline.distance_to_baseline(embedding)
        
        self.assertEqual(distance, 0.0)
    
    def test_empty_baseline_returns_neutral_score(self):
        """Unestablished baseline should return 0.5 score."""
        embedding = generate_embedding(np.random.randn(128).astype(np.float32))
        score = self.baseline.get_baseline_score(embedding)
        
        self.assertEqual(score, 0.5)
    
    def test_baseline_score_bounded(self):
        """Baseline score should always be in [0, 1]."""
        # Build baseline
        for i in range(15):
            vector = np.random.randn(128).astype(np.float32) * 0.1
            embedding = generate_embedding(vector)
            self.baseline.add_embedding(embedding, 'session_1')
        
        # Test various embeddings
        for _ in range(20):
            vector = np.random.randn(128).astype(np.float32) * np.random.uniform(0.1, 100)
            embedding = generate_embedding(vector)
            score = self.baseline.get_baseline_score(embedding)
            
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)
    
    def test_distance_non_negative(self):
        """Distance to baseline should never be negative."""
        # Build baseline
        for i in range(15):
            vector = np.random.randn(128).astype(np.float32) * 0.1
            embedding = generate_embedding(vector)
            self.baseline.add_embedding(embedding, 'session_1')
        
        # Test various embeddings
        for _ in range(20):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            distance = self.baseline.distance_to_baseline(embedding)
            
            self.assertGreaterEqual(distance, 0.0)
    
    def test_cluster_radii_positive(self):
        """All cluster radii should be positive."""
        # Build baseline with diverse data
        for i in range(25):
            vector = np.random.randn(128).astype(np.float32) * (1 + i * 0.1)
            embedding = generate_embedding(vector)
            self.baseline.add_embedding(embedding, 'session_1')
        
        for cluster in self.baseline._clusters:
            self.assertGreater(cluster.radius, 0.0)


class TestDistanceTrackerInvariants(unittest.TestCase):
    """Test distance tracker invariants."""
    
    def setUp(self):
        self.baseline = PersonalBaseline('test_user', 'test_exercise')
        
        # Build baseline
        for i in range(20):
            vector = np.random.randn(128).astype(np.float32) * 0.5
            embedding = generate_embedding(vector)
            self.baseline.add_embedding(embedding, 'baseline_session')
        
        self.tracker = DistanceTracker(self.baseline)
    
    def test_baseline_score_in_rep_distance(self):
        """RepDistance baseline_score should be in [0, 1]."""
        for i in range(10):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            rep_distance = self.tracker.track_rep(embedding, 'test_session')
            
            self.assertGreaterEqual(rep_distance.baseline_score, 0.0)
            self.assertLessEqual(rep_distance.baseline_score, 1.0)
    
    def test_zone_always_assigned(self):
        """Every rep should be assigned a zone."""
        for i in range(10):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            rep_distance = self.tracker.track_rep(embedding, 'test_session')
            
            self.assertIsInstance(rep_distance.zone, DistanceZone)
    
    def test_fatigue_index_bounded(self):
        """Fatigue index should be in [0, 1]."""
        # Add reps
        for i in range(15):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            self.tracker.track_rep(embedding, 'test_session')
        
        analysis = self.tracker.analyze_session('test_session')
        self.assertIsNotNone(analysis)
        assert analysis is not None
        self.assertGreaterEqual(analysis.fatigue_index, 0.0)
        self.assertLessEqual(analysis.fatigue_index, 1.0)
    
    def test_decomposition_sums_to_one(self):
        """Distance decomposition components should sum to ~1."""
        for i in range(5):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            rep_distance = self.tracker.track_rep(embedding, 'test_session')
            
            if rep_distance.decomposition:
                total = sum(rep_distance.decomposition.values())
                self.assertAlmostEqual(total, 1.0, places=5)


class TestDeterminism(unittest.TestCase):
    """Test deterministic behavior."""
    
    def test_same_input_same_distance(self):
        """Same embedding should always give same distance."""
        baseline = PersonalBaseline('test_user', 'test_exercise')
        
        # Build baseline with fixed seed
        np.random.seed(42)
        for i in range(20):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            baseline.add_embedding(embedding, 'session_1')
        
        # Test embedding
        test_vector = np.array([0.1] * 128, dtype=np.float32)
        test_embedding = generate_embedding(test_vector)
        
        # Should get same distance multiple times
        distances = [baseline.distance_to_baseline(test_embedding) for _ in range(5)]
        
        self.assertEqual(len(set(distances)), 1)  # All same
    
    def test_same_input_same_score(self):
        """Same embedding should always give same baseline score."""
        baseline = PersonalBaseline('test_user', 'test_exercise')
        
        # Build baseline with fixed seed
        np.random.seed(42)
        for i in range(20):
            vector = np.random.randn(128).astype(np.float32)
            embedding = generate_embedding(vector)
            baseline.add_embedding(embedding, 'session_1')
        
        # Test embedding
        test_vector = np.array([0.5] * 128, dtype=np.float32)
        test_embedding = generate_embedding(test_vector)
        
        # Should get same score multiple times
        scores = [baseline.get_baseline_score(test_embedding) for _ in range(5)]
        
        self.assertEqual(len(set(scores)), 1)  # All same


class TestEdgeCases(unittest.TestCase):
    """Test edge cases."""
    
    def test_empty_session_analysis(self):
        """Analyzing empty session should return None."""
        baseline = PersonalBaseline('test_user', 'test_exercise')
        tracker = DistanceTracker(baseline)
        
        analysis = tracker.analyze_session('nonexistent_session')
        
        self.assertIsNone(analysis)
    
    def test_single_rep_session(self):
        """Session with single rep should handle gracefully."""
        baseline = PersonalBaseline('test_user', 'test_exercise')
        tracker = DistanceTracker(baseline)
        
        vector = np.random.randn(128).astype(np.float32)
        embedding = generate_embedding(vector)
        tracker.track_rep(embedding, 'single_rep_session')
        
        analysis = tracker.analyze_session('single_rep_session')
        
        self.assertIsNotNone(analysis)
        assert analysis is not None
        self.assertEqual(analysis.n_reps, 1)
        self.assertEqual(analysis.fatigue_index, 0.0)  # Can't compute fatigue with 1 rep
    
    def test_all_zero_embedding(self):
        """All-zero embedding should be handled."""
        vector = np.zeros(128, dtype=np.float32)
        embedding = generate_embedding(vector)
        
        self.assertTrue(embedding.is_valid)
        self.assertEqual(embedding.norm, 0.0)
    
    def test_very_high_dimensional_variance(self):
        """High variance embeddings should be handled."""
        baseline = PersonalBaseline('test_user', 'test_exercise')
        
        for i in range(20):
            # High variance between embeddings
            vector = np.random.randn(128).astype(np.float32) * (10 + i * 5)
            embedding = generate_embedding(vector)
            baseline.add_embedding(embedding, 'session_1')
        
        # Should establish baseline without crashing
        self.assertTrue(baseline.is_established)
        
        # Distance should still work
        test_vector = np.random.randn(128).astype(np.float32) * 50
        test_embedding = generate_embedding(test_vector)
        distance = baseline.distance_to_baseline(test_embedding)
        
        self.assertIsInstance(distance, float)
        self.assertFalse(np.isnan(distance))


if __name__ == '__main__':
    unittest.main()
