import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from 'react';
import {
  Background,
  ConnectionMode,
  MiniMap,
  Panel,
  ReactFlow,
  useNodesInitialized,
  useReactFlow,
  useUpdateNodeInternals,
  type Connection,
  type Edge,
  type EdgeChange,
  type NodeChange,
  type Viewport,
} from '@xyflow/react';
import { Icon } from '../Icon';
import { connectionPresentation } from '../connectionFocus';
import { isValidConnection } from '../graph';
import type { FlowNode, Run, RunOutput } from '../types';
import { isSectionNode, type StoryNodeType } from '../workspace';
import { Palette } from '../Palette';
import { ShotOverview } from '../ShotOverview';
import { CanvasNode, nodeTypes } from '../CanvasNode';
import { isRelatedConnection } from './graphAdapters';

export interface WorkspaceProps {
  nodes: FlowNode[];
  edges: Edge[];
  runs: Run[];
  viewport: Viewport;
  selectedId?: string;
  onAddNode: (type: StoryNodeType, position: { x: number; y: number }) => void;
  onSelectNode: (id?: string) => void;
  onFocusNode: (id: string) => void;
  onPreview: (id: string, output?: RunOutput) => void;
  onNodesChange: (changes: NodeChange<FlowNode>[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  onConnect: (connection: Connection) => void;
  onViewportChange: (viewport: Viewport) => void;
  onDeleteNodes: (nodes: FlowNode[]) => void;
}

export function Workspace(props: WorkspaceProps) {
  const { screenToFlowPosition, fitView, zoomIn, zoomOut, zoomTo } = useReactFlow();
  const flowShellRef = useRef<HTMLElement>(null);
  const [paletteCollapsed, setPaletteCollapsed] = useState(() => window.innerWidth <= 1050);
  const [minimapOpen, setMinimapOpen] = useState(false);
  const [view, setView] = useState<'canvas' | 'shots'>('canvas');
  const [tool, setTool] = useState<'select' | 'hand'>('select');
  const [searchRequest, setSearchRequest] = useState(0);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [addMenuOpen, setAddMenuOpen] = useState(false);
  const shortcutButtonRef = useRef<HTMLButtonElement>(null);
  const addButtonRef = useRef<HTMLButtonElement>(null);
  const toolbarRef = useRef<HTMLDivElement>(null);
  const [connectionFocus, setConnectionFocus] = useState<{ id: string; pulse: number }>();
  const presentation = useMemo(() => connectionPresentation(
    props.nodes.map((node) => ({ ...node, selected: node.id === props.selectedId })),
    props.edges, connectionFocus?.id, connectionFocus?.pulse, props.viewport.zoom,
  ), [props.nodes, props.edges, props.selectedId, connectionFocus, props.viewport.zoom]);
  const focusedConnection = presentation.focus;
  const clearConnectionFocus = useCallback(() => setConnectionFocus(undefined), []);
  const highlightConnection = (id: string) => {
    setConnectionFocus((current) => ({ id, pulse: (current?.pulse || 0) + 1 }));
    props.onSelectNode(undefined);
  };
  useEffect(() => {
    if (!focusedConnection) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !event.defaultPrevented) clearConnectionFocus();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [focusedConnection?.edge.id, clearConnectionFocus]);
  useEffect(() => {
    const query = window.matchMedia('(max-width: 1050px)');
    const handleResize = () => setPaletteCollapsed(query.matches);
    query.addEventListener('change', handleResize);
    return () => query.removeEventListener('change', handleResize);
  }, []);
  const focusNode = (id: string) => {
    setView('canvas');
    clearConnectionFocus();
    if (window.innerWidth <= 1050) setPaletteCollapsed(true);
    props.onFocusNode(id);
    // Allow the inline editor to mount before focusing the card.
    window.requestAnimationFrame(() => void fitView({ nodes: [{ id }], padding: 0.3, maxZoom: 1.05, duration: 280 }));
  };
  const onDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    const type = event.dataTransfer.getData('application/x-canvas-node') as StoryNodeType;
    if (!type || !['document', 'section', 'asset', 'image', 'video', 'audio'].includes(type)) return;
    clearConnectionFocus();
    if (window.innerWidth <= 1050) setPaletteCollapsed(true);
    props.onAddNode(type, screenToFlowPosition({ x: event.clientX, y: event.clientY }));
  };
  const addFromPalette = (type: StoryNodeType) => {
    const bounds = flowShellRef.current?.getBoundingClientRect();
    if (!bounds) return;
    clearConnectionFocus();
    setView('canvas');
    setAddMenuOpen(false);
    if (window.innerWidth <= 1050) setPaletteCollapsed(true);
    // The canvas renderer can be hidden in shot overview. Use its visible shell
    // and the shared viewport instead of measuring the hidden React Flow DOM.
    const center = { x: (bounds.width / 2 - props.viewport.x) / props.viewport.zoom, y: (bounds.height / 2 - props.viewport.y) / props.viewport.zoom };
    props.onAddNode(type, { x: center.x - 160, y: center.y - 80 });
  };
  const openSearch = () => {
    setPaletteCollapsed(false);
    setSearchRequest((request) => request + 1);
  };
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.isComposing || event.ctrlKey || event.metaKey || event.altKey || document.querySelector('[aria-modal="true"]')) return;
      const target = event.target instanceof Element ? event.target : null;
      if (target?.closest('input, textarea, select, [contenteditable="true"], [role="textbox"]')) return;
      if (event.key === 'Escape') {
        if (shortcutsOpen) { setShortcutsOpen(false); shortcutButtonRef.current?.focus(); }
        if (addMenuOpen) { setAddMenuOpen(false); addButtonRef.current?.focus(); }
        return;
      }
      if (event.key === '/') { event.preventDefault(); openSearch(); }
      else if (event.key === '?') { event.preventDefault(); setShortcutsOpen((open) => !open); setAddMenuOpen(false); }
      else if (view === 'canvas' && !event.repeat) {
        const key = event.key.toLowerCase();
        if (key === 'v') setTool('select');
        else if (key === 'h') setTool('hand');
        else if (key === 'f') {
          event.preventDefault();
          void fitView({ ...(event.shiftKey && props.selectedId ? { nodes: [{ id: props.selectedId }], maxZoom: 1.05 } : {}), padding: 0.2, duration: 280 });
        }
        else if (event.key === '0') { event.preventDefault(); void zoomTo(1, { duration: 220 }); }
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [view, shortcutsOpen, addMenuOpen, props.selectedId, fitView, zoomTo]);
  useEffect(() => {
    if (!shortcutsOpen && !addMenuOpen) return;
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && !toolbarRef.current?.contains(event.target)) { setShortcutsOpen(false); setAddMenuOpen(false); }
    };
    document.addEventListener('pointerdown', closeOutside);
    return () => document.removeEventListener('pointerdown', closeOutside);
  }, [shortcutsOpen, addMenuOpen]);
  return (
    <>
      <Palette nodes={props.nodes} selectedId={props.selectedId} searchRequest={searchRequest} onAdd={addFromPalette} onSelect={focusNode} collapsed={paletteCollapsed} onToggle={() => {
        setPaletteCollapsed((collapsed) => !collapsed);
      }} />
      <div className="workbench-stage">
      <div className="workspace-toolbar" ref={toolbarRef}>
        <div className="workspace-view-switch" role="group" aria-label="工作区视图">
          <button type="button" className={view === 'canvas' ? 'active' : ''} aria-pressed={view === 'canvas'} onClick={() => setView('canvas')}><Icon name="grid" size={16} />节点画布</button>
          <button type="button" className={view === 'shots' ? 'active' : ''} aria-pressed={view === 'shots'} onClick={() => { setView('shots'); clearConnectionFocus(); }}><Icon name="storyboard" size={16} />镜头总览</button>
        </div>
        <div className="workspace-toolbar-actions">
          <button type="button" onClick={openSearch} aria-label="查找组件" title="查找组件 /"><Icon name="search" size={16} /><span>查找</span><kbd>/</kbd></button>
          <button ref={shortcutButtonRef} type="button" aria-label="快捷键帮助" title="快捷键 ?" aria-expanded={shortcutsOpen} onClick={() => { setShortcutsOpen((open) => !open); setAddMenuOpen(false); }}><Icon name="keyboard" size={17} /></button>
          <button ref={addButtonRef} className="workspace-add-button" type="button" aria-expanded={addMenuOpen} onClick={() => { setAddMenuOpen((open) => !open); setShortcutsOpen(false); }}><Icon name="plus" size={16} /><span>添加</span><Icon name="chevronDown" size={12} /></button>
        </div>
        {addMenuOpen && <div className="workspace-add-menu" aria-label="添加组件">
          {(['document', 'section', 'asset', 'image', 'video', 'audio'] as const).map((type, index) => <button type="button" key={type} onClick={() => addFromPalette(type)}><Icon name={type} size={17} /><span>{['故事文档', '镜头分区', '参考素材', '图片创作', '视频镜头', '音乐与配音'][index]}</span></button>)}
          <small>添加后编辑草稿，再确认生成</small>
        </div>}
        {shortcutsOpen && <div className="shortcut-popover" aria-label="画布快捷键">
          <div className="shortcut-popover-head"><strong>更顺手地创作</strong><button type="button" aria-label="关闭快捷键帮助" onClick={() => { setShortcutsOpen(false); shortcutButtonRef.current?.focus(); }}><Icon name="close" size={16} /></button></div>
          <dl>{[['V', '选择与移动组件'], ['H', '抓手平移画布'], ['Space', '按住临时平移'], ['F', '查看全部组件'], ['Shift F', '定位选中组件'], ['0', '恢复 100%'], ['/', '搜索组件'], ['Delete', '删除选中组件或连线']].map(([key, label]) => <div key={key}><dt>{label}</dt><dd><kbd>{key}</kbd></dd></div>)}</dl>
          <p>编辑文字时不会触发画布快捷键。</p>
        </div>}
      </div>
      <section ref={flowShellRef} className="flow-shell" style={{ '--overview-label-size': `${Math.min(96, 10 / props.viewport.zoom)}px`, '--connection-ring': `${2 / props.viewport.zoom}px`, '--connection-gap': `${5 / props.viewport.zoom}px`, '--connection-label-size': `${11 / props.viewport.zoom}px`, '--connection-label-offset': `${27 / props.viewport.zoom}px` } as CSSProperties} onDrop={onDrop} onDragOver={(event) => { event.preventDefault(); event.dataTransfer.dropEffect = 'copy'; }}>
        {view === 'shots' && <ShotOverview nodes={props.nodes} edges={props.edges} runs={props.runs} selectedId={props.selectedId} onSelect={focusNode} onLocate={focusNode} onPreview={props.onPreview} onAdd={() => addFromPalette('video')} />}
        <div className="flow-viewport" hidden={view !== 'canvas'}>
        <ReactFlow<FlowNode, Edge>
          nodes={presentation.nodes}
          edges={presentation.edges}
          nodeTypes={nodeTypes}
          onNodesChange={props.onNodesChange}
          onEdgesChange={(changes) => {
            props.onEdgesChange(changes);
            const chosen = changes.find((change) => change.type === 'select' && change.selected);
            if (chosen && 'id' in chosen) highlightConnection(chosen.id);
            else if (changes.some((change) => 'id' in change && change.id === connectionFocus?.id && (change.type === 'remove' || change.type === 'select' && !change.selected))) clearConnectionFocus();
          }}
          onConnect={props.onConnect}
          onEdgeClick={(_, edge) => highlightConnection(edge.id)}
          onNodeClick={(_, node) => { clearConnectionFocus(); if (window.innerWidth <= 1050) setPaletteCollapsed(true); props.onSelectNode(node.id); }}
          onPaneClick={() => { clearConnectionFocus(); props.onSelectNode(undefined); }}
          onNodesDelete={props.onDeleteNodes}
          onMoveEnd={(_, nextViewport) => props.onViewportChange(nextViewport)}
          isValidConnection={(connection) => isRelatedConnection(connection as Connection, props.nodes) || isValidConnection(connection as Connection, props.nodes)}
          connectionMode={ConnectionMode.Strict}
          minZoom={0.04}
          maxZoom={2}
          deleteKeyCode={view === 'canvas' && !shortcutsOpen && !addMenuOpen ? ['Backspace', 'Delete'] : null}
          snapToGrid
          snapGrid={[16, 16]}
          nodesDraggable={tool === 'select'}
          nodesConnectable={tool === 'select'}
          panOnDrag={tool === 'hand' ? true : [1, 2]}
          selectionOnDrag={tool === 'select'}
          panActivationKeyCode="Space"
          selectionKeyCode="Shift"
          viewport={props.viewport}
          fitView={false}
          proOptions={{ hideAttribution: true }}
          className={`main-flow${props.viewport.zoom < 0.4 ? ' is-overview' : ''}${focusedConnection ? ' has-connection-focus' : ''}`}
        >
          <FlowInternalsSync nodes={props.nodes} />
          <Background color="#3a3e45" gap={24} size={1} />
          <Panel position="top-left" className="canvas-tool-modes" role="group" aria-label="画布工具">
            <button type="button" aria-label="选择工具" aria-pressed={tool === 'select'} title="选择与移动 · V" onClick={() => setTool('select')}><Icon name="cursor" size={17} /></button>
            <button type="button" aria-label="抓手工具" aria-pressed={tool === 'hand'} title="抓手平移 · H" onClick={() => setTool('hand')}><Icon name="hand" size={17} /></button>
            <span>{tool === 'select' ? '选择' : '平移'}</span>
          </Panel>
          <Panel position="bottom-left" className="view-controls">
            <button type="button" onClick={() => void zoomOut({ duration: 180 })} aria-label="缩小" title="缩小"><Icon name="zoomOut" /></button>
            <button type="button" onClick={() => void zoomTo(1, { duration: 220 })} className="zoom-value" title="恢复 100%" aria-label="恢复 100%">{Math.round(props.viewport.zoom * 100)}%</button>
            <button type="button" onClick={() => void zoomIn({ duration: 180 })} aria-label="放大" title="放大"><Icon name="zoomIn" /></button>
            <span className="control-divider" />
            <button type="button" onClick={() => void fitView({ padding: 0.12, duration: 320 })} aria-label="全局概览" title="全局概览"><Icon name="fit" /></button>
            <button type="button" disabled={!props.selectedId} onClick={() => { if (props.selectedId) focusNode(props.selectedId); }} aria-label="定位选中组件" title="定位选中 · Shift F"><Icon name="search" size={16} /></button>
            <button type="button" onClick={() => setMinimapOpen((open) => !open)} aria-label="缩略地图" aria-pressed={minimapOpen} title="缩略地图"><Icon name="layers" /></button>
          </Panel>
          {minimapOpen && <MiniMap nodeColor={(node) => {
            const kind = (node.data as unknown as { nodeType?: string } | undefined)?.nodeType;
            return kind === 'video' ? '#b8a5db' : kind === 'image' ? '#9cbddc' : kind === 'audio' ? '#d5ae76' : kind === 'asset' ? '#b3a286' : kind === 'document' ? '#8e98ae' : '#465160';
          }} maskColor="rgba(21, 23, 25, 0.72)" position="bottom-right" />}
          <Panel position="bottom-right" className="canvas-statusbar"><span>{props.nodes.filter((node) => !isSectionNode(node)).length} 张卡片</span><span className="connection-legend"><i className="input-line" />实际输入<i className="reference-line" />资料关联</span></Panel>
          {focusedConnection && <Panel position="top-left" className="connection-focus-panel">
            <div className="connection-focus-heading"><span><Icon name="link" size={15} />{focusedConnection.related ? '资料关联' : '实际输入'}</span><button type="button" className="icon-button" onClick={clearConnectionFocus} aria-label="取消连线高亮" title="取消高亮 · Esc"><Icon name="close" size={15} /></button></div>
            <div className="connection-endpoints" role="status">
              <button type="button" onClick={() => focusNode(focusedConnection.source.id)} title={`定位起点：${focusedConnection.source.data.label}`}><small>起点</small><strong>{focusedConnection.source.data.label}</strong></button>
              <Icon name="chevronRight" size={16} />
              <button type="button" onClick={() => focusNode(focusedConnection.target.id)} title={`定位终点：${focusedConnection.target.data.label}`}><small>终点</small><strong>{focusedConnection.target.data.label}</strong></button>
            </div>
            <div className="connection-focus-footer"><span>{focusedConnection.related ? '仅作资料关联，不参与生成输入' : '起点的输出作为终点的生成输入'}</span><button type="button" onClick={() => void fitView({ nodes: [{ id: focusedConnection.source.id }, { id: focusedConnection.target.id }], padding: { top: '230px', bottom: '60px', left: '50px', right: '50px' }, maxZoom: 1, duration: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 360 })}><Icon name="fit" size={14} />查看两端</button></div>
          </Panel>}
        </ReactFlow>
        {!props.nodes.length && <div className="canvas-empty-state"><div className="empty-state-icon"><Icon name="film" size={32} /></div><small>从一个想法，开始一场创作</small><h2>你的下一个故事，从这里开始</h2><p>先写故事、放入参考，或直接创建第一个镜头。<br />用连线把创作需要的内容连接起来。</p><div className="empty-actions"><button type="button" onClick={() => addFromPalette('document')}><Icon name="document" />写故事</button><button type="button" onClick={() => addFromPalette('asset')}><Icon name="asset" />添加参考</button><button type="button" onClick={() => addFromPalette('video')}><Icon name="video" />创建镜头</button></div><span>自动保存草稿 · 确认后才会生成</span></div>}
        </div>
      </section>
      </div>
    </>
  );
}

function FlowInternalsSync({ nodes }: { nodes: FlowNode[] }) {
  const nodesInitialized = useNodesInitialized({ includeHiddenNodes: true });
  const updateNodeInternals = useUpdateNodeInternals();
  const handleSignature = nodes.map((node) => `${node.id}:${node.data.nodeType}:${node.data.mode || ''}`).join('|');
  const nodeIds = useMemo(() => nodes.map((node) => node.id), [handleSignature]);

  useEffect(() => {
    if (!nodesInitialized || !nodeIds.length) return;
    const frame = window.requestAnimationFrame(() => updateNodeInternals(nodeIds));
    return () => window.cancelAnimationFrame(frame);
  }, [handleSignature, nodeIds, nodesInitialized, updateNodeInternals]);

  return null;
}
