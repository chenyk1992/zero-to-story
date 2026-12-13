import { useMemo } from 'react';
import type { Edge } from '@xyflow/react';
import { capabilityLabel, commonKeys, connectionIssue, hasValue, isCapabilitySelectable, isFieldRequired, optionsForMode, selectionIssue } from '../capabilities';
import { outputForRun, resolveMediaOutput, sortRuns } from '../graph';
import type { Capability, CapabilityField, CanvasNodeType, FlowNode, Run } from '../types';
import { type HistoryEntry, type StoryNodeData } from '../workspace';
import { TARGET_LABELS } from './ConnectionLists';

export interface InspectorModelInput {
  node?: FlowNode;
  nodes: FlowNode[];
  edges: Edge[];
  capabilities: Capability[];
  runs: Run[];
  reorderedRun?: string;
}

function stableSnapshotValue(value: unknown): string {
  if (value === undefined || value === null || value === '') return '∅';
  if (Array.isArray(value)) return `[${value.map(stableSnapshotValue).join(',')}]`;
  if (typeof value === 'object') {
    return `{${Object.entries(value as Record<string, unknown>).sort(([left], [right]) => left.localeCompare(right)).map(([key, item]) => `${key}:${stableSnapshotValue(item)}`).join('|')}}`;
  }
  return JSON.stringify(value);
}

export function draftParameters(data: StoryNodeData) {
  return {
    ...data.options[data.provider],
    duration: data.duration,
    aspect_ratio: data.aspect_ratio,
    megapixels: data.megapixels,
  };
}

function draftDiffersFromRun(data: StoryNodeData, run?: Run): boolean {
  if (!run) return false;
  if (run.matches_current === false) return true;
  const snapshot = run.snapshot;
  if (snapshot.provider !== data.provider || snapshot.model !== data.model || snapshot.mode !== data.mode || snapshot.prompt !== data.prompt) return true;
  const currentParameters: Record<string, unknown> = draftParameters(data);
  const snapshotParameters = snapshot.parameters || {};
  const keys = new Set([...Object.keys(currentParameters), ...Object.keys(snapshotParameters)]);
  return [...keys].some((key) => stableSnapshotValue(currentParameters[key]) !== stableSnapshotValue(snapshotParameters[key]));
}

export function useInspectorModel(input: InspectorModelInput) {
  const { node, nodes, edges, capabilities, runs, reorderedRun } = input;
  const providerCaps = useMemo(() => capabilities.filter((capability) => capability.node_types.includes((node?.data.nodeType || 'video') as CanvasNodeType)), [capabilities, node?.data.nodeType]);
  const orderedRuns = useMemo(() => sortRuns(runs), [runs]);
  const orderedLatestRun = useMemo(() => orderedRuns.find((run) => run.node_id === node?.id), [orderedRuns, node?.id]);
  const orderedLatestSuccess = useMemo(() => orderedRuns.find((run) => run.node_id === node?.id && run.status === 'succeeded' && run.outputs?.length), [orderedRuns, node?.id]);
  const linkedMedia = useMemo(() => node ? resolveMediaOutput(node.id, nodes, edges, runs) : undefined, [node, nodes, edges, runs]);

  if (!node) return undefined;

  const currentCapability = providerCaps.find((capability) => capability.id === node.data.provider);
  const providerOptions = providerCaps.length
    ? [
      { value: '', label: '请选择生成方式', disabled: false },
      ...providerCaps.map((capability) => ({
        value: capability.id,
        label: capabilityLabel(capability),
        disabled: !isCapabilitySelectable(capability, (node?.data.nodeType || 'video') as CanvasNodeType),
      })),
      ...(node?.data.provider && !currentCapability
        ? [{ value: node.data.provider, label: `${node.data.provider}（当前配置不可用）`, disabled: true }]
        : []),
    ]
    : node?.data.provider
      ? [{ value: node.data.provider, label: `${node.data.provider}（等待能力信息）`, disabled: false }]
      : [{ value: '', label: '请选择生成方式', disabled: false }];
  const modelOptions = currentCapability?.models?.map((option) => ({ value: option.id, label: option.label })) || [];
  const modeOptions = currentCapability?.modes?.map((option) => ({ value: option.id, label: option.label })) || [];
  const applicable = (field: CapabilityField) => !field.modes || field.modes.includes(node?.data.mode || '');
  const parameters = node?.data.options[node.data.provider] ?? {};
  const activeFields = currentCapability?.fields.filter(applicable).map((field) => ({
    ...field, required: isFieldRequired(field, node?.data.mode ?? '', parameters),
    options: optionsForMode(field, node?.data.mode ?? ''),
  })) ?? [];
  const dynamicSpecFields = activeFields.filter((field) => field.group !== 'advanced' && !commonKeys.some((key) => key === field.key));
  const advancedFields = activeFields.filter((field) => field.group === 'advanced');
  const optionWarnings = currentCapability ? Object.entries(parameters).flatMap(([key, value]) => {
    if (value === undefined) return [];
    if (commonKeys.some((common) => common === key)) return [{ key, message: `专属参数不能覆盖 ${key}` }];
    if (!hasValue(value)) return [];
    const field = currentCapability.fields.find((item) => item.key === key);
    if (!field) return [{ key, message: `当前方式不支持参数 ${key}` }];
    if (!applicable(field)) return [{ key, message: `当前模式不支持${field.label}` }];
    const expectedType = field.type === 'select' || field.type === 'text' ? 'string' : field.type;
    if (typeof value !== expectedType || expectedType === 'number' && !Number.isFinite(value)) {
      return [{ key, message: `${field.label}的历史值类型无效` }];
    }
    return [];
  }) : [];
  const durationField = activeFields.find((field) => field.key === 'duration');
  const aspectField = activeFields.find((field) => field.key === 'aspect_ratio');
  const megapixelsField = activeFields.find((field) => field.key === 'megapixels');
  const unsupportedCommonFields = currentCapability && node
    ? commonKeys.filter((key) => hasValue(node.data[key]) && !activeFields.some((field) => field.key === key))
    : [];

  const data = node.data as unknown as StoryNodeData;
  const isGeneration = data.nodeType === 'image' || data.nodeType === 'video' || data.nodeType === 'audio';
  const hasInputSection = isGeneration && (data.nodeType !== 'audio' || data.mode === 'clone' || currentCapability?.input_rules?.[data.mode]?.allowed?.includes('reference_audios') || edges.some((edge) => edge.target === node.id && edge.targetHandle === 'reference_audio'));
  const isMusic = data.nodeType === 'audio' && data.provider === 'comfy-minimax-music';
  const referenceRunKey = orderedLatestRun ? `${node.id}:${orderedLatestRun.id}` : undefined;
  const draftChanged = Boolean((referenceRunKey && reorderedRun === referenceRunKey) || data.resultChanged || draftDiffersFromRun(data, orderedLatestRun));
  const effectiveRunStatus = orderedLatestRun?.status || data.runStatus;
  const effectiveRunError = orderedLatestRun?.error || data.runError;
  const handles = new Set(edges.filter((edge) => edge.target === node.id).map((edge) => edge.targetHandle ?? ''));
  const issue = optionWarnings[0]?.message
    ?? selectionIssue(data.provider, data.model, data.mode, data.nodeType as CanvasNodeType, capabilities, draftParameters(data), 'snapshot')
    ?? connectionIssue(currentCapability, data.mode, parameters, handles, TARGET_LABELS);
  const selectionReady = issue === undefined;
  const currentOutput = outputForRun(orderedLatestSuccess) || linkedMedia;
  const importPath = data.import_path ?? data.asset?.path ?? '';
  const originalAcceptedOutput = orderedLatestSuccess?.outputs?.[0];
  const hasAcceptedDerivedOutput = Boolean(originalAcceptedOutput && currentOutput && originalAcceptedOutput.path !== currentOutput.path);
  const historyEntries: HistoryEntry[] = [
    ...(hasAcceptedDerivedOutput && orderedLatestSuccess && originalAcceptedOutput ? [{
      id: `accepted-original-${orderedLatestSuccess.id}`,
      label: '原始生成版',
      asset: { path: originalAcceptedOutput.path, kind: originalAcceptedOutput.kind, name: originalAcceptedOutput.name || '原始生成版' },
      generation_snapshot: orderedLatestSuccess.snapshot,
      status: '原始生成版',
    }] : []),
    ...(data.history || []),
    ...(data.runHistory || [])
      .filter((run) => run.id !== orderedLatestSuccess?.id && run.status === 'succeeded' && run.outputs?.length)
      .map((run) => ({
        id: `run-${run.id}`,
        label: run.outputs[0].name || '历史成功成品',
        asset: { path: run.outputs[0].path, kind: run.outputs[0].kind, name: run.outputs[0].name || '历史成功成品' },
        generation_snapshot: run.snapshot,
        status: '历史成功',
      })),
  ];

  return {
    providerOptions, modelOptions, modeOptions, parameters, activeFields, dynamicSpecFields, advancedFields, optionWarnings,
    durationField, aspectField, megapixelsField, unsupportedCommonFields, currentCapability,
    orderedLatestRun, orderedLatestSuccess, linkedMedia,
    data, isGeneration, hasInputSection, isMusic, referenceRunKey, draftChanged, effectiveRunStatus, effectiveRunError,
    issue, selectionReady, currentOutput, importPath, hasAcceptedDerivedOutput, historyEntries,
  };
}

export type InspectorModel = NonNullable<ReturnType<typeof useInspectorModel>>;
