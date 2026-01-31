import { createContext, useContext, useEffect, useRef, useCallback } from 'react';
import { useSessionStore } from '../../stores';

const WebSocketContext = createContext(null);

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';

/**
 * WebSocketProvider - Manages real-time connection to ML backend
 * Handles pose data streaming, rep detection, and live metrics
 */
export function WebSocketProvider({ children }) {
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = 5;

  const {
    isActive,
    sessionId,
    setWsConnected,
    updateLiveMetrics,
    setPhase,
    incrementRep,
    addRep,
    addEmbedding,
  } = useSessionStore();

  // Message handler
  const handleMessage = useCallback((event) => {
    try {
      const message = JSON.parse(event.data);
      const { type, payload } = message;

      switch (type) {
        case 'METRICS_UPDATE':
          updateLiveMetrics(payload.metrics);
          break;

        case 'PHASE_CHANGE':
          setPhase(payload.newPhase);
          break;

        case 'REP_DETECTED':
          incrementRep();
          addRep(payload.rep);
          if (payload.rep.embedding) {
            addEmbedding(payload.rep.embedding);
          }
          break;

        case 'POSTURE_ALERT':
          updateLiveMetrics({ postureHints: payload.hints });
          break;

        case 'BASELINE_UPDATE':
          // Handle baseline updates via user store
          break;

        case 'ERROR':
          console.error('WebSocket error from server:', payload);
          break;

        default:
          console.log('Unknown message type:', type);
      }
    } catch (error) {
      console.error('Failed to parse WebSocket message:', error);
    }
  }, [updateLiveMetrics, setPhase, incrementRep, addRep, addEmbedding]);

  // Connect to WebSocket
  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    const url = sessionId ? `${WS_URL}/session/${sessionId}` : WS_URL;
    
    try {
      wsRef.current = new WebSocket(url);

      wsRef.current.onopen = () => {
        console.log('WebSocket connected');
        setWsConnected(true);
        reconnectAttempts.current = 0;
      };

      wsRef.current.onmessage = handleMessage;

      wsRef.current.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setWsConnected(false);

        // Attempt reconnection if session is active
        if (isActive && reconnectAttempts.current < maxReconnectAttempts) {
          reconnectAttempts.current += 1;
          const delay = Math.min(1000 * Math.pow(2, reconnectAttempts.current), 30000);
          console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttempts.current})`);
          reconnectTimeoutRef.current = setTimeout(connect, delay);
        }
      };

      wsRef.current.onerror = (error) => {
        console.error('WebSocket error:', error);
      };
    } catch (error) {
      console.error('Failed to create WebSocket:', error);
    }
  }, [sessionId, isActive, handleMessage, setWsConnected]);

  // Disconnect from WebSocket
  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }
    
    if (wsRef.current) {
      wsRef.current.close(1000, 'Session ended');
      wsRef.current = null;
    }
    
    setWsConnected(false);
    reconnectAttempts.current = 0;
  }, [setWsConnected]);

  // Send message through WebSocket
  const send = useCallback((type, payload) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type,
        payload,
        timestamp: Date.now(),
        sessionId,
      }));
      return true;
    }
    console.warn('WebSocket not connected, message not sent');
    return false;
  }, [sessionId]);

  // Send pose frame data
  const sendPoseFrame = useCallback((landmarks, frameIndex) => {
    return send('POSE_FRAME', {
      landmarks,
      frameIndex,
      timestamp: Date.now(),
    });
  }, [send]);

  // Connect when session starts
  useEffect(() => {
    if (isActive && sessionId) {
      connect();
    } else {
      disconnect();
    }

    return () => {
      disconnect();
    };
  }, [isActive, sessionId, connect, disconnect]);

  const value = {
    isConnected: useSessionStore((state) => state.wsConnected),
    connect,
    disconnect,
    send,
    sendPoseFrame,
  };

  return (
    <WebSocketContext.Provider value={value}>
      {children}
    </WebSocketContext.Provider>
  );
}

export function useWebSocket() {
  const context = useContext(WebSocketContext);
  if (!context) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return context;
}

export default WebSocketProvider;
