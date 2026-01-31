#!/usr/bin/env python
"""
Motion Capture Demo
===================
Demonstrates the FIZI motion capture system with webcam input.

Usage:
    python demo.py              # Run with webcam
    python demo.py --video path/to/video.mp4  # Run with video file
"""

import sys
import cv2
import argparse
import numpy as np

# Add parent directory to path for imports
sys.path.insert(0, '..')

from motion_capture import (
    SessionConfig,
    MotionCaptureSession,
    MediaPipePoseExtractor,
    PoseVisualizer,
    print_session_summary,
    validate_session_for_exercise,
    SessionStatus,
)


def run_webcam_demo(duration: float = 30.0, show_metrics: bool = True):
    """
    Run motion capture demo with webcam.
    
    Args:
        duration: Maximum capture duration in seconds
        show_metrics: Whether to show metrics overlay
    """
    print("=" * 50)
    print("FIZI Motion Capture Demo - Webcam")
    print("=" * 50)
    print("\nControls:")
    print("  Q - Quit")
    print("  M - Toggle metrics display")
    print("  V - Toggle velocity vectors")
    print("\nStarting webcam capture...")
    
    # Configuration
    config = SessionConfig(
        model_complexity=1,  # Use medium complexity for real-time
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7,
        target_fps=30.0,
    )
    
    # Initialize components
    session = MotionCaptureSession(config)
    visualizer = PoseVisualizer()
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Could not open webcam")
        return
    
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    
    # State
    show_velocity = False
    frame_id = 0
    
    session.start()
    
    try:
        with MediaPipePoseExtractor(config) as extractor:
            import time
            start_time = time.time()
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    print("Failed to read frame")
                    break
                
                current_time = time.time() - start_time
                
                # Check duration
                if current_time > duration:
                    print(f"\nReached {duration}s duration limit")
                    break
                
                # Extract pose
                pose_frame = extractor.extract(frame, frame_id, current_time)
                
                # Process frame
                display_frame = frame.copy()
                status = SessionStatus.VALID
                
                if pose_frame:
                    is_valid, reason = session.process_frame(pose_frame)
                    
                    # Draw pose
                    display_frame = visualizer.draw_pose(display_frame, pose_frame)
                    
                    if is_valid and show_metrics:
                        metrics = session.get_current_metrics()
                        if metrics:
                            display_frame = visualizer.draw_metrics_overlay(
                                display_frame, metrics, position=(10, 30)
                            )
                            
                            if show_velocity:
                                display_frame = visualizer.draw_velocity_vectors(
                                    display_frame, pose_frame, metrics
                                )
                    
                    if not is_valid:
                        cv2.putText(display_frame, f"Rejected: {reason}", 
                                   (10, frame.shape[0] - 30),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                else:
                    cv2.putText(display_frame, "No pose detected", (10, 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                
                # Draw status
                display_frame = visualizer.draw_status_overlay(
                    display_frame, 
                    status,
                    session.valid_frame_count,
                    session.rejected_frame_count,
                    position=(frame.shape[1] - 300, 30)
                )
                
                # Draw timer
                cv2.putText(display_frame, f"Time: {current_time:.1f}s / {duration:.0f}s",
                           (10, frame.shape[0] - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                
                # Show frame
                cv2.imshow('FIZI Motion Capture', display_frame)
                
                # Handle key presses
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    print("\nQuitting...")
                    break
                elif key == ord('m'):
                    show_metrics = not show_metrics
                    print(f"Metrics display: {'ON' if show_metrics else 'OFF'}")
                elif key == ord('v'):
                    show_velocity = not show_velocity
                    print(f"Velocity vectors: {'ON' if show_velocity else 'OFF'}")
                
                frame_id += 1
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    # Get and print analysis
    analysis = session.stop()
    print_session_summary(analysis)
    
    # Validate for exercise
    is_valid, message = validate_session_for_exercise(analysis)
    print(f"Exercise Validation: {'✅' if is_valid else '❌'} {message}")
    
    return analysis


def run_video_demo(video_path: str, show_metrics: bool = True):
    """
    Run motion capture demo with video file.
    
    Args:
        video_path: Path to video file
        show_metrics: Whether to show metrics overlay
    """
    print("=" * 50)
    print(f"FIZI Motion Capture Demo - Video")
    print(f"File: {video_path}")
    print("=" * 50)
    
    # Configuration
    config = SessionConfig(
        model_complexity=2,  # Use high complexity for video analysis
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7,
    )
    
    # Initialize components
    session = MotionCaptureSession(config)
    visualizer = PoseVisualizer()
    
    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"ERROR: Could not open video: {video_path}")
        return
    
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    config.target_fps = fps
    
    print(f"Video FPS: {fps}, Total frames: {total_frames}")
    print("\nProcessing...")
    
    frame_id = 0
    session.start()
    
    try:
        with MediaPipePoseExtractor(config) as extractor:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                timestamp = frame_id / fps
                
                # Extract and process pose
                pose_frame = extractor.extract(frame, frame_id, timestamp)
                
                display_frame = frame.copy()
                
                if pose_frame:
                    is_valid, reason = session.process_frame(pose_frame)
                    display_frame = visualizer.draw_pose(display_frame, pose_frame)
                    
                    if is_valid and show_metrics:
                        metrics = session.get_current_metrics()
                        if metrics:
                            display_frame = visualizer.draw_metrics_overlay(
                                display_frame, metrics
                            )
                
                # Progress
                progress = (frame_id + 1) / total_frames * 100
                cv2.putText(display_frame, f"Progress: {progress:.1f}%", 
                           (10, frame.shape[0] - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                
                cv2.imshow('FIZI Motion Capture - Video', display_frame)
                
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                
                frame_id += 1
                
                # Limit to max frames
                if frame_id >= config.max_session_frames:
                    break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    # Get and print analysis
    analysis = session.stop()
    print_session_summary(analysis)
    
    # Validate for exercise
    is_valid, message = validate_session_for_exercise(analysis)
    print(f"Exercise Validation: {'✅' if is_valid else '❌'} {message}")
    
    return analysis


def main():
    parser = argparse.ArgumentParser(description='FIZI Motion Capture Demo')
    parser.add_argument('--video', '-v', type=str, help='Path to video file')
    parser.add_argument('--duration', '-d', type=float, default=30.0,
                       help='Capture duration in seconds (webcam mode)')
    parser.add_argument('--no-metrics', action='store_true',
                       help='Disable metrics overlay')
    
    args = parser.parse_args()
    
    if args.video:
        run_video_demo(args.video, show_metrics=not args.no_metrics)
    else:
        run_webcam_demo(duration=args.duration, show_metrics=not args.no_metrics)


if __name__ == '__main__':
    main()
