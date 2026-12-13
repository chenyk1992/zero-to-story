import { useState } from 'react';
import { ReactFlowProvider } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import './styles.css';
import { hasExecutableSelection } from './capabilities';
import { Icon } from './Icon';
import { NodeEditingProvider } from './NodeEditing';
import { Inspector } from './Inspector';
import type { StoryNodePatch } from './workspace';
import { GENERATION_KINDS } from './app/graphAdapters';
import { PreviewModal, MediaModal } from './app/PreviewModals';
import { StoryMetaBar, TopBar } from './app/TopBar';
import { useAssetImport } from './app/useAssetImport';
import { useAutosave } from './app/useAutosave';
import { useCanvasCatalog } from './app/useCanvasCatalog';
import { useCanvasData } from './app/useCanvasData';
import { useCanvasRefs } from './app/canvasRefs';
import { useConnectionStatus } from './app/useConnectionStatus';
import { useDraftSave } from './app/useDraftSave';
import { useGraphEditing } from './app/useGraphEditing';
import { useNodeExecution } from './app/useNodeExecution';
import { useRunHistory } from './app/useRunHistory';
import { Workspace } from './app/WorkspaceCanvas';
import './workbench.css';

function App() {
  const refs = useCanvasRefs();
  const catalog = useCanvasCatalog();
  const status = useConnectionStatus();
  const save = useDraftSave(refs, catalog);
  const graph = useGraphEditing(refs, {
    capabilities: catalog.capabilities,
    markDirty: save.markDirty,
    saveCanvas: save.saveCanvas,
    setConnectionError: status.setConnectionError,
  });
  const runs = useRunHistory(refs, graph.setNodes);
  const data = useCanvasData(refs, {
    setCanvases: catalog.setCanvases,
    setCapabilities: catalog.setCapabilities,
    setConnectionError: status.setConnectionError,
    setLoading: status.setLoading,
    markDirty: save.markDirty,
    resetSaved: save.resetSaved,
    setVersion: save.setVersion,
    hydrateGraph: graph.hydrateGraph,
    resetEditingState: graph.resetEditingState,
    refreshRuns: runs.refreshRuns,
    refreshContinuations: runs.refreshContinuations,
    refreshProductionSummary: runs.refreshProductionSummary,
    resetRunHistory: runs.resetRunHistory,
  });
  const execution = useNodeExecution(refs, {
    saveCanvas: save.saveCanvas,
    saveBlocked: save.saveBlocked,
    setNodes: graph.setNodes,
    setRuns: runs.setRuns,
  });
  const assets = useAssetImport(refs, {
    updateNodeById: graph.updateNodeById,
    setConnectionError: status.setConnectionError,
  });
  useAutosave(refs, save.saveCanvas, {
    activeId: data.activeId,
    dirty: save.dirty,
    nodes: graph.nodes,
    edges: graph.edges,
    viewport: graph.viewport,
    canvasName: data.canvasName,
    workspaceMeta: data.workspaceMeta,
  });
  const [storyInfoOpen, setStoryInfoOpen] = useState(false);

  const { activeId, workspaceMeta } = data;
  const { nodes, edges, selectedId, isComposing } = graph;
  const { capabilities } = catalog;
  const { connectionError, loading } = status;

  // Keep an unmount/blur from an old canvas from editing a reused node ID.
  const updateCurrentCanvasNode = (id: string, patch: StoryNodePatch) => {
    if (refs.activeIdRef.current === activeId) graph.updateNodeById(id, patch);
  };
  const setCurrentCanvasComposing = (id: string, composing: boolean) => {
    if (refs.activeIdRef.current === activeId) graph.setNodeComposing(id, composing);
  };
  const renderNodeSettings = (id: string) => {
    const node = nodes.find((item) => item.id === id);
    if (!node) return null;
    return <Inspector key={`${activeId}:${id}`} embedded node={node} nodes={nodes} edges={edges} capabilities={capabilities} runs={runs.runs}
      canExecute={Boolean(activeId && !isComposing && !execution.submittingNodes.has(`${activeId}:${id}`) && GENERATION_KINDS.has(node.data.nodeType) && hasExecutableSelection(node.data.provider, node.data.model, node.data.mode, node.data.nodeType, capabilities, node.data.options[node.data.provider] || {}))}
      saveBlocked={save.saveBlocked}
      onUpdate={(patch) => updateCurrentCanvasNode(id, patch)}
      onUpdateOptions={(provider, key, value) => graph.updateNodeOptions(id, provider, key, value)}
      onMoveReference={graph.moveReference}
      onSelectNode={graph.selectNode}
      onRemove={() => graph.removeNodeById(id)}
      onExecute={() => void execution.handleExecute(id)}
      onUploadAsset={(file) => assets.handleUploadAsset(id, file)}
      onImportAssetPath={() => assets.handleImportPath(id)}
      onCompositionChange={(composing) => setCurrentCanvasComposing(id, composing)}
      onOpenPreview={runs.setPreviewRun} onOpenMedia={runs.setPreviewMedia} />;
  };
  const currentCanvas = catalog.canvases.find((canvas) => canvas.id === activeId);

  return (
    <main className="app-shell">
      <TopBar
        canvases={catalog.canvases}
        activeId={activeId}
        currentCanvas={currentCanvas}
        connectionError={connectionError}
        saveState={save.saveState}
        saveError={save.saveError}
        continuationState={runs.continuationState}
        continuationSummary={runs.continuationSummary}
        productionSummary={runs.productionSummary}
        storyInfoOpen={storyInfoOpen}
        onSelectCanvas={(canvasId) => void data.handleSelectCanvas(canvasId)}
        onCreate={() => void data.handleCreate()}
        onRefreshContinuations={activeId ? () => {
          void Promise.all([runs.refreshContinuations(activeId), runs.refreshProductionSummary(activeId)]);
        } : undefined}
        onToggleStoryInfo={() => setStoryInfoOpen((open) => !open)}
        onRetrySave={save.retrySave}
      />
      {storyInfoOpen && <StoryMetaBar workspaceMeta={workspaceMeta} nodes={nodes} onUpdate={data.updateWorkspace} />}
      <div className="workspace">
        <NodeEditingProvider value={{ updateNode: updateCurrentCanvasNode, setComposing: setCurrentCanvasComposing, renderSettings: renderNodeSettings, finishEditing: () => graph.selectNode(undefined) }}><ReactFlowProvider>
          <Workspace
            key={activeId}
            nodes={nodes}
            edges={edges}
            runs={runs.runs}
            viewport={graph.viewport}
            selectedId={selectedId}
            onAddNode={graph.addNodeAt}
            onSelectNode={graph.selectNode}
            onFocusNode={graph.selectNode}
            onPreview={(_id, output) => { if (output) runs.setPreviewMedia(output); }}
            onNodesChange={graph.handleNodesChange}
            onEdgesChange={graph.handleEdgesChange}
            onConnect={graph.handleConnect}
            onViewportChange={graph.handleViewportChange}
            onDeleteNodes={graph.handleDeleteNodes}
          />
        </ReactFlowProvider></NodeEditingProvider>
      </div>
      {loading && <div className="loading-overlay"><div className="loader-ring" /><span>正在打开画布…</span></div>}
      {connectionError && !activeId && !loading && <div className="connection-overlay"><div className="connection-card"><div className="connection-icon"><Icon name="link" size={28} /></div><h2>画布服务暂时未连接</h2><p>{connectionError}</p><button type="button" onClick={() => window.location.reload()}>重新连接</button></div></div>}
      {runs.previewRun && <PreviewModal run={runs.previewRun} onClose={() => runs.setPreviewRun(undefined)} />}
      {!runs.previewRun && runs.previewMedia && <MediaModal output={runs.previewMedia} onClose={() => runs.setPreviewMedia(undefined)} />}
    </main>
  );
}

export default App;
