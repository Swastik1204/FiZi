import { NavLink, useLocation } from 'react-router-dom';
import { useUIStore, useSessionStore, usePeripheralStore } from '../../stores';
import { useAuth } from '../../contexts/AuthContext';

// Icons (using simple SVG for now, can be replaced with icon library)
const Icons = {
  Dashboard: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
    </svg>
  ),
  Play: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
  Profile: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
    </svg>
  ),
  History: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
  Settings: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
    </svg>
  ),
  Logout: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
    </svg>
  ),
  Menu: () => (
    <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
    </svg>
  ),
  ChevronLeft: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
    </svg>
  ),
  ChevronRight: () => (
    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
    </svg>
  ),
  Camera: () => (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
    </svg>
  ),
  Wifi: () => (
    <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.111 16.404a5.5 5.5 0 017.778 0M12 20h.01m-7.08-7.071c3.904-3.905 10.236-3.905 14.141 0M1.394 9.393c5.857-5.857 15.355-5.857 21.213 0" />
    </svg>
  ),
};

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: Icons.Dashboard },
  { to: '/session/live', label: 'Start Workout', icon: Icons.Play },
  { to: '/profile', label: 'Capability Profile', icon: Icons.Profile },
  { to: '/history', label: 'Session History', icon: Icons.History },
  { to: '/settings', label: 'Settings', icon: Icons.Settings },
];

export default function Sidebar() {
  const location = useLocation();
  const { logout } = useAuth();
  const { sidebarCollapsed, collapseSidebar, expandSidebar } = useUIStore();
  const { isActive: sessionActive, wsConnected } = useSessionStore();
  const { cameraActive, devices } = usePeripheralStore();

  const handleLogout = async () => {
    try {
      await logout();
    } catch (error) {
      console.error('Logout failed:', error);
    }
  };

  return (
    <aside
      className={`
        fixed left-0 top-0 h-full z-30
        bg-carbon-950 border-r border-carbon-800
        flex flex-col
        transition-all duration-300 ease-in-out
        ${sidebarCollapsed ? 'w-16' : 'w-64'}
      `}
    >
      {/* Logo Section */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-carbon-800">
        {!sidebarCollapsed && (
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-gradient-to-br from-fizi-500 to-fizi-700 rounded-lg flex items-center justify-center shadow-glow-red">
              <span className="text-white font-display font-bold text-lg">F</span>
            </div>
            <span className="font-display font-bold text-xl text-white tracking-wide">
              FIZI
            </span>
          </div>
        )}
        <button
          onClick={() => (sidebarCollapsed ? expandSidebar() : collapseSidebar())}
          className="p-2 rounded-lg hover:bg-carbon-800 transition-colors"
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {sidebarCollapsed ? <Icons.ChevronRight /> : <Icons.ChevronLeft />}
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-4 overflow-y-auto">
        <ul className="space-y-1 px-2">
          {navItems.map(({ to, label, icon: Icon }) => {
            const isActive = location.pathname === to || 
              (to === '/session/live' && location.pathname.startsWith('/session'));
            
            return (
              <li key={to}>
                <NavLink
                  to={to}
                  className={`
                    flex items-center gap-3 px-3 py-2.5 rounded-lg
                    transition-all duration-200
                    ${isActive
                      ? 'bg-fizi-500/20 text-fizi-400 shadow-inner-glow'
                      : 'text-carbon-300 hover:bg-carbon-800 hover:text-white'
                    }
                  `}
                >
                  <Icon />
                  {!sidebarCollapsed && (
                    <span className="font-medium">{label}</span>
                  )}
                  {to === '/session/live' && sessionActive && !sidebarCollapsed && (
                    <span className="ml-auto w-2 h-2 bg-pulse-500 rounded-full animate-pulse" />
                  )}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* Device Status */}
      <div className="px-2 py-3 border-t border-carbon-800">
        <div className={`flex ${sidebarCollapsed ? 'flex-col items-center gap-2' : 'items-center gap-3'} px-3`}>
          {/* Camera indicator */}
          <div
            className={`
              flex items-center justify-center w-8 h-8 rounded-lg
              ${cameraActive ? 'bg-pulse-500/20 text-pulse-400' : 'bg-carbon-800 text-carbon-500'}
            `}
            title={cameraActive ? 'Camera active' : 'Camera inactive'}
          >
            <Icons.Camera />
          </div>
          
          {/* WebSocket indicator */}
          <div
            className={`
              flex items-center justify-center w-8 h-8 rounded-lg
              ${wsConnected ? 'bg-volt-500/20 text-volt-400' : 'bg-carbon-800 text-carbon-500'}
            `}
            title={wsConnected ? 'Connected' : 'Disconnected'}
          >
            <Icons.Wifi />
          </div>

          {!sidebarCollapsed && (
            <span className="text-xs text-carbon-500">
              {devices.length} device{devices.length !== 1 ? 's' : ''}
            </span>
          )}
        </div>
      </div>

      {/* Logout Button */}
      <div className="p-2 border-t border-carbon-800">
        <button
          onClick={handleLogout}
          className={`
            w-full flex items-center gap-3 px-3 py-2.5 rounded-lg
            text-carbon-400 hover:bg-fizi-500/10 hover:text-fizi-400
            transition-all duration-200
            ${sidebarCollapsed ? 'justify-center' : ''}
          `}
        >
          <Icons.Logout />
          {!sidebarCollapsed && <span className="font-medium">Logout</span>}
        </button>
      </div>
    </aside>
  );
}
