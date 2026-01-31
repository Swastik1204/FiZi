import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './contexts/AuthContext'
import { ThemeProvider, WebSocketProvider, PeripheralProvider } from './components/providers'
import { MainLayout } from './components/layout'
import ProtectedRoute from './components/ProtectedRoute'
import Login from './pages/Login'
import Register from './pages/Register'

// Import screens
import {
  DashboardScreen,
  LiveSessionScreen,
  SessionSummaryScreen,
  CapabilityProfileScreen,
  HistoryScreen,
  SettingsScreen,
} from './components/screens'

function App() {
  return (
    <Router>
      <AuthProvider>
        <ThemeProvider>
          <PeripheralProvider>
            <WebSocketProvider>
              <Routes>
                {/* Public routes */}
                <Route path="/" element={<Navigate to="/login" replace />} />
                <Route path="/login" element={<Login />} />
                <Route path="/register" element={<Register />} />
                
                {/* Protected routes with main layout */}
                <Route
                  element={
                    <ProtectedRoute>
                      <MainLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route path="/dashboard" element={<DashboardScreen />} />
                  <Route path="/session/live" element={<LiveSessionScreen />} />
                  <Route path="/session/:sessionId/summary" element={<SessionSummaryScreen />} />
                  <Route path="/profile" element={<CapabilityProfileScreen />} />
                  <Route path="/history" element={<HistoryScreen />} />
                  <Route path="/settings" element={<SettingsScreen />} />
                </Route>

                {/* Catch all - redirect to dashboard */}
                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </WebSocketProvider>
          </PeripheralProvider>
        </ThemeProvider>
      </AuthProvider>
    </Router>
  )
}

export default App
