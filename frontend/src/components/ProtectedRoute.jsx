import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'

const ProtectedRoute = ({ children }) => {
  const { user, loading } = useAuth()

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-carbon-950">
        <div className="flex flex-col items-center gap-4">
          {/* FIZI Loading spinner */}
          <div className="relative">
            <div className="w-16 h-16 border-4 border-carbon-800 rounded-full" />
            <div className="absolute inset-0 w-16 h-16 border-4 border-fizi-500 border-t-transparent rounded-full animate-spin" />
          </div>
          <p className="text-carbon-400 text-sm">Loading FIZI...</p>
        </div>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  // If children provided, render them; otherwise render Outlet for nested routes
  return children || <Outlet />
}

export default ProtectedRoute
