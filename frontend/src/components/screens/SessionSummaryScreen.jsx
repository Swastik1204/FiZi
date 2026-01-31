import { useParams, useNavigate } from 'react-router-dom';
import { useUserStore, useSessionStore } from '../../stores';
import { Card, GlassCard, StatCard } from '../ui/Card';
import { Button } from '../ui/Button';
import { ProgressBar, ZoneIndicator } from '../ui/Progress';
import { 
  CapabilityRadar, 
  CapabilityBar,
  DistanceGraph, 
  FatigueCurve,
  EmbeddingScatter,
  MiniSkeleton 
} from '../visualization';

/**
 * SessionSummaryScreen - Post-workout analysis and insights
 */
export default function SessionSummaryScreen() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { sessionHistory, capabilities, baseline } = useUserStore();
  const { reps, embeddings, exerciseType, startTime } = useSessionStore();

  // Find session in history or use current session data
  const sessionData = sessionHistory.find(s => s.id === sessionId) || {
    id: sessionId,
    date: new Date(startTime || Date.now()).toISOString(),
    exerciseType: exerciseType || 'Unknown',
    duration: startTime ? Date.now() - startTime : 0,
    totalReps: reps.length,
    completedSets: 1,
    averageQuality: reps.length > 0 
      ? Math.round(reps.reduce((sum, r) => sum + (r.quality?.overall || 75), 0) / reps.length)
      : 0,
    driftAnalysis: {
      pattern: 'STABLE',
      confidence: 0.85,
      trendSlope: -0.02,
      changePoints: [],
      description: 'Consistent performance throughout the session.',
    },
    outlierCount: reps.filter(r => r.quality?.overall < 50).length,
    outlierIndices: reps.map((r, i) => r.quality?.overall < 50 ? i : null).filter(i => i !== null),
    insights: [
      { type: 'strength', title: 'Great Control', description: 'Your movement control was excellent throughout the session.' },
      { type: 'observation', title: 'Consistent Tempo', description: 'You maintained a steady rhythm across all reps.' },
      { type: 'weakness', title: 'Late-Set Fatigue', description: 'Consider adding more rest between sets to maintain quality.' },
    ],
    recommendations: [
      'Focus on hip mobility before your next session',
      'Try tempo variations to build more control',
      'Increase rest time if fatigue appears before rep 8',
    ],
  };

  // Prepare visualization data
  const distanceData = reps.map((rep, i) => ({
    repIndex: i + 1,
    distance: rep.quality ? (100 - rep.quality.overall) / 100 : 0.3,
    zone: rep.quality?.overall > 80 ? 'optimal' : rep.quality?.overall > 60 ? 'good' : rep.quality?.overall > 40 ? 'moderate' : 'deviation',
  }));

  const fatigueData = reps.map((rep, i) => ({
    repIndex: i + 1,
    fatigueValue: Math.min(1, 0.1 + (i / reps.length) * 0.6 + Math.random() * 0.1),
  }));

  const embeddingPoints = embeddings.map((emb, i) => ({
    x: Math.random() * 2 - 1 + (i / embeddings.length) * 0.5,
    y: Math.random() * 2 - 1,
    repIndex: i + 1,
    zone: distanceData[i]?.zone || 'moderate',
  }));

  // Drift pattern styling
  const driftPatternStyles = {
    STABLE: { color: 'text-pulse-400', bg: 'bg-pulse-500/20', icon: '→' },
    IMPROVING: { color: 'text-pulse-400', bg: 'bg-pulse-500/20', icon: '↗' },
    FATIGUING: { color: 'text-flare-400', bg: 'bg-flare-500/20', icon: '↘' },
    INCONSISTENT: { color: 'text-fizi-400', bg: 'bg-fizi-500/20', icon: '↔' },
    WARMUP: { color: 'text-volt-400', bg: 'bg-volt-500/20', icon: '↗' },
    BREAKDOWN: { color: 'text-fizi-400', bg: 'bg-fizi-500/20', icon: '↓' },
  };

  const driftStyle = driftPatternStyles[sessionData.driftAnalysis?.pattern] || driftPatternStyles.STABLE;

  // Format duration
  const formatDuration = (ms) => {
    const minutes = Math.floor(ms / 60000);
    const seconds = Math.floor((ms % 60000) / 1000);
    return `${minutes}m ${seconds}s`;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-display font-bold text-white">Session Summary</h1>
          <p className="text-carbon-400">
            {sessionData.exerciseType} • {new Date(sessionData.date).toLocaleDateString()}
          </p>
        </div>
        <Button variant="secondary" onClick={() => navigate('/dashboard')}>
          Back to Dashboard
        </Button>
      </div>

      {/* Quick Stats Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Total Reps"
          value={sessionData.totalReps}
          color="red"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          }
        />
        <StatCard
          label="Avg Quality"
          value={sessionData.averageQuality}
          unit="%"
          color="green"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
        <StatCard
          label="Duration"
          value={formatDuration(sessionData.duration)}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
        <StatCard
          label="Outliers"
          value={sessionData.outlierCount}
          color={sessionData.outlierCount > 2 ? 'yellow' : 'default'}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
          }
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-12 gap-6">
        {/* Drift Classification */}
        <Card className="col-span-12 md:col-span-4">
          <h3 className="text-lg font-semibold text-white mb-4">Session Pattern</h3>
          
          <div className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg ${driftStyle.bg} mb-4`}>
            <span className={`text-2xl ${driftStyle.color}`}>{driftStyle.icon}</span>
            <span className={`font-display font-bold text-lg ${driftStyle.color}`}>
              {sessionData.driftAnalysis?.pattern}
            </span>
          </div>

          <p className="text-carbon-400 text-sm mb-4">
            {sessionData.driftAnalysis?.description}
          </p>

          <div className="space-y-3">
            <div className="flex justify-between text-sm">
              <span className="text-carbon-500">Confidence</span>
              <span className="text-white">{Math.round((sessionData.driftAnalysis?.confidence || 0) * 100)}%</span>
            </div>
            <ProgressBar 
              value={(sessionData.driftAnalysis?.confidence || 0) * 100} 
              color="blue" 
            />
          </div>
        </Card>

        {/* Distance Graph */}
        <Card className="col-span-12 md:col-span-8">
          <h3 className="text-lg font-semibold text-white mb-4">Performance Trajectory</h3>
          <DistanceGraph
            data={distanceData}
            width={600}
            height={200}
            showZones
            showTrendLine
          />
        </Card>

        {/* Fatigue Curve */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Fatigue Progression</h3>
          <FatigueCurve
            data={fatigueData}
            width={400}
            height={180}
            warningThreshold={0.6}
            criticalThreshold={0.8}
          />
        </Card>

        {/* Embedding Visualization */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Embedding Space</h3>
          <EmbeddingScatter
            points={embeddingPoints}
            centroid={{ x: 0, y: 0 }}
            width={350}
            height={300}
          />
        </Card>

        {/* Capability Impact */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Session Capability Profile</h3>
          <CapabilityRadar
            capabilities={capabilities}
            baseline={baseline.hasBaseline ? baseline : null}
            size={280}
          />
        </Card>

        {/* Coaching Insights */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Coaching Insights</h3>
          <div className="space-y-3">
            {sessionData.insights?.map((insight, i) => {
              const typeStyles = {
                strength: { icon: '💪', bg: 'bg-pulse-500/10', border: 'border-pulse-500/30' },
                weakness: { icon: '⚠️', bg: 'bg-flare-500/10', border: 'border-flare-500/30' },
                observation: { icon: '👁️', bg: 'bg-volt-500/10', border: 'border-volt-500/30' },
                milestone: { icon: '🏆', bg: 'bg-fizi-500/10', border: 'border-fizi-500/30' },
              };
              const style = typeStyles[insight.type] || typeStyles.observation;

              return (
                <div key={i} className={`p-3 rounded-lg ${style.bg} border ${style.border}`}>
                  <div className="flex items-center gap-2 mb-1">
                    <span>{style.icon}</span>
                    <span className="font-medium text-white">{insight.title}</span>
                  </div>
                  <p className="text-sm text-carbon-400">{insight.description}</p>
                </div>
              );
            })}
          </div>
        </Card>

        {/* Recommendations */}
        <Card className="col-span-12">
          <h3 className="text-lg font-semibold text-white mb-4">Recommendations for Next Session</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {sessionData.recommendations?.map((rec, i) => (
              <GlassCard key={i} className="flex items-start gap-3">
                <div className="w-8 h-8 rounded-lg bg-fizi-500/20 flex items-center justify-center flex-shrink-0">
                  <span className="text-fizi-400 font-bold">{i + 1}</span>
                </div>
                <p className="text-sm text-carbon-300">{rec}</p>
              </GlassCard>
            ))}
          </div>
        </Card>
      </div>

      {/* Action Buttons */}
      <div className="flex justify-center gap-4 pt-4">
        <Button variant="secondary" onClick={() => navigate('/history')}>
          View All Sessions
        </Button>
        <Button variant="primary" onClick={() => navigate('/session/live')}>
          Start New Session
        </Button>
      </div>
    </div>
  );
}
