import { ContinuationStatus, type ContinuationLoadState, type ContinuationSummary } from '../ContinuationStatus';
import { Icon } from '../Icon';
import type { Canvas, FlowNode, ProductionSummary } from '../types';
import { isSectionNode, mediaCountForNode, type StoryNodeData, type WorkspaceMeta } from '../workspace';
import type { SaveState } from './useDraftSave';

export interface TopBarProps {
  canvases: Canvas[];
  activeId?: string;
  currentCanvas?: Canvas;
  connectionError: string;
  saveState: SaveState;
  saveError: string;
  continuationState: ContinuationLoadState;
  continuationSummary?: ContinuationSummary;
  productionSummary?: ProductionSummary;
  storyInfoOpen: boolean;
  onSelectCanvas: (canvasId: string) => void;
  onCreate: () => void;
  onRefreshContinuations?: () => void;
  onToggleStoryInfo: () => void;
  onRetrySave: () => void;
}

function nowLabel(value?: string): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
}

export function TopBar(props: TopBarProps) {
  const { canvases, activeId, currentCanvas, connectionError, saveState, saveError, continuationState, continuationSummary, productionSummary, storyInfoOpen } = props;
  const statusLabel = saveState === 'saving' ? '保存中' : saveState === 'dirty' ? '待保存' : saveState === 'conflict' ? '版本冲突' : saveState === 'error' ? '保存失败' : '已保存';
  const statusClass = saveState === 'saved' ? 'status-saved' : saveState === 'conflict' || saveState === 'error' ? 'status-error' : saveState === 'saving' ? 'status-saving' : 'status-dirty';
  return (
    <header className="topbar">
      <div className="topbar-title"><div className="app-mark"><Icon name="film" size={20} /></div><strong>导演工作台</strong></div>
      <div className="canvas-switcher">
        <select value={activeId || ''} onChange={(event) => props.onSelectCanvas(event.target.value)} disabled={!canvases.length} aria-label="选择画布">
          {!canvases.length && <option value="">未连接</option>}
          {canvases.map((canvas) => <option key={canvas.id} value={canvas.id}>{canvas.name || '未命名画布'}</option>)}
        </select>
        <button className="new-canvas-button" type="button" onClick={props.onCreate} title="新建故事画布" aria-label="新建画布"><Icon name="plus" /><span>新建</span></button>
      </div>
      <div className="topbar-actions">
        {connectionError && <span className="connection-note" title={connectionError}>服务提示</span>}
        <span className={`save-indicator ${statusClass}`} role="status" title={saveState === 'saved' ? `已自动保存 ${nowLabel(currentCanvas?.updated_at)}` : saveError || statusLabel}><Icon name={saveState === 'saved' ? 'check' : saveState === 'error' || saveState === 'conflict' ? 'alert' : 'history'} size={14} /><span>{statusLabel}</span></span>
        <ContinuationStatus state={continuationState} summary={continuationSummary} productionSummary={productionSummary} onRefresh={props.onRefreshContinuations} />
        <button className={`inspector-toggle${storyInfoOpen ? ' active' : ''}`} type="button" onClick={props.onToggleStoryInfo} aria-label="章节信息" aria-expanded={storyInfoOpen} title="编辑故事与章节信息"><Icon name="info" /><span>章节信息</span></button>
        {saveError && <button className="save-error-button" type="button" title={saveError} onClick={props.onRetrySave}>重试</button>}
      </div>
    </header>
  );
}

export interface StoryMetaBarProps {
  workspaceMeta: WorkspaceMeta;
  nodes: FlowNode[];
  onUpdate: (patch: Partial<WorkspaceMeta>) => void;
}

export function StoryMetaBar({ workspaceMeta, nodes, onUpdate }: StoryMetaBarProps) {
  return (
    <section className="story-meta-bar" aria-label="故事章节信息">
      <label className="story-meta-field story-title-field"><span>故事标题</span><input value={workspaceMeta.story} onChange={(event) => onUpdate({ story: event.target.value })} placeholder="例如：雨夜归途" /></label>
      <label className="story-meta-field story-chapter-field"><span>章节</span><input value={workspaceMeta.chapter} onChange={(event) => onUpdate({ chapter: event.target.value })} placeholder="第1章" /></label>
      <label className="story-meta-field story-summary-field"><span>章节摘要</span><input value={workspaceMeta.summary} onChange={(event) => onUpdate({ summary: event.target.value })} placeholder="这一章发生了什么？" /></label>
      <span className="story-meta-count">{nodes.filter((node) => !isSectionNode(node)).length} 个组件 · {nodes.reduce((count, node) => count + mediaCountForNode({ data: node.data as unknown as StoryNodeData }), 0)} 份已有媒体 · {nodes.filter((node) => isSectionNode(node)).length} 个分区</span>
    </section>
  );
}
