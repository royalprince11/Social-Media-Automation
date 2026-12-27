import React, { useLayoutEffect, useRef } from "react";
import { Physics, PhysicsProps, useRapier } from "@react-three/rapier";
import { useCurrentFrame, useVideoConfig } from "remotion";

export interface DeterministicPhysicsProps
  extends Omit<PhysicsProps, "timeStep" | "paused" | "interpolate"> {
  /** Override composition fps if a nested sequence runs at a different rate. */
  fpsOverride?: number;
  /** Number of fixed physics substeps per Remotion frame (default: 1). */
  substepsPerFrame?: number;
  /** Safety cap when seeking from frame 0 to a high frame index. */
  maxStepsPerRender?: number;
}

interface FrameStepperProps {
  fps: number;
  substepsPerFrame: number;
  maxStepsPerRender: number;
}

/**
 * Steps Rapier strictly from Remotion's `useCurrentFrame()` so renders remain
 * deterministic across multi-worker frame-by-frame export.
 *
 * Strictly for Local Antigravity 3D renders — NEVER used in GitHub Cloud 2D (`--gl=swangle`).
 */
const RemotionFrameStepper: React.FC<FrameStepperProps> = ({
  fps,
  substepsPerFrame,
  maxStepsPerRender,
}) => {
  const frame = useCurrentFrame();
  const { step, world, rapier, setWorld } = useRapier();
  const initialSnapshotRef = useRef<Uint8Array | null>(null);
  const lastFrameRef = useRef<number>(-1);

  useLayoutEffect(() => {
    if (!initialSnapshotRef.current) {
      initialSnapshotRef.current = world.takeSnapshot();
      lastFrameRef.current = 0;
    }

    const dt = 1 / (Math.max(1, fps) * Math.max(1, substepsPerFrame));
    const targetFrame = Math.max(0, Math.floor(frame));

    // If a worker jumps backwards, restore the clean t=0 snapshot and replay deterministically.
    if (targetFrame < lastFrameRef.current && initialSnapshotRef.current) {
      const restored = rapier.World.restoreSnapshot(initialSnapshotRef.current);
      setWorld(restored);
      lastFrameRef.current = 0;
    }

    const deltaFrames = targetFrame - lastFrameRef.current;
    if (deltaFrames > 0) {
      const totalSteps = Math.min(maxStepsPerRender, deltaFrames * Math.max(1, substepsPerFrame));
      for (let i = 0; i < totalSteps; i += 1) {
        step(dt);
      }
      lastFrameRef.current = targetFrame;
    }
  }, [frame, fps, substepsPerFrame, maxStepsPerRender, step, world, rapier, setWorld]);

  return null;
};

/**
 * Standalone deterministic `<Physics>` wrapper for Local Antigravity 3D episodes
 * (e.g., falling coins, microchips, blocks, or rigid-body data props).
 */
export const DeterministicPhysics: React.FC<DeterministicPhysicsProps> = ({
  children,
  fpsOverride,
  substepsPerFrame = 1,
  maxStepsPerRender = 1800,
  gravity = [0, -9.81, 0],
  ...rest
}) => {
  const { fps: videoFps } = useVideoConfig();
  const fps = Math.max(1, fpsOverride ?? videoFps);

  return (
    <Physics
      {...rest}
      gravity={gravity}
      timeStep={1 / fps}
      paused={true}
      interpolate={false}
      updateLoop="follow"
    >
      <RemotionFrameStepper
        fps={fps}
        substepsPerFrame={substepsPerFrame}
        maxStepsPerRender={maxStepsPerRender}
      />
      {children}
    </Physics>
  );
};

export default DeterministicPhysics;
