"""
Embedding Visualization
=======================
Visualize embedding clusters using PCA and UMAP.
"""

import numpy as np
from typing import List, Dict, Any, Optional, Tuple, Union, TYPE_CHECKING
from dataclasses import dataclass, field
from collections import defaultdict
import warnings

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from ml.motion_capture.performance_embedding import PerformanceEmbedding
from .test_sessions import TestSession, LabeledRep, RepLabel

# Type-only imports for type checking
if TYPE_CHECKING:
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from sklearn.decomposition import PCA
    from sklearn.manifold import TSNE
    from sklearn.preprocessing import StandardScaler

# Optional imports for visualization
plt: Any = None
Patch: Any = None
PCA: Any = None
TSNE: Any = None
StandardScaler: Any = None
umap: Any = None

try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt  # type: ignore
    from matplotlib.patches import Patch  # type: ignore
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    warnings.warn("matplotlib not installed. Visualization will be limited.")

try:
    from sklearn.decomposition import PCA  # type: ignore
    from sklearn.manifold import TSNE  # type: ignore
    from sklearn.preprocessing import StandardScaler  # type: ignore
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
    warnings.warn("sklearn not installed. PCA/t-SNE will not be available.")

try:
    import umap  # type: ignore
    HAS_UMAP = True
except ImportError:
    HAS_UMAP = False
    warnings.warn("umap-learn not installed. UMAP will not be available.")


# =============================================================================
# Data Structures
# =============================================================================

@dataclass
class ClusterAnalysis:
    """
    Results from cluster analysis.
    
    Attributes:
        reduced_embeddings: Dimensionality-reduced embeddings (Nx2 or Nx3)
        method: Reduction method used (PCA, UMAP, t-SNE)
        labels: Cluster labels or ground truth labels
        cluster_centers: Centers of each cluster
        variance_explained: Variance explained (for PCA)
        silhouette_score: Cluster quality metric
        metadata: Additional analysis data
    """
    reduced_embeddings: np.ndarray
    method: str
    labels: List[str]
    cluster_centers: Optional[Dict[str, np.ndarray]] = None
    variance_explained: Optional[float] = None
    silhouette_score: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


# =============================================================================
# Embedding Visualizer
# =============================================================================

class EmbeddingVisualizer:
    """
    Visualize performance embeddings using dimensionality reduction.
    
    Supports:
    - PCA (Principal Component Analysis)
    - UMAP (Uniform Manifold Approximation and Projection)
    - t-SNE (t-distributed Stochastic Neighbor Embedding)
    """
    
    # Color schemes
    LABEL_COLORS = {
        RepLabel.GOOD: '#2ecc71',      # Green
        RepLabel.ACCEPTABLE: '#f39c12', # Orange
        RepLabel.BAD: '#e74c3c',        # Red
    }
    
    USER_COLORS = [
        '#3498db', '#9b59b6', '#1abc9c', '#e74c3c', '#f39c12',
        '#2c3e50', '#16a085', '#c0392b', '#8e44ad', '#27ae60',
    ]
    
    def __init__(self, random_state: int = 42):
        """
        Initialize visualizer.
        
        Args:
            random_state: Random seed for reproducibility
        """
        self.random_state = random_state
        self._scaler = StandardScaler() if HAS_SKLEARN else None
    
    def extract_embedding_matrix(
        self, 
        sessions: List[TestSession]
    ) -> Tuple[np.ndarray, List[Dict[str, Any]]]:
        """
        Extract embedding matrix and metadata from sessions.
        
        Args:
            sessions: List of test sessions
            
        Returns:
            Tuple of (embedding matrix [N x D], metadata list)
        """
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
                    'confidence': rep.embedding.confidence,
                })
        
        return np.array(embeddings), metadata
    
    def reduce_pca(
        self, 
        embeddings: np.ndarray, 
        n_components: int = 2,
        scale: bool = True
    ) -> Tuple[np.ndarray, float]:
        """
        Reduce dimensionality using PCA.
        
        Args:
            embeddings: Embedding matrix [N x D]
            n_components: Target dimensions
            scale: Whether to standardize features
            
        Returns:
            Tuple of (reduced embeddings, variance explained)
        """
        if not HAS_SKLEARN:
            raise ImportError("sklearn required for PCA")
        
        X = embeddings.copy()
        
        if scale and self._scaler:
            X = self._scaler.fit_transform(X)
        
        pca = PCA(n_components=n_components, random_state=self.random_state)
        reduced = pca.fit_transform(X)
        
        variance_explained = float(np.sum(pca.explained_variance_ratio_))
        
        return reduced, variance_explained
    
    def reduce_umap(
        self, 
        embeddings: np.ndarray,
        n_components: int = 2,
        n_neighbors: int = 15,
        min_dist: float = 0.1,
        scale: bool = True
    ) -> np.ndarray:
        """
        Reduce dimensionality using UMAP.
        
        Args:
            embeddings: Embedding matrix [N x D]
            n_components: Target dimensions
            n_neighbors: UMAP neighbor parameter
            min_dist: UMAP minimum distance
            scale: Whether to standardize features
            
        Returns:
            Reduced embeddings
        """
        if not HAS_UMAP:
            raise ImportError("umap-learn required for UMAP reduction")
        
        X = embeddings.copy()
        
        if scale and self._scaler:
            X = self._scaler.fit_transform(X)
        
        reducer = umap.UMAP(
            n_components=n_components,
            n_neighbors=n_neighbors,
            min_dist=min_dist,
            random_state=self.random_state
        )
        
        return reducer.fit_transform(X)
    
    def reduce_tsne(
        self, 
        embeddings: np.ndarray,
        n_components: int = 2,
        perplexity: float = 30.0,
        scale: bool = True
    ) -> np.ndarray:
        """
        Reduce dimensionality using t-SNE.
        
        Args:
            embeddings: Embedding matrix [N x D]
            n_components: Target dimensions
            perplexity: t-SNE perplexity
            scale: Whether to standardize features
            
        Returns:
            Reduced embeddings
        """
        if not HAS_SKLEARN:
            raise ImportError("sklearn required for t-SNE")
        
        X = embeddings.copy()
        
        if scale and self._scaler:
            X = self._scaler.fit_transform(X)
        
        tsne = TSNE(
            n_components=n_components,
            perplexity=min(perplexity, len(X) - 1),
            random_state=self.random_state
        )
        
        return tsne.fit_transform(X)
    
    def analyze_clusters(
        self,
        sessions: List[TestSession],
        method: str = 'pca',
        n_components: int = 2,
        **kwargs
    ) -> ClusterAnalysis:
        """
        Perform cluster analysis on session embeddings.
        
        Args:
            sessions: List of test sessions
            method: Reduction method ('pca', 'umap', 'tsne')
            n_components: Target dimensions
            **kwargs: Additional method-specific parameters
            
        Returns:
            ClusterAnalysis results
        """
        # Extract embeddings
        embeddings, metadata = self.extract_embedding_matrix(sessions)
        
        # Reduce dimensions
        variance_explained = None
        
        if method == 'pca':
            reduced, variance_explained = self.reduce_pca(
                embeddings, n_components, **kwargs
            )
        elif method == 'umap':
            reduced = self.reduce_umap(embeddings, n_components, **kwargs)
        elif method == 'tsne':
            reduced = self.reduce_tsne(embeddings, n_components, **kwargs)
        else:
            raise ValueError(f"Unknown method: {method}")
        
        # Extract labels
        labels = [m['label'].value for m in metadata]
        
        # Compute cluster centers
        cluster_centers = {}
        for label in RepLabel:
            mask = [m['label'] == label for m in metadata]
            if any(mask):
                cluster_centers[label.value] = np.mean(reduced[mask], axis=0)
        
        # Compute silhouette score if sklearn available
        silhouette = None
        if HAS_SKLEARN and len(set(labels)) > 1:
            from sklearn.metrics import silhouette_score
            try:
                silhouette = float(silhouette_score(reduced, labels))
            except:
                pass
        
        return ClusterAnalysis(
            reduced_embeddings=reduced,
            method=method,
            labels=labels,
            cluster_centers=cluster_centers,
            variance_explained=variance_explained,
            silhouette_score=silhouette,
            metadata={'raw_metadata': metadata}
        )
    
    def plot_by_label(
        self,
        sessions: List[TestSession],
        method: str = 'pca',
        title: Optional[str] = None,
        figsize: Tuple[int, int] = (10, 8),
        save_path: Optional[str] = None,
        **kwargs
    ) -> Optional[ClusterAnalysis]:
        """
        Create scatter plot colored by quality label.
        
        Args:
            sessions: List of test sessions
            method: Reduction method
            title: Plot title
            figsize: Figure size
            save_path: Path to save figure
            **kwargs: Additional reduction parameters
            
        Returns:
            ClusterAnalysis results (or None if matplotlib unavailable)
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib required for plotting")
            return self.analyze_clusters(sessions, method, **kwargs)
        
        analysis = self.analyze_clusters(sessions, method, **kwargs)
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # Plot each label
        for label in RepLabel:
            mask = [l == label.value for l in analysis.labels]
            if any(mask):
                points = analysis.reduced_embeddings[mask]
                ax.scatter(
                    points[:, 0], points[:, 1],
                    c=self.LABEL_COLORS[label],
                    label=label.value.capitalize(),
                    alpha=0.6,
                    s=50
                )
        
        # Plot cluster centers
        if analysis.cluster_centers:
            for label_name, center in analysis.cluster_centers.items():
                ax.scatter(
                    center[0], center[1],
                    c='black', marker='x', s=200, linewidths=3,
                    label=f'{label_name} center' if label_name == list(analysis.cluster_centers.keys())[0] else None
                )
        
        ax.set_xlabel(f'{method.upper()} Component 1')
        ax.set_ylabel(f'{method.upper()} Component 2')
        
        if title:
            ax.set_title(title)
        else:
            subtitle = f"(Variance explained: {analysis.variance_explained:.1%})" if analysis.variance_explained else ""
            ax.set_title(f'Embedding Clusters by Quality Label - {method.upper()} {subtitle}')
        
        ax.legend()
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            plt.close()
        
        return analysis
    
    def plot_by_user(
        self,
        sessions: List[TestSession],
        method: str = 'pca',
        title: Optional[str] = None,
        figsize: Tuple[int, int] = (10, 8),
        save_path: Optional[str] = None,
        **kwargs
    ) -> Optional[ClusterAnalysis]:
        """
        Create scatter plot colored by user.
        
        Args:
            sessions: List of test sessions
            method: Reduction method
            title: Plot title
            figsize: Figure size
            save_path: Path to save figure
            **kwargs: Additional reduction parameters
            
        Returns:
            ClusterAnalysis results
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib required for plotting")
            return self.analyze_clusters(sessions, method, **kwargs)
        
        analysis = self.analyze_clusters(sessions, method, **kwargs)
        metadata = analysis.metadata['raw_metadata']
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # Get unique users
        users = list(set(m['user_id'] for m in metadata))
        user_colors = {user: self.USER_COLORS[i % len(self.USER_COLORS)] 
                      for i, user in enumerate(users)}
        
        # Plot each user
        for user in users:
            mask = [m['user_id'] == user for m in metadata]
            if any(mask):
                points = analysis.reduced_embeddings[mask]
                ax.scatter(
                    points[:, 0], points[:, 1],
                    c=user_colors[user],
                    label=user,
                    alpha=0.6,
                    s=50
                )
        
        ax.set_xlabel(f'{method.upper()} Component 1')
        ax.set_ylabel(f'{method.upper()} Component 2')
        
        if title:
            ax.set_title(title)
        else:
            ax.set_title(f'Embedding Clusters by User - {method.upper()}')
        
        ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            plt.close()
        
        return analysis
    
    def plot_session_trajectory(
        self,
        session: TestSession,
        method: str = 'pca',
        title: Optional[str] = None,
        figsize: Tuple[int, int] = (10, 8),
        save_path: Optional[str] = None,
        **kwargs
    ) -> Optional[ClusterAnalysis]:
        """
        Plot trajectory of reps within a single session.
        
        Shows how rep quality evolves over the session.
        
        Args:
            session: Single test session
            method: Reduction method
            title: Plot title
            figsize: Figure size
            save_path: Path to save figure
            
        Returns:
            ClusterAnalysis results
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib required for plotting")
            return None
        
        analysis = self.analyze_clusters([session], method, **kwargs)
        reduced = analysis.reduced_embeddings
        
        fig, ax = plt.subplots(figsize=figsize)
        
        # Plot points colored by label
        for i, rep in enumerate(session.labeled_reps):
            ax.scatter(
                reduced[i, 0], reduced[i, 1],
                c=self.LABEL_COLORS[rep.label],
                s=100,
                zorder=2
            )
            # Add rep number
            ax.annotate(
                str(i + 1),
                (reduced[i, 0], reduced[i, 1]),
                fontsize=8,
                ha='center', va='bottom',
                xytext=(0, 5), textcoords='offset points'
            )
        
        # Draw trajectory line
        ax.plot(
            reduced[:, 0], reduced[:, 1],
            'k--', alpha=0.3, linewidth=1,
            zorder=1
        )
        
        # Arrow showing direction
        if len(reduced) >= 2:
            ax.annotate(
                '', xy=reduced[-1], xytext=reduced[-2],
                arrowprops=dict(arrowstyle='->', color='gray', lw=1.5)
            )
        
        # Legend
        legend_elements = [
            Patch(facecolor=self.LABEL_COLORS[label], label=label.value.capitalize())
            for label in RepLabel
        ]
        ax.legend(handles=legend_elements)
        
        ax.set_xlabel(f'{method.upper()} Component 1')
        ax.set_ylabel(f'{method.upper()} Component 2')
        
        if title:
            ax.set_title(title)
        else:
            ax.set_title(f'Session Trajectory: {session.session_id[:8]}... ({session.user_id})')
        
        ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            plt.close()
        
        return analysis
    
    def plot_comparison_grid(
        self,
        sessions: List[TestSession],
        methods: List[str] = ['pca', 'umap'],
        figsize: Tuple[int, int] = (16, 6),
        save_path: Optional[str] = None
    ) -> Dict[str, ClusterAnalysis]:
        """
        Create grid comparing different reduction methods.
        
        Args:
            sessions: List of test sessions
            methods: List of methods to compare
            figsize: Figure size
            save_path: Path to save figure
            
        Returns:
            Dictionary of method -> ClusterAnalysis
        """
        if not HAS_MATPLOTLIB:
            warnings.warn("matplotlib required for plotting")
            return {}
        
        n_methods = len(methods)
        fig, axes = plt.subplots(1, n_methods, figsize=figsize)
        
        if n_methods == 1:
            axes = [axes]
        
        results = {}
        
        for ax, method in zip(axes, methods):
            try:
                analysis = self.analyze_clusters(sessions, method)
                results[method] = analysis
                
                # Plot by label
                for label in RepLabel:
                    mask = [l == label.value for l in analysis.labels]
                    if any(mask):
                        points = analysis.reduced_embeddings[mask]
                        ax.scatter(
                            points[:, 0], points[:, 1],
                            c=self.LABEL_COLORS[label],
                            label=label.value.capitalize(),
                            alpha=0.6,
                            s=50
                        )
                
                subtitle = ""
                if analysis.variance_explained:
                    subtitle = f"\n(Var: {analysis.variance_explained:.1%})"
                if analysis.silhouette_score:
                    subtitle += f" (Sil: {analysis.silhouette_score:.2f})"
                
                ax.set_title(f'{method.upper()}{subtitle}')
                ax.set_xlabel('Component 1')
                ax.set_ylabel('Component 2')
                ax.legend()
                ax.grid(True, alpha=0.3)
                
            except ImportError as e:
                ax.text(0.5, 0.5, f'{method} not available\n{str(e)}',
                       ha='center', va='center', transform=ax.transAxes)
                ax.set_title(method.upper())
        
        plt.suptitle('Embedding Visualization Comparison', fontsize=14)
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            plt.close()
        
        return results


def create_visualization_report(
    sessions: List[TestSession],
    output_dir: str,
    methods: List[str] = ['pca', 'umap']
) -> Dict[str, Any]:
    """
    Create comprehensive visualization report.
    
    Args:
        sessions: List of test sessions
        output_dir: Directory to save figures
        methods: Reduction methods to use
        
    Returns:
        Report dictionary with file paths and analysis results
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    visualizer = EmbeddingVisualizer()
    
    report = {
        'files': [],
        'analyses': {}
    }
    
    # 1. Overall by label
    for method in methods:
        try:
            path = str(output_path / f'clusters_by_label_{method}.png')
            analysis = visualizer.plot_by_label(
                sessions, method=method, save_path=path
            )
            if analysis:
                report['files'].append(path)
                report['analyses'][f'by_label_{method}'] = {
                    'method': method,
                    'variance_explained': analysis.variance_explained,
                    'silhouette_score': analysis.silhouette_score,
                }
        except Exception as e:
            report['analyses'][f'by_label_{method}'] = {'error': str(e)}
    
    # 2. By user
    for method in methods[:1]:  # Just PCA for user plot
        try:
            path = str(output_path / f'clusters_by_user_{method}.png')
            visualizer.plot_by_user(sessions, method=method, save_path=path)
            report['files'].append(path)
        except Exception as e:
            pass
    
    # 3. Comparison grid
    try:
        path = str(output_path / 'method_comparison.png')
        visualizer.plot_comparison_grid(sessions, methods=methods, save_path=path)
        report['files'].append(path)
    except Exception as e:
        pass
    
    # 4. Sample session trajectories
    if sessions:
        for i, session in enumerate(sessions[:3]):  # First 3 sessions
            try:
                path = str(output_path / f'trajectory_session_{i+1}.png')
                visualizer.plot_session_trajectory(session, save_path=path)
                report['files'].append(path)
            except Exception as e:
                pass
    
    return report
