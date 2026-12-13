import { useState } from 'react';
import type { Edge, Viewport } from '@xyflow/react';
import { DEFAULT_VIEWPORT } from '../graph';
import type { FlowNode, Run } from '../types';
import { DEFAULT_WORKSPACE, type WorkspaceMeta } from '../workspace';

export type MutableRef<T> = { current: T };

export interface CanvasRefs {
  versionRef: MutableRef<number>;
  nameRef: MutableRef<string>;
  activeIdRef: MutableRef<string | undefined>;
  nodesRef: MutableRef<FlowNode[]>;
  edgesRef: MutableRef<Edge[]>;
  runsRef: MutableRef<Run[]>;
  runsRequestRef: MutableRef<number>;
  runsInFlightRef: MutableRef<{ canvasId: string; requestNumber: number } | undefined>;
  continuationsRequestRef: MutableRef<number>;
  productionRequestRef: MutableRef<number>;
  viewportRef: MutableRef<Viewport>;
  selectedIdRef: MutableRef<string | undefined>;
  dirtyRef: MutableRef<boolean>;
  draftRevisionRef: MutableRef<number>;
  composingRef: MutableRef<boolean>;
  composingNodesRef: MutableRef<Set<string>>;
  submissionsRef: MutableRef<Set<string>>;
  saveTimerRef: MutableRef<number | undefined>;
  savePromisesRef: MutableRef<Map<string, Promise<boolean>>>;
  saveRequestTokensRef: MutableRef<Map<string, symbol>>;
  pendingAudioDefaultsRef: MutableRef<Set<string>>;
  bootRef: MutableRef<boolean>;
  workspaceRef: MutableRef<WorkspaceMeta>;
  graphMetaRef: MutableRef<Record<string, unknown>>;
}

export function createCanvasRefs(): CanvasRefs {
  return {
    versionRef: { current: 0 },
    nameRef: { current: '' },
    activeIdRef: { current: undefined },
    nodesRef: { current: [] },
    edgesRef: { current: [] },
    runsRef: { current: [] },
    runsRequestRef: { current: 0 },
    runsInFlightRef: { current: undefined },
    continuationsRequestRef: { current: 0 },
    productionRequestRef: { current: 0 },
    viewportRef: { current: DEFAULT_VIEWPORT },
    selectedIdRef: { current: undefined },
    dirtyRef: { current: false },
    draftRevisionRef: { current: 0 },
    composingRef: { current: false },
    composingNodesRef: { current: new Set<string>() },
    submissionsRef: { current: new Set<string>() },
    saveTimerRef: { current: undefined },
    savePromisesRef: { current: new Map<string, Promise<boolean>>() },
    saveRequestTokensRef: { current: new Map<string, symbol>() },
    pendingAudioDefaultsRef: { current: new Set<string>() },
    bootRef: { current: false },
    workspaceRef: { current: DEFAULT_WORKSPACE },
    graphMetaRef: { current: {} },
  };
}

export function useCanvasRefs(): CanvasRefs {
  return useState(createCanvasRefs)[0];
}
