"""
Distance Analysis
=================
Analyze embedding distances across users, sessions, and labels.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import itertools

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .test_sessions import TestSession, LabeledRep, RepLabel


# =============================================================================
# Data Structures
# =============================================================================

class DistanceMetric(Enum):
    """Distance metrics for embedding comparison."""
    EUCLIDEAN = "euclidean"
    COSINE = "cosine"
    MANHATTAN = "manhattan"


@dataclass
class DistanceMetrics:
    """
    Statistical summary of distances.
    
    Attributes:
        mean: Mean distance
        std: Standard deviation
        min: Minimum distance
        max: Maximum distance
        median: Median distance
        p25: 25th percentile
        p75: 75th percentile
        n_pairs: Number of pairs analyzed
    """
    mean: float
    std: float
    min: float
    max: float
    median: float
    p25: float
    p75: float
    n_pairs: int
    
    @classmethod
    def from_distances(cls, distances: List[float]) -> 'DistanceMetrics':
        """Create from list of distances."""
        if not distances:
            return cls(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0)
        
        arr = np.array(distances)
        return cls(
            mean=float(np.mean(arr)),
            std=float(np.std(arr)),
            min=float(np.min(arr)),
            max=float(np.max(arr)),
            median=float(np.median(arr)),
            p25=float(np.percentile(arr, 25)),
            p75=float(np.percentile(arr, 75)),
            n_pairs=len(distances)
        )
    
    def to_dict(self) -> Dict[str, float]:
        return {
            'mean': self.mean,
            'std': self.std,
            'min': self.min,
            'max': self.max,
            'median': self.median,
            'p25': self.p25,
            'p75': self.p75,
            'n_pairs': self.n_pairs,
        }


@dataclass
class CrossSessionAnalysis:
    """
    Analysis of distances within and across sessions for a user.
    
    Attributes:
        user_id: User identifier
        exercise_id: Exercise type
        within_session: Distances within each session
        across_session: Distances across different sessions
        session_means: Mean embedding per session
        consistency_score: How consistent the user is across sessions
    """
    user_id: str
    exercise_id: str
    within_session: Dict[str, DistanceMetrics]  # session_id -> metrics
    across_session: DistanceMetrics
    session_means: Dict[str, np.ndarray]
    consistency_score: float
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics."""
        within_means = [m.mean for m in self.within_session.values()]
        return {
            'user_id': self.user_id,
            'exercise_id': self.exercise_id,
            'n_sessions': len(self.within_session),
            'avg_within_session_distance': float(np.mean(within_means)) if within_means else 0.0,
            'across_session_distance': self.across_session.mean,
            'consistency_score': self.consistency_score,
        }


@dataclass
class CrossUserAnalysis:
    """
    Analysis of distances across different users.
    
    Attributes:
        exercise_id: Exercise type
        within_user: Average within-user distances
        across_user: Distances across different users
        user_centroids: Mean embedding per user
        separability_score: How well users are separated
        label_separability: How well quality labels are separated
    """
    exercise_id: str
    within_user: Dict[str, DistanceMetrics]  # user_id -> metrics
    across_user: DistanceMetrics
    user_centroids: Dict[str, np.ndarray]
    separability_score: float
    label_separability: Dict[Tuple[RepLabel, RepLabel], DistanceMetrics]
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary statistics."""
        within_means = [m.mean for m in self.within_user.values()]
        return {
            'exercise_id': self.exercise_id,
            'n_users': len(self.within_user),
            'avg_within_user_distance': float(np.mean(within_means)) if within_means else 0.0,
            'across_user_distance': self.across_user.mean,
            'separability_score': self.separability_score,
        }


# =============================================================================
# Distance Analyzer
# =============================================================================

class DistanceAnalyzer:
    """
    Analyze embedding distances across various dimensions.
    
    Computes:
    - Within-session distances (same user, same session)
    - Cross-session distances (same user, different sessions)
    - Cross-user distances (different users)
    - Label-based distances (same label vs different labels)
    """
    
    def __init__(self, metric: DistanceMetric = DistanceMetric.EUCLIDEAN):
        """
        Initialize analyzer.
        
        Args:
            metric: Distance metric to use
        """
        self.metric = metric
    
    def compute_distance(
        self, 
        emb1: PerformanceEmbedding, 
        emb2: PerformanceEmbedding
    ) -> float:
        """Compute distance between two embeddings."""
        if self.metric == DistanceMetric.EUCLIDEAN:
            return emb1.distance(emb2, 'euclidean')
        elif self.metric == DistanceMetric.COSINE:
            return emb1.distance(emb2, 'cosine')
        elif self.metric == DistanceMetric.MANHATTAN:
            return emb1.distance(emb2, 'manhattan')
        else:
            return emb1.distance(emb2, 'euclidean')
    
    def compute_pairwise_distances(
        self, 
        embeddings: List[PerformanceEmbedding]
    ) -> np.ndarray:
        """Compute pairwise distance matrix."""
        n = len(embeddings)
        distances = np.zeros((n, n))
        
        for i in range(n):
            for j in range(i + 1, n):
                d = self.compute_distance(embeddings[i], embeddings[j])
                distances[i, j] = d
                distances[j, i] = d
        
        return distances
    
    def analyze_session(self, session: TestSession) -> DistanceMetrics:
        """
        Analyze within-session distances.
        
        Args:
            session: Test session to analyze
            
        Returns:
            Distance metrics for the session
        """
        embeddings = session.get_all_embeddings()
        
        if len(embeddings) < 2:
            return DistanceMetrics.from_distances([])
        
        distances = []
        for i, emb1 in enumerate(embeddings):
            for emb2 in embeddings[i + 1:]:
                distances.append(self.compute_distance(emb1, emb2))
        
        return DistanceMetrics.from_distances(distances)
    
    def analyze_cross_session(
        self, 
        sessions: List[TestSession],
        user_id: Optional[str] = None
    ) -> CrossSessionAnalysis:
        """
        Analyze distances within and across sessions for a user.
        
        Args:
            sessions: List of sessions (should be same user, same exercise)
            user_id: User ID (inferred from first session if not provided)
            
        Returns:
            Cross-session analysis results
        """
        if not sessions:
            raise ValueError("No sessions provided")
        
        user_id = user_id or sessions[0].user_id
        exercise_id = sessions[0].exercise_id
        
        # Filter to single user
        user_sessions = [s for s in sessions if s.user_id == user_id]
        
        # Within-session distances
        within_session = {}
        session_means = {}
        
        for session in user_sessions:
            within_session[session.session_id] = self.analyze_session(session)
            
            # Compute session mean embedding
            embeddings = session.get_all_embeddings()
            if embeddings:
                vectors = np.array([e.vector for e in embeddings])
                session_means[session.session_id] = np.mean(vectors, axis=0)
        
        # Across-session distances (using session means)
        across_distances = []
        session_ids = list(session_means.keys())
        
        for i, sid1 in enumerate(session_ids):
            for sid2 in session_ids[i + 1:]:
                d = float(np.linalg.norm(session_means[sid1] - session_means[sid2]))
                across_distances.append(d)
        
        across_session = DistanceMetrics.from_distances(across_distances)
        
        # Consistency score: ratio of within-session to across-session variance
        within_vars = [m.std ** 2 for m in within_session.values() if m.n_pairs > 0]
        avg_within_var = np.mean(within_vars) if within_vars else 0.0
        across_var = across_session.std ** 2 if across_session.n_pairs > 0 else 0.0
        
        # Higher score = more consistent across sessions
        consistency_score = 1.0 / (1.0 + across_var / (avg_within_var + 1e-10))
        
        return CrossSessionAnalysis(
            user_id=user_id,
            exercise_id=exercise_id,
            within_session=within_session,
            across_session=across_session,
            session_means=session_means,
            consistency_score=float(consistency_score)
        )
    
    def analyze_cross_user(
        self, 
        sessions: List[TestSession],
        exercise_id: Optional[str] = None
    ) -> CrossUserAnalysis:
        """
        Analyze distances across different users.
        
        Args:
            sessions: List of sessions from multiple users
            exercise_id: Exercise filter (uses first session's exercise if not provided)
            
        Returns:
            Cross-user analysis results
        """
        if not sessions:
            raise ValueError("No sessions provided")
        
        exercise_id = exercise_id or sessions[0].exercise_id
        
        # Filter by exercise
        exercise_sessions = [s for s in sessions if s.exercise_id == exercise_id]
        
        # Group by user
        user_sessions: Dict[str, List[TestSession]] = defaultdict(list)
        for session in exercise_sessions:
            user_sessions[session.user_id].append(session)
        
        # Within-user distances and centroids
        within_user = {}
        user_centroids = {}
        all_user_embeddings: Dict[str, List[PerformanceEmbedding]] = {}
        
        for user_id, user_sess in user_sessions.items():
            # Collect all embeddings for this user
            user_embs = []
            for session in user_sess:
                user_embs.extend(session.get_all_embeddings())
            
            all_user_embeddings[user_id] = user_embs
            
            # Within-user distances
            if len(user_embs) >= 2:
                distances = []
                for i, emb1 in enumerate(user_embs):
                    for emb2 in user_embs[i + 1:]:
                        distances.append(self.compute_distance(emb1, emb2))
                within_user[user_id] = DistanceMetrics.from_distances(distances)
            else:
                within_user[user_id] = DistanceMetrics.from_distances([])
            
            # User centroid
            if user_embs:
                vectors = np.array([e.vector for e in user_embs])
                user_centroids[user_id] = np.mean(vectors, axis=0)
        
        # Across-user distances (between centroids)
        across_distances = []
        user_ids = list(user_centroids.keys())
        
        for i, uid1 in enumerate(user_ids):
            for uid2 in user_ids[i + 1:]:
                d = float(np.linalg.norm(user_centroids[uid1] - user_centroids[uid2]))
                across_distances.append(d)
        
        across_user = DistanceMetrics.from_distances(across_distances)
        
        # Separability score: ratio of across-user to within-user variance
        within_vars = [m.std ** 2 for m in within_user.values() if m.n_pairs > 0]
        avg_within_var = np.mean(within_vars) if within_vars else 0.0
        across_var = across_user.std ** 2 if across_user.n_pairs > 0 else 0.0
        
        # Higher score = better user separation
        separability_score = across_var / (avg_within_var + 1e-10)
        
        # Label separability
        label_separability = self._analyze_label_distances(exercise_sessions)
        
        return CrossUserAnalysis(
            exercise_id=exercise_id,
            within_user=within_user,
            across_user=across_user,
            user_centroids=user_centroids,
            separability_score=float(separability_score),
            label_separability=label_separability
        )
    
    def _analyze_label_distances(
        self, 
        sessions: List[TestSession]
    ) -> Dict[Tuple[RepLabel, RepLabel], DistanceMetrics]:
        """Analyze distances between different quality labels."""
        # Group reps by label
        reps_by_label: Dict[RepLabel, List[LabeledRep]] = {label: [] for label in RepLabel}
        
        for session in sessions:
            for rep in session.labeled_reps:
                reps_by_label[rep.label].append(rep)
        
        # Compute distances between label pairs
        label_distances = {}
        labels = list(RepLabel)
        
        for i, label1 in enumerate(labels):
            for label2 in labels[i:]:
                reps1 = reps_by_label[label1]
                reps2 = reps_by_label[label2]
                
                distances = []
                
                if label1 == label2:
                    # Same label: compare pairs within
                    for i, rep1 in enumerate(reps1):
                        for rep2 in reps1[i + 1:]:
                            d = self.compute_distance(rep1.embedding, rep2.embedding)
                            distances.append(d)
                else:
                    # Different labels: compare all pairs
                    for rep1 in reps1:
                        for rep2 in reps2:
                            d = self.compute_distance(rep1.embedding, rep2.embedding)
                            distances.append(d)
                
                label_distances[(label1, label2)] = DistanceMetrics.from_distances(distances)
                if label1 != label2:
                    label_distances[(label2, label1)] = label_distances[(label1, label2)]
        
        return label_distances
    
    def compute_full_analysis(
        self, 
        sessions: List[TestSession]
    ) -> Dict[str, Any]:
        """
        Compute comprehensive distance analysis.
        
        Args:
            sessions: All test sessions
            
        Returns:
            Complete analysis results
        """
        # Group by exercise
        by_exercise: Dict[str, List[TestSession]] = defaultdict(list)
        for session in sessions:
            by_exercise[session.exercise_id].append(session)
        
        results = {
            'by_exercise': {},
            'summary': {}
        }
        
        for exercise_id, exercise_sessions in by_exercise.items():
            # Cross-user analysis for this exercise
            cross_user = self.analyze_cross_user(exercise_sessions, exercise_id)
            
            # Per-user cross-session analysis
            users = set(s.user_id for s in exercise_sessions)
            user_analyses = {}
            
            for user_id in users:
                user_sessions = [s for s in exercise_sessions if s.user_id == user_id]
                if len(user_sessions) >= 2:
                    user_analyses[user_id] = self.analyze_cross_session(
                        user_sessions, user_id
                    ).get_summary()
            
            results['by_exercise'][exercise_id] = {
                'cross_user': cross_user.get_summary(),
                'per_user': user_analyses,
                'label_separability': {
                    f"{l1.value}_vs_{l2.value}": m.to_dict()
                    for (l1, l2), m in cross_user.label_separability.items()
                    if l1.value <= l2.value  # Avoid duplicates
                }
            }
        
        # Overall summary
        all_within = []
        all_across = []
        for ex_data in results['by_exercise'].values():
            all_within.append(ex_data['cross_user']['avg_within_user_distance'])
            all_across.append(ex_data['cross_user']['across_user_distance'])
        
        results['summary'] = {
            'n_exercises': len(by_exercise),
            'n_sessions': len(sessions),
            'n_users': len(set(s.user_id for s in sessions)),
            'avg_within_user_distance': float(np.mean(all_within)) if all_within else 0.0,
            'avg_across_user_distance': float(np.mean(all_across)) if all_across else 0.0,
        }
        
        return results


def print_distance_analysis(analysis: Dict[str, Any]) -> None:
    """Print formatted distance analysis."""
    print("=" * 70)
    print("DISTANCE ANALYSIS REPORT")
    print("=" * 70)
    
    summary = analysis['summary']
    print(f"\nOverall Summary:")
    print(f"  Exercises: {summary['n_exercises']}")
    print(f"  Sessions:  {summary['n_sessions']}")
    print(f"  Users:     {summary['n_users']}")
    print(f"  Avg within-user distance:  {summary['avg_within_user_distance']:.4f}")
    print(f"  Avg across-user distance:  {summary['avg_across_user_distance']:.4f}")
    
    for exercise_id, ex_data in analysis['by_exercise'].items():
        print(f"\n{'-' * 70}")
        print(f"Exercise: {exercise_id.upper()}")
        print(f"{'-' * 70}")
        
        cu = ex_data['cross_user']
        print(f"\nCross-User Analysis:")
        print(f"  Users analyzed: {cu['n_users']}")
        print(f"  Avg within-user distance: {cu['avg_within_user_distance']:.4f}")
        print(f"  Across-user distance:     {cu['across_user_distance']:.4f}")
        print(f"  Separability score:       {cu['separability_score']:.4f}")
        
        print(f"\nLabel Separability:")
        for key, metrics in ex_data['label_separability'].items():
            print(f"  {key:25s}: mean={metrics['mean']:.4f}, std={metrics['std']:.4f}")
    
    print("=" * 70)
