import { useCallback, useState, type Dispatch, type SetStateAction } from 'react';
import { executeNode } from '../api';
import type { FlowNode, Run } from '../types';
import type { CanvasRefs } from './canvasRefs';
import { GENERATION_KINDS } from './graphAdapters';
import { latestRun } from './runPresentation';

const NON_REEXECUTABLE_STATUSES = new Set(['pending_agent', 'queued', 'running', 'unknown']);

function requestId(): string {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export interface NodeExecutionDeps {
  saveCanvas: (force?: boolean) => Promise<boolean>;
  saveBlocked: boolean;
  setNodes: Dispatch<SetStateAction<FlowNode[]>>;
  setRuns: Dispatch<SetStateAction<Run[]>>;
}

export function useNodeExecution(refs: CanvasRefs, deps: NodeExecutionDeps) {
  const { saveCanvas, saveBlocked, setNodes, setRuns } = deps;
  const [submittingNodes, setSubmittingNodes] = useState(new Set<string>());

  const handleExecute = useCallback(async (nodeId: string) => {
    const node = refs.nodesRef.current.find((item) => item.id === nodeId);
    const canvasId = refs.activeIdRef.current;
    if (!node || !canvasId || !GENERATION_KINDS.has(node.data.nodeType) || saveBlocked || refs.composingRef.current) return;
    if (NON_REEXECUTABLE_STATUSES.has(latestRun(refs.runsRef.current, node.id)?.status || node.data.runStatus || '')) return;
    const submissionKey = `${canvasId}:${nodeId}`;
    if (refs.submissionsRef.current.has(submissionKey)) return;
    refs.submissionsRef.current.add(submissionKey);
    setSubmittingNodes(new Set(refs.submissionsRef.current));
    try {
      const saved = await saveCanvas(true);
      if (refs.activeIdRef.current !== canvasId || !saved || refs.dirtyRef.current || saveBlocked || refs.composingRef.current) return;
      const savedVersion = refs.versionRef.current;
      const run = await executeNode(canvasId, node.id, savedVersion, requestId());
      if (refs.activeIdRef.current !== canvasId) return;
      setRuns((current) => [run, ...current.filter((item) => item.id !== run.id)]);
      setNodes((current) => current.map((item) => item.id === node.id ? { ...item, data: { ...item.data, runStatus: run.status, runError: run.error, resultChanged: run.matches_current === false } } : item));
    } catch (error) {
      if (refs.activeIdRef.current !== canvasId) return;
      const message = error instanceof Error ? error.message : '执行请求失败';
      setNodes((current) => current.map((item) => item.id === node.id ? { ...item, data: { ...item.data, runStatus: 'failed', runError: message } } : item));
    } finally {
      refs.submissionsRef.current.delete(submissionKey);
      setSubmittingNodes(new Set(refs.submissionsRef.current));
    }
  }, [saveBlocked, saveCanvas, setNodes, setRuns]);

  return { submittingNodes, handleExecute };
}

export type NodeExecution = ReturnType<typeof useNodeExecution>;
