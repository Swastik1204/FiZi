import { useRef, useEffect, useCallback } from 'react';

// MediaPipe Pose connections (pairs of landmark indices)
const POSE_CONNECTIONS = [
  // Face
  [0, 1], [1, 2], [2, 3], [3, 7], [0, 4], [4, 5], [5, 6], [6, 8],
  // Torso
  [9, 10], [11, 12], [11, 23], [12, 24], [23, 24],
  // Left arm
  [11, 13], [13, 15], [15, 17], [15, 19], [15, 21], [17, 19],
  // Right arm
  [12, 14], [14, 16], [16, 18], [16, 20], [16, 22], [18, 20],
  // Left leg
  [23, 25], [25, 27], [27, 29], [27, 31], [29, 31],
  // Right leg
  [24, 26], [26, 28], [28, 30], [28, 32], [30, 32],
];

// Landmark indices for key body parts
const LANDMARK_GROUPS = {
  face: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
  leftArm: [11, 13, 15, 17, 19, 21],
  rightArm: [12, 14, 16, 18, 20, 22],
  torso: [11, 12, 23, 24],
  leftLeg: [23, 25, 27, 29, 31],
  rightLeg: [24, 26, 28, 30, 32],
};

/**
 * SkeletonOverlay - Canvas-based real-time skeleton renderer
 * Optimized for 30fps rendering without React re-renders
 */
export default function SkeletonOverlay({
  landmarks = [],
  width = 640,
  height = 480,
  highlightedJoints = [],
  showConfidence = true,
  jointRadius = 6,
  lineWidth = 3,
  colors = {
    default: '#f83b3b',      // FIZI red
    highlighted: '#f59e0b',  // Warning yellow
    lowConfidence: '#6d6d6d', // Gray
    connections: 'rgba(248, 59, 59, 0.6)',
  },
  className = '',
}) {
  const canvasRef = useRef(null);
  const animationRef = useRef(null);
  const landmarksRef = useRef(landmarks);

  // Update landmarks ref when props change
  useEffect(() => {
    landmarksRef.current = landmarks;
  }, [landmarks]);

  // Get joint color based on state
  const getJointColor = useCallback((index, visibility) => {
    if (highlightedJoints.includes(index)) {
      return colors.highlighted;
    }
    if (visibility < 0.5) {
      return colors.lowConfidence;
    }
    return colors.default;
  }, [highlightedJoints, colors]);

  // Draw function
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const currentLandmarks = landmarksRef.current;

    // Clear canvas
    ctx.clearRect(0, 0, width, height);

    if (!currentLandmarks || currentLandmarks.length === 0) {
      return;
    }

    // Draw connections first (underneath joints)
    ctx.strokeStyle = colors.connections;
    ctx.lineWidth = lineWidth;
    ctx.lineCap = 'round';

    for (const [startIdx, endIdx] of POSE_CONNECTIONS) {
      const start = currentLandmarks[startIdx];
      const end = currentLandmarks[endIdx];

      if (!start || !end) continue;
      if (start.visibility < 0.3 || end.visibility < 0.3) continue;

      ctx.beginPath();
      ctx.moveTo(start.x * width, start.y * height);
      ctx.lineTo(end.x * width, end.y * height);
      ctx.stroke();
    }

    // Draw joints
    for (let i = 0; i < currentLandmarks.length; i++) {
      const landmark = currentLandmarks[i];
      if (!landmark || landmark.visibility < 0.3) continue;

      const x = landmark.x * width;
      const y = landmark.y * height;
      const color = getJointColor(i, landmark.visibility);
      const radius = highlightedJoints.includes(i) ? jointRadius * 1.5 : jointRadius;

      // Outer glow
      ctx.beginPath();
      ctx.arc(x, y, radius + 2, 0, Math.PI * 2);
      ctx.fillStyle = color + '40'; // 25% opacity
      ctx.fill();

      // Inner joint
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();

      // Highlight ring for important joints
      if (highlightedJoints.includes(i)) {
        ctx.beginPath();
        ctx.arc(x, y, radius + 4, 0, Math.PI * 2);
        ctx.strokeStyle = colors.highlighted;
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    }

    // Draw confidence indicator if enabled
    if (showConfidence && currentLandmarks.length > 0) {
      const avgConfidence = currentLandmarks.reduce((sum, l) => sum + (l?.visibility || 0), 0) / currentLandmarks.length;
      
      ctx.fillStyle = avgConfidence > 0.7 ? colors.default : colors.lowConfidence;
      ctx.font = '12px Inter, sans-serif';
      ctx.fillText(`Confidence: ${Math.round(avgConfidence * 100)}%`, 10, 20);
    }
  }, [width, height, colors, lineWidth, jointRadius, highlightedJoints, showConfidence, getJointColor]);

  // Animation loop
  useEffect(() => {
    const animate = () => {
      draw();
      animationRef.current = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [draw]);

  return (
    <canvas
      ref={canvasRef}
      width={width}
      height={height}
      className={`absolute inset-0 pointer-events-none ${className}`}
      style={{ zIndex: 10 }}
    />
  );
}

/**
 * MiniSkeleton - Small skeleton preview for rep history
 */
export function MiniSkeleton({
  landmarks = [],
  size = 80,
  color = '#f83b3b',
  className = '',
}) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !landmarks.length) return;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, size, size);

    // Scale factor
    const scale = size;

    // Draw connections
    ctx.strokeStyle = color + '60';
    ctx.lineWidth = 1;

    for (const [startIdx, endIdx] of POSE_CONNECTIONS) {
      const start = landmarks[startIdx];
      const end = landmarks[endIdx];

      if (!start || !end) continue;

      ctx.beginPath();
      ctx.moveTo(start.x * scale, start.y * scale);
      ctx.lineTo(end.x * scale, end.y * scale);
      ctx.stroke();
    }

    // Draw key joints only
    ctx.fillStyle = color;
    const keyJoints = [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28];
    
    for (const i of keyJoints) {
      const landmark = landmarks[i];
      if (!landmark) continue;

      ctx.beginPath();
      ctx.arc(landmark.x * scale, landmark.y * scale, 2, 0, Math.PI * 2);
      ctx.fill();
    }
  }, [landmarks, size, color]);

  return (
    <canvas
      ref={canvasRef}
      width={size}
      height={size}
      className={`bg-carbon-900 rounded ${className}`}
    />
  );
}
