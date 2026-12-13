import type { Edge } from '@xyflow/react';
import { outputForRun, resolveMediaOutput, sortRuns } from '../graph';
import type { FlowNode, PreviewInfo, Run, RunOutput } from '../types';
import { GENERATION_KINDS } from './graphAdapters';

export function latestSuccessfulRun(runs: Run[], nodeId: string): Run | undefined {
  return sortRuns(runs).find((run) => run.node_id === nodeId && run.status === 'succeeded' && run.outputs?.length);
}

export function latestRun(runs: Run[], nodeId: string): Run | undefined {
  return sortRuns(runs).find((run) => run.node_id === nodeId);
}

function firstOutput(run?: Run): RunOutput | undefined {
  return outputForRun(run);
}

export function decorateNodes(nodes: FlowNode[], edges: Edge[], runs: Run[], onPreview: (nodeId: string, output?: RunOutput) => void): FlowNode[] {
  const runsByNode = new Map<string, Run[]>();
  for (const run of sortRuns(runs)) {
    const history = runsByNode.get(run.node_id) || [];
    history.push(run);
    runsByNode.set(run.node_id, history);
  }
  return nodes.map((node) => {
    const media = resolveMediaOutput(node.id, nodes, edges, runs);
    if (!GENERATION_KINDS.has(node.data.nodeType) && !media) return node;
    const nodeRuns = runsByNode.get(node.id) || [];
    const last = nodeRuns[0];
    const runHistory = nodeRuns.filter((run) => run.status === 'succeeded' && run.outputs?.length);
    const success = runHistory[0];
    const output = firstOutput(success) || media;
    const preview: PreviewInfo | undefined = output ? { runId: success?.id || `asset-${node.id}`, output } : undefined;
    return {
      ...node,
      data: {
        ...node.data,
        runStatus: last?.status,
        runError: last?.error,
        resultChanged: last?.matches_current === false,
        latestPreview: preview,
        latestSuccessfulRun: success,
        runHistory,
        onPreview: preview ? (requestedOutput) => onPreview(node.id, requestedOutput) : undefined,
      },
    };
  });
}
