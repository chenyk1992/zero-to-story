import { useCallback, useEffect, useState } from 'react';
import {
  applyEdgeChanges,
  applyNodeChanges,
  type Connection,
  type Edge,
  type EdgeChange,
  type NodeChange,
  type Viewport,
} from '@xyflow/react';
import { addCanvasEdge, DEFAULT_VIEWPORT, isValidConnection, moveReferenceEdge, normalizeEdges } from '../graph';
import type { Capability, FlowNode } from '../types';
import type { StoryNodePatch, StoryNodeType } from '../workspace';
import type { CanvasRefs } from './canvasRefs';
import { applyAudioCapabilityDefaults, applyCapabilityDefaults, createWorkspaceNode, isRelatedConnection, styledEdges, toWorkspaceNode, type RawApiNode } from './graphAdapters';

export interface GraphEditingDeps {
  capabilities: Capability[];
  markDirty: () => void;
  saveCanvas: (force?: boolean) => Promise<boolean>;
  setConnectionError: (message: string) => void;
}

export function useGraphEditing(refs: CanvasRefs, deps: GraphEditingDeps) {
  const { capabilities, markDirty, saveCanvas, setConnectionError } = deps;
  const [nodes, setNodes] = useState<FlowNode[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [viewport, setViewport] = useState<Viewport>(DEFAULT_VIEWPORT);
  const [selectedId, setSelectedId] = useState<string>();
  const [isComposing, setIsComposing] = useState(false);

  refs.nodesRef.current = nodes;
  refs.edgesRef.current = edges;
  refs.viewportRef.current = viewport;
  refs.selectedIdRef.current = selectedId;

  const selectNode = useCallback((id?: string) => {
    if (refs.selectedIdRef.current === id) return;
    refs.selectedIdRef.current = id;
    setSelectedId(id);
    markDirty();
  }, [markDirty]);

  useEffect(() => {
    if (!capabilities.length) return;
    setNodes((current) => {
      let changed = false;
      const next = current.map((node) => {
        const routed = applyCapabilityDefaults(node, capabilities);
        const hydrated = refs.pendingAudioDefaultsRef.current.has(node.id)
          ? applyAudioCapabilityDefaults(routed, capabilities)
          : routed;
        if (refs.pendingAudioDefaultsRef.current.has(node.id) && hydrated.data.provider) refs.pendingAudioDefaultsRef.current.delete(node.id);
        if (hydrated !== node) changed = true;
        return hydrated;
      });
      if (changed) markDirty();
      return next;
    });
  }, [capabilities, markDirty]);

  const updateNodeById = useCallback((id: string, patch: StoryNodePatch) => {
    const selected = refs.nodesRef.current.find((node) => node.id === id);
    if (!selected) return;
    const changedAudioProvider = selected.data.nodeType === 'audio'
      && patch.provider !== undefined && patch.provider !== selected.data.provider;
    if (changedAudioProvider) refs.pendingAudioDefaultsRef.current.delete(id);
    const next = refs.nodesRef.current.map((node) => {
      if (node.id !== id) return node;
      const updated = { ...node, data: { ...node.data, ...patch, resultChanged: Boolean(node.data.latestSuccessfulRun) } };
      return changedAudioProvider ? applyAudioCapabilityDefaults(updated, capabilities) : updated;
    });
    refs.nodesRef.current = next;
    setNodes(next);
    markDirty();
  }, [capabilities, markDirty]);

  const updateNodeOptions = useCallback((id: string, provider: string, key: string, value: string | number | boolean | undefined) => {
    const node = refs.nodesRef.current.find((item) => item.id === id);
    if (!node) return;
    updateNodeById(id, { options: { ...node.data.options, [provider]: { ...node.data.options[provider], [key]: value } } });
  }, [updateNodeById]);

  const setNodeComposing = useCallback((id: string, composing: boolean) => {
    if (composing) refs.composingNodesRef.current.add(id);
    else refs.composingNodesRef.current.delete(id);
    refs.composingRef.current = refs.composingNodesRef.current.size > 0;
    setIsComposing(refs.composingRef.current);
    if (refs.saveTimerRef.current) window.clearTimeout(refs.saveTimerRef.current);
    if (!refs.composingRef.current && refs.dirtyRef.current) {
      refs.saveTimerRef.current = window.setTimeout(() => void saveCanvas(), 250);
    }
  }, [saveCanvas]);

  const addNodeAt = useCallback((nodeType: StoryNodeType, position: { x: number; y: number }) => {
    const routed = applyCapabilityDefaults(createWorkspaceNode(nodeType, position), capabilities);
    const node = applyAudioCapabilityDefaults(routed, capabilities);
    if (nodeType === 'audio' && !node.data.provider) refs.pendingAudioDefaultsRef.current.add(node.id);
    setNodes((current) => [...current, node]);
    refs.selectedIdRef.current = node.id;
    setSelectedId(node.id);

    markDirty();
  }, [capabilities, markDirty]);

  const removeNodeById = useCallback((id: string) => {
    setNodes((current) => current.filter((node) => node.id !== id));
    setEdges((current) => current.filter((edge) => edge.source !== id && edge.target !== id));
    refs.selectedIdRef.current = undefined;
    setSelectedId(undefined);

    markDirty();
  }, [markDirty]);

  const resetEditingState = useCallback(() => {
    refs.composingNodesRef.current.clear();
    refs.composingRef.current = false;
    setIsComposing(false);
    refs.pendingAudioDefaultsRef.current.clear();
  }, []);

  const hydrateGraph = useCallback((rawGraph: Record<string, unknown>, nextViewport: Viewport | undefined, preserveSelection: boolean) => {
    const nextEdges = styledEdges(normalizeEdges(Array.isArray(rawGraph.edges) ? rawGraph.edges as never[] : undefined));
    const rawNodes = Array.isArray(rawGraph.nodes) ? rawGraph.nodes as RawApiNode[] : [];
    const nextNodes = rawNodes.map(toWorkspaceNode);
    setNodes(nextNodes);
    setEdges(nextEdges);
    refs.nodesRef.current = nextNodes;
    refs.edgesRef.current = nextEdges;
    setViewport(nextViewport || DEFAULT_VIEWPORT);
    const nextSelection = preserveSelection && refs.selectedIdRef.current && nextNodes.some((node) => node.id === refs.selectedIdRef.current) ? refs.selectedIdRef.current : Array.isArray(rawGraph.selection) ? rawGraph.selection[0] as string | undefined : undefined;
    refs.selectedIdRef.current = nextSelection;
    setSelectedId(nextSelection);
  }, []);

  const handleNodesChange = useCallback((changes: NodeChange<FlowNode>[]) => {
    setNodes((current) => applyNodeChanges(changes, current) as FlowNode[]);
    const selectionChanges = changes.filter((change) => change.type === 'select');
    if (selectionChanges.length) {
      const selectedChange = [...selectionChanges].reverse().find((change) => change.type === 'select' && change.selected);
      if (selectedChange && 'id' in selectedChange) {
        selectNode(selectedChange.id);
      } else if (selectionChanges.some((change) => change.type === 'select' && !change.selected && 'id' in change && change.id === refs.selectedIdRef.current)) {
        selectNode(undefined);
      }
    }
    if (changes.some((change) => ['add', 'remove', 'position', 'replace'].includes(change.type))) markDirty();
  }, [markDirty, selectNode]);

  const handleEdgesChange = useCallback((changes: EdgeChange[]) => {
    setEdges((current) => {
      const nextEdges = applyEdgeChanges(changes, current);
      refs.edgesRef.current = nextEdges;
      return nextEdges;
    });
    if (changes.some((change) => change.type !== 'select')) markDirty();
  }, [markDirty]);

  const handleConnect = useCallback((connection: Connection) => {
    if (isRelatedConnection(connection, refs.nodesRef.current) || isValidConnection(connection, refs.nodesRef.current)) {
      setConnectionError('');
      setEdges((current) => {
        const nextEdges = styledEdges(addCanvasEdge(current, connection));
        refs.edgesRef.current = nextEdges;
        return nextEdges;
      });
      markDirty();
    }
  }, [markDirty, setConnectionError]);

  const handleViewportChange = useCallback((nextViewport: Viewport) => {
    const previous = refs.viewportRef.current;
    const unchanged = Math.abs(previous.x - nextViewport.x) < 0.01
      && Math.abs(previous.y - nextViewport.y) < 0.01
      && Math.abs(previous.zoom - nextViewport.zoom) < 0.0001;
    setViewport(nextViewport);
    refs.viewportRef.current = nextViewport;
    if (!unchanged) markDirty();
  }, [markDirty]);

  const handleDeleteNodes = useCallback((deleted: FlowNode[]) => {
    const deletedIds = new Set(deleted.map((node) => node.id));
    setEdges((current) => current.filter((edge) => !deletedIds.has(edge.source) && !deletedIds.has(edge.target)));
    if (deletedIds.has(refs.selectedIdRef.current || '')) {
      refs.selectedIdRef.current = undefined;
      setSelectedId(undefined);
    }
    markDirty();
  }, [markDirty]);

  const moveReference = useCallback((edgeId: string, direction: -1 | 1) => {
    setEdges((current) => moveReferenceEdge(current, edgeId, direction));
    markDirty();
  }, [markDirty]);

  return {
    nodes, edges, viewport, selectedId, isComposing, setNodes,
    selectNode, updateNodeById, updateNodeOptions, setNodeComposing, addNodeAt, removeNodeById,
    resetEditingState, hydrateGraph,
    handleNodesChange, handleEdgesChange, handleConnect, handleViewportChange, handleDeleteNodes, moveReference,
  };
}

export type GraphEditing = ReturnType<typeof useGraphEditing>;
