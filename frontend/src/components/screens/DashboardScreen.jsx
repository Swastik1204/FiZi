import { useNavigate } from 'react-router-dom';
import { useUserStore, useSessionStore } from '../../stores';
import { useAuth } from '../../contexts/AuthContext';
import { Card, GlassCard, StatCard } from '../ui/Card';
import { Button } from '../ui/Button';
import { ProgressBar, CircularProgress } from '../ui/Progress';
import { CapabilityRadar, MiniDistanceGraph } from '../visualization';

/**
 * DashboardScreen - Main landing page after login
 */
export default function DashboardScreen() {
  const navigate = useNavigate();
  const { currentUser } = useAuth();
  const { capabilities, baseline, sessionHistory } = useUserStore();
  const { isActive } = useSessionStore();

  // Calculate stats
  const totalReps = sessionHistory.reduce((sum, s) => sum + (s.totalReps || 0), 0);
  const totalSessions = sessionHistory.length;
  const avgQuality = sessionHistory.length > 0
    ? Math.round(sessionHistory.reduce((sum, s) => sum + (s.averageQuality || 0), 0) / sessionHistory.length)
    : 0;

  // Get recent sessions
  const recentSessions = sessionHistory.slice(0, 5);

  // Greeting based on time
  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  };

  // Format relative time
  const getRelativeTime = (date) => {
    const now = new Date();
    const diff = now - new Date(date);
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    
    if (days === 0) return 'Today';
    if (days === 1) return 'Yesterday';
    if (days < 7) return `${days} days ago`;
    return new Date(date).toLocaleDateString();
  };

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-display font-bold text-white">
            {getGreeting()}, {currentUser?.displayName?.split(' ')[0] || 'Athlete'}
          </h1>
          <p className="text-carbon-400">Ready to train?</p>
        </div>
        <Button
          variant="primary"
          size="lg"
          onClick={() => navigate('/session/live')}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        >
          Start Workout
        </Button>
      </div>

      {/* Active Session Alert */}
      {isActive && (
        <GlassCard className="flex items-center justify-between bg-fizi-500/10 border-fizi-500/30">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-fizi-500/20 flex items-center justify-center animate-pulse">
              <span className="w-3 h-3 rounded-full bg-fizi-500" />
            </div>
            <div>
              <p className="font-medium text-white">Session in Progress</p>
              <p className="text-sm text-carbon-400">You have an active workout session</p>
            </div>
          </div>
          <Button variant="outline" onClick={() => navigate('/session/live')}>
            Return to Session
          </Button>
        </GlassCard>
      )}

      {/* Stats Overview */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Total Reps"
          value={totalReps}
          color="red"
          trend={totalReps > 100 ? 'up' : null}
          trendValue={totalReps > 100 ? '+' + (totalReps - 100) : ''}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          }
        />
        <StatCard
          label="Sessions"
          value={totalSessions}
          color="blue"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
          }
        />
        <StatCard
          label="Avg Quality"
          value={avgQuality}
          unit="%"
          color="green"
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
        <StatCard
          label="Baseline"
          value={baseline.hasBaseline ? 'Active' : 'Building'}
          color={baseline.hasBaseline ? 'green' : 'yellow'}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </svg>
          }
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-12 gap-6">
        {/* Capability Preview */}
        <Card className="col-span-12 md:col-span-6 lg:col-span-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Capability Profile</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate('/profile')}>
              View Details
            </Button>
          </div>
          <div className="flex justify-center">
            <CapabilityRadar capabilities={capabilities} size={260} showLabels />
          </div>
        </Card>

        {/* Recent Sessions */}
        <Card className="col-span-12 md:col-span-6 lg:col-span-7">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-white">Recent Sessions</h3>
            <Button variant="ghost" size="sm" onClick={() => navigate('/history')}>
              View All
            </Button>
          </div>
          
          {recentSessions.length > 0 ? (
            <div className="space-y-3">
              {recentSessions.map((session, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between p-3 bg-carbon-900/50 rounded-lg hover:bg-carbon-900 transition-colors cursor-pointer"
                  onClick={() => navigate(`/session/${session.id}/summary`)}
                >
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-fizi-500/20 flex items-center justify-center">
                      <svg className="w-5 h-5 text-fizi-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                      </svg>
                    </div>
                    <div>
                      <p className="font-medium text-white">{session.exerciseType}</p>
                      <p className="text-sm text-carbon-500">{getRelativeTime(session.date)}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="font-display font-bold text-white">{session.totalReps} reps</p>
                    <p className="text-sm text-carbon-500">{session.averageQuality}% quality</p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="h-48 flex flex-col items-center justify-center text-center">
              <svg className="w-12 h-12 text-carbon-700 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              <p className="text-carbon-500 mb-2">No sessions yet</p>
              <p className="text-sm text-carbon-600">Complete your first workout to see it here</p>
            </div>
          )}
        </Card>

        {/* Baseline Progress */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Baseline Progress</h3>
          
          <div className="flex items-center gap-6">
            <CircularProgress
              value={Math.min(100, (baseline.repCount / 50) * 100)}
              size={120}
              color={baseline.hasBaseline ? 'green' : 'yellow'}
              label={baseline.hasBaseline ? 'Complete' : 'Building'}
            />
            <div className="flex-1">
              <p className="text-sm text-carbon-400 mb-2">
                {baseline.hasBaseline
                  ? 'Your baseline is established and actively tracking your performance.'
                  : `Complete ${50 - (baseline.repCount || 0)} more quality reps to establish your baseline.`}
              </p>
              <ProgressBar
                value={Math.min(100, ((baseline.repCount || 0) / 50) * 100)}
                color={baseline.hasBaseline ? 'green' : 'yellow'}
                showLabel
                label="Progress to baseline"
              />
            </div>
          </div>
        </Card>

        {/* Quick Actions */}
        <Card className="col-span-12 md:col-span-6">
          <h3 className="text-lg font-semibold text-white mb-4">Quick Actions</h3>
          
          <div className="grid grid-cols-2 gap-3">
            <GlassCard
              className="cursor-pointer hover:bg-white/10 transition-colors"
              onClick={() => navigate('/session/live')}
            >
              <div className="w-10 h-10 rounded-lg bg-fizi-500/20 flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-fizi-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                </svg>
              </div>
              <p className="font-medium text-white">New Session</p>
              <p className="text-xs text-carbon-500">Start a workout</p>
            </GlassCard>

            <GlassCard
              className="cursor-pointer hover:bg-white/10 transition-colors"
              onClick={() => navigate('/profile')}
            >
              <div className="w-10 h-10 rounded-lg bg-volt-500/20 flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-volt-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                </svg>
              </div>
              <p className="font-medium text-white">View Profile</p>
              <p className="text-xs text-carbon-500">Check capabilities</p>
            </GlassCard>

            <GlassCard
              className="cursor-pointer hover:bg-white/10 transition-colors"
              onClick={() => navigate('/history')}
            >
              <div className="w-10 h-10 rounded-lg bg-pulse-500/20 flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-pulse-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <p className="font-medium text-white">History</p>
              <p className="text-xs text-carbon-500">Past sessions</p>
            </GlassCard>

            <GlassCard
              className="cursor-pointer hover:bg-white/10 transition-colors"
              onClick={() => navigate('/settings')}
            >
              <div className="w-10 h-10 rounded-lg bg-flare-500/20 flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-flare-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                </svg>
              </div>
              <p className="font-medium text-white">Settings</p>
              <p className="text-xs text-carbon-500">Preferences</p>
            </GlassCard>
          </div>
        </Card>
      </div>
    </div>
  );
}
