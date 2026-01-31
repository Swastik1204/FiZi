import { Outlet } from 'react-router-dom';
import { useUIStore } from '../../stores';
import Sidebar from './Sidebar';
import ToastContainer from '../ui/ToastContainer';

/**
 * MainLayout - Primary application shell
 * Contains sidebar navigation and main content area
 */
export default function MainLayout() {
  const { sidebarCollapsed } = useUIStore();

  return (
    <div className="min-h-screen bg-carbon-950 bg-mesh-pattern">
      {/* Sidebar */}
      <Sidebar />

      {/* Main Content */}
      <main
        className={`
          min-h-screen transition-all duration-300
          ${sidebarCollapsed ? 'ml-16' : 'ml-64'}
        `}
      >
        <div className="p-6">
          <Outlet />
        </div>
      </main>

      {/* Toast Notifications */}
      <ToastContainer />
    </div>
  );
}
