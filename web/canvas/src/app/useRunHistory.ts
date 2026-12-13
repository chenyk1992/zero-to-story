import { useCallback, useState, type Dispatch, type SetStateAction } from 'react';
import { getContinuations, getProductionMetrics, getRuns } from '../api';
import { resolveMediaOutput } from '../graph';
import type { FlowNode, ProductionSummary, Run, RunOutput } from '../types';
import type { ContinuationLoadState, ContinuationSummary } from '../ContinuationStatus';
import { summarizeContinuations } from '../continuations';
import type { CanvasRefs } from './canvasRefs';
import { decorateNodes, latestSuccessfulRun } from './runPresentation';

export function useRunHistory(refs: CanvasRefs, setNodes: Dispatch<SetStateAction<FlowNode[]>>) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [continuationState, setContinuationState] = useState<ContinuationLoadState>('loading');
  const [continuationSummary, setContinuationSummary] = useState<ContinuationSummary>();
  const [productionSummary, setProductionSummary] = useState<ProductionSummary>();
  const [previewRun, setPreviewRun] = useState<Run>();
  const [previewMedia, setPreviewMedia] = useState<RunOutput>();

  refs.runsRef.current = runs;

  const refreshRuns = useCallback(async (canvasId: string) => {
    // Slow history requests must finish before the next poll starts. Otherwise
    // every response can be invalidated by the shorter polling interval.
    if (refs.runsInFlightRef.current?.canvasId === canvasId) return;
    const requestNumber = ++refs.runsRequestRef.current;
    refs.runsInFlightRef.current = { canvasId, requestNumber };
    try {
      const response = await getRuns(canvasId);
      if (refs.activeIdRef.current !== canvasId || requestNumber !== refs.runsRequestRef.current) return;
      const nextRuns = response.runs || [];
      setRuns(nextRuns);
      setNodes((current) => decorateNodes(current, refs.edgesRef.current, nextRuns, (nodeId, requestedOutput) => {
        if (requestedOutput) {
          setPreviewMedia(requestedOutput);
          return;
        }
        const success = latestSuccessfulRun(nextRuns, nodeId);
        if (success) setPreviewRun(success);
        else {
          // Resolve against the latest node ref when the preview is clicked.
          // Importing a replacement asset must never reopen a stale closure.
          const media = resolveMediaOutput(nodeId, refs.nodesRef.current, refs.edgesRef.current, nextRuns);
          if (media) setPreviewMedia(media);
        }
      }));
    } catch {
      // The canvas remains usable when run history is temporarily unavailable.
    } finally {
      if (refs.runsInFlightRef.current?.requestNumber === requestNumber) {
        refs.runsInFlightRef.current = undefined;
      }
    }
  }, [setNodes]);

  const refreshContinuations = useCallback(async (canvasId: string) => {
    const requestNumber = ++refs.continuationsRequestRef.current;
    const continuations = await Promise.allSettled([getContinuations(canvasId)]);
    if (refs.activeIdRef.current !== canvasId || requestNumber !== refs.continuationsRequestRef.current) return;
    if (continuations[0].status === 'fulfilled') {
      setContinuationSummary(summarizeContinuations(continuations[0].value));
      setContinuationState('available');
    } else {
      setContinuationSummary(undefined);
      setContinuationState('unavailable');
    }
  }, []);

  const refreshProductionSummary = useCallback(async (canvasId: string) => {
    const requestNumber = ++refs.productionRequestRef.current;
    try {
      const production = await getProductionMetrics(canvasId);
      if (refs.activeIdRef.current !== canvasId || requestNumber !== refs.productionRequestRef.current) return;
      setProductionSummary(production);
    } catch {
      if (refs.activeIdRef.current !== canvasId || requestNumber !== refs.productionRequestRef.current) return;
      setProductionSummary(undefined);
    }
  }, []);

  const resetRunHistory = useCallback(() => {
    refs.runsRequestRef.current += 1;
    refs.continuationsRequestRef.current += 1;
    refs.productionRequestRef.current += 1;
    setRuns([]);
    setContinuationSummary(undefined);
    setProductionSummary(undefined);
    setContinuationState('loading');
  }, []);

  return {
    runs, continuationState, continuationSummary, productionSummary, previewRun, previewMedia,
    setRuns, setPreviewRun, setPreviewMedia,
    refreshRuns, refreshContinuations, refreshProductionSummary, resetRunHistory,
  };
}

export type RunHistory = ReturnType<typeof useRunHistory>;
