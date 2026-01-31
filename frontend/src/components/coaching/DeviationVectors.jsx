import { useRef, useEffect, useCallback, useMemo } from 'react';

/**
 * DeviationVectors - Correction arrows showing WHERE and HOW to move
 * Like GPS recalculating your route, but for your body
 */

// Severity-based colors matching FIZI design system
const SEVERITY_COLORS = {
  low: { fill: '#4ade80', stroke: '#22c55e' },    // pulse-400/500
  medium: { fill: '#fbbf24', stroke: '#f59e0b' }, // flare-400/500
  high: { fill: '#f87171', stroke: '#ef4444' },   // fizi-400/500
};

// Arrow rendering constants
const ARROW_CONFIG = {
  minLength: 20,
  maxLength: 60,
  headSize: 8,
  lineWidth: 3,
  pulseSpeed: {
    low: 0,
    medium: 2000,  // 2s cycle
    high: 800,     // 0.8s cycle
  },
};

export default function DeviationVectors({
  deviationData,
  canvasWidth,
  canvasHeight,
  className = '',
}) {
  const canvasRef = useRef(null);
  const animationRef = useRef(null);
  const startTimeRef = useRef(Date.now());

  // Filter and sort vectors for display
  const visibleVectors = useMemo(() => {
    if (!deviationData?.enabled || !deviationData?.vectors) return [];
    
    return deviationData.vectors
      .filter(v => v.deviationMagnitude > 5) // Suppress tiny corrections
      .sort((a, b) => b.priority - a.priority)
      .slice(0, deviationData.maxVisible || 2);
  }, [deviationData]);

  // Calculate arrow properties from deviation data
  const calculateArrow = useCallback((vector) => {
    const startX = vector.currentPosition.x * canvasWidth;
    const startY = vector.currentPosition.y * canvasHeight;
    const endX = vector.targetPosition.x * canvasWidth;
    const endY = vector.targetPosition.y * canvasHeight;

    // Direction vector
    const dx = endX - startX;
    const dy = endY - startY;
    const distance = Math.sqrt(dx * dx + dy * dy);
    
    // Clamp arrow length
    const clampedLength = Math.min(
      Math.max(distance, ARROW_CONFIG.minLength),
      ARROW_CONFIG.maxLength
    );
    
    // Normalized direction
    const nx = dx / distance;
    const ny = dy / distance;

    return {
      startX,
      startY,
      endX: startX + nx * clampedLength,
      endY: startY + ny * clampedLength,
      angle: Math.atan2(dy, dx),
      length: clampedLength,
    };
  }, [canvasWidth, canvasHeight]);

  // Draw an arrow with arrowhead
  const drawArrow = useCallback((ctx, arrow, colors, pulse = 1) => {
    const { startX, startY, endX, endY, angle } = arrow;
    const headSize = ARROW_CONFIG.headSize;

    // Apply pulse effect to opacity
    const baseOpacity = 0.9;
    const opacity = baseOpacity * (0.6 + 0.4 * pulse);

    // Glow effect
    ctx.shadowColor = colors.fill;
    ctx.shadowBlur = 10 * pulse;

    // Draw line
    ctx.beginPath();
    ctx.moveTo(startX, startY);
    ctx.lineTo(endX, endY);
    ctx.strokeStyle = colors.stroke;
    ctx.lineWidth = ARROW_CONFIG.lineWidth;
    ctx.globalAlpha = opacity;
    ctx.stroke();

    // Draw arrowhead
    ctx.beginPath();
    ctx.moveTo(endX, endY);
    ctx.lineTo(
      endX - headSize * Math.cos(angle - Math.PI / 6),
      endY - headSize * Math.sin(angle - Math.PI / 6)
    );
    ctx.lineTo(
      endX - headSize * Math.cos(angle + Math.PI / 6),
      endY - headSize * Math.sin(angle + Math.PI / 6)
    );
    ctx.closePath();
    ctx.fillStyle = colors.fill;
    ctx.fill();

    // Reset
    ctx.shadowBlur = 0;
    ctx.globalAlpha = 1;
  }, []);

  // Draw correction text label
  const drawLabel = useCallback((ctx, vector, arrow) => {
    if (!vector.correctionText) return;

    const labelX = arrow.startX;
    const labelY = arrow.startY - 20;

    // Background pill
    ctx.font = '12px Inter, system-ui, sans-serif';
    const textWidth = ctx.measureText(vector.correctionText).width;
    const padding = 8;

    ctx.fillStyle = 'rgba(3, 7, 18, 0.8)'; // carbon-950
    ctx.beginPath();
    ctx.roundRect(
      labelX - textWidth / 2 - padding,
      labelY - 10,
      textWidth + padding * 2,
      20,
      4
    );
    ctx.fill();

    // Text
    ctx.fillStyle = SEVERITY_COLORS[vector.severity]?.fill || '#ffffff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(vector.correctionText, labelX, labelY);
  }, []);

  // Main render function
  const render = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvasWidth, canvasHeight);

    if (visibleVectors.length === 0) return;

    const elapsed = Date.now() - startTimeRef.current;

    visibleVectors.forEach((vector) => {
      const arrow = calculateArrow(vector);
      const colors = SEVERITY_COLORS[vector.severity] || SEVERITY_COLORS.medium;
      
      // Calculate pulse value (0-1) based on severity
      const pulseSpeed = ARROW_CONFIG.pulseSpeed[vector.severity];
      let pulse = 1;
      if (pulseSpeed > 0) {
        pulse = 0.5 + 0.5 * Math.sin((elapsed / pulseSpeed) * Math.PI * 2);
      }

      drawArrow(ctx, arrow, colors, pulse);
      drawLabel(ctx, vector, arrow);
    });
  }, [visibleVectors, canvasWidth, canvasHeight, calculateArrow, drawArrow, drawLabel]);

  // Animation loop
  useEffect(() => {
    const animate = () => {
      render();
      animationRef.current = requestAnimationFrame(animate);
    };

    if (deviationData?.enabled && visibleVectors.length > 0) {
      startTimeRef.current = Date.now();
      animate();
    }

    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [deviationData?.enabled, visibleVectors.length, render]);

  // Show suppression reason if vectors are disabled
  if (deviationData?.suppressionReason) {
    return null; // Silently suppressed - don't show UI noise
  }

  if (!deviationData?.enabled || visibleVectors.length === 0) {
    return null;
  }

  return (
    <canvas
      ref={canvasRef}
      width={canvasWidth}
      height={canvasHeight}
      className={`absolute inset-0 pointer-events-none ${className}`}
      style={{ zIndex: 40 }}
    />
  );
}
