# FIZI Persistence API Router
# FastAPI endpoints for session, reps, baselines, and drift analysis

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Awaitable, TypeVar, Union, cast
from datetime import datetime
from firebase_admin import firestore as admin_firestore
from google.cloud import firestore as gc_firestore
from ..auth import get_current_user_uid
import numpy as np
import base64
import inspect

router = APIRouter(prefix="/api/persistence", tags=["Persistence"])

T = TypeVar("T")


async def _resolve(value: Union[T, Awaitable[T]]) -> T:
    if inspect.isawaitable(value):
        return await cast(Awaitable[T], value)
    return cast(T, value)

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class BodyProportions(BaseModel):
    armSpanRatio: float = Field(ge=0.8, le=1.2)
    legLengthRatio: float = Field(ge=0.3, le=0.6)
    torsoLengthRatio: float = Field(ge=0.2, le=0.5)
    shoulderWidthRatio: float = Field(ge=0.1, le=0.4)
    hipWidthRatio: float = Field(ge=0.1, le=0.3)

class UserProfileUpdate(BaseModel):
    displayName: Optional[str] = None
    bodyProportions: Optional[BodyProportions] = None
    dominantSide: Optional[str] = Field(None, pattern="^(left|right|ambidextrous)$")
    experienceLevel: Optional[str] = Field(None, pattern="^(beginner|intermediate|advanced|elite)$")
    onboardingComplete: Optional[bool] = None

class SessionCreateRequest(BaseModel):
    exerciseId: str
    exerciseType: str = Field(default="strength", pattern="^(strength|mobility|cardio|compound)$")

class RepQuality(BaseModel):
    overall: float = Field(ge=0, le=100)
    rom: float = Field(ge=0, le=100)
    tempo: float = Field(ge=0, le=100)
    control: float = Field(ge=0, le=100)
    symmetry: float = Field(ge=0, le=100)

class PhaseData(BaseModel):
    phase: str
    duration: int
    quality: float

class DeviationHotspot(BaseModel):
    jointIndex: int
    jointName: str
    deviationType: str
    magnitude: float
    severity: str
    correctionText: str

class ValidationMarkers(BaseModel):
    continuityScore: float = Field(ge=0, le=1)
    physicsScore: float = Field(ge=0, le=1)
    temporalScore: float = Field(ge=0, le=1)
    isOutlier: bool = False
    flags: List[str] = []

class RepData(BaseModel):
    repIndex: int
    startTime: int  # ms timestamp
    endTime: int
    duration: int
    embedding: Optional[List[float]] = None  # 128-dim vector
    distanceToBaseline: float
    distanceToSessionMean: float = 0
    quality: RepQuality
    zone: str = Field(pattern="^(optimal|good|moderate|deviation|outlier)$")
    fatigueIndex: float = Field(ge=0, le=1)
    fatigueClassification: str
    phases: List[PhaseData] = []
    deviationHotspots: List[DeviationHotspot] = []
    cameraQuality: float = 100
    validationMarkers: Optional[ValidationMarkers] = None

class RepBatchRequest(BaseModel):
    sessionId: str
    reps: List[RepData]

class FatigueSample(BaseModel):
    rep: int
    fatigue: float
    classification: str

class FatigueCurve(BaseModel):
    samples: List[FatigueSample]
    peakFatigue: float
    fatigueSlope: float

class QualityDistribution(BaseModel):
    optimal: int = 0
    good: int = 0
    moderate: int = 0
    deviation: int = 0
    outlier: int = 0

class RepSummary(BaseModel):
    totalReps: int
    completedSets: int
    averageQuality: float
    qualityDistribution: QualityDistribution

class DriftAnalysis(BaseModel):
    pattern: str
    confidence: float
    trendSlope: float
    changePoints: List[int]
    description: str

class CoachingInsight(BaseModel):
    type: str
    title: str
    description: str
    metric: Optional[str] = None
    value: Optional[float] = None

class SessionEndRequest(BaseModel):
    sessionId: str
    duration: int
    completionReason: str = "user_ended"
    repSummary: RepSummary
    fatigueCurve: FatigueCurve
    driftAnalysis: Optional[DriftAnalysis] = None
    insights: List[CoachingInsight] = []
    recommendations: List[str] = []

class BaselineUpdateRequest(BaseModel):
    exerciseId: str
    centroid: List[float]  # 128-dim
    repCount: int
    clusterInfo: Optional[Dict[str, Any]] = None
    driftDirection: Optional[str] = None
    driftMagnitude: Optional[float] = None

class CapabilityDelta(BaseModel):
    mobility: Optional[float] = None
    control: Optional[float] = None
    power: Optional[float] = None
    symmetry: Optional[float] = None
    endurance: Optional[float] = None
    tempo: Optional[float] = None


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_db():
    """Get Firestore client"""
    return admin_firestore.client()

def compress_embedding(embedding: List[float]) -> Optional[str]:
    """Compress 128-dim embedding to base64"""
    if not embedding or len(embedding) != 128:
        return None
    float_array = np.array(embedding, dtype=np.float32)
    return base64.b64encode(float_array.tobytes()).decode('utf-8')

def decompress_embedding(base64_str: str) -> Optional[List[float]]:
    """Decompress base64 to 128-dim embedding"""
    if not base64_str:
        return None
    try:
        bytes_data = base64.b64decode(base64_str)
        float_array = np.frombuffer(bytes_data, dtype=np.float32)
        return float_array.tolist()
    except Exception as e:
        print(f"Error decompressing embedding: {e}")
        return None

async def validate_session_ownership(db, user_id: str, session_id: str):
    """Verify user owns the session"""
    session_ref = db.collection('users').document(user_id).collection('sessions').document(session_id)
    session = await _resolve(session_ref.get())
    if not session.exists:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_ref


# ============================================================================
# USER PROFILE ENDPOINTS
# ============================================================================

@router.get("/profile")
async def get_profile(user_id: str = Depends(get_current_user_uid)):
    """Get user profile"""
    db = get_db()
    user_ref = db.collection('users').document(user_id)
    user_doc = await _resolve(user_ref.get())
    
    if not user_doc.exists:
        raise HTTPException(status_code=404, detail="User profile not found")
    
    return {"profile": user_doc.to_dict()}

@router.patch("/profile")
async def update_profile(
    updates: UserProfileUpdate,
    user_id: str = Depends(get_current_user_uid)
):
    """Update user profile"""
    db = get_db()
    user_ref = db.collection('users').document(user_id)
    
    update_data = {k: v for k, v in updates.dict().items() if v is not None}
    if updates.bodyProportions:
        update_data['bodyProportions'] = updates.bodyProportions.dict()
    
    update_data['updatedAt'] = gc_firestore.SERVER_TIMESTAMP
    
    user_ref.update(update_data)
    
    return {"success": True, "message": "Profile updated"}


# ============================================================================
# SESSION ENDPOINTS
# ============================================================================

@router.post("/sessions/start")
async def start_session(
    request: SessionCreateRequest,
    user_id: str = Depends(get_current_user_uid)
):
    """Start a new workout session"""
    db = get_db()
    
    # Create session document
    sessions_ref = db.collection('users').document(user_id).collection('sessions')
    session_data = {
        'userId': user_id,
        'exerciseId': request.exerciseId,
        'exerciseType': request.exerciseType,
        'startedAt': gc_firestore.SERVER_TIMESTAMP,
        'endedAt': None,
        'status': 'active',
        'duration': 0,
        'completionReason': None,
        'repSummary': {
            'totalReps': 0,
            'completedSets': 0,
            'averageQuality': 0,
            'qualityDistribution': {
                'optimal': 0, 'good': 0, 'moderate': 0, 'deviation': 0, 'outlier': 0
            }
        },
        'cameraQuality': {
            'averageScore': 0,
            'worstScore': 100,
            'issueFrequency': {},
            'repositionCount': 0
        },
        'fatigueCurve': {
            'samples': [],
            'peakFatigue': 0,
            'fatigueSlope': 0
        },
        'safetyEvents': [],
        'driftAnalysis': None,
        'outlierAnalysis': {
            'count': 0,
            'indices': [],
            'suspicionScore': 0,
            'flags': []
        },
        'baselineImpact': None,
        'insights': [],
        'recommendations': [],
        'recoveryData': {
            'lastSyncedRepIndex': 0,
            'pendingReps': [],
            'crashRecovered': False
        }
    }
    
    # Add document and get reference
    doc_ref = sessions_ref.document()
    session_data['sessionId'] = doc_ref.id
    doc_ref.set(session_data)
    
    # Update user's last active
    db.collection('users').document(user_id).update({
        'lastActiveAt': gc_firestore.SERVER_TIMESTAMP
    })
    
    return {
        "sessionId": doc_ref.id,
        "status": "active",
        "message": "Session started"
    }

@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Get session details"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, session_id)
    session_doc = await _resolve(session_ref.get())
    
    return {"session": session_doc.to_dict()}

@router.post("/sessions/end")
async def end_session(
    request: SessionEndRequest,
    user_id: str = Depends(get_current_user_uid)
):
    """End a workout session"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, request.sessionId)
    
    # Update session with final data
    update_data = {
        'endedAt': gc_firestore.SERVER_TIMESTAMP,
        'status': 'completed',
        'completionReason': request.completionReason,
        'duration': request.duration,
        'repSummary': request.repSummary.dict(),
        'fatigueCurve': request.fatigueCurve.dict(),
        'insights': [i.dict() for i in request.insights],
        'recommendations': request.recommendations
    }
    
    if request.driftAnalysis:
        update_data['driftAnalysis'] = request.driftAnalysis.dict()
    
    session_ref.update(update_data)
    
    # Update streak
    await _update_streak(db, user_id)
    
    # Update personal records
    await _check_personal_records(db, user_id, request)
    
    return {"success": True, "message": "Session ended"}

@router.get("/sessions/recent")
async def get_recent_sessions(
    limit: int = 10,
    exercise_id: Optional[str] = None,
    user_id: str = Depends(get_current_user_uid)
):
    """Get recent sessions"""
    db = get_db()
    sessions_ref = db.collection('users').document(user_id).collection('sessions')
    
    query = sessions_ref.order_by('startedAt', direction=gc_firestore.Query.DESCENDING).limit(limit)
    
    if exercise_id:
        query = sessions_ref.where('exerciseId', '==', exercise_id).order_by('startedAt', direction=gc_firestore.Query.DESCENDING).limit(limit)
    
    docs = query.stream()
    sessions = [doc.to_dict() for doc in docs]
    
    return {"sessions": sessions, "count": len(sessions)}

@router.post("/sessions/{session_id}/abandon")
async def abandon_session(
    session_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Mark session as abandoned"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, session_id)
    
    session_ref.update({
        'endedAt': gc_firestore.SERVER_TIMESTAMP,
        'status': 'abandoned',
        'completionReason': 'user_abandoned'
    })
    
    return {"success": True, "message": "Session abandoned"}

@router.get("/sessions/recover")
async def check_recoverable_session(
    user_id: str = Depends(get_current_user_uid)
):
    """Check for active sessions that can be recovered"""
    db = get_db()
    sessions_ref = db.collection('users').document(user_id).collection('sessions')
    
    query = sessions_ref.where('status', '==', 'active').order_by('startedAt', direction=gc_firestore.Query.DESCENDING).limit(1)
    
    docs = list(query.stream())
    
    if not docs:
        return {"hasRecoverable": False, "session": None}
    
    session = docs[0].to_dict()
    
    # Check if too old (>24 hours)
    started_at = session.get('startedAt')
    if started_at:
        if hasattr(started_at, 'timestamp'):
            age_hours = (datetime.now().timestamp() - started_at.timestamp()) / 3600
            if age_hours > 24:
                # Auto-abandon old sessions
                docs[0].reference.update({
                    'status': 'abandoned',
                    'completionReason': 'timeout'
                })
                return {"hasRecoverable": False, "session": None}
    
    return {"hasRecoverable": True, "session": session}


# ============================================================================
# REP ENDPOINTS
# ============================================================================

@router.post("/reps/batch")
async def batch_write_reps(
    request: RepBatchRequest,
    user_id: str = Depends(get_current_user_uid)
):
    """Batch write reps to session"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, request.sessionId)
    
    reps_ref = session_ref.collection('reps')
    batch = db.batch()
    
    outlier_count = 0
    outlier_indices = []
    
    for rep in request.reps:
        rep_doc_ref = reps_ref.document()
        
        rep_data = {
            'repId': rep_doc_ref.id,
            'repIndex': rep.repIndex,
            'sessionId': request.sessionId,
            'startTime': datetime.fromtimestamp(rep.startTime / 1000),
            'endTime': datetime.fromtimestamp(rep.endTime / 1000),
            'duration': rep.duration,
            'embedding': compress_embedding(rep.embedding) if rep.embedding else None,
            'embeddingVersion': 1,
            'distanceToBaseline': rep.distanceToBaseline,
            'distanceToSessionMean': rep.distanceToSessionMean,
            'quality': rep.quality.dict(),
            'zone': rep.zone,
            'fatigueIndex': rep.fatigueIndex,
            'fatigueClassification': rep.fatigueClassification,
            'phases': [p.dict() for p in rep.phases],
            'deviationHotspots': [d.dict() for d in rep.deviationHotspots[:3]],
            'cameraQuality': rep.cameraQuality,
            'validationMarkers': rep.validationMarkers.dict() if rep.validationMarkers else {
                'continuityScore': 1,
                'physicsScore': 1,
                'temporalScore': 1,
                'isOutlier': False,
                'flags': []
            }
        }
        
        batch.set(rep_doc_ref, rep_data)
        
        # Track outliers
        if rep.validationMarkers and rep.validationMarkers.isOutlier:
            outlier_count += 1
            outlier_indices.append(rep.repIndex)
    
    # Commit batch
    batch.commit()
    
    # Update session recovery data
    if request.reps:
        last_rep_index = max(r.repIndex for r in request.reps)
        session_ref.update({
            'recoveryData.lastSyncedRepIndex': last_rep_index,
            'outlierAnalysis.count': gc_firestore.Increment(outlier_count),
            'outlierAnalysis.indices': gc_firestore.ArrayUnion(outlier_indices)
        })
    
    return {
        "success": True,
        "repsWritten": len(request.reps),
        "outlierCount": outlier_count
    }

@router.get("/sessions/{session_id}/reps")
async def get_session_reps(
    session_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Get all reps for a session"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, session_id)
    
    reps_ref = session_ref.collection('reps')
    query = reps_ref.order_by('repIndex')
    
    docs = query.stream()
    reps = []
    
    for doc in docs:
        rep_data = doc.to_dict()
        # Decompress embedding if present
        if rep_data.get('embedding'):
            rep_data['embedding'] = {'vector': decompress_embedding(rep_data['embedding'])}
        reps.append(rep_data)
    
    return {"reps": reps, "count": len(reps)}


# ============================================================================
# BASELINE ENDPOINTS
# ============================================================================

@router.get("/baselines/{exercise_id}")
async def get_baseline(
    exercise_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Get baseline for an exercise"""
    db = get_db()
    baseline_ref = db.collection('users').document(user_id).collection('baselines').document(exercise_id)
    baseline_doc = await _resolve(baseline_ref.get())
    
    if not baseline_doc.exists:
        return {"hasBaseline": False, "baseline": None}
    
    baseline = baseline_doc.to_dict()
    
    # Decompress centroid
    if baseline.get('centroid'):
        baseline['centroid'] = decompress_embedding(baseline['centroid'])
    
    # Decompress cluster centroids
    if baseline.get('clusterInfo', {}).get('clusterCentroids'):
        baseline['clusterInfo']['clusterCentroids'] = [
            decompress_embedding(c) for c in baseline['clusterInfo']['clusterCentroids']
        ]
    
    return {"hasBaseline": True, "baseline": baseline}

@router.post("/baselines/update")
async def update_baseline(
    request: BaselineUpdateRequest,
    user_id: str = Depends(get_current_user_uid)
):
    """Update baseline for an exercise"""
    db = get_db()
    baseline_ref = db.collection('users').document(user_id).collection('baselines').document(request.exerciseId)
    
    # Get existing to preserve history
    existing = baseline_ref.get()
    drift_history = []
    centroid_version = 0
    
    if existing.exists:
        data = existing.to_dict()
        drift_history = data.get('driftHistory', [])
        centroid_version = data.get('centroidVersion', 0)
    
    # Add drift entry
    if request.driftDirection or request.driftMagnitude:
        drift_history.append({
            'date': datetime.now().isoformat().split('T')[0],
            'direction': request.driftDirection or 'stable',
            'magnitude': request.driftMagnitude or 0,
            'trigger': 'session_complete'
        })
        drift_history = drift_history[-30:]  # Keep last 30
    
    # Prepare baseline data
    baseline_data = {
        'exerciseId': request.exerciseId,
        'hasBaseline': True,
        'updatedAt': gc_firestore.SERVER_TIMESTAMP,
        'repCount': request.repCount,
        'centroid': compress_embedding(request.centroid),
        'centroidVersion': centroid_version + 1,
        'autoUpdate': True,
        'updateThreshold': 0.15,
        'minRepsForUpdate': 20,
        'driftHistory': drift_history
    }
    
    if request.clusterInfo:
        cluster_info = request.clusterInfo.copy()
        if 'clusterCentroids' in cluster_info:
            cluster_info['clusterCentroids'] = [
                compress_embedding(c) for c in cluster_info['clusterCentroids']
            ]
        baseline_data['clusterInfo'] = cluster_info
    
    if not existing.exists:
        baseline_data['createdAt'] = gc_firestore.SERVER_TIMESTAMP
    
    baseline_ref.set(baseline_data, merge=True)
    
    return {"success": True, "centroidVersion": centroid_version + 1}


# ============================================================================
# CAPABILITY ENDPOINTS
# ============================================================================

@router.get("/capabilities")
async def get_capabilities(
    user_id: str = Depends(get_current_user_uid)
):
    """Get user capabilities"""
    db = get_db()
    cap_ref = db.collection('users').document(user_id).collection('capabilities').document('current')
    cap_doc = cap_ref.get()
    
    if not cap_doc.exists:
        return {"capabilities": None}
    
    return {"capabilities": cap_doc.to_dict()}

@router.post("/capabilities/update")
async def update_capabilities(
    deltas: CapabilityDelta,
    user_id: str = Depends(get_current_user_uid)
):
    """Update capability metrics"""
    db = get_db()
    cap_ref = db.collection('users').document(user_id).collection('capabilities').document('current')
    cap_doc = cap_ref.get()
    
    if not cap_doc.exists:
        raise HTTPException(status_code=404, detail="Capabilities not found")
    
    data = cap_doc.to_dict()
    today = datetime.now().isoformat().split('T')[0]
    
    updates = {
        'updatedAt': gc_firestore.SERVER_TIMESTAMP,
        'calculatedFromSessions': gc_firestore.Increment(1)
    }
    
    capabilities = ['mobility', 'control', 'power', 'symmetry', 'endurance', 'tempo']
    
    for cap in capabilities:
        delta_value = getattr(deltas, cap, None)
        if delta_value is not None:
            current = data.get(cap, {'current': 0, 'baseline': 0, 'trend': 'stable', 'percentile': 50, 'history': []})
            new_value = max(0, min(100, current['current'] + delta_value))
            
            history = current.get('history', [])
            
            # Add to history
            if not history or history[-1]['date'] != today:
                history.append({'date': today, 'value': new_value})
                if len(history) > 12:
                    history = history[-12:]
            else:
                history[-1]['value'] = new_value
            
            # Calculate trend
            trend = 'stable'
            if len(history) >= 3:
                recent = [h['value'] for h in history[-3:]]
                slope = (recent[2] - recent[0]) / 2
                if slope > 2:
                    trend = 'improving'
                elif slope < -2:
                    trend = 'declining'
            
            updates[cap] = {
                'current': new_value,
                'baseline': current.get('baseline', new_value),
                'trend': trend,
                'percentile': current.get('percentile', 50),
                'history': history
            }
    
    cap_ref.update(updates)
    
    return {"success": True, "message": "Capabilities updated"}


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@router.get("/analytics/drift/{session_id}")
async def analyze_session_drift(
    session_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Analyze drift patterns in a session"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, session_id)
    
    # Get reps
    reps_ref = session_ref.collection('reps')
    reps = [doc.to_dict() for doc in reps_ref.order_by('repIndex').stream()]
    
    if len(reps) < 5:
        return {"analysis": None, "message": "Insufficient data for drift analysis"}
    
    # Analyze drift
    distances = [r['distanceToBaseline'] for r in reps]
    fatigue_values = [r['fatigueIndex'] for r in reps]
    
    # Calculate trend
    slope = _calculate_slope(distances)
    
    # Detect change points (simplified)
    change_points = []
    window_size = 5
    for i in range(window_size, len(distances) - window_size):
        before_mean = np.mean(distances[i-window_size:i])
        after_mean = np.mean(distances[i:i+window_size])
        if abs(after_mean - before_mean) > 0.15:
            change_points.append(i)
    
    # Classify pattern
    fatigue_corr = np.corrcoef(distances, fatigue_values)[0, 1] if len(distances) > 2 else 0
    
    if abs(slope) < 0.005 and len(change_points) == 0:
        pattern = 'STABLE'
        description = 'Consistent form throughout session'
    elif slope < -0.01:
        pattern = 'IMPROVING'
        description = 'Form improved over the session'
    elif slope > 0.01 and fatigue_corr > 0.5:
        pattern = 'FATIGUING'
        description = f'Form degraded with fatigue after rep {change_points[0] if change_points else len(reps)//2}'
    elif len(change_points) > 2:
        pattern = 'INCONSISTENT'
        description = 'Variable form with multiple changes'
    elif distances[:5] and np.mean(distances[:5]) > np.mean(distances[5:15] if len(distances) > 15 else distances[5:]):
        pattern = 'WARMUP'
        description = 'Initial warmup phase detected'
    elif slope > 0.02 and max(distances[-5:]) > 0.5:
        pattern = 'BREAKDOWN'
        description = 'Significant form breakdown detected'
    else:
        pattern = 'STABLE'
        description = 'Generally consistent form'
    
    analysis = {
        'pattern': pattern,
        'confidence': min(0.95, 0.5 + len(reps) * 0.01),
        'trendSlope': round(slope, 4),
        'changePoints': change_points[:5],  # Limit to 5
        'description': description
    }
    
    # Update session with analysis
    session_ref.update({'driftAnalysis': analysis})
    
    return {"analysis": analysis}

@router.get("/analytics/suspicion/{session_id}")
async def analyze_session_suspicion(
    session_id: str,
    user_id: str = Depends(get_current_user_uid)
):
    """Analyze session for potential cheating/anomalies"""
    db = get_db()
    session_ref = await validate_session_ownership(db, user_id, session_id)
    
    # Get reps
    reps_ref = session_ref.collection('reps')
    reps = [doc.to_dict() for doc in reps_ref.order_by('repIndex').stream()]
    
    if len(reps) < 3:
        return {"suspicionScore": 0, "flags": [], "message": "Insufficient data"}
    
    flags = []
    suspicion_score = 0
    
    # 1. Check timing
    durations = [r['duration'] for r in reps]
    avg_duration = np.mean(durations)
    if avg_duration < 500:
        flags.append('impossibleTiming')
        suspicion_score += 0.4
    
    # 2. Check consistency
    qualities = [r['quality']['overall'] for r in reps]
    quality_std = np.std(qualities)
    if quality_std < 1 and len(reps) > 10:
        flags.append('perfectConsistency')
        suspicion_score += 0.3
    
    # 3. Check validation markers
    validation_issues = sum(1 for r in reps if r.get('validationMarkers', {}).get('isOutlier', False))
    if validation_issues > len(reps) * 0.3:
        flags.append('physicsViolation')
        suspicion_score += 0.25
    
    suspicion_score = min(1.0, suspicion_score)
    
    # Update session
    session_ref.update({
        'outlierAnalysis.suspicionScore': suspicion_score,
        'outlierAnalysis.flags': flags
    })
    
    return {
        "suspicionScore": suspicion_score,
        "flags": flags,
        "isValid": suspicion_score < 0.5
    }


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _calculate_slope(values):
    """Calculate linear regression slope"""
    if len(values) < 2:
        return 0
    n = len(values)
    x = list(range(n))
    sum_x = sum(x)
    sum_y = sum(values)
    sum_xy = sum(x[i] * values[i] for i in range(n))
    sum_x2 = sum(xi**2 for xi in x)
    
    denom = n * sum_x2 - sum_x**2
    if denom == 0:
        return 0
    return (n * sum_xy - sum_x * sum_y) / denom

async def _update_streak(db, user_id: str):
    """Update streak data after session"""
    streak_ref = db.collection('users').document(user_id).collection('streaks').document('current')
    streak_doc = streak_ref.get()
    
    if not streak_doc.exists:
        return
    
    data = streak_doc.to_dict()
    today = datetime.now().isoformat().split('T')[0]
    yesterday = (datetime.now().replace(hour=0, minute=0, second=0) - __import__('datetime').timedelta(days=1)).isoformat().split('T')[0]
    
    current_streak = data.get('currentStreak', {'days': 0, 'startDate': None, 'lastActiveDate': None})
    
    if current_streak['lastActiveDate'] == today:
        return  # Already active today
    
    if current_streak['lastActiveDate'] == yesterday:
        new_streak = {
            'days': current_streak['days'] + 1,
            'startDate': current_streak['startDate'],
            'lastActiveDate': today
        }
    else:
        new_streak = {
            'days': 1,
            'startDate': today,
            'lastActiveDate': today
        }
    
    longest_streak = data.get('longestStreak', {'days': 0})
    if new_streak['days'] > longest_streak['days']:
        longest_streak = {
            'days': new_streak['days'],
            'startDate': new_streak['startDate'],
            'endDate': today
        }
    
    streak_ref.update({
        'updatedAt': gc_firestore.SERVER_TIMESTAMP,
        'currentStreak': new_streak,
        'longestStreak': longest_streak
    })

async def _check_personal_records(db, user_id: str, session_data: SessionEndRequest):
    """Check and update personal records"""
    pr_ref = db.collection('users').document(user_id).collection('personalRecords').document('current')
    pr_doc = pr_ref.get()
    
    if not pr_doc.exists:
        return
    
    # Update global stats
    pr_ref.update({
        'updatedAt': gc_firestore.SERVER_TIMESTAMP,
        'global.totalSessions': gc_firestore.Increment(1),
        'global.totalReps': gc_firestore.Increment(session_data.repSummary.totalReps),
        'global.totalMinutes': gc_firestore.Increment(session_data.duration // 60)
    })
