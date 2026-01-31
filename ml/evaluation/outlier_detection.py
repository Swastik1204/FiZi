"""
Outlier Detection and Drift Analysis
=====================================
Detect anomalous embeddings and performance drift over time.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple, TYPE_CHECKING
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict
import warnings

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .test_sessions import TestSession, LabeledRep, RepLabel

# Type-only imports
if TYPE_CHECKING:
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    import matplotlib.pyplot as plt

# Pre-declare for type checking
IsolationForest: Any = None
LocalOutlierFactor: Any = None
plt: Any = None

# Optional imports
try:
    from sklearn.ensemble import IsolationForest  # type: ignore
    from sklearn.neighbors import LocalOutlierFactor  # type: ignore
    from sklearn.covariance import EllipticEnvelope
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
    warnings.warn("sklearn not installed. Outlier detection will be limited.")

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt  # type: ignore
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class AnomalyReport:
    """
    Report of detected anomalies.
    
    Attributes:
        outlier_indices: Indices of detected outliers
        outlier_scores: Anomaly scores for each point
        threshold: Score threshold used
        method: Detection method used
        outlier_metadata: Details about each outlier
        contamination: Estimated contamination ratio
    """
    outlier_indices: List[int]
    outlier_scores: np.ndarray
    threshold: float
    method: str
    outlier_metadata: List[Dict[str, Any]]
    contamination: float
    
    @property
    def n_outliers(self) -> int:
        return len(self.outlier_indices)
    
    @property
    def outlier_rate(self) -> float:
        total = len(self.outlier_scores)
        return self.n_outliers / total if total > 0 else 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            'method': self.method,
            'n_outliers': self.n_outliers,
            'outlier_rate': self.outlier_rate,
            'threshold': self.threshold,
            'contamination': self.contamination,
            'score_mean': float(np.mean(self.outlier_scores)),
            'score_std': float(np.std(self.outlier_scores)),
        }


@dataclass
class DriftReport:
    """
    Report of performance drift over time.
    
    Attributes:
        user_id: User identifier
        exercise_id: Exercise type
        time_points: Timestamps for measurements
        drift_scores: Drift from baseline at each point
        trend_direction: Overall trend direction (-1, 0, 1)
        trend_magnitude: Strength of trend
        significant_changes: Points with significant changes
        baseline_embedding: Baseline used for comparison
    """
    user_id: str
    exercise_id: str
    time_points: List[datetime]
    drift_scores: List[float]
    trend_direction: int  # -1 = declining, 0 = stable, 1 = improving
    trend_magnitude: float
    significant_changes: List[Tuple[int, float]]  # (index, change)
    baseline_embedding: Optional[np.ndarray] = None
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'n_time_points': len(self.time_points),
            'trend_direction': self.trend_direction,
            'trend_magnitude': self.trend_magnitude,
            'n_significant_changes': len(self.significant_changes),
            'avg_drift': float(np.mean(self.drift_scores)) if self.drift_scores else 0.0,
            'max_drift': float(np.max(self.drift_scores)) if self.drift_scores else 0.0,
        }


# =============================================================================
# Outlier Detector
# =============================================================================

class OutlierDetector:
    """
    Detect outlier embeddings using various methods.
    
    Methods:
    - Isolation Forest: Good for high-dimensional data
    - Local Outlier Factor: Density-based detection
    - Elliptic Envelope: Assumes Gaussian distribution
    - Z-Score: Simple statistical approach
    """
    
    def __init__(self, contamination: float = 0.1, random_state: int = 42):
        """
        Initialize detector.
        
        Args:
            contamination: Expected proportion of outliers
            random_state: Random seed for reproducibility
        """
        self.contamination = contamination
        self.random_state = random_state
    
    def detect_isolation_forest(
        self, 
        embeddings: np.ndarray,
        metadata: Optional[List[Dict]] = None,
        n_estimators: int = 100
    ) -> AnomalyReport:
        """
        Detect outliers using Isolation Forest.
        
        Args:
            embeddings: Embedding matrix [N x D]
            metadata: Optional metadata for each embedding
            n_estimators: Number of trees
            
        Returns:
            AnomalyReport with detected outliers
        """
        if not HAS_SKLEARN:
            raise ImportError("sklearn required for Isolation Forest")
        
        model = IsolationForest(
            contamination=self.contamination,
            n_estimators=n_estimators,
            random_state=self.random_state
        )
        
        predictions = model.fit_predict(embeddings)
        scores = -model.decision_function(embeddings)  # Higher = more anomalous
        
        outlier_indices = np.where(predictions == -1)[0].tolist()
        threshold = np.percentile(scores, (1 - self.contamination) * 100)
        
        outlier_metadata = []
        if metadata:
            outlier_metadata = [metadata[i] for i in outlier_indices]
        
        return AnomalyReport(
            outlier_indices=outlier_indices,
            outlier_scores=scores,
            threshold=float(threshold),
            method='isolation_forest',
            outlier_metadata=outlier_metadata,
            contamination=self.contamination
        )
    
    def detect_lof(
        self, 
        embeddings: np.ndarray,
        metadata: Optional[List[Dict]] = None,
        n_neighbors: int = 20
    ) -> AnomalyReport:
        """
        Detect outliers using Local Outlier Factor.
        
        Args:
            embeddings: Embedding matrix [N x D]
            metadata: Optional metadata for each embedding
            n_neighbors: Number of neighbors for LOF
            
        Returns:
            AnomalyReport with detected outliers
        """
        if not HAS_SKLEARN:
            raise ImportError("sklearn required for LOF")
        
        n_neighbors = min(n_neighbors, len(embeddings) - 1)
        
        model = LocalOutlierFactor(
            n_neighbors=n_neighbors,
            contamination=self.contamination
        )
        
        predictions = model.fit_predict(embeddings)
        scores = -model.negative_outlier_factor_  # Higher = more anomalous
        
        outlier_indices = np.where(predictions == -1)[0].tolist()
        threshold = np.percentile(scores, (1 - self.contamination) * 100)
        
        outlier_metadata = []
        if metadata:
            outlier_metadata = [metadata[i] for i in outlier_indices]
        
        return AnomalyReport(
            outlier_indices=outlier_indices,
            outlier_scores=scores,
            threshold=float(threshold),
            method='local_outlier_factor',
            outlier_metadata=outlier_metadata,
            contamination=self.contamination
        )
    
    def detect_zscore(
        self, 
        embeddings: np.ndarray,
        metadata: Optional[List[Dict]] = None,
        threshold: float = 3.0
    ) -> AnomalyReport:
        """
        Detect outliers using Z-score (Mahalanobis-like distance).
        
        Args:
            embeddings: Embedding matrix [N x D]
            metadata: Optional metadata for each embedding
            threshold: Z-score threshold for outliers
            
        Returns:
            AnomalyReport with detected outliers
        """
        # Compute centroid and distances
        centroid = np.mean(embeddings, axis=0)
        distances = np.linalg.norm(embeddings - centroid, axis=1)
        
        # Z-score normalization
        mean_dist = np.mean(distances)
        std_dist = np.std(distances)
        
        if std_dist < 1e-10:
            z_scores = np.zeros_like(distances)
        else:
            z_scores = (distances - mean_dist) / std_dist
        
        outlier_indices = np.where(z_scores > threshold)[0].tolist()
        
        outlier_metadata = []
        if metadata:
            outlier_metadata = [metadata[i] for i in outlier_indices]
        
        actual_contamination = len(outlier_indices) / len(embeddings) if len(embeddings) > 0 else 0.0
        
        return AnomalyReport(
            outlier_indices=outlier_indices,
            outlier_scores=z_scores,
            threshold=threshold,
            method='zscore',
            outlier_metadata=outlier_metadata,
            contamination=actual_contamination
        )
    
    def detect_from_sessions(
        self, 
        sessions: List[TestSession],
        method: str = 'isolation_forest',
        **kwargs
    ) -> AnomalyReport:
        """
        Detect outliers from test sessions.
        
        Args:
            sessions: List of test sessions
            method: Detection method
            **kwargs: Additional method parameters
            
        Returns:
            AnomalyReport with detected outliers
        """
        # Extract embeddings and metadata
        embeddings = []
        metadata = []
        
        for session in sessions:
            for rep in session.labeled_reps:
                embeddings.append(rep.embedding.vector)
                metadata.append({
                    'session_id': session.session_id,
                    'user_id': session.user_id,
                    'exercise_id': session.exercise_id,
                    'rep_id': rep.rep_id,
                    'label': rep.label,
                })
        
        embeddings = np.array(embeddings)
        
        if method == 'isolation_forest':
            return self.detect_isolation_forest(embeddings, metadata, **kwargs)
        elif method == 'lof':
            return self.detect_lof(embeddings, metadata, **kwargs)
        elif method == 'zscore':
            return self.detect_zscore(embeddings, metadata, **kwargs)
        else:
            raise ValueError(f"Unknown method: {method}")
    
    def detect_by_label(
        self, 
        sessions: List[TestSession],
        label: RepLabel,
        method: str = 'zscore'
    ) -> AnomalyReport:
        """
        Detect outliers within a specific quality label.
        
        Useful for finding "mislabeled" or unusual reps.
        
        Args:
            sessions: List of test sessions
            label: Quality label to analyze
            method: Detection method
            
        Returns:
            AnomalyReport for reps with this label
        """
        # Filter to specific label
        embeddings = []
        metadata = []
        
        for session in sessions:
            for rep in session.labeled_reps:
                if rep.label == label:
                    embeddings.append(rep.embedding.vector)
                    metadata.append({
                        'session_id': session.session_id,
                        'user_id': session.user_id,
                        'rep_id': rep.rep_id,
                        'label': rep.label,
                    })
        
        if len(embeddings) < 5:
            return AnomalyReport(
                outlier_indices=[],
                outlier_scores=np.array([]),
                threshold=0.0,
                method=method,
                outlier_metadata=[],
                contamination=0.0
            )
        
        embeddings = np.array(embeddings)
        
        if method == 'zscore':
            return self.detect_zscore(embeddings, metadata)
        else:
            return self.detect_isolation_forest(embeddings, metadata)


# =============================================================================
# Drift Analyzer
# =============================================================================

class DriftAnalyzer:
    """
    Analyze performance drift over time.
    
    Tracks how a user's embeddings change across sessions to detect:
    - Improvement (drift toward "good" embeddings)
    - Decline (drift toward "bad" embeddings)
    - Instability (high variance in drift)
    """
    
    def __init__(self, significance_threshold: float = 0.1):
        """
        Initialize analyzer.
        
        Args:
            significance_threshold: Threshold for significant changes
        """
        self.significance_threshold = significance_threshold
    
    def analyze_user_drift(
        self,
        sessions: List[TestSession],
        user_id: str,
        exercise_id: Optional[str] = None,
        use_good_baseline: bool = True
    ) -> DriftReport:
        """
        Analyze drift for a specific user.
        
        Args:
            sessions: All test sessions
            user_id: User to analyze
            exercise_id: Optional exercise filter
            use_good_baseline: Use "good" embeddings as baseline
            
        Returns:
            DriftReport with drift analysis
        """
        # Filter sessions
        user_sessions = [s for s in sessions if s.user_id == user_id]
        if exercise_id:
            user_sessions = [s for s in user_sessions if s.exercise_id == exercise_id]
        
        if not user_sessions:
            return DriftReport(
                user_id=user_id,
                exercise_id=exercise_id or 'unknown',
                time_points=[],
                drift_scores=[],
                trend_direction=0,
                trend_magnitude=0.0,
                significant_changes=[]
            )
        
        exercise_id = exercise_id or user_sessions[0].exercise_id
        
        # Sort by timestamp
        user_sessions.sort(key=lambda s: s.timestamp)
        
        # Compute baseline
        if use_good_baseline:
            baseline = self._compute_good_baseline(user_sessions)
        else:
            baseline = self._compute_first_session_baseline(user_sessions)
        
        # Compute drift at each time point
        time_points = []
        drift_scores = []
        session_means = []
        
        for session in user_sessions:
            embeddings = session.get_all_embeddings()
            if embeddings:
                vectors = np.array([e.vector for e in embeddings])
                session_mean = np.mean(vectors, axis=0)
                session_means.append(session_mean)
                
                # Distance from baseline
                drift = float(np.linalg.norm(session_mean - baseline))
                drift_scores.append(drift)
                time_points.append(session.timestamp)
        
        # Analyze trend
        trend_direction, trend_magnitude = self._analyze_trend(drift_scores)
        
        # Find significant changes
        significant_changes = self._find_significant_changes(drift_scores)
        
        return DriftReport(
            user_id=user_id,
            exercise_id=exercise_id,
            time_points=time_points,
            drift_scores=drift_scores,
            trend_direction=trend_direction,
            trend_magnitude=trend_magnitude,
            significant_changes=significant_changes,
            baseline_embedding=baseline
        )
    
    def analyze_all_users(
        self,
        sessions: List[TestSession],
        exercise_id: Optional[str] = None
    ) -> Dict[str, DriftReport]:
        """
        Analyze drift for all users.
        
        Args:
            sessions: All test sessions
            exercise_id: Optional exercise filter
            
        Returns:
            Dictionary mapping user_id to DriftReport
        """
        users = set(s.user_id for s in sessions)
        
        reports = {}
        for user_id in users:
            reports[user_id] = self.analyze_user_drift(
                sessions, user_id, exercise_id
            )
        
        return reports
    
    def detect_regression(
        self,
        sessions: List[TestSession],
        user_id: str,
        window_size: int = 3
    ) -> List[Tuple[int, float]]:
        """
        Detect performance regression (decline).
        
        Args:
            sessions: Test sessions
            user_id: User to analyze
            window_size: Rolling window size
            
        Returns:
            List of (session_index, regression_score) for detected regressions
        """
        drift_report = self.analyze_user_drift(sessions, user_id)
        
        if len(drift_report.drift_scores) < window_size + 1:
            return []
        
        regressions = []
        scores = drift_report.drift_scores
        
        for i in range(window_size, len(scores)):
            # Compare current to moving average of previous
            window_avg = np.mean(scores[i - window_size:i])
            
            if scores[i] > window_avg * (1 + self.significance_threshold):
                regression_score = (scores[i] - window_avg) / window_avg
                regressions.append((i, regression_score))
        
        return regressions
    
    def _compute_good_baseline(
        self, 
        sessions: List[TestSession]
    ) -> np.ndarray:
        """Compute baseline from 'good' labeled embeddings."""
        good_embeddings = []
        
        for session in sessions:
            for rep in session.labeled_reps:
                if rep.label == RepLabel.GOOD:
                    good_embeddings.append(rep.embedding.vector)
        
        if good_embeddings:
            return np.mean(good_embeddings, axis=0)
        else:
            # Fall back to all embeddings
            all_embeddings = []
            for session in sessions:
                for rep in session.labeled_reps:
                    all_embeddings.append(rep.embedding.vector)
            return np.mean(all_embeddings, axis=0) if all_embeddings else np.zeros(128)
    
    def _compute_first_session_baseline(
        self, 
        sessions: List[TestSession]
    ) -> np.ndarray:
        """Compute baseline from first session."""
        if not sessions:
            return np.zeros(128)
        
        sessions_sorted = sorted(sessions, key=lambda s: s.timestamp)
        first_session = sessions_sorted[0]
        
        embeddings = first_session.get_all_embeddings()
        if embeddings:
            vectors = np.array([e.vector for e in embeddings])
            return np.mean(vectors, axis=0)
        
        return np.zeros(128)
    
    def _analyze_trend(
        self, 
        scores: List[float]
    ) -> Tuple[int, float]:
        """
        Analyze trend direction and magnitude.
        
        Returns:
            Tuple of (direction, magnitude)
            direction: -1 (decreasing), 0 (stable), 1 (increasing)
        """
        if len(scores) < 2:
            return 0, 0.0
        
        # Simple linear regression slope
        x = np.arange(len(scores))
        slope = np.polyfit(x, scores, 1)[0]
        
        # Normalize by mean
        mean_score = np.mean(scores)
        if mean_score > 1e-10:
            normalized_slope = slope / mean_score
        else:
            normalized_slope = 0.0
        
        # Determine direction
        if normalized_slope > self.significance_threshold:
            direction = 1  # Increasing drift (potentially declining performance)
        elif normalized_slope < -self.significance_threshold:
            direction = -1  # Decreasing drift (potentially improving)
        else:
            direction = 0  # Stable
        
        return direction, abs(float(normalized_slope))
    
    def _find_significant_changes(
        self, 
        scores: List[float]
    ) -> List[Tuple[int, float]]:
        """Find points with significant changes."""
        if len(scores) < 2:
            return []
        
        significant = []
        
        for i in range(1, len(scores)):
            change = (scores[i] - scores[i-1]) / (scores[i-1] + 1e-10)
            
            if abs(change) > self.significance_threshold:
                significant.append((i, change))
        
        return significant
    
    def plot_drift(
        self,
        drift_report: DriftReport,
        figsize: Tuple[int, int] = (12, 6),
        save_path: Optional[str] = None
    ) -> None:
        """
        Plot drift over time.
        
        Args:
            drift_report: DriftReport to visualize
            figsize: Figure size
            save_path: Path to save figure
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib required for plotting")
            return
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # Plot drift scores
        x = range(len(drift_report.drift_scores))
        ax.plot(x, drift_report.drift_scores, 'b-o', label='Drift Score', linewidth=2)
        
        # Mark significant changes
        for idx, change in drift_report.significant_changes:
            color = 'red' if change > 0 else 'green'
            ax.axvline(x=idx, color=color, linestyle='--', alpha=0.5)
            ax.annotate(
                f'{change:+.2f}',
                (idx, drift_report.drift_scores[idx]),
                xytext=(5, 10), textcoords='offset points',
                fontsize=8, color=color
            )
        
        # Trend line
        if len(drift_report.drift_scores) >= 2:
            z = np.polyfit(x, drift_report.drift_scores, 1)
            p = np.poly1d(z)
            ax.plot(x, p(x), 'r--', alpha=0.5, label='Trend')
        
        ax.set_xlabel('Session')
        ax.set_ylabel('Drift from Baseline')
        ax.set_title(f'Performance Drift: {drift_report.user_id} - {drift_report.exercise_id}')
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            plt.close()


# =============================================================================
# Utility Functions
# =============================================================================

def print_anomaly_report(report: AnomalyReport) -> None:
    """Print formatted anomaly report."""
    print("=" * 60)
    print("ANOMALY DETECTION REPORT")
    print("=" * 60)
    print(f"Method: {report.method}")
    print(f"Contamination: {report.contamination:.2%}")
    print(f"Threshold: {report.threshold:.4f}")
    print(f"Outliers detected: {report.n_outliers}")
    print(f"Outlier rate: {report.outlier_rate:.2%}")
    print()
    
    if report.outlier_metadata:
        print("Outlier Details:")
        for i, meta in enumerate(report.outlier_metadata[:10]):  # First 10
            print(f"  {i+1}. User: {meta.get('user_id', 'N/A')}, "
                  f"Rep: {meta.get('rep_id', 'N/A')}, "
                  f"Label: {meta.get('label', 'N/A')}")
        
        if len(report.outlier_metadata) > 10:
            print(f"  ... and {len(report.outlier_metadata) - 10} more")
    
    print("=" * 60)


def print_drift_report(report: DriftReport) -> None:
    """Print formatted drift report."""
    print("=" * 60)
    print("DRIFT ANALYSIS REPORT")
    print("=" * 60)
    print(f"User: {report.user_id}")
    print(f"Exercise: {report.exercise_id}")
    print(f"Sessions analyzed: {len(report.time_points)}")
    print()
    
    trend_map = {-1: 'Improving', 0: 'Stable', 1: 'Declining'}
    print(f"Trend: {trend_map[report.trend_direction]}")
    print(f"Trend magnitude: {report.trend_magnitude:.4f}")
    print()
    
    if report.drift_scores:
        print(f"Average drift: {np.mean(report.drift_scores):.4f}")
        print(f"Max drift: {np.max(report.drift_scores):.4f}")
    
    if report.significant_changes:
        print(f"\nSignificant changes: {len(report.significant_changes)}")
        for idx, change in report.significant_changes[:5]:
            direction = "↑" if change > 0 else "↓"
            print(f"  Session {idx}: {direction} {abs(change):.2%}")
    
    print("=" * 60)
