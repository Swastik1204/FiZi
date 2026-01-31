import { createContext, useContext, useEffect, useCallback, useRef } from 'react';
import { usePeripheralStore } from '../../stores';

const PeripheralContext = createContext(null);

/**
 * PeripheralProvider - Abstraction layer for VR/AR/Wearable devices
 * Provides unified interface for hardware regardless of specific device
 */
export function PeripheralProvider({ children }) {
  const {
    addDevice,
    removeDevice,
    updateDeviceStatus,
    setCameraActive,
    setCameraPermission,
    setSelectedCamera,
    setAvailableCameras,
    setVrSupported,
    setVrActive,
    addWearable,
    removeWearable,
    updateLatency,
  } = usePeripheralStore();

  const xrSessionRef = useRef(null);
  const mediaStreamRef = useRef(null);

  // =========================================================================
  // Camera Management
  // =========================================================================

  const enumerateCameras = useCallback(async () => {
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cameras = devices
        .filter((device) => device.kind === 'videoinput')
        .map((device) => ({
          id: device.deviceId,
          name: device.label || `Camera ${device.deviceId.slice(0, 8)}`,
        }));
      setAvailableCameras(cameras);
      return cameras;
    } catch (error) {
      console.error('Failed to enumerate cameras:', error);
      return [];
    }
  }, [setAvailableCameras]);

  const requestCameraAccess = useCallback(async (deviceId = null) => {
    try {
      const constraints = {
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          frameRate: { ideal: 30 },
          ...(deviceId && { deviceId: { exact: deviceId } }),
        },
        audio: false,
      };

      // Release existing stream
      if (mediaStreamRef.current) {
        mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      }

      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      mediaStreamRef.current = stream;

      setCameraPermission('granted');
      setCameraActive(true);

      // Get the actual camera being used
      const videoTrack = stream.getVideoTracks()[0];
      if (videoTrack) {
        const settings = videoTrack.getSettings();
        setSelectedCamera({
          id: settings.deviceId,
          name: videoTrack.label,
          width: settings.width,
          height: settings.height,
          frameRate: settings.frameRate,
        });

        addDevice({
          id: settings.deviceId,
          type: 'camera',
          name: videoTrack.label,
          status: 'connected',
          batteryLevel: null,
          latencyMs: 0,
          lastSeen: Date.now(),
        });
      }

      // Enumerate cameras after permission granted
      await enumerateCameras();

      return stream;
    } catch (error) {
      console.error('Camera access denied:', error);
      setCameraPermission('denied');
      setCameraActive(false);
      throw error;
    }
  }, [setCameraPermission, setCameraActive, setSelectedCamera, addDevice, enumerateCameras]);

  const stopCamera = useCallback(() => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    setCameraActive(false);
  }, [setCameraActive]);

  const getCameraStream = useCallback(() => {
    return mediaStreamRef.current;
  }, []);

  // =========================================================================
  // VR/AR (WebXR) Management
  // =========================================================================

  const checkXRSupport = useCallback(async () => {
    if (!navigator.xr) {
      setVrSupported(false);
      return { vr: false, ar: false };
    }

    try {
      const vrSupported = await navigator.xr.isSessionSupported('immersive-vr');
      const arSupported = await navigator.xr.isSessionSupported('immersive-ar');
      
      setVrSupported(vrSupported || arSupported);
      
      return { vr: vrSupported, ar: arSupported };
    } catch (error) {
      console.error('XR support check failed:', error);
      setVrSupported(false);
      return { vr: false, ar: false };
    }
  }, [setVrSupported]);

  const startXRSession = useCallback(async (mode = 'immersive-vr') => {
    if (!navigator.xr) {
      throw new Error('WebXR not supported');
    }

    try {
      const session = await navigator.xr.requestSession(mode, {
        requiredFeatures: ['local-floor'],
        optionalFeatures: ['hand-tracking', 'hit-test'],
      });

      xrSessionRef.current = session;
      setVrActive(true);

      addDevice({
        id: 'xr-headset',
        type: mode === 'immersive-ar' ? 'ar_device' : 'vr_headset',
        name: 'XR Headset',
        status: 'connected',
        batteryLevel: null,
        latencyMs: 0,
        lastSeen: Date.now(),
      });

      session.addEventListener('end', () => {
        xrSessionRef.current = null;
        setVrActive(false);
        removeDevice('xr-headset');
      });

      return session;
    } catch (error) {
      console.error('Failed to start XR session:', error);
      throw error;
    }
  }, [setVrActive, addDevice, removeDevice]);

  const endXRSession = useCallback(async () => {
    if (xrSessionRef.current) {
      await xrSessionRef.current.end();
      xrSessionRef.current = null;
    }
    setVrActive(false);
  }, [setVrActive]);

  // =========================================================================
  // Wearable (Bluetooth) Management
  // =========================================================================

  const scanForWearables = useCallback(async () => {
    if (!navigator.bluetooth) {
      console.warn('Web Bluetooth not supported');
      return [];
    }

    try {
      // Request device with common fitness device services
      const device = await navigator.bluetooth.requestDevice({
        filters: [
          { services: ['heart_rate'] },
          { services: ['battery_service'] },
          // Add more service UUIDs as needed
        ],
        optionalServices: ['device_information'],
      });

      const wearable = {
        id: device.id,
        name: device.name || 'Unknown Wearable',
        type: 'heart_rate',
        status: 'connected',
        batteryLevel: null,
        lastSeen: Date.now(),
      };

      addWearable(wearable);
      addDevice({ ...wearable, type: 'heart_rate' });

      // Set up disconnect listener
      device.addEventListener('gattserverdisconnected', () => {
        updateDeviceStatus(device.id, 'disconnected');
        removeWearable(device.id);
      });

      return device;
    } catch (error) {
      console.error('Bluetooth scan failed:', error);
      return null;
    }
  }, [addWearable, addDevice, updateDeviceStatus, removeWearable]);

  // =========================================================================
  // Haptic Feedback (Gamepad/Controller)
  // =========================================================================

  const triggerHaptic = useCallback((intensity = 0.5, duration = 100) => {
    // Try gamepad haptics first
    const gamepads = navigator.getGamepads ? navigator.getGamepads() : [];
    for (const gamepad of gamepads) {
      if (gamepad?.vibrationActuator) {
        gamepad.vibrationActuator.playEffect('dual-rumble', {
          duration,
          strongMagnitude: intensity,
          weakMagnitude: intensity * 0.5,
        });
        return true;
      }
    }

    // Try Vibration API for mobile
    if (navigator.vibrate) {
      navigator.vibrate(duration);
      return true;
    }

    return false;
  }, []);

  // =========================================================================
  // Latency Measurement
  // =========================================================================

  const measureLatency = useCallback((startTime) => {
    const latency = Date.now() - startTime;
    updateLatency(latency);
    return latency;
  }, [updateLatency]);

  // =========================================================================
  // Cleanup
  // =========================================================================

  useEffect(() => {
    // Check XR support on mount
    checkXRSupport();

    // Enumerate cameras on mount (may require permission)
    enumerateCameras();

    return () => {
      // Cleanup on unmount
      stopCamera();
      endXRSession();
    };
  }, [checkXRSupport, enumerateCameras, stopCamera, endXRSession]);

  const value = {
    // Camera
    requestCameraAccess,
    stopCamera,
    getCameraStream,
    enumerateCameras,
    
    // VR/AR
    checkXRSupport,
    startXRSession,
    endXRSession,
    
    // Wearables
    scanForWearables,
    
    // Haptics
    triggerHaptic,
    
    // Latency
    measureLatency,
    
    // Store state (for convenience)
    ...usePeripheralStore(),
  };

  return (
    <PeripheralContext.Provider value={value}>
      {children}
    </PeripheralContext.Provider>
  );
}

export function usePeripherals() {
  const context = useContext(PeripheralContext);
  if (!context) {
    throw new Error('usePeripherals must be used within a PeripheralProvider');
  }
  return context;
}

export default PeripheralProvider;
