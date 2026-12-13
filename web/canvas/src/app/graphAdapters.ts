import type { Connection, Edge } from '@xyflow/react';
import { autoCapabilityForNode, isCapabilitySelectable } from '../capabilities';
import { createFlowNode, toFlowNode } from '../graph';
import type { CanvasNodeData, CanvasNodeType, Capability, FlowNode } from '../types';
import { isStoryNodeType, isSectionNode, type StoryNodeData, type StoryNodeType } from '../workspace';

export const GENERATION_KINDS = new Set<CanvasNodeType>(['image', 'video', 'audio']);

export interface RawApiNode {
  id?: string;
  type?: string;
  position?: { x: number; y: number };
  data?: Record<string, unknown>;
}

function extendedData(data: CanvasNodeData, nodeType: StoryNodeType, patch: Partial<StoryNodeData> = {}): CanvasNodeData {
  return { ...data, ...patch, nodeType } as CanvasNodeData;
}

export function createWorkspaceNode(nodeType: StoryNodeType, position: { x: number; y: number }): FlowNode {
  if (nodeType !== 'document' && nodeType !== 'section') return createFlowNode(nodeType as CanvasNodeType, position);
  const fallback = createFlowNode('asset', position);
  const data = nodeType === 'document'
    ? extendedData(fallback.data, nodeType, { label: '新文档', content: '# 新文档\n\n记录这一章的故事、分镜或创作说明。', category: 'document', description: '' })
    : extendedData(fallback.data, nodeType, { label: '镜头分区', width: 620, height: 360, description: '拖入角色、分镜和视频卡到这个区域。' });
  return { ...fallback, data, zIndex: nodeType === 'section' ? -1 : 1 };
}

export function applyCapabilityDefaults(node: FlowNode, capabilities: Capability[]): FlowNode {
  if (!GENERATION_KINDS.has(node.data.nodeType)) return node;
  const capability = node.data.provider
    ? capabilities.find((item) => item.id === node.data.provider && item.node_types.includes(node.data.nodeType))
    : autoCapabilityForNode(capabilities, node.data.nodeType);
  if (!capability || !isCapabilitySelectable(capability, node.data.nodeType)) return node;
  const provider = node.data.provider || capability.id;
  const model = !node.data.model && capability.models.length === 1 ? capability.models[0].id : node.data.model;
  const mode = !node.data.mode && capability.modes.length === 1 ? capability.modes[0].id : node.data.mode;
  if (provider === node.data.provider && model === node.data.model && mode === node.data.mode) return node;
  return { ...node, data: { ...node.data, provider, model, mode } };
}

export function applyAudioCapabilityDefaults(node: FlowNode, capabilities: Capability[]): FlowNode {
  if (node.data.nodeType !== 'audio' || !node.data.provider) return node;
  const capability = capabilities.find((item) => item.id === node.data.provider && item.node_types.includes('audio'));
  if (!capability) return node;
  const current = node.data.options[node.data.provider] || {};
  const next = { ...current };
  let changed = false;
  for (const field of capability.fields) {
    if (field.default !== undefined && next[field.key] === undefined) {
      next[field.key] = field.default;
      changed = true;
    }
  }
  if (!changed) return node;
  return {
    ...node,
    data: {
      ...node.data,
      options: { ...node.data.options, [node.data.provider]: next },
    },
  };
}

export function toWorkspaceNode(raw: RawApiNode): FlowNode {
  const rawType = raw.type || raw.data?.nodeType;
  if (isStoryNodeType(rawType) && (rawType === 'document' || rawType === 'section')) {
    const fallback = createWorkspaceNode(rawType, raw.position || { x: 80, y: 80 });
    return {
      ...fallback,
      id: raw.id || fallback.id,
      position: raw.position || fallback.position,
      data: extendedData(fallback.data, rawType, (raw.data || {}) as Partial<StoryNodeData>),
      zIndex: rawType === 'section' ? -1 : 1,
    };
  }
  const node = toFlowNode(raw as never);
  const nodeType = (node.data.nodeType || rawType) as StoryNodeType;
  return isStoryNodeType(nodeType) ? { ...node, zIndex: nodeType === 'section' ? -1 : 1, data: node.data } : node;
}

export function styledEdges(edges: Edge[]): Edge[] {
  return edges.map((edge) => edge.targetHandle === 'related'
    ? { ...edge, type: 'smoothstep', className: `${edge.className || ''} related-edge`.trim(), style: { ...edge.style, stroke: '#71809a', strokeWidth: 1.4, strokeDasharray: '6 5' } }
    : edge);
}

export function isRelatedConnection(connection: Connection, nodes: FlowNode[]): boolean {
  if (!connection.source || !connection.target || connection.source === connection.target || connection.targetHandle !== 'related') return false;
  const source = nodes.find((node) => node.id === connection.source);
  const target = nodes.find((node) => node.id === connection.target);
  return Boolean(source && target && !isSectionNode(source) && !isSectionNode(target) && (!connection.sourceHandle || connection.sourceHandle === 'output'));
}
