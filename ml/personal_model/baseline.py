"""
Personal Baseline Builder
=========================
Build and maintain personal performance baselines without supervised labels.

Uses unsupervised methods to identify stable, high-quality performance patterns
from a user's embedding history.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from sklearn.cluster import KMeans as KMeansType
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
import warnings

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding

# Optional imports
KMeans: Any = None
try:
    from sklearn.cluster import KMeans  # type: ignore
    from sklearn.cluster import DBSCAN
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import silhouette_score
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
    warnings.warn("sklearn not installed. Clustering will be limited.")


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class BaselineConfig:
    """
    Configuration for baseline building.
    
    Attributes:
        min_reps_for_baseline: Minimum reps needed to establish baseline
        baseline_percentile: Use top N% most consistent reps for baseline
        consistency_window: Number of recent reps for consistency calculation
        baseline_update_interval: How often to update baseline (in reps)
        outlier_threshold: Z-score threshold for outlier detection
        decay_factor: Weight decay for older embeddings (0-1, 1=no decay)
        n_baseline_clusters: Number of clusters for baseline representation
    """
    min_reps_for_baseline: int = 20
    baseline_percentile: float = 0.3  # Top 30%
    consistency_window: int = 10
    baseline_update_interval: int = 10
    outlier_threshold: float = 2.5
    decay_factor: float = 0.95
    n_baseline_clusters: int = 3


# =============================================================================
# Baseline Cluster
# =============================================================================

@dataclass
class BaselineCluster:
    """
    A cluster representing a mode of good performance.
    
    Attributes:
        centroid: Cluster center embedding
        covariance: Covariance matrix (or diagonal variance)
        n_samples: Number of samples in cluster
        radius: Average distance to centroid
        weight: Relative importance of this cluster
        metadata: Additional cluster information
    """
    centroid: np.ndarray
    covariance: Optional[np.ndarray] = None
    n_samples: int = 0
    radius: float = 0.0
    weight: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def distance_to(self, embedding: np.ndarray) -> float:
        """Compute distance from embedding to cluster centroid."""
        return float(np.linalg.norm(embedding - self.centroid))
    
    def mahalanobis_distance(self, embedding: np.ndarray) -> float:
        """Compute Mahalanobis distance if covariance available."""
        if self.covariance is None:
            return self.distance_to(embedding)
        
        diff = embedding - self.centroid
        try:
            inv_cov = np.linalg.inv(self.covariance + 1e-6 * np.eye(len(self.centroid)))
            return float(np.sqrt(diff @ inv_cov @ diff))
        except np.linalg.LinAlgError:
            return self.distance_to(embedding)
    
    def is_within_baseline(self, embedding: np.ndarray, threshold: float = 2.0) -> bool:
        """Check if embedding is within baseline radius."""
        return self.distance_to(embedding) <= self.radius * threshold


# =============================================================================
# Embedding Record
# =============================================================================

@dataclass
class EmbeddingRecord:
    """
    Record of an embedding with metadata for baseline building.
    
    Attributes:
        embedding: The performance embedding vector
        timestamp: When this rep occurred
        session_id: Session identifier
        rep_index: Index within session
        consistency_score: How consistent this rep is with neighbors
        is_baseline_candidate: Whether this rep is a baseline candidate
    """
    embedding: np.ndarray
    timestamp: datetime
    session_id: str
    rep_index: int
    consistency_score: float = 0.0
    is_baseline_candidate: bool = False


# =============================================================================
# Personal Baseline
# =============================================================================

class PersonalBaseline:
    """
    Build and maintain personal performance baseline without labels.
    
    Key principles:
    1. Baseline = user's most consistent, stable performance
    2. No external labels - uses self-consistency as quality proxy
    3. Adapts over time while preserving stability
    4. Handles multiple "modes" of good performance (clusters)
    
    Usage:
        baseline = PersonalBaseline(user_id='user_123', exercise_id='push_up')
        
        # Add embeddings as user performs reps
        for embedding in session_embeddings:
            baseline.add_embedding(embedding, session_id='session_1')
        
        # Query baseline
        distance = baseline.distance_to_baseline(new_embedding)
        is_good = baseline.is_within_baseline(new_embedding)
    """
    
    def __init__(
        self,
        user_id: str,
        exercise_id: str,
        config: Optional[BaselineConfig] = None
    ):
        """
        Initialize personal baseline.
        
        Args:
            user_id: Unique user identifier
            exercise_id: Exercise type identifier
            config: Baseline configuration
        """
        self.user_id = user_id
        self.exercise_id = exercise_id
        self.config = config or BaselineConfig()
        
        # Embedding history
        self._history: List[EmbeddingRecord] = []
        self._embedding_dim: Optional[int] = None
        
        # Baseline state
        self._clusters: List[BaselineCluster] = []
        self._global_centroid: Optional[np.ndarray] = None
        self._global_std: Optional[np.ndarray] = None
        
        # Tracking
        self._reps_since_update: int = 0
        self._baseline_established: bool = False
        self._creation_time: datetime = datetime.now()
        self._last_update_time: Optional[datetime] = None
    
    @property
    def is_established(self) -> bool:
        """Check if baseline has been established."""
        return self._baseline_established
    
    @property
    def n_reps(self) -> int:
        """Total number of reps recorded."""
        return len(self._history)
    
    @property
    def n_clusters(self) -> int:
        """Number of baseline clusters."""
        return len(self._clusters)
    
    def add_embedding(
        self,
        embedding: PerformanceEmbedding,
        session_id: str,
        timestamp: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Add new embedding to history and potentially update baseline.
        
        Args:
            embedding: Performance embedding to add
            session_id: Current session identifier
            timestamp: When rep occurred (default: now)
            
        Returns:
            Dictionary with baseline status and distance metrics
        """
        timestamp = timestamp or datetime.now()
        vector = embedding.vector
        
        # Initialize embedding dimension
        if self._embedding_dim is None:
            self._embedding_dim = len(vector)
        
        # Create record
        record = EmbeddingRecord(
            embedding=vector,
            timestamp=timestamp,
            session_id=session_id,
            rep_index=len(self._history)
        )
        
        # Compute consistency with recent history
        if len(self._history) >= 2:
            record.consistency_score = self._compute_consistency(vector)
        
        self._history.append(record)
        self._reps_since_update += 1
        
        # Check if we should update baseline
        result = {
            'n_reps': self.n_reps,
            'baseline_established': self._baseline_established,
            'consistency_score': record.consistency_score,
        }
        
        # Initial baseline establishment
        if not self._baseline_established:
            if self.n_reps >= self.config.min_reps_for_baseline:
                self._build_initial_baseline()
                result['baseline_established'] = True
                result['event'] = 'baseline_established'
        else:
            # Periodic update
            if self._reps_since_update >= self.config.baseline_update_interval:
                self._update_baseline()
                result['event'] = 'baseline_updated'
            
            # Compute distance to baseline
            result['distance_to_baseline'] = self.distance_to_baseline(embedding)
            result['is_within_baseline'] = self.is_within_baseline(embedding)
        
        return result
    
    def _compute_consistency(self, embedding: np.ndarray) -> float:
        """
        Compute consistency score based on similarity to recent embeddings.
        
        Higher score = more consistent with recent performance.
        """
        window = self.config.consistency_window
        recent = [r.embedding for r in self._history[-window:]]
        
        if len(recent) < 2:
            return 1.0
        
        # Compute distances to recent embeddings
        distances = [
            np.linalg.norm(embedding - r)
            for r in recent
        ]
        
        # Consistency = inverse of mean distance (normalized)
        mean_dist = np.mean(distances)
        
        # Normalize by expected distance
        if self._global_std is not None:
            expected_dist = np.linalg.norm(self._global_std)
            consistency = np.exp(-mean_dist / (expected_dist + 1e-6))
        else:
            # Use simple threshold
            consistency = np.exp(-mean_dist / 100)
        
        return float(np.clip(consistency, 0, 1))
    
    def _select_baseline_candidates(self) -> List[int]:
        """
        Select top percentile of embeddings by consistency for baseline.
        
        Returns:
            Indices of selected embeddings
        """
        # Compute consistency scores for all embeddings
        embeddings = np.array([r.embedding for r in self._history])
        n = len(embeddings)
        
        # Compute pairwise distances to neighbors
        consistency_scores = np.zeros(n)
        
        for i in range(n):
            # Use neighbors within window
            start = max(0, i - self.config.consistency_window // 2)
            end = min(n, i + self.config.consistency_window // 2 + 1)
            
            neighbors = embeddings[start:end]
            if len(neighbors) > 1:
                distances = [
                    np.linalg.norm(embeddings[i] - neighbors[j])
                    for j in range(len(neighbors)) if start + j != i
                ]
                consistency_scores[i] = 1.0 / (np.mean(distances) + 1e-6)
        
        # Also consider temporal stability (low variance in recent window)
        temporal_stability = np.zeros(n)
        for i in range(n):
            start = max(0, i - self.config.consistency_window)
            end = i + 1
            window_embeddings = embeddings[start:end]
            if len(window_embeddings) > 1:
                variance = np.mean(np.var(window_embeddings, axis=0))
                temporal_stability[i] = 1.0 / (variance + 1e-6)
        
        # Combine scores
        combined_scores = consistency_scores * temporal_stability
        
        # Apply time decay (more recent = higher weight)
        decay = np.array([
            self.config.decay_factor ** (n - 1 - i)
            for i in range(n)
        ])
        combined_scores *= decay
        
        # Select top percentile
        threshold = np.percentile(combined_scores, (1 - self.config.baseline_percentile) * 100)
        candidates = np.where(combined_scores >= threshold)[0].tolist()
        
        # Update records
        for i, record in enumerate(self._history):
            record.is_baseline_candidate = i in candidates
            record.consistency_score = float(combined_scores[i])
        
        return candidates
    
    def _build_initial_baseline(self) -> None:
        """Build initial baseline from history."""
        candidates = self._select_baseline_candidates()
        
        if len(candidates) < 3:
            # Not enough candidates, use all
            candidates = list(range(len(self._history)))
        
        candidate_embeddings = np.array([
            self._history[i].embedding for i in candidates
        ])
        
        # Compute global statistics
        self._global_centroid = np.mean(candidate_embeddings, axis=0)
        self._global_std = np.std(candidate_embeddings, axis=0)
        
        # Build clusters
        self._build_clusters(candidate_embeddings)
        
        self._baseline_established = True
        self._last_update_time = datetime.now()
        self._reps_since_update = 0
    
    def _build_clusters(self, embeddings: np.ndarray) -> None:
        """
        Build baseline clusters from embeddings.
        
        Uses standardization before clustering to handle different feature scales.
        This is critical because embedding components have different magnitudes:
        - ROM features: ~0-180 (degrees)
        - Tempo features: ~0-10 (seconds)
        - Velocity/Symmetry: ~0-1 (normalized)
        """
        n_samples = len(embeddings)
        n_clusters = min(self.config.n_baseline_clusters, n_samples // 3)
        n_clusters = max(1, n_clusters)
        
        if n_clusters == 1 or not HAS_SKLEARN or n_samples < 6:
            # Single cluster (simple baseline)
            centroid = np.mean(embeddings, axis=0)
            distances = [np.linalg.norm(e - centroid) for e in embeddings]
            
            self._clusters = [BaselineCluster(
                centroid=centroid,
                covariance=np.cov(embeddings.T) if n_samples > 1 else None,
                n_samples=n_samples,
                radius=float(np.mean(distances) + np.std(distances)),
                weight=1.0
            )]
        else:
            # Multi-cluster baseline with standardization
            try:
                # Ensure sklearn is available (already checked in outer if, but be explicit)
                if not HAS_SKLEARN:
                    raise ImportError("sklearn not available")
                
                # Import locally to satisfy type checker
                from sklearn.preprocessing import StandardScaler as Scaler
                from sklearn.metrics import silhouette_score as sil_score_fn
                
                # Standardize embeddings before clustering to handle different feature scales
                # This ensures KMeans treats all dimensions fairly
                scaler = Scaler()
                embeddings_scaled = scaler.fit_transform(embeddings)
                
                # Store scaler parameters for distance computation
                self._scaler_mean = scaler.mean_
                self._scaler_std = scaler.scale_
                
                # Fit KMeans on standardized data
                kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
                labels = kmeans.fit_predict(embeddings_scaled)
                
                # Validate cluster quality with silhouette score
                if n_samples >= 2 * n_clusters:
                    try:
                        sil_score = sil_score_fn(embeddings_scaled, labels)
                        if sil_score < 0.1:
                            # Poor clustering - fall back to single cluster
                            warnings.warn(f"Poor cluster quality (silhouette={sil_score:.3f}), using single cluster")
                            centroid = np.mean(embeddings, axis=0)
                            distances = [np.linalg.norm(e - centroid) for e in embeddings]
                            self._clusters = [BaselineCluster(
                                centroid=centroid,
                                n_samples=n_samples,
                                radius=float(np.mean(distances) + np.std(distances)),
                                weight=1.0
                            )]
                            return
                    except Exception:
                        pass  # Continue with clustering even if silhouette fails
                
                self._clusters = []
                for i in range(n_clusters):
                    mask = labels == i
                    cluster_embeddings = embeddings[mask]  # Use original (unscaled) embeddings
                    
                    if len(cluster_embeddings) < 2:
                        continue
                    
                    # Transform cluster center back to original space
                    centroid = scaler.inverse_transform(kmeans.cluster_centers_[i:i+1])[0]
                    distances = [np.linalg.norm(e - centroid) for e in cluster_embeddings]
                    
                    cluster = BaselineCluster(
                        centroid=centroid,
                        covariance=np.cov(cluster_embeddings.T) if len(cluster_embeddings) > 2 else None,
                        n_samples=len(cluster_embeddings),
                        radius=float(np.mean(distances) + np.std(distances)),
                        weight=len(cluster_embeddings) / n_samples
                    )
                    self._clusters.append(cluster)
                
                # Sort by weight
                self._clusters.sort(key=lambda c: c.weight, reverse=True)
                
            except Exception as e:
                # Fallback to single cluster
                warnings.warn(f"Clustering failed: {e}. Using single cluster.")
                centroid = np.mean(embeddings, axis=0)
                distances = [np.linalg.norm(e - centroid) for e in embeddings]
                
                self._clusters = [BaselineCluster(
                    centroid=centroid,
                    n_samples=n_samples,
                    radius=float(np.mean(distances) + np.std(distances)),
                    weight=1.0
                )]
    
    def _update_baseline(self) -> None:
        """Update baseline with recent data."""
        if not self._baseline_established:
            return
        
        # Re-select candidates with updated history
        candidates = self._select_baseline_candidates()
        
        if len(candidates) < 5:
            return
        
        candidate_embeddings = np.array([
            self._history[i].embedding for i in candidates
        ])
        
        # Update global statistics with momentum
        new_centroid = np.mean(candidate_embeddings, axis=0)
        new_std = np.std(candidate_embeddings, axis=0)
        
        momentum = 0.8  # How much to keep old baseline
        if self._global_centroid is not None:
            self._global_centroid = momentum * self._global_centroid + (1 - momentum) * new_centroid
        else:
            self._global_centroid = new_centroid
        if self._global_std is not None:
            self._global_std = momentum * self._global_std + (1 - momentum) * new_std
        else:
            self._global_std = new_std
        
        # Rebuild clusters
        self._build_clusters(candidate_embeddings)
        
        self._last_update_time = datetime.now()
        self._reps_since_update = 0
    
    def distance_to_baseline(
        self, 
        embedding: PerformanceEmbedding,
        method: str = 'min_cluster'
    ) -> float:
        """
        Compute distance from embedding to baseline.
        
        Args:
            embedding: Performance embedding to measure
            method: 'min_cluster' (nearest cluster), 'weighted' (weighted average),
                   'global' (global centroid)
                   
        Returns:
            Distance to baseline (lower = closer to good performance)
        """
        if not self._baseline_established:
            return 0.0
        
        vector = embedding.vector
        
        if method == 'global' or len(self._clusters) == 0:
            return float(np.linalg.norm(vector - self._global_centroid))
        
        elif method == 'min_cluster':
            distances = [c.distance_to(vector) for c in self._clusters]
            return float(np.min(distances))
        
        elif method == 'weighted':
            distances = [c.distance_to(vector) for c in self._clusters]
            weights = [c.weight for c in self._clusters]
            return float(np.average(distances, weights=weights))
        
        else:
            raise ValueError(f"Unknown method: {method}")
    
    def is_within_baseline(
        self, 
        embedding: PerformanceEmbedding,
        threshold: float = 2.0
    ) -> bool:
        """
        Check if embedding is within baseline bounds.
        
        Args:
            embedding: Performance embedding to check
            threshold: Multiplier on baseline radius
            
        Returns:
            True if within baseline
        """
        if not self._baseline_established:
            return True  # No baseline yet
        
        vector = embedding.vector
        
        # Check against any cluster
        return any(c.is_within_baseline(vector, threshold) for c in self._clusters)
    
    def get_baseline_score(self, embedding: PerformanceEmbedding) -> float:
        """
        Get normalized baseline score (0-1, higher = better).
        
        Args:
            embedding: Performance embedding to score
            
        Returns:
            Score between 0 and 1
        """
        if not self._baseline_established:
            return 0.5  # Neutral
        
        distance = self.distance_to_baseline(embedding)
        
        # Normalize by expected baseline distance
        expected_distance = np.mean([c.radius for c in self._clusters])
        
        # Convert to score (exponential decay)
        score = np.exp(-distance / (expected_distance + 1e-6))
        
        return float(np.clip(score, 0, 1))
    
    def get_baseline_summary(self) -> Dict[str, Any]:
        """Get summary of current baseline state."""
        if not self._baseline_established:
            return {
                'established': False,
                'n_reps': self.n_reps,
                'reps_needed': self.config.min_reps_for_baseline - self.n_reps
            }
        
        return {
            'established': True,
            'n_reps': self.n_reps,
            'n_clusters': len(self._clusters),
            'cluster_weights': [c.weight for c in self._clusters],
            'cluster_sizes': [c.n_samples for c in self._clusters],
            'avg_radius': float(np.mean([c.radius for c in self._clusters])),
            'last_update': self._last_update_time.isoformat() if self._last_update_time else None,
            'baseline_candidates': sum(1 for r in self._history if r.is_baseline_candidate),
        }
    
    def get_cluster_membership(self, embedding: PerformanceEmbedding) -> Dict[str, Any]:
        """
        Determine which cluster an embedding belongs to.
        
        Args:
            embedding: Performance embedding
            
        Returns:
            Cluster membership information
        """
        if not self._baseline_established or len(self._clusters) == 0:
            return {'cluster_id': -1, 'distances': []}
        
        vector = embedding.vector
        distances = [(i, c.distance_to(vector)) for i, c in enumerate(self._clusters)]
        distances.sort(key=lambda x: x[1])
        
        nearest_id, nearest_dist = distances[0]
        
        return {
            'cluster_id': nearest_id,
            'nearest_distance': nearest_dist,
            'all_distances': {i: d for i, d in distances},
            'within_cluster': self._clusters[nearest_id].is_within_baseline(vector),
        }
    
    def export_state(self) -> Dict[str, Any]:
        """Export baseline state for persistence."""
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'config': {
                'min_reps_for_baseline': self.config.min_reps_for_baseline,
                'baseline_percentile': self.config.baseline_percentile,
                'consistency_window': self.config.consistency_window,
                'baseline_update_interval': self.config.baseline_update_interval,
                'outlier_threshold': self.config.outlier_threshold,
                'decay_factor': self.config.decay_factor,
                'n_baseline_clusters': self.config.n_baseline_clusters,
            },
            'baseline_established': self._baseline_established,
            'n_reps': self.n_reps,
            'global_centroid': self._global_centroid.tolist() if self._global_centroid is not None else None,
            'global_std': self._global_std.tolist() if self._global_std is not None else None,
            'clusters': [
                {
                    'centroid': c.centroid.tolist(),
                    'n_samples': c.n_samples,
                    'radius': c.radius,
                    'weight': c.weight,
                }
                for c in self._clusters
            ],
            'creation_time': self._creation_time.isoformat(),
            'last_update_time': self._last_update_time.isoformat() if self._last_update_time else None,
        }
    
    @classmethod
    def from_state(cls, state: Dict[str, Any]) -> 'PersonalBaseline':
        """Restore baseline from exported state."""
        config = BaselineConfig(**state.get('config', {}))
        baseline = cls(
            user_id=state['user_id'],
            exercise_id=state['exercise_id'],
            config=config
        )
        
        baseline._baseline_established = state.get('baseline_established', False)
        
        if state.get('global_centroid'):
            baseline._global_centroid = np.array(state['global_centroid'])
        if state.get('global_std'):
            baseline._global_std = np.array(state['global_std'])
        
        baseline._clusters = [
            BaselineCluster(
                centroid=np.array(c['centroid']),
                n_samples=c['n_samples'],
                radius=c['radius'],
                weight=c['weight']
            )
            for c in state.get('clusters', [])
        ]
        
        if state.get('creation_time'):
            baseline._creation_time = datetime.fromisoformat(state['creation_time'])
        if state.get('last_update_time'):
            baseline._last_update_time = datetime.fromisoformat(state['last_update_time'])
        
        return baseline
