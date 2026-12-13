import { useState } from 'react';
import type { Run } from '../types';
import { Icon } from '../Icon';
import { SnapshotDetails } from './SnapshotDetails';

export const RUN_STATUS_LABELS: Record<string, string> = {
  queued: '已确认',
  pending_agent: '已确认，待 Agent 执行',
  running: '生成中',
  succeeded: '生成完成',
  failed: '执行失败',
  unknown: '远端状态待核实',
  cancelled: '已取消未提交任务',
};

export function TaskRecords({ run, embedded, initialExpanded }: { run: Run; embedded: boolean; initialExpanded: boolean }) {
  const [expanded, setExpanded] = useState(false);
  const label = RUN_STATUS_LABELS[run.status] || run.status;
  if (!embedded) return <>
    <RunSummary run={run} />
    <SnapshotDetails snapshot={run.snapshot} title={`本次任务实际使用的输入 · ${label}`} frozen initialExpanded={initialExpanded} />
  </>;
  const showStatus = run.status !== 'succeeded' || run.review && run.review.decision !== 'ACCEPT' || run.attention_state && run.attention_state !== 'active';
  return <>
    {showStatus && <RunSummary run={run} />}
    <div className="node-task-records">
      <button type="button" className="snapshot-toggle" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded} aria-label={`任务记录：${label}`}>
        <span><Icon name="history" size={14} />任务记录</span><small>{label}<Icon name={expanded ? 'chevronUp' : 'chevronDown'} size={14} /></small>
      </button>
      {expanded && <div className="node-task-body">
        {!showStatus && <RunSummary run={run} />}
        <SnapshotDetails snapshot={run.snapshot} frozen contentOnly />
      </div>}
    </div>
  </>;
}

export function RunSummary({ run }: { run: Run }) {
  const stages: Record<string, string> = { input_validation: '检查输入', upload: '上传素材', submit: '提交生成', generation: '生成', collection: '收集结果', media_validation: '检查媒体' };
  const decisions: Record<string, string> = { ACCEPT: '已采用', REJECT: '需要修复', INCONCLUSIVE: '需要局部复核' };
  const attentionLabels: Record<string, string> = { paused: '已暂停', abandoned: '已放弃' };
  const attention = run.attention_state && run.attention_state !== 'active'
    ? ` · ${attentionLabels[run.attention_state] || '需要关注'}${run.attention_reason ? `：${run.attention_reason}` : ''}`
    : '';
  return <div className={`run-summary run-${run.status}`}><span className="run-summary-dot" /><span>{RUN_STATUS_LABELS[run.status] || run.status}{run.stage ? ` · ${stages[run.stage] || run.stage}` : ''}{run.review ? ` · ${decisions[run.review.decision]}` : ''}{attention}</span>{run.outputs?.length > 0 && <small>{run.outputs.length} 个输出</small>}</div>;
}
