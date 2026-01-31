"""
Test Evaluation Framework
=========================
Unit tests for the evaluation framework components.
"""

import unittest
import numpy as np
import tempfile
import shutil
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.evaluation.test_sessions import (
    RepLabel,
    LabeledRep,
    TestSession,
    TestSessionGenerator,
    PushUpSessionGenerator,
    BicepCurlSessionGenerator,
    generate_test_dataset,
)
from ml.evaluation.distance_analysis import (
    DistanceMetric,
    DistanceAnalyzer,
)
from ml.evaluation.outlier_detection import (
    OutlierDetector,
    DriftAnalyzer,
)
from ml.evaluation.visualization import (
    EmbeddingVisualizer,
)
from ml.evaluation.framework import (
    EvaluationConfig,
    EvaluationFramework,
    EvaluationReport,
)


class TestRepLabel(unittest.TestCase):
    """Test RepLabel enum."""
    
    def test_label_values(self):
        """Test label values exist."""
        self.assertEqual(RepLabel.GOOD.value, 'good')
        self.assertEqual(RepLabel.ACCEPTABLE.value, 'acceptable')
        self.assertEqual(RepLabel.BAD.value, 'bad')
    
    def test_all_labels(self):
        """Test all labels can be iterated."""
        labels = list(RepLabel)
        self.assertEqual(len(labels), 3)


class TestPushUpSessionGenerator(unittest.TestCase):
    """Test push-up session generation."""
    
    def setUp(self):
        self.generator = PushUpSessionGenerator(seed=42)
    
    def test_generate_single_session(self):
        """Test generating a single session."""
        session = self.generator.generate_session(
            user_id='test_user',
            n_reps=5,
            label_distribution={RepLabel.GOOD: 1.0}
        )
        
        self.assertIsInstance(session, TestSession)
        self.assertEqual(session.user_id, 'test_user')
        self.assertEqual(session.exercise_id, 'push_up')
        self.assertEqual(len(session.labeled_reps), 5)
    
    def test_embedding_dimensions(self):
        """Test embeddings have correct dimensions."""
        session = self.generator.generate_session(
            user_id='test_user',
            n_reps=3
        )
        
        for rep in session.labeled_reps:
            # embedding is PerformanceEmbedding, get vector
            self.assertEqual(rep.embedding.vector.shape, (128,))
    
    def test_quality_distribution(self):
        """Test quality distribution is respected."""
        session = self.generator.generate_session(
            user_id='test_user',
            n_reps=100,
            label_distribution={
                RepLabel.GOOD: 0.5,
                RepLabel.ACCEPTABLE: 0.3,
                RepLabel.BAD: 0.2
            }
        )
        
        label_counts = {label: 0 for label in RepLabel}
        for rep in session.labeled_reps:
            label_counts[rep.label] += 1
        
        # Check approximate distribution (with tolerance)
        self.assertGreater(label_counts[RepLabel.GOOD], 30)
        self.assertGreater(label_counts[RepLabel.ACCEPTABLE], 15)
        self.assertGreater(label_counts[RepLabel.BAD], 5)


class TestBicepCurlSessionGenerator(unittest.TestCase):
    """Test bicep curl session generation."""
    
    def setUp(self):
        self.generator = BicepCurlSessionGenerator(seed=42)
    
    def test_generate_session(self):
        """Test generating a bicep curl session."""
        session = self.generator.generate_session(
            user_id='test_user',
            n_reps=5
        )
        
        self.assertEqual(session.exercise_id, 'bicep_curl')
        self.assertEqual(len(session.labeled_reps), 5)


class TestGenerateDataset(unittest.TestCase):
    """Test dataset generation."""
    
    def test_generate_test_dataset(self):
        """Test generating full test dataset."""
        dataset = generate_test_dataset(
            n_users=2,
            sessions_per_user=2,
            reps_per_session=5,
            exercises=['push_up'],
            seed=42
        )
        
        self.assertIn('push_up', dataset)
        sessions = dataset['push_up']
        self.assertEqual(len(sessions), 4)  # 2 users x 2 sessions


class TestDistanceAnalyzer(unittest.TestCase):
    """Test distance analysis."""
    
    def setUp(self):
        self.analyzer = DistanceAnalyzer(metric=DistanceMetric.EUCLIDEAN)
        
        # Generate test data
        generator = PushUpSessionGenerator(seed=42)
        self.sessions = [
            generator.generate_session(f'user_{i}', n_reps=5)
            for i in range(3)
        ]
    
    def test_compute_pairwise_distances(self):
        """Test pairwise distance computation."""
        # Use PerformanceEmbedding objects, not raw arrays
        embeddings = self.sessions[0].get_all_embeddings()
        distances = self.analyzer.compute_pairwise_distances(embeddings)
        
        self.assertEqual(distances.shape[0], len(embeddings))
        self.assertEqual(distances.shape[1], len(embeddings))
        np.testing.assert_array_almost_equal(np.diag(distances), 0)
    
    def test_analyze_session(self):
        """Test session analysis."""
        session = self.sessions[0]
        metrics = self.analyzer.analyze_session(session)
        
        self.assertIsNotNone(metrics)
        self.assertGreaterEqual(metrics.mean, 0)
    
    def test_full_analysis(self):
        """Test complete distance analysis."""
        results = self.analyzer.compute_full_analysis(self.sessions)
        
        self.assertIn('by_exercise', results)
        self.assertIn('summary', results)


class TestDriftAnalyzer(unittest.TestCase):
    """Test drift analysis."""
    
    def setUp(self):
        self.analyzer = DriftAnalyzer(
            significance_threshold=0.1
        )
        
        # Generate sessions with drift
        generator = PushUpSessionGenerator(seed=42)
        self.sessions = [
            generator.generate_session('user_a', n_reps=5)
            for _ in range(5)
        ]
    
    def test_analyze_user_drift(self):
        """Test user drift analysis."""
        report = self.analyzer.analyze_user_drift(
            self.sessions, 'user_a'
        )
        
        self.assertEqual(report.user_id, 'user_a')
        self.assertIn(report.trend_direction, [-1, 0, 1])


class TestOutlierDetector(unittest.TestCase):
    """Test outlier detection."""
    
    def setUp(self):
        self.detector = OutlierDetector(
            contamination=0.1,
            random_state=42
        )
        
        # Generate test data
        generator = PushUpSessionGenerator(seed=42)
        self.sessions = [
            generator.generate_session('user', n_reps=20)
        ]
    
    def test_detect_zscore(self):
        """Test Z-score outlier detection."""
        embeddings = np.random.randn(50, 128)
        # Add clear outliers
        embeddings[0] = embeddings[0] * 10
        
        report = self.detector.detect_zscore(embeddings)
        
        self.assertGreater(len(report.outlier_indices), 0)
        self.assertEqual(report.method, 'zscore')
    
    def test_detect_from_sessions(self):
        """Test detection from sessions."""
        report = self.detector.detect_from_sessions(
            self.sessions, method='zscore'
        )
        
        self.assertIsNotNone(report)


class TestEmbeddingVisualizer(unittest.TestCase):
    """Test embedding visualization."""
    
    def setUp(self):
        self.visualizer = EmbeddingVisualizer(random_state=42)
        
        generator = PushUpSessionGenerator(seed=42)
        self.sessions = [
            generator.generate_session(f'user_{i}', n_reps=10)
            for i in range(3)
        ]
    
    def test_extract_embedding_matrix(self):
        """Test embedding matrix extraction."""
        embeddings, metadata = self.visualizer.extract_embedding_matrix(
            self.sessions
        )
        
        self.assertEqual(embeddings.shape[1], 128)
        self.assertEqual(len(metadata), embeddings.shape[0])
    
    def test_reduce_pca(self):
        """Test PCA reduction."""
        embeddings, metadata = self.visualizer.extract_embedding_matrix(self.sessions)
        
        try:
            reduced, variance_explained = self.visualizer.reduce_pca(embeddings, n_components=2)
            self.assertEqual(reduced.shape[1], 2)
            self.assertGreater(variance_explained, 0)
            self.assertLessEqual(variance_explained, 1)
        except ImportError:
            self.skipTest("sklearn not available")


class TestEvaluationConfig(unittest.TestCase):
    """Test evaluation configuration."""
    
    def test_default_config(self):
        """Test default configuration."""
        config = EvaluationConfig()
        
        self.assertEqual(config.n_users, 5)
        self.assertEqual(config.sessions_per_user, 3)
        self.assertEqual(config.reps_per_session, 10)
    
    def test_to_dict(self):
        """Test config serialization."""
        config = EvaluationConfig()
        d = config.to_dict()
        
        self.assertIn('n_users', d)
        self.assertIn('exercises', d)


class TestEvaluationFramework(unittest.TestCase):
    """Test main evaluation framework."""
    
    def setUp(self):
        self.config = EvaluationConfig(
            n_users=2,
            sessions_per_user=2,
            reps_per_session=5,
            exercises=['push_up'],
            output_dir=tempfile.mkdtemp(),
            seed=42
        )
        self.framework = EvaluationFramework(self.config)
    
    def tearDown(self):
        # Cleanup temp directory
        if hasattr(self, 'config'):
            shutil.rmtree(self.config.output_dir, ignore_errors=True)
    
    def test_generate_dataset(self):
        """Test dataset generation."""
        sessions = self.framework.generate_dataset()
        
        self.assertIn('push_up', sessions)
        self.assertEqual(len(self.framework.all_sessions), 4)
    
    def test_run_distance_analysis(self):
        """Test distance analysis run."""
        self.framework.generate_dataset()
        results = self.framework.run_distance_analysis()
        
        self.assertIn('by_exercise', results)
        self.assertIn('summary', results)
    
    def test_quick_evaluation(self):
        """Test quick evaluation."""
        results = self.framework.run_quick_evaluation()
        
        self.assertIn('n_sessions', results)
        self.assertIn('n_reps', results)


class TestEvaluationReport(unittest.TestCase):
    """Test evaluation report."""
    
    def setUp(self):
        from datetime import datetime
        
        self.report = EvaluationReport(
            config=EvaluationConfig(),
            timestamp=datetime.now(),
            dataset_summary={'n_users': 5, 'n_sessions': 15, 'n_reps': 150, 'exercises': ['push_up']},
            distance_analysis={'summary': {'avg_within_user_distance': 1.0, 'avg_across_user_distance': 2.0}},
            outlier_analysis={'zscore': {'n_outliers': 5, 'outlier_rate': 0.03}},
            drift_analysis={'user_1': {'trend_direction': 0, 'trend_magnitude': 0.01}},
            visualization_paths=['viz1.png', 'viz2.png'],
            recommendations=['Test recommendation']
        )
    
    def test_to_dict(self):
        """Test report serialization."""
        d = self.report.to_dict()
        
        self.assertIn('config', d)
        self.assertIn('timestamp', d)
        self.assertIn('recommendations', d)
    
    def test_save(self):
        """Test report saving."""
        with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
            self.report.save(f.name)
            
            import json
            with open(f.name) as rf:
                data = json.load(rf)
            
            self.assertIn('config', data)


if __name__ == '__main__':
    # Run tests with verbosity
    unittest.main(verbosity=2)
