"""
Evaluation Framework
====================
Main framework for running comprehensive embedding evaluations.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import json
import warnings

import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from .test_sessions import (
    TestSession,
    RepLabel,
    TestSessionGenerator,
    PushUpSessionGenerator,
    BicepCurlSessionGenerator,
    generate_test_dataset,
    print_session_summary,
)
from .distance_analysis import (
    DistanceAnalyzer,
    DistanceMetric,
    CrossSessionAnalysis,
    CrossUserAnalysis,
    print_distance_analysis,
)
from .visualization import (
    EmbeddingVisualizer,
    ClusterAnalysis,
    create_visualization_report,
)
from .outlier_detection import (
    OutlierDetector,
    DriftAnalyzer,
    AnomalyReport,
    DriftReport,
    print_anomaly_report,
    print_drift_report,
)


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class EvaluationConfig:
    """
    Configuration for evaluation framework.
    
    Attributes:
        n_users: Number of users to simulate
        sessions_per_user: Sessions per user
        reps_per_session: Reps per session
        exercises: List of exercises to test
        output_dir: Directory for output files
        seed: Random seed for reproducibility
        
        distance_metric: Metric for distance analysis
        outlier_contamination: Expected outlier ratio
        drift_threshold: Threshold for significant drift
        visualization_methods: Dimensionality reduction methods
    """
    # Data generation
    n_users: int = 5
    sessions_per_user: int = 3
    reps_per_session: int = 10
    exercises: List[str] = field(default_factory=lambda: ['push_up', 'bicep_curl'])
    seed: Optional[int] = 42
    
    # Output
    output_dir: str = './evaluation_output'
    
    # Analysis parameters
    distance_metric: str = 'euclidean'
    outlier_contamination: float = 0.1
    drift_threshold: float = 0.1
    visualization_methods: List[str] = field(default_factory=lambda: ['pca', 'umap'])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'n_users': self.n_users,
            'sessions_per_user': self.sessions_per_user,
            'reps_per_session': self.reps_per_session,
            'exercises': self.exercises,
            'seed': self.seed,
            'output_dir': self.output_dir,
            'distance_metric': self.distance_metric,
            'outlier_contamination': self.outlier_contamination,
            'drift_threshold': self.drift_threshold,
            'visualization_methods': self.visualization_methods,
        }


# =============================================================================
# Evaluation Report
# =============================================================================

@dataclass
class EvaluationReport:
    """
    Complete evaluation report.
    
    Attributes:
        config: Evaluation configuration
        timestamp: When evaluation was run
        dataset_summary: Summary of generated dataset
        distance_analysis: Distance analysis results
        outlier_analysis: Outlier detection results
        drift_analysis: Drift analysis results
        visualization_paths: Paths to generated visualizations
        recommendations: Generated recommendations
    """
    config: EvaluationConfig
    timestamp: datetime
    dataset_summary: Dict[str, Any]
    distance_analysis: Dict[str, Any]
    outlier_analysis: Dict[str, Any]
    drift_analysis: Dict[str, Any]
    visualization_paths: List[str]
    recommendations: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'config': self.config.to_dict(),
            'timestamp': self.timestamp.isoformat(),
            'dataset_summary': self.dataset_summary,
            'distance_analysis': self.distance_analysis,
            'outlier_analysis': self.outlier_analysis,
            'drift_analysis': self.drift_analysis,
            'visualization_paths': self.visualization_paths,
            'recommendations': self.recommendations,
        }
    
    def save(self, path: str) -> None:
        """Save report to JSON file."""
        with open(path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2, default=str)
    
    def print_summary(self) -> None:
        """Print evaluation summary."""
        print("\n" + "=" * 70)
        print("EVALUATION REPORT SUMMARY")
        print("=" * 70)
        
        print(f"\nTimestamp: {self.timestamp}")
        
        print(f"\n--- Dataset ---")
        ds = self.dataset_summary
        print(f"Users: {ds.get('n_users', 'N/A')}")
        print(f"Sessions: {ds.get('n_sessions', 'N/A')}")
        print(f"Total Reps: {ds.get('n_reps', 'N/A')}")
        print(f"Exercises: {', '.join(ds.get('exercises', []))}")
        
        print(f"\n--- Distance Analysis ---")
        da = self.distance_analysis.get('summary', {})
        print(f"Avg Within-User Distance: {da.get('avg_within_user_distance', 0):.4f}")
        print(f"Avg Across-User Distance: {da.get('avg_across_user_distance', 0):.4f}")
        
        print(f"\n--- Outlier Analysis ---")
        for method, data in self.outlier_analysis.items():
            if isinstance(data, dict):
                print(f"{method}: {data.get('n_outliers', 0)} outliers "
                      f"({data.get('outlier_rate', 0):.1%})")
        
        print(f"\n--- Drift Analysis ---")
        for user_id, data in list(self.drift_analysis.items())[:5]:
            if isinstance(data, dict):
                trend_map = {-1: '↓', 0: '→', 1: '↑'}
                trend = trend_map.get(data.get('trend_direction', 0), '?')
                print(f"{user_id}: {trend} (magnitude: {data.get('trend_magnitude', 0):.4f})")
        
        print(f"\n--- Visualizations ---")
        print(f"Generated {len(self.visualization_paths)} visualization files")
        
        if self.recommendations:
            print(f"\n--- Recommendations ---")
            for i, rec in enumerate(self.recommendations, 1):
                print(f"{i}. {rec}")
        
        print("=" * 70)


# =============================================================================
# Main Evaluation Framework
# =============================================================================

class EvaluationFramework:
    """
    Main framework for running embedding evaluations.
    
    Usage:
        framework = EvaluationFramework(config)
        report = framework.run_full_evaluation()
        report.print_summary()
    """
    
    def __init__(self, config: Optional[EvaluationConfig] = None):
        """
        Initialize framework.
        
        Args:
            config: Evaluation configuration
        """
        self.config = config or EvaluationConfig()
        
        # Initialize components
        self.distance_analyzer = DistanceAnalyzer(
            metric=DistanceMetric(self.config.distance_metric)
        )
        self.outlier_detector = OutlierDetector(
            contamination=self.config.outlier_contamination,
            random_state=self.config.seed or 42
        )
        self.drift_analyzer = DriftAnalyzer(
            significance_threshold=self.config.drift_threshold
        )
        self.visualizer = EmbeddingVisualizer(
            random_state=self.config.seed or 42
        )
        
        # Storage
        self.sessions: Dict[str, List[TestSession]] = {}
        self.all_sessions: List[TestSession] = []
    
    def generate_dataset(self) -> Dict[str, List[TestSession]]:
        """
        Generate synthetic test dataset.
        
        Returns:
            Dictionary mapping exercise_id to list of sessions
        """
        print("Generating test dataset...")
        
        self.sessions = generate_test_dataset(
            n_users=self.config.n_users,
            sessions_per_user=self.config.sessions_per_user,
            reps_per_session=self.config.reps_per_session,
            exercises=self.config.exercises,
            seed=self.config.seed
        )
        
        # Flatten to all sessions
        self.all_sessions = []
        for exercise_sessions in self.sessions.values():
            self.all_sessions.extend(exercise_sessions)
        
        print(f"Generated {len(self.all_sessions)} sessions")
        return self.sessions
    
    def run_distance_analysis(self) -> Dict[str, Any]:
        """
        Run comprehensive distance analysis.
        
        Returns:
            Analysis results
        """
        print("Running distance analysis...")
        
        results = self.distance_analyzer.compute_full_analysis(self.all_sessions)
        return results
    
    def run_outlier_analysis(self) -> Dict[str, Any]:
        """
        Run outlier detection.
        
        Returns:
            Outlier analysis results
        """
        print("Running outlier detection...")
        
        results = {}
        
        # Overall outlier detection
        try:
            isolation_report = self.outlier_detector.detect_from_sessions(
                self.all_sessions, method='isolation_forest'
            )
            results['isolation_forest'] = isolation_report.get_summary()
        except Exception as e:
            results['isolation_forest'] = {'error': str(e)}
        
        try:
            zscore_report = self.outlier_detector.detect_from_sessions(
                self.all_sessions, method='zscore'
            )
            results['zscore'] = zscore_report.get_summary()
        except Exception as e:
            results['zscore'] = {'error': str(e)}
        
        # Per-label outliers
        results['by_label'] = {}
        for label in RepLabel:
            try:
                label_report = self.outlier_detector.detect_by_label(
                    self.all_sessions, label
                )
                results['by_label'][label.value] = label_report.get_summary()
            except Exception as e:
                results['by_label'][label.value] = {'error': str(e)}
        
        return results
    
    def run_drift_analysis(self) -> Dict[str, Any]:
        """
        Run drift analysis for all users.
        
        Returns:
            Drift analysis results
        """
        print("Running drift analysis...")
        
        results = {}
        
        users = set(s.user_id for s in self.all_sessions)
        
        for user_id in users:
            try:
                drift_report = self.drift_analyzer.analyze_user_drift(
                    self.all_sessions, user_id
                )
                results[user_id] = drift_report.get_summary()
            except Exception as e:
                results[user_id] = {'error': str(e)}
        
        return results
    
    def run_visualization(self) -> List[str]:
        """
        Generate visualizations.
        
        Returns:
            List of generated file paths
        """
        print("Generating visualizations...")
        
        output_dir = Path(self.config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            report = create_visualization_report(
                self.all_sessions,
                str(output_dir),
                methods=self.config.visualization_methods
            )
            return report.get('files', [])
        except Exception as e:
            print(f"Visualization error: {e}")
            return []
    
    def generate_recommendations(
        self,
        distance_analysis: Dict[str, Any],
        outlier_analysis: Dict[str, Any],
        drift_analysis: Dict[str, Any]
    ) -> List[str]:
        """
        Generate recommendations based on analysis.
        
        Returns:
            List of recommendation strings
        """
        recommendations = []
        
        # Distance-based recommendations
        summary = distance_analysis.get('summary', {})
        within_dist = summary.get('avg_within_user_distance', 0)
        across_dist = summary.get('avg_across_user_distance', 0)
        
        if across_dist > 0 and within_dist / across_dist > 0.8:
            recommendations.append(
                "User separability is low. Consider adding user-specific normalization "
                "or more discriminative features."
            )
        
        # Check label separability for each exercise
        for ex_id, ex_data in distance_analysis.get('by_exercise', {}).items():
            label_sep = ex_data.get('label_separability', {})
            good_bad = label_sep.get('good_vs_bad', {})
            good_good = label_sep.get('good_vs_good', {})
            
            if good_bad and good_good:
                if good_bad.get('mean', 0) < good_good.get('mean', 0) * 1.5:
                    recommendations.append(
                        f"For {ex_id}: 'Good' and 'Bad' reps are not well separated. "
                        f"Consider improving ROM or tempo features."
                    )
        
        # Outlier-based recommendations
        zscore_data = outlier_analysis.get('zscore', {})
        if zscore_data.get('outlier_rate', 0) > 0.15:
            recommendations.append(
                "High outlier rate detected. Check data quality or consider "
                "adjusting outlier threshold."
            )
        
        # Drift-based recommendations
        declining_users = []
        for user_id, data in drift_analysis.items():
            if isinstance(data, dict) and data.get('trend_direction', 0) == 1:
                declining_users.append(user_id)
        
        if len(declining_users) > len(drift_analysis) * 0.3:
            recommendations.append(
                f"Multiple users ({len(declining_users)}) showing performance decline. "
                f"Consider implementing fatigue detection."
            )
        
        if not recommendations:
            recommendations.append(
                "Embedding system appears to be performing well. "
                "Continue monitoring with more data."
            )
        
        return recommendations
    
    def run_full_evaluation(self) -> EvaluationReport:
        """
        Run complete evaluation pipeline.
        
        Returns:
            Complete EvaluationReport
        """
        print("=" * 60)
        print("FIZI EMBEDDING EVALUATION FRAMEWORK")
        print("=" * 60)
        
        # Generate dataset
        self.generate_dataset()
        
        # Dataset summary
        n_reps = sum(
            len(s.labeled_reps) 
            for sessions in self.sessions.values() 
            for s in sessions
        )
        
        label_counts = {label: 0 for label in RepLabel}
        for session in self.all_sessions:
            for rep in session.labeled_reps:
                label_counts[rep.label] += 1
        
        dataset_summary = {
            'n_users': self.config.n_users,
            'n_sessions': len(self.all_sessions),
            'n_reps': n_reps,
            'exercises': list(self.sessions.keys()),
            'label_distribution': {
                label.value: count / n_reps if n_reps > 0 else 0
                for label, count in label_counts.items()
            }
        }
        
        # Run analyses
        distance_analysis = self.run_distance_analysis()
        outlier_analysis = self.run_outlier_analysis()
        drift_analysis = self.run_drift_analysis()
        visualization_paths = self.run_visualization()
        
        # Generate recommendations
        recommendations = self.generate_recommendations(
            distance_analysis, outlier_analysis, drift_analysis
        )
        
        # Create report
        report = EvaluationReport(
            config=self.config,
            timestamp=datetime.now(),
            dataset_summary=dataset_summary,
            distance_analysis=distance_analysis,
            outlier_analysis=outlier_analysis,
            drift_analysis=drift_analysis,
            visualization_paths=visualization_paths,
            recommendations=recommendations
        )
        
        # Save report
        output_dir = Path(self.config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        report_path = output_dir / 'evaluation_report.json'
        report.save(str(report_path))
        print(f"\nReport saved to: {report_path}")
        
        return report
    
    def run_quick_evaluation(self) -> Dict[str, Any]:
        """
        Run quick evaluation with minimal output.
        
        Returns:
            Quick summary dictionary
        """
        # Generate minimal dataset
        self.config.n_users = 3
        self.config.sessions_per_user = 2
        self.config.reps_per_session = 5
        
        self.generate_dataset()
        
        # Basic distance analysis only
        distance_analysis = self.run_distance_analysis()
        
        return {
            'n_sessions': len(self.all_sessions),
            'n_reps': sum(len(s.labeled_reps) for s in self.all_sessions),
            'avg_within_user_distance': distance_analysis.get('summary', {}).get('avg_within_user_distance', 0),
            'avg_across_user_distance': distance_analysis.get('summary', {}).get('avg_across_user_distance', 0),
        }


# =============================================================================
# CLI Entry Point
# =============================================================================

def run_evaluation(
    n_users: int = 5,
    sessions_per_user: int = 3,
    reps_per_session: int = 10,
    output_dir: str = './evaluation_output',
    seed: Optional[int] = 42,
    verbose: bool = True
) -> EvaluationReport:
    """
    Convenience function to run evaluation.
    
    Args:
        n_users: Number of users to simulate
        sessions_per_user: Sessions per user
        reps_per_session: Reps per session
        output_dir: Output directory
        seed: Random seed
        verbose: Print summary
        
    Returns:
        EvaluationReport
    """
    config = EvaluationConfig(
        n_users=n_users,
        sessions_per_user=sessions_per_user,
        reps_per_session=reps_per_session,
        output_dir=output_dir,
        seed=seed
    )
    
    framework = EvaluationFramework(config)
    report = framework.run_full_evaluation()
    
    if verbose:
        report.print_summary()
    
    return report


if __name__ == '__main__':
    # Run evaluation when executed directly
    report = run_evaluation(
        n_users=5,
        sessions_per_user=3,
        reps_per_session=10,
        output_dir='./evaluation_output',
        verbose=True
    )
