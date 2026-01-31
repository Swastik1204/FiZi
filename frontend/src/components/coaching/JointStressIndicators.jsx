import { useRef, useEffect, useCallback, useMemo } from 'react';

/**
 * JointStressIndicators - Early warning system before joint failure
 * Highlights joints approaching biomechanical stress limits
 */

// Stress level visual configurations
const STRESS_CONFIG = {
  0: { // NORMAL - no indicator
    color: 'transparent',
    glow: 'transparent',
    pulseSpeed: 0,
    radius: 0,
  },
  1: { // ELEVATED - yellow halo
    color: 'rgba(251, 191, 36, 0.8)', // flare-400
    glow: 'rgba(251, 191, 36, 0.3)',
    pulseSpeed: 2000,
    radius: 12,
  },
  2: { // HIGH - orange pulse
    color: 'rgba(249, 115, 22, 0.9)', // orange-500
    glow: 'rgba(249, 115, 22, 0.4)',
    pulseSpeed: 1000,
    radius: 16,
  },
  3: { // CRITICAL - red strobe
    color: 'rgba(239, 68, 68, 1)', // fizi-500
    glow: 'rgba(239, 68, 68, 0.6)',
    pulseSpeed: 400,
    radius: 20,
  },
};

// MediaPipe landmark positions for stress indicators
const JOINT_POSITIONS = {
  left_shoulder: 11,
  right_shoulder: 12,
  left_elbow: 13,
  right_elbow: 14,
  left_wrist: 15,
  right_wrist: 16,
  left_hip: 23,
  right_hip: 24,
  left_knee: 25,
  right_knee: 26,
  left_ankle: 27,
  right_ankle: 28,
  spine: 23, // Approximate with hip center
};

export default function JointStressIndicators({
  stressData,
  landmarks, // Current pose landmarks for positioning
  canvasWidth,
  canvasHeight,
  className = '',
}) {
  const canvasRef = useRef(null);
  const animationRef = useRef(null);
  const startTimeRef = useRef(Date.now());

  // Filter joints that need stress indicators
  const activeStressJoints = useMemo(() => {
    if (!stressData?.enabled || !stressData?.joints) return [];
    return stressData.joints.filter(j => j.stressLevel > 0);
  }, [stressData]);

  // Get landmark position for a joint
  const getJointPosition = useCallback((jointName, jointIndex) => {
    if (!landmarks || landmarks.length === 0) return null;

    // Try direct index first
    if (jointIndex !== undefined && landmarks[jointIndex]) {
      const lm = landmarks[jointIndex];
      if (lm.visibility > 0.5) {
        return { x: lm.x * canvasWidth, y: lm.y * canvasHeight };
      }
    }

    // Fallback to named position
    const namedIndex = JOINT_POSITIONS[jointName];
    if (namedIndex !== undefined && landmarks[namedIndex]) {
      const lm = landmarks[namedIndex];
      if (lm.visibility > 0.5) {
        return { x: lm.x * canvasWidth, y: lm.y * canvasHeight };
      }
    }

    // Special case: spine (average of hip positions)
    if (jointName === 'spine' || jointName === 'lumbar') {
      const leftHip = landmarks[23];
      const rightHip = landmarks[24];
      if (leftHip && rightHip && leftHip.visibility > 0.5 && rightHip.visibility > 0.5) {
        return {
          x: ((leftHip.x + rightHip.x) / 2) * canvasWidth,
          y: ((leftHip.y + rightHip.y) / 2) * canvasHeight - 50, // Offset up for spine
        };
      }
    }

    return null;
  }, [landmarks, canvasWidth, canvasHeight]);

  // Draw stress indicator for a joint
  const drawStressIndicator = useCallback((ctx, joint, position, pulse) => {
    const config = STRESS_CONFIG[joint.stressLevel];
    if (!config || config.radius === 0) return;

    const { x, y } = position;
    const pulseScale = 0.8 + 0.4 * pulse;
    const radius = config.radius * pulseScale;

    // Outer glow
    const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius * 2);
    gradient.addColorStop(0, config.glow);
    gradient.addColorStop(1, 'transparent');
    
    ctx.beginPath();
    ctx.arc(x, y, radius * 2, 0, Math.PI * 2);
    ctx.fillStyle = gradient;
    ctx.fill();

    // Inner ring
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, Math.PI * 2);
    ctx.strokeStyle = config.color;
    ctx.lineWidth = joint.stressLevel === 3 ? 4 : 3;
    ctx.stroke();

    // Critical level: Add strobe effect
    if (joint.stressLevel === 3 && pulse > 0.7) {
      ctx.beginPath();
      ctx.arc(x, y, radius * 1.5, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(239, 68, 68, ${pulse * 0.5})`;
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    // Warning text for HIGH and CRITICAL
    if (joint.stressLevel >= 2 && joint.warningText) {
      ctx.font = 'bold 11px Inter, system-ui, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      
      // Background
      const textWidth = ctx.measureText(joint.warningText).width;
      ctx.fillStyle = 'rgba(3, 7, 18, 0.85)';
      ctx.beginPath();
      ctx.roundRect(x - textWidth / 2 - 6, y + radius + 4, textWidth + 12, 18, 4);
      ctx.fill();

      // Text
      ctx.fillStyle = config.color;
      ctx.fillText(joint.warningText, x, y + radius + 8);
    }
  }, []);

  // Main render function
  const render = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvasWidth, canvasHeight);

    if (activeStressJoints.length === 0) return;

    const elapsed = Date.now() - startTimeRef.current;

    activeStressJoints.forEach((joint) => {
      const position = getJointPosition(joint.jointName, joint.jointIndex);
      if (!position) return;

      const config = STRESS_CONFIG[joint.stressLevel];
      let pulse = 1;
      if (config.pulseSpeed > 0) {
        pulse = 0.5 + 0.5 * Math.sin((elapsed / config.pulseSpeed) * Math.PI * 2);
      }

      drawStressIndicator(ctx, joint, position, pulse);
    });
  }, [activeStressJoints, canvasWidth, canvasHeight, getJointPosition, drawStressIndicator]);

  // Animation loop
  useEffect(() => {
    const animate = () => {
      render();
      animationRef.current = requestAnimationFrame(animate);
    };

    if (stressData?.enabled && activeStressJoints.length > 0) {
      startTimeRef.current = Date.now();
      animate();
    }

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [stressData?.enabled, activeStressJoints.length, render]);

  if (!stressData?.enabled) return null;

  return (
    <>
      <canvas
        ref={canvasRef}
        width={canvasWidth}
        height={canvasHeight}
        className={`absolute inset-0 pointer-events-none ${className}`}
        style={{ zIndex: 50 }}
      />
      
      {/* Global stress warning banner */}
      {stressData.shouldPauseCoaching && (
        <div 
          className="absolute top-4 left-1/2 -translate-x-1/2 px-4 py-2 bg-fizi-500/90 rounded-lg text-white font-semibold text-sm animate-pulse z-60"
          style={{ zIndex: 60 }}
        >
          ⚠️ High Joint Stress - Consider Stopping
        </div>
      )}
    </>
  );
}
