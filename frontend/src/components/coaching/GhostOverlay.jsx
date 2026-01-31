import { useRef, useEffect, useCallback } from 'react';

/**
 * GhostOverlay - Renders the "ideal twin" skeleton from personal baseline
 * Shows users where they SHOULD be, temporally aligned with current rep phase
 */

// MediaPipe pose connections (same as live skeleton)
const POSE_CONNECTIONS = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16], // Arms
  [11, 23], [12, 24], [23, 24], // Torso
  [23, 25], [25, 27], [27, 29], [27, 31], // Left leg
  [24, 26], [26, 28], [28, 30], [28, 32], // Right leg
  [15, 17], [15, 19], [15, 21], // Left hand
  [16, 18], [16, 20], [16, 22], // Right hand
];

// Joint indices that are most important for form (larger nodes)
const KEY_JOINTS = [11, 12, 13, 14, 23, 24, 25, 26, 27, 28]; // Shoulders, elbows, hips, knees, ankles

export default function GhostOverlay({ 
  ghostData, 
  canvasWidth, 
  canvasHeight,
  formScore = 0.85,
  className = '' 
}) {
  const canvasRef = useRef(null);
  const animationRef = useRef(null);

  // Calculate dynamic opacity based on form score
  const calculateOpacity = useCallback(() => {
    if (!ghostData?.enabled) return 0;
    
    const baseOpacity = ghostData.opacityMultiplier ?? 0.4;
    
    // Fade ghost when form is good (user doesn't need guidance)
    if (formScore > 0.9) return baseOpacity * 0.5;  // 20% effective
    if (formScore > 0.7) return baseOpacity;         // 40% effective
    return baseOpacity * 1.5;                        // 60% effective (capped)
  }, [ghostData, formScore]);

  // Render the ghost skeleton
  const renderGhost = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas || !ghostData?.currentFrame?.landmarks) return;

    const ctx = canvas.getContext('2d');
    const landmarks = ghostData.currentFrame.landmarks;
    const opacity = calculateOpacity();

    ctx.clearRect(0, 0, canvasWidth, canvasHeight);

    if (opacity === 0) return;

    // Ghost color: Cyan/Volt for distinction from live skeleton
    const ghostColor = `rgba(56, 189, 248, ${opacity})`; // volt-400
    const ghostGlow = `rgba(56, 189, 248, ${opacity * 0.3})`;

    // Draw connections (bones)
    ctx.strokeStyle = ghostColor;
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.setLineDash([4, 4]); // Dashed lines to differentiate from live

    POSE_CONNECTIONS.forEach(([startIdx, endIdx]) => {
      const start = landmarks[startIdx];
      const end = landmarks[endIdx];
      
      if (!start || !end) return;
      if (start.visibility < 0.5 || end.visibility < 0.5) return;

      ctx.beginPath();
      ctx.moveTo(start.x * canvasWidth, start.y * canvasHeight);
      ctx.lineTo(end.x * canvasWidth, end.y * canvasHeight);
      ctx.stroke();
    });

    ctx.setLineDash([]); // Reset dash

    // Draw joints (hollow circles for ghost)
    landmarks.forEach((landmark, index) => {
      if (!landmark || landmark.visibility < 0.5) return;

      const x = landmark.x * canvasWidth;
      const y = landmark.y * canvasHeight;
      const isKeyJoint = KEY_JOINTS.includes(index);
      const radius = isKeyJoint ? 6 : 4;

      // Outer glow
      ctx.beginPath();
      ctx.arc(x, y, radius + 3, 0, Math.PI * 2);
      ctx.fillStyle = ghostGlow;
      ctx.fill();

      // Hollow circle (ghost indicator)
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.strokeStyle = ghostColor;
      ctx.lineWidth = 2;
      ctx.stroke();
    });

  }, [ghostData, canvasWidth, canvasHeight, calculateOpacity]);

  // Animation loop
  useEffect(() => {
    const animate = () => {
      renderGhost();
      animationRef.current = requestAnimationFrame(animate);
    };

    if (ghostData?.enabled) {
      animate();
    }

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [ghostData?.enabled, renderGhost]);

  if (!ghostData?.enabled) return null;

  return (
    <canvas
      ref={canvasRef}
      width={canvasWidth}
      height={canvasHeight}
      className={`absolute inset-0 pointer-events-none ${className}`}
      style={{ zIndex: 20 }}
    />
  );
}
