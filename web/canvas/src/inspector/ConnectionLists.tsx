import { useState } from 'react';
import type { Edge } from '@xyflow/react';
import { sortRuns } from '../graph';
import type { FlowNode, Run } from '../types';
import { categoryLabelForNode, isSectionNode, type StoryNodeData } from '../workspace';
import { Icon } from '../Icon';
import type { InspectorProps } from './InspectorProps';
import { Section } from './InspectorFields';

export const TARGET_LABELS: Record<string, string> = {
  first_frame: '首帧',
  last_frame: '尾帧',
  reference_image: '图片参考',
  reference_video: '视频参考',
  reference_audio: '音频参考',
};

export function IncomingSources({ node, nodes, edges, runs, onSelectNode, onMoveReference }: Pick<InspectorProps, 'node' | 'nodes' | 'edges' | 'runs' | 'onSelectNode' | 'onMoveReference'>) {
  if (!node) return null;
  const incoming = edges.filter((edge) => edge.target === node.id && edge.targetHandle !== 'related');
  if (!incoming.length) return <p className="muted-note input-empty-note"><Icon name="link" size={14} />还没有接入素材。可以从其他节点右侧的圆点拖到这里。</p>;
  const references = incoming.filter((edge) => edge.targetHandle === 'reference_image');
  let referenceNumber = 0;
  return (
    <div className="source-list">
      {incoming.map((edge) => {
        const source = nodes.find((item) => item.id === edge.source);
        const derivedId = edge.sourceHandle?.startsWith('output:') ? edge.sourceHandle.slice('output:'.length) : '';
        const derived = derivedId ? source?.data.derived_outputs?.find((item) => item.id === derivedId) : undefined;
        const sourceLabel = derived ? `${source?.data.label || '未知节点'} · ${derived.label || '派生输出'}` : (source?.data.label || '未知节点');
        const isReference = edge.targetHandle === 'reference_image';
        const sourceRun = sortRuns(runs).find((run) => run.node_id === edge.source && run.status === 'succeeded'
          && (!edge.data?.source_run_id || run.id === edge.data.source_run_id));
        const count = derived || edge.data?.require_accept ? 1 : Math.max(1, sourceRun?.outputs.filter((output) => output.kind === 'image').length || 0);
        const firstNumber = referenceNumber + 1;
        if (isReference) referenceNumber += count;
        const referenceLabel = count === 1 ? `图 ${firstNumber}` : `图 ${firstNumber}–${referenceNumber}`;
        const position = references.findIndex((item) => item.id === edge.id);
        return (
          <div key={edge.id}>
          <button className="source-chip" type="button" onClick={() => source && onSelectNode(source.id)}>
            <Icon name="link" size={14} />
            <span>{isReference ? `${referenceLabel} · ` : ''}{sourceLabel}</span>
            <small><Icon name="arrowUpRight" size={12} />{TARGET_LABELS[edge.targetHandle || ''] || '输入'}</small>
          </button>
          {isReference && onMoveReference && <div className="reference-order">
            <button type="button" disabled={position === 0} onClick={() => onMoveReference(edge.id, -1)} aria-label={`${referenceLabel}上移`}>上移</button>
            <button type="button" disabled={position === references.length - 1} onClick={() => onMoveReference(edge.id, 1)} aria-label={`${referenceLabel}下移`}>下移</button>
          </div>}
          </div>
        );
      })}
    </div>
  );
}

export function RelatedComponents({ node, nodes, edges, onSelectNode }: Pick<InspectorProps, 'node' | 'nodes' | 'edges' | 'onSelectNode'>) {
  const [collapsed, setCollapsed] = useState(true);
  if (!node) return null;
  const related = Array.from(new Map(edges
    .filter((edge) => edge.targetHandle === 'related' && (edge.source === node.id || edge.target === node.id))
    .map((edge) => {
      const incoming = edge.target === node.id;
      const other = nodes.find((item) => item.id === (incoming ? edge.source : edge.target));
      return other && !isSectionNode(other) ? { id: `${edge.id}-${other.id}`, node: other, direction: incoming ? '来自' : '关联到' } : undefined;
    })
    .filter((item): item is { id: string; node: FlowNode; direction: string } => Boolean(item))
    .map((item) => [`${item.node.id}-${item.direction}`, item] as const)).values());

  return (
    <Section title={`关联组件${related.length ? `（${related.length}）` : ''}`} className="related-section">
      <button className="collapse-button related-toggle" type="button" onClick={() => setCollapsed((value) => !value)} aria-expanded={!collapsed}>
        <span>{collapsed ? '展开关联组件' : '收起关联组件'}</span><Icon name={collapsed ? 'chevronDown' : 'chevronUp'} size={15} />
      </button>
      {!collapsed && (related.length ? (
        <div className="source-list related-list">
          {related.map(({ id, node: other, direction }) => {
            const otherData = other.data as unknown as StoryNodeData;
            return (
              <button className="source-chip related-chip" type="button" key={id} onClick={() => onSelectNode(other.id)}>
                <Icon name="link" size={14} />
                <span className="related-chip-copy"><strong>{otherData.label || '未命名组件'}</strong><small>{categoryLabelForNode({ data: otherData })}{otherData.panel_id ? ` · ${otherData.panel_id}` : ''}</small></span>
                <small className="related-direction">{direction}</small>
              </button>
            );
          })}
        </div>
      ) : <p className="muted-note">还没有资料关联。可以把其他组件的输出圆点拖到这个组件左侧的“关联”端口。</p>)}
    </Section>
  );
}
