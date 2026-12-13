import { useEffect } from 'react';
import type { Edge, Viewport } from '@xyflow/react';
import type { FlowNode } from '../types';
import type { WorkspaceMeta } from '../workspace';
import type { CanvasRefs } from './canvasRefs';

export interface AutosaveDraft {
  activeId?: string;
  dirty: boolean;
  nodes: FlowNode[];
  edges: Edge[];
  viewport: Viewport;
  canvasName: string;
  workspaceMeta: WorkspaceMeta;
}

export function useAutosave(refs: CanvasRefs, saveCanvas: (force?: boolean) => Promise<boolean>, draft: AutosaveDraft) {
  const { activeId, dirty, nodes, edges, viewport, canvasName, workspaceMeta } = draft;

  useEffect(() => {
    if (!activeId || !dirty) return;
    if (refs.saveTimerRef.current) window.clearTimeout(refs.saveTimerRef.current);
    refs.saveTimerRef.current = window.setTimeout(() => {
      if (!refs.composingRef.current) void saveCanvas();
    }, 800);
    return () => { if (refs.saveTimerRef.current) window.clearTimeout(refs.saveTimerRef.current); };
  }, [activeId, dirty, nodes, edges, viewport, canvasName, workspaceMeta, saveCanvas]);
}
