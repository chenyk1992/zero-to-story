import { useCallback, useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import type { Viewport } from '@xyflow/react';
import { createCanvas, getCanvas, getCanvases, getCapabilities } from '../api';
import type { Canvas, Capability } from '../types';
import { DEFAULT_WORKSPACE, normalizeWorkspace, type WorkspaceMeta } from '../workspace';
import type { CanvasRefs } from './canvasRefs';

const GRAPH_BASE_KEYS = new Set(['nodes', 'edges', 'viewport', 'selection', 'workspace']);

export interface CanvasDataDeps {
  setCapabilities: (capabilities: Capability[]) => void;
  setConnectionError: (message: string) => void;
  setLoading: (loading: boolean) => void;
  setCanvases: Dispatch<SetStateAction<Canvas[]>>;
  markDirty: () => void;
  resetSaved: () => void;
  setVersion: (version: number) => void;
  hydrateGraph: (rawGraph: Record<string, unknown>, viewport: Viewport | undefined, preserveSelection: boolean) => void;
  resetEditingState: () => void;
  refreshRuns: (canvasId: string) => Promise<void>;
  refreshContinuations: (canvasId: string) => Promise<void>;
  refreshProductionSummary: (canvasId: string) => Promise<void>;
  resetRunHistory: () => void;
}

export function useCanvasData(refs: CanvasRefs, deps: CanvasDataDeps) {
  const {
    setCanvases, setCapabilities, setConnectionError, setLoading,
    markDirty, resetSaved, setVersion, hydrateGraph, resetEditingState,
    refreshRuns, refreshContinuations, refreshProductionSummary, resetRunHistory,
  } = deps;
  const [activeId, setActiveId] = useState<string>();
  const [canvasName, setCanvasName] = useState('');
  const [workspaceMeta, setWorkspaceMeta] = useState<WorkspaceMeta>(DEFAULT_WORKSPACE);

  refs.nameRef.current = canvasName;
  refs.activeIdRef.current = activeId;

  const applyCanvas = useCallback((canvas: Canvas, preserveSelection = false) => {
    if (refs.activeIdRef.current !== canvas.id) {
      resetEditingState();
      refs.activeIdRef.current = canvas.id;
      resetRunHistory();
    }
    setActiveId(canvas.id);
    setCanvasName(canvas.name);
    setVersion(canvas.version);
    const rawGraph = (canvas.graph || {}) as unknown as Record<string, unknown>;
    const nextWorkspace = normalizeWorkspace(rawGraph.workspace, canvas.name);
    const graphMeta = Object.fromEntries(Object.entries(rawGraph).filter(([key]) => !GRAPH_BASE_KEYS.has(key)));
    refs.workspaceRef.current = nextWorkspace;
    refs.graphMetaRef.current = graphMeta;
    setWorkspaceMeta(nextWorkspace);
    hydrateGraph(rawGraph, canvas.graph?.viewport, preserveSelection);

    if (typeof window !== 'undefined' && window.history?.replaceState) {
      const url = new URL(window.location.href);
      url.searchParams.set('canvas', canvas.id);
      window.history.replaceState(null, '', url);
    }
    resetSaved();
  }, [hydrateGraph, resetEditingState, resetRunHistory, resetSaved, setVersion]);

  const refreshCanvasBundle = useCallback(async (canvasId: string) => {
    await Promise.all([refreshRuns(canvasId), refreshContinuations(canvasId)]);
    void refreshProductionSummary(canvasId);
  }, [refreshContinuations, refreshProductionSummary, refreshRuns]);

  useEffect(() => {
    if (refs.bootRef.current) return;
    refs.bootRef.current = true;
    let cancelled = false;
    setLoading(true);
    Promise.allSettled([getCanvases(), getCapabilities()]).then(async ([canvasResult, capabilityResult]) => {
      if (cancelled) return;
      if (capabilityResult.status === 'fulfilled') setCapabilities(capabilityResult.value.capabilities || []);
      else setConnectionError('能力信息暂时不可用，画布仍可编辑，执行前会由服务端再次校验。');
      if (canvasResult.status === 'fulfilled') {
        setCanvases(canvasResult.value.canvases || []);
        const requestedId = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('canvas') : null;
        const first = canvasResult.value.canvases?.find((canvas) => canvas.id === requestedId) || canvasResult.value.canvases?.[0];
        if (first) {
          try {
            const full = await getCanvas(first.id);
            if (!cancelled) {
              applyCanvas(full);
              await refreshCanvasBundle(full.id);
            }
          } catch {
            if (!cancelled) setConnectionError('无法打开第一个画布。请检查本地服务状态。');
          }
        } else {
          try {
            const created = await createCanvas('新故事 · 第1章');
            if (!cancelled) {
              setCanvases([created]);
              applyCanvas(created);
              await refreshContinuations(created.id);
              void refreshProductionSummary(created.id);
            }
          } catch {
            if (!cancelled) setConnectionError('还没有画布，点击“新建画布”后可以重试。');
          }
        }
      } else if (!cancelled) {
        setConnectionError('暂时无法连接画布服务。启动本地服务后可以重新加载。');
      }
      if (!cancelled) setLoading(false);
    });
    return () => { cancelled = true; };
  }, [applyCanvas, refreshCanvasBundle, refreshContinuations, refreshProductionSummary, refreshRuns, setCanvases, setCapabilities, setConnectionError, setLoading]);

  const updateWorkspace = useCallback((patch: Partial<WorkspaceMeta>) => {
    const next = { ...refs.workspaceRef.current, ...patch };
    refs.workspaceRef.current = next;
    setWorkspaceMeta(next);
    if (patch.story !== undefined) {
      const name = patch.story.trim() || '未命名故事';
      setCanvasName(name);
      refs.nameRef.current = name;
    }
    markDirty();
  }, [markDirty]);

  const handleCreate = useCallback(async () => {
    try {
      const created = await createCanvas('新故事 · 第1章');
      setCanvases((current) => [...current, created]);
      applyCanvas(created);
      updateWorkspace({ story: '新故事', chapter: '第1章', summary: '' });
      await refreshContinuations(created.id);
      void refreshProductionSummary(created.id);
      setConnectionError('');
    } catch (error) {
      setConnectionError(error instanceof Error ? error.message : '新建画布失败');
    }
  }, [applyCanvas, refreshContinuations, refreshProductionSummary, setCanvases, setConnectionError, updateWorkspace]);

  const handleSelectCanvas = useCallback(async (canvasId: string) => {
    if (canvasId === refs.activeIdRef.current) return;
    if (refs.dirtyRef.current || refs.composingRef.current) {
      const confirmed = window.confirm('当前画布有未保存改动。切换后会放弃这些改动，是否继续？');
      if (!confirmed) return;
    }
    try {
      const canvas = await getCanvas(canvasId);
      applyCanvas(canvas);
      await Promise.all([refreshRuns(canvas.id), refreshContinuations(canvas.id)]);
      void refreshProductionSummary(canvas.id);
    } catch (error) {
      setConnectionError(error instanceof Error ? error.message : '打开画布失败');
    }
  }, [applyCanvas, refreshContinuations, refreshProductionSummary, refreshRuns, setConnectionError]);

  const handleNameChange = (name: string) => {
    setCanvasName(name);
    refs.nameRef.current = name;
    markDirty();
  };

  useEffect(() => {
    if (!activeId) return;
    const timer = window.setInterval(async () => {
      if (refs.dirtyRef.current || refs.composingRef.current || refs.savePromisesRef.current.has(activeId)) {
        await Promise.all([refreshRuns(activeId), refreshContinuations(activeId)]);
        return;
      }
      try {
        const remote = await getCanvas(activeId);
        if (refs.activeIdRef.current !== activeId) return;
        if (remote.version > refs.versionRef.current && !refs.dirtyRef.current && !refs.composingRef.current && !refs.savePromisesRef.current.has(activeId)) applyCanvas(remote, true);
      } catch {
        // Polling is best-effort and must never replace a local draft.
      }
      if (refs.activeIdRef.current !== activeId) return;
      await Promise.all([refreshRuns(activeId), refreshContinuations(activeId)]);
    }, 3500);
    return () => window.clearInterval(timer);
  }, [activeId, applyCanvas, refreshContinuations, refreshRuns]);

  useEffect(() => {
    if (!activeId) return;
    const timer = window.setInterval(() => {
      void refreshProductionSummary(activeId);
    }, 15000);
    return () => window.clearInterval(timer);
  }, [activeId, refreshProductionSummary]);

  return { activeId, canvasName, workspaceMeta, applyCanvas, updateWorkspace, handleCreate, handleSelectCanvas, handleNameChange };
}

export type CanvasData = ReturnType<typeof useCanvasData>;
