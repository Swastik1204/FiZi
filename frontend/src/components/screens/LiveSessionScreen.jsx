import { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { useSessionStore, useSettingsStore, useUIStore } from '../../stores';
import { usePeripherals } from '../providers/PeripheralProvider';
import { useWebSocket } from '../providers/WebSocketProvider';
import { Card, GlassCard, StatCard } from '../ui/Card';
import { Button, IconButton } from '../ui/Button';
import { FatigueMeter, ZoneIndicator, PhaseIndicator, CircularProgress } from '../ui/Progress';
import { SkeletonOverlay } from '../visualization';
import { ARCoachingLayer, CameraGuidance, useCoachingCalculations } from '../coaching';

/**
 * LiveSessionScreen - Main workout interface with real-time feedback and AR coaching
 */
export default function LiveSessionScreen() {
  const navigate = useNavigate();
  const videoRef = useRef(null);
  const containerRef = useRef(null);
  const [landmarks, setLandmarks] = useState([]);
  const [isCalibrating, setIsCalibrating] = useState(false);
  const [sessionMode, setSessionMode] = useState('setup'); // 'setup' | 'workout' | 'paused'
  const [canvasDimensions, setCanvasDimensions] = useState({ width: 640, height: 480 });
  
  const {
    isActive,
    sessionId,
    exerciseType,
    currentRep,
    currentSet,
    phase,
    liveMetrics,
    startSession,
    endSession,
    reps,
  } = useSessionStore();

  const {
    showSkeleton,
    showMetrics,
    showHints,
    audioFeedback,
    exercisePresets,
  } = useSettingsStore();

  const { addToast } = useUIStore();
  const { requestCameraAccess, stopCamera, getCameraStream, cameraActive } = usePeripherals();
  const { isConnected, sendPoseFrame } = useWebSocket();

  const [selectedExercise, setSelectedExercise] = useState(exercisePresets[0]?.id || 'squat');

  // Mock coaching state for AR layer (would come from WebSocket in production)
  const [coachingState, setCoachingState] = useState(null);
  
  // Mock camera quality (would come from ML analysis)
  const [cameraQuality, setCameraQuality] = useState({
    overallScore: 85,
    visibilityScore: 90,
    angleScore: 80,
    distanceScore: 85,
    lightingScore: 82,
    issues: [],
    repositionHint: null,
    isAcceptable: true,
  });

  // Calculate coaching data from live metrics
  const calculatedCoaching = useCoachingCalculations(
    liveMetrics,
    { hasBaseline: currentRep >= 3, referenceFrame: null },
    { landmarks }
  );

  // Use calculated coaching or mock state
  const activeCoaching = coachingState || calculatedCoaching;

  // Update canvas dimensions when video loads
  useEffect(() => {
    const updateDimensions = () => {
      if (containerRef.current) {
        setCanvasDimensions({
          width: containerRef.current.offsetWidth,
          height: containerRef.current.offsetHeight,
        });
      }
    };
    
    updateDimensions();
    window.addEventListener('resize', updateDimensions);
    return () => window.removeEventListener('resize', updateDimensions);
  }, []);

  // Start camera when component mounts
  useEffect(() => {
    const initCamera = async () => {
      try {
        const stream = await requestCameraAccess();
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      } catch (error) {
        addToast({
          type: 'error',
          title: 'Camera Error',
          message: 'Could not access camera. Please check permissions.',
        });
      }
    };

    initCamera();

    return () => {
      stopCamera();
    };
  }, [requestCameraAccess, stopCamera, addToast]);

  // Update video source when camera stream changes
  useEffect(() => {
    const stream = getCameraStream();
    if (videoRef.current && stream) {
      videoRef.current.srcObject = stream;
    }
  }, [getCameraStream, cameraActive]);

  // Handle session start
  const handleStartSession = useCallback(() => {
    const newSessionId = `session_${Date.now()}`;
    startSession(newSessionId, selectedExercise);
    setSessionMode('workout');
    
    addToast({
      type: 'success',
      title: 'Session Started',
      message: `Starting ${selectedExercise} workout. Get in position!`,
    });
  }, [startSession, selectedExercise, addToast]);

  // Handle session end
  const handleEndSession = useCallback(() => {
    endSession();
    setSessionMode('setup');
    
    // Navigate to summary
    if (sessionId) {
      navigate(`/session/${sessionId}/summary`);
    }
  }, [endSession, sessionId, navigate]);

  // Format time
  const formatTime = (ms) => {
    const seconds = Math.floor(ms / 1000);
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
  };

  const sessionDuration = isActive ? Date.now() - useSessionStore.getState().startTime : 0;

  return (
    <div className="h-[calc(100vh-3rem)] flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-2xl font-display font-bold text-white">
            {isActive ? 'Live Session' : 'Start Workout'}
          </h1>
          {isActive && (
            <p className="text-carbon-400 text-sm">
              {exerciseType} • Set {currentSet}
            </p>
          )}
        </div>
        
        <div className="flex items-center gap-3">
          {/* Connection status */}
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm ${
            isConnected ? 'bg-pulse-500/20 text-pulse-400' : 'bg-carbon-800 text-carbon-500'
          }`}>
            <span className={`w-2 h-2 rounded-full ${isConnected ? 'bg-pulse-400 animate-pulse' : 'bg-carbon-500'}`} />
            {isConnected ? 'Connected' : 'Offline'}
          </div>

          {/* Session timer */}
          {isActive && (
            <div className="px-4 py-2 bg-carbon-900 rounded-lg">
              <span className="font-mono text-lg text-white">{formatTime(sessionDuration)}</span>
            </div>
          )}
        </div>
      </div>

      {/* Main content */}
      <div className="flex-1 grid grid-cols-12 gap-4 min-h-0">
        {/* Camera View - Main area */}
        <div className="col-span-8 relative">
          <Card className="h-full relative overflow-hidden" padding="none">
            {/* Container for canvas dimensions */}
            <div ref={containerRef} className="relative w-full h-full">
              {/* Video feed */}
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="w-full h-full object-cover"
                style={{ transform: 'scaleX(-1)' }} // Mirror for natural feel
              />

              {/* Skeleton overlay */}
              {showSkeleton && cameraActive && (
                <SkeletonOverlay
                  landmarks={landmarks}
                  width={canvasDimensions.width}
                  height={canvasDimensions.height}
                  highlightedJoints={liveMetrics.postureHints.map(h => h.jointIndex)}
                />
              )}

              {/* AR Coaching Layer - Integrated coaching overlays */}
              {cameraActive && (
                <ARCoachingLayer
                  coachingState={activeCoaching}
                  currentLandmarks={landmarks}
                  canvasWidth={canvasDimensions.width}
                  canvasHeight={canvasDimensions.height}
                  mode={sessionMode}
                  showCameraQuality={true}
                  enableGhost={isActive && showHints}
                  enableVectors={isActive && showHints}
                  enableStress={isActive}
                />
              )}

              {/* Phase indicator overlay */}
              {isActive && (
                <div className="absolute top-4 left-4 z-60">
                  <PhaseIndicator phase={phase} />
                </div>
              )}

              {/* Rep counter overlay */}
              {isActive && (
                <div className="absolute top-4 right-4 z-60">
                  <GlassCard className="text-center min-w-[100px]">
                    <p className="text-xs text-carbon-400 uppercase tracking-wide">Reps</p>
                    <p className="text-4xl font-display font-bold text-white animate-rep-count">
                      {currentRep}
                    </p>
                  </GlassCard>
                </div>
              )}

              {/* Camera setup overlay (pre-session) */}
              {!isActive && cameraActive && (
                <div className="absolute bottom-4 left-4 right-4 z-60">
                  <CameraGuidance 
                    cameraQuality={cameraQuality} 
                    mode="compact"
                  />
                </div>
              )}
            </div>

            {/* Camera not active overlay */}
            {!cameraActive && (
              <div className="absolute inset-0 flex items-center justify-center bg-carbon-950/80">
                <div className="text-center">
                  <svg className="w-16 h-16 mx-auto text-carbon-600 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
                  </svg>
                  <p className="text-carbon-400">Camera not available</p>
                  <Button
                    variant="outline"
                    className="mt-4"
                    onClick={() => requestCameraAccess()}
                  >
                    Enable Camera
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>

        {/* Metrics Panel - Right side */}
        <div className="col-span-4 flex flex-col gap-4 min-h-0 overflow-y-auto">
          {/* Session controls */}
          {!isActive ? (
            <Card>
              <h3 className="text-lg font-semibold text-white mb-4">Start Session</h3>
              
              {/* Exercise selection */}
              <div className="mb-4">
                <label className="block text-sm text-carbon-400 mb-2">Exercise</label>
                <select
                  value={selectedExercise}
                  onChange={(e) => setSelectedExercise(e.target.value)}
                  className="w-full bg-carbon-800 border border-carbon-700 rounded-lg px-3 py-2 text-white focus:border-fizi-500 focus:outline-none"
                >
                  {exercisePresets.map((preset) => (
                    <option key={preset.id} value={preset.id}>
                      {preset.name}
                    </option>
                  ))}
                </select>
              </div>

              <Button
                variant="primary"
                size="lg"
                fullWidth
                onClick={handleStartSession}
                disabled={!cameraActive}
                icon={
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                  </svg>
                }
              >
                Start Workout
              </Button>
            </Card>
          ) : (
            <>
              {/* Zone indicator */}
              <Card>
                <div className="flex items-center justify-between mb-3">
                  <span className="text-sm text-carbon-400">Performance Zone</span>
                  <ZoneIndicator zone={liveMetrics.zone} />
                </div>
                <CircularProgress
                  value={100 - liveMetrics.distanceToBaseline * 100}
                  max={100}
                  size={100}
                  color={liveMetrics.zone === 'optimal' || liveMetrics.zone === 'good' ? 'green' : liveMetrics.zone === 'outlier' ? 'red' : 'yellow'}
                  label="Quality"
                />
              </Card>

              {/* Fatigue meter */}
              <Card>
                <FatigueMeter value={liveMetrics.fatigueIndex} showLabel />
              </Card>

              {/* Quick stats */}
              {showMetrics && (
                <div className="grid grid-cols-2 gap-3">
                  <StatCard
                    label="Distance"
                    value={liveMetrics.distanceToBaseline.toFixed(2)}
                    color={liveMetrics.zone === 'optimal' ? 'green' : liveMetrics.zone === 'outlier' ? 'red' : 'default'}
                  />
                  <StatCard
                    label="Avg Quality"
                    value={reps.length > 0 ? Math.round(reps.reduce((sum, r) => sum + (r.quality?.overall || 0), 0) / reps.length) : 0}
                    unit="%"
                  />
                </div>
              )}

              {/* End session button */}
              <Button
                variant="danger"
                size="lg"
                fullWidth
                onClick={handleEndSession}
                icon={
                  <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 10a1 1 0 011-1h4a1 1 0 011 1v4a1 1 0 01-1 1h-4a1 1 0 01-1-1v-4z" />
                  </svg>
                }
              >
                End Session
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
