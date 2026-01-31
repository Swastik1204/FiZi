import { useState } from 'react';
import { Link } from 'react-router-dom';
import { GlassCard, StatCard } from '../ui';

// Mock data for session history
const mockSessions = [
  {
    id: 'session-001',
    date: '2024-01-15T10:30:00Z',
    exerciseType: 'squat',
    duration: 1847,
    totalReps: 45,
    avgScore: 0.82,
    improvement: 0.05,
    highlights: ['Best ROM achieved', 'Consistent tempo'],
  },
  {
    id: 'session-002',
    date: '2024-01-14T09:15:00Z',
    exerciseType: 'deadlift',
    duration: 2156,
    totalReps: 38,
    avgScore: 0.78,
    improvement: 0.03,
    highlights: ['Improved hip hinge'],
  },
  {
    id: 'session-003',
    date: '2024-01-12T16:45:00Z',
    exerciseType: 'bench_press',
    duration: 1523,
    totalReps: 52,
    avgScore: 0.85,
    improvement: -0.02,
    highlights: ['Strong lockout'],
  },
  {
    id: 'session-004',
    date: '2024-01-10T11:00:00Z',
    exerciseType: 'squat',
    duration: 1690,
    totalReps: 40,
    avgScore: 0.77,
    improvement: 0.08,
    highlights: ['Depth improved', 'Better knee tracking'],
  },
  {
    id: 'session-005',
    date: '2024-01-08T14:20:00Z',
    exerciseType: 'overhead_press',
    duration: 1234,
    totalReps: 35,
    avgScore: 0.72,
    improvement: 0.04,
    highlights: ['Core stability improved'],
  },
];

const exerciseLabels = {
  squat: 'Squat',
  deadlift: 'Deadlift',
  bench_press: 'Bench Press',
  overhead_press: 'Overhead Press',
  row: 'Row',
  lunge: 'Lunge',
};

const exerciseColors = {
  squat: 'bg-fizi-500',
  deadlift: 'bg-volt-500',
  bench_press: 'bg-pulse-500',
  overhead_press: 'bg-flare-500',
  row: 'bg-purple-500',
  lunge: 'bg-cyan-500',
};

function formatDuration(seconds) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function formatDate(dateString) {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now - date) / (1000 * 60 * 60 * 24));
  
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function SessionCard({ session }) {
  const scoreColor = session.avgScore >= 0.8 ? 'text-pulse-400' : 
                     session.avgScore >= 0.6 ? 'text-flare-400' : 'text-fizi-400';
  
  return (
    <Link to={`/session/${session.id}/summary`}>
      <GlassCard className="p-4 hover:border-fizi-500/50 transition-all cursor-pointer group">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 rounded-lg ${exerciseColors[session.exerciseType]} flex items-center justify-center`}>
              <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                  d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
            </div>
            <div>
              <h3 className="font-semibold text-white group-hover:text-fizi-400 transition-colors">
                {exerciseLabels[session.exerciseType] || session.exerciseType}
              </h3>
              <p className="text-sm text-carbon-400">{formatDate(session.date)}</p>
            </div>
          </div>
          
          <div className="text-right">
            <p className={`text-xl font-bold ${scoreColor}`}>
              {Math.round(session.avgScore * 100)}%
            </p>
            <p className={`text-xs ${session.improvement >= 0 ? 'text-pulse-400' : 'text-fizi-400'}`}>
              {session.improvement >= 0 ? '+' : ''}{Math.round(session.improvement * 100)}%
            </p>
          </div>
        </div>
        
        <div className="flex items-center gap-4 text-sm text-carbon-400">
          <span className="flex items-center gap-1">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            {formatDuration(session.duration)}
          </span>
          <span className="flex items-center gap-1">
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            {session.totalReps} reps
          </span>
        </div>
        
        {session.highlights.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {session.highlights.slice(0, 2).map((highlight, i) => (
              <span key={i} className="text-xs px-2 py-1 bg-carbon-800 rounded-full text-carbon-300">
                {highlight}
              </span>
            ))}
          </div>
        )}
      </GlassCard>
    </Link>
  );
}

export default function HistoryScreen() {
  const [filter, setFilter] = useState('all');
  const [timeRange, setTimeRange] = useState('week');
  
  const filteredSessions = filter === 'all' 
    ? mockSessions 
    : mockSessions.filter(s => s.exerciseType === filter);
  
  // Calculate stats
  const totalSessions = mockSessions.length;
  const totalReps = mockSessions.reduce((sum, s) => sum + s.totalReps, 0);
  const avgScore = mockSessions.reduce((sum, s) => sum + s.avgScore, 0) / totalSessions;
  const totalTime = mockSessions.reduce((sum, s) => sum + s.duration, 0);
  
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-display font-bold text-white">Session History</h1>
          <p className="text-carbon-400 mt-1">Review your past workouts and track progress</p>
        </div>
        
        <div className="flex items-center gap-2">
          <select
            value={timeRange}
            onChange={(e) => setTimeRange(e.target.value)}
            className="px-3 py-2 bg-carbon-800 border border-carbon-700 rounded-lg text-sm text-white focus:outline-none focus:border-fizi-500"
          >
            <option value="week">This Week</option>
            <option value="month">This Month</option>
            <option value="year">This Year</option>
            <option value="all">All Time</option>
          </select>
        </div>
      </div>
      
      {/* Stats Overview */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          label="Total Sessions"
          value={totalSessions}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
            </svg>
          }
        />
        <StatCard
          label="Total Reps"
          value={totalReps}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
          }
        />
        <StatCard
          label="Avg Score"
          value={`${Math.round(avgScore * 100)}%`}
          trend={5}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
            </svg>
          }
        />
        <StatCard
          label="Total Time"
          value={`${Math.round(totalTime / 60)}m`}
          icon={
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          }
        />
      </div>
      
      {/* Filter Tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-2">
        <button
          onClick={() => setFilter('all')}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
            filter === 'all'
              ? 'bg-fizi-500 text-white'
              : 'bg-carbon-800 text-carbon-400 hover:text-white'
          }`}
        >
          All Exercises
        </button>
        {Object.entries(exerciseLabels).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setFilter(key)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap ${
              filter === key
                ? 'bg-fizi-500 text-white'
                : 'bg-carbon-800 text-carbon-400 hover:text-white'
            }`}
          >
            {label}
          </button>
        ))}
      </div>
      
      {/* Session List */}
      <div className="space-y-3">
        {filteredSessions.length > 0 ? (
          filteredSessions.map((session) => (
            <SessionCard key={session.id} session={session} />
          ))
        ) : (
          <GlassCard className="p-12 text-center">
            <svg className="w-16 h-16 mx-auto text-carbon-600 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} 
                d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
            </svg>
            <h3 className="text-lg font-semibold text-carbon-300 mb-2">No sessions found</h3>
            <p className="text-carbon-500">Start a new workout to see your history here</p>
          </GlassCard>
        )}
      </div>
      
      {/* Load More */}
      {filteredSessions.length > 0 && (
        <div className="text-center">
          <button className="px-6 py-2 text-sm text-carbon-400 hover:text-white transition-colors">
            Load more sessions
          </button>
        </div>
      )}
    </div>
  );
}
