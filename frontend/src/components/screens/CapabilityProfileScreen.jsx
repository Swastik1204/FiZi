import { useUserStore } from '../../stores';
import { Card, GlassCard, StatCard } from '../ui/Card';
import { Button } from '../ui/Button';
import { ProgressBar } from '../ui/Progress';
import { CapabilityRadar, CapabilityBar } from '../visualization';

/**
 * CapabilityProfileScreen - User's performance profile and baselines
 */
export default function CapabilityProfileScreen() {
  const { capabilities, baseline, sessionHistory } = useUserStore();

  // Calculate overall score
  const overallScore = Object.values(capabilities).reduce(
    (sum, cap) => sum + (cap.current || 0), 0
  ) / 6;

  // Calculate trend summary
  const trends = Object.values(capabilities).map(cap => cap.trend);
  const improvingCount = trends.filter(t => t === 'improving').length;
  const decliningCount = trends.filter(t => t === 'declining').length;

  // Capability descriptions
  const capabilityDescriptions = {
    mobility: 'Range of motion across all joints during exercises',
    control: 'Smoothness and stability of movement execution',
    power: 'Peak velocity and force generation during lifts',
    symmetry: 'Balance between left and right sides',
    endurance: 'Ability to maintain quality over extended sets',
    tempo: 'Consistency and rhythm of movement timing',
  };

  // Trend icons and colors
  const trendStyles = {
    improving: { icon: '↑', color: 'text-pulse-400', label: 'Improving' },
    stable: { icon: '→', color: 'text-carbon-400', label: 'Stable' },
    declining: { icon: '↓', color: 'text-fizi-400', label: 'Declining' },
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-display font-bold text-white">Capability Profile</h1>
          <p className="text-carbon-400">Your personalized performance baseline</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-carbon-500">
            Based on {baseline.repCount || 0} tracked reps
          </span>
          {baseline.lastUpdated && (
            <span className="text-xs text-carbon-600">
              Updated {new Date(baseline.lastUpdated).toLocaleDateString()}
            </span>
          )}
        </div>
      </div>

      {/* Summary Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Overall Score"
          value={Math.round(overallScore)}
          unit="/100"
          color="red"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </svg>
          }
        />
        <StatCard
          label="Improving"
          value={improvingCount}
          unit="/6"
          color="green"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
            </svg>
          }
        />
        <StatCard
          label="Sessions"
          value={sessionHistory.length}
          color="blue"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
          }
        />
        <StatCard
          label="Baseline Status"
          value={baseline.hasBaseline ? 'Active' : 'Building'}
          color={baseline.hasBaseline ? 'green' : 'yellow'}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
            </svg>
          }
        />
      </div>

      {/* Main Content */}
      <div className="grid grid-cols-12 gap-6">
        {/* Radar Chart */}
        <Card className="col-span-12 lg:col-span-5">
          <h3 className="text-lg font-semibold text-white mb-4">Capability Radar</h3>
          <div className="flex justify-center">
            <CapabilityRadar
              capabilities={capabilities}
              baseline={baseline.hasBaseline ? {
                mobility: baseline.centroid ? 70 : 0,
                control: baseline.centroid ? 65 : 0,
                power: baseline.centroid ? 75 : 0,
                symmetry: baseline.centroid ? 80 : 0,
                endurance: baseline.centroid ? 60 : 0,
                tempo: baseline.centroid ? 72 : 0,
              } : null}
              size={320}
              showBaseline={baseline.hasBaseline}
            />
          </div>
        </Card>

        {/* Detailed Breakdown */}
        <Card className="col-span-12 lg:col-span-7">
          <h3 className="text-lg font-semibold text-white mb-4">Detailed Breakdown</h3>
          <div className="space-y-5">
            {Object.entries(capabilities).map(([key, value]) => {
              const trend = trendStyles[value.trend] || trendStyles.stable;
              
              return (
                <div key={key}>
                  <div className="flex items-center justify-between mb-2">
                    <div>
                      <span className="text-white font-medium capitalize">{key}</span>
                      <p className="text-xs text-carbon-500">{capabilityDescriptions[key]}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`text-sm ${trend.color} flex items-center gap-1`}>
                        {trend.icon} {trend.label}
                      </span>
                      <span className="text-lg font-display font-bold text-white">
                        {Math.round(value.current || 0)}
                      </span>
                    </div>
                  </div>
                  <div className="relative">
                    <CapabilityBar
                      label=""
                      current={value.current || 0}
                      baseline={value.baseline || null}
                      showTrend={false}
                    />
                    {/* Percentile indicator */}
                    {value.percentile && (
                      <div 
                        className="absolute top-0 h-full w-0.5 bg-volt-500"
                        style={{ left: `${value.percentile}%` }}
                        title={`${value.percentile}th percentile`}
                      />
                    )}
                  </div>
                  {value.percentile && (
                    <p className="text-xs text-carbon-500 mt-1">
                      {value.percentile}th percentile vs. community
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </Card>

        {/* Baseline Info */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Baseline Status</h3>
          
          {baseline.hasBaseline ? (
            <div className="space-y-4">
              <div className="flex items-center gap-3 p-3 bg-pulse-500/10 rounded-lg border border-pulse-500/30">
                <div className="w-10 h-10 rounded-full bg-pulse-500/20 flex items-center justify-center">
                  <svg className="w-5 h-5 text-pulse-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <div>
                  <p className="font-medium text-white">Baseline Established</p>
                  <p className="text-sm text-carbon-400">Your personal baseline is active and tracking</p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="p-3 bg-carbon-900 rounded-lg">
                  <p className="text-sm text-carbon-500">Tracked Reps</p>
                  <p className="text-xl font-display font-bold text-white">{baseline.repCount}</p>
                </div>
                <div className="p-3 bg-carbon-900 rounded-lg">
                  <p className="text-sm text-carbon-500">Clusters</p>
                  <p className="text-xl font-display font-bold text-white">
                    {baseline.clusterInfo?.numClusters || 1}
                  </p>
                </div>
              </div>

              {baseline.clusterInfo && (
                <div>
                  <p className="text-sm text-carbon-500 mb-2">Cluster Quality</p>
                  <ProgressBar
                    value={(baseline.clusterInfo.silhouetteScore || 0) * 100}
                    color={baseline.clusterInfo.silhouetteScore > 0.5 ? 'green' : 'yellow'}
                    showLabel
                    label="Silhouette Score"
                  />
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center gap-3 p-3 bg-flare-500/10 rounded-lg border border-flare-500/30">
                <div className="w-10 h-10 rounded-full bg-flare-500/20 flex items-center justify-center">
                  <svg className="w-5 h-5 text-flare-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <div>
                  <p className="font-medium text-white">Building Baseline</p>
                  <p className="text-sm text-carbon-400">Complete more sessions to establish your baseline</p>
                </div>
              </div>

              <div className="p-3 bg-carbon-900 rounded-lg">
                <div className="flex justify-between mb-2">
                  <span className="text-sm text-carbon-500">Progress</span>
                  <span className="text-sm text-white">{baseline.repCount || 0} / 50 reps</span>
                </div>
                <ProgressBar
                  value={((baseline.repCount || 0) / 50) * 100}
                  color="yellow"
                />
              </div>

              <p className="text-sm text-carbon-500">
                Complete at least 50 quality reps across multiple sessions to establish your personal baseline.
              </p>
            </div>
          )}
        </Card>

        {/* Recent Performance Trend */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Performance Trend</h3>
          
          {sessionHistory.length > 0 ? (
            <div className="space-y-4">
              {/* Mini trend chart placeholder */}
              <div className="h-32 bg-carbon-900 rounded-lg flex items-center justify-center">
                <span className="text-carbon-500 text-sm">
                  Trend visualization coming soon
                </span>
              </div>

              {/* Recent sessions list */}
              <div className="space-y-2">
                <p className="text-sm text-carbon-500">Recent Sessions</p>
                {sessionHistory.slice(0, 3).map((session, i) => (
                  <div key={i} className="flex items-center justify-between p-2 bg-carbon-900 rounded-lg">
                    <div>
                      <p className="text-sm text-white">{session.exerciseType}</p>
                      <p className="text-xs text-carbon-500">
                        {new Date(session.date).toLocaleDateString()}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-medium text-white">
                        {session.totalReps} reps
                      </p>
                      <p className="text-xs text-carbon-500">
                        {session.averageQuality}% quality
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="h-48 flex flex-col items-center justify-center text-center">
              <svg className="w-12 h-12 text-carbon-700 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
              <p className="text-carbon-500">No sessions recorded yet</p>
              <Button variant="outline" size="sm" className="mt-3" onClick={() => window.location.href = '/session/live'}>
                Start First Session
              </Button>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
