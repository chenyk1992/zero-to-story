import { useState, type Ref } from 'react';
import { mediaUrl } from '../api';
import { assetToOutput } from '../graph';
import type { HistoryEntry, Run, RunOutput } from '../types';
import type { StoryNodeData } from '../workspace';
import { Icon } from '../Icon';
import { Section } from './InspectorFields';
import { SnapshotDetails } from './SnapshotDetails';

export function OutputPreview({ output, title, status, help, onOpen, sectionRef }: { output: Run['outputs'][number]; title: string; status: string; help: string; onOpen: () => void; sectionRef?: Ref<HTMLElement> }) {
  const [measuredDuration, setMeasuredDuration] = useState<{ path: string; durationMs: number }>();
  if (!output) return null;
  const isImage = output.kind.startsWith('image') || /\.(png|jpe?g|webp|gif)$/i.test(output.path);
  const isAudio = output.kind.startsWith('audio') || /\.(mp3|wav|m4a|aac|ogg|flac)$/i.test(output.path);
  const durationMs = output.metadata?.duration_ms ?? (measuredDuration?.path === output.path ? measuredDuration.durationMs : undefined);
  const materials = output.metadata?.review_materials;
  return (
    <section ref={sectionRef} className="preview-section">
      <div className="section-title"><h3><Icon name={isImage ? 'image' : isAudio ? 'audio' : 'film'} size={15} />{title}</h3><span className="success-badge">{status}</span></div>
      <button className="preview-card" type="button" onClick={onOpen}>
        {isImage ? <img src={mediaUrl(output.path)} alt={output.name || '生成图片'} /> : isAudio ? <span className="preview-audio-placeholder"><Icon name="audio" size={32} /><span>{output.name || '音频素材'}</span></span> : <video src={mediaUrl(output.path)} muted preload="metadata" onLoadedMetadata={(event) => { const video = event.currentTarget; if (video.duration > 0) { setMeasuredDuration({ path: output.path, durationMs: video.duration * 1000 }); video.currentTime = Math.min(0.05, video.duration / 2); } }} />}
        <span className="preview-overlay"><Icon name={isImage ? 'expand' : isAudio ? 'play' : 'play'} size={13} />{isImage ? '查看原图' : isAudio ? '播放音频' : '播放视频'}</span>
      </button>
      <p className="field-help">{help}</p>
      {!isImage && typeof durationMs === 'number' && <p className="field-help">实际时长 {(durationMs / 1000).toFixed(2)} 秒</p>}
      {isImage && output.metadata?.width && output.metadata?.height && <p className="field-help">实际尺寸 {output.metadata.width} × {output.metadata.height}{output.metadata.has_transparency ? ' · 含透明区域' : ''}{output.metadata.steps ? ` · ${output.metadata.steps} 步` : ''}</p>}
      {materials?.status === 'ready' && <div className="review-materials">
        <p className="field-help">待审材料已就绪 · 内容仍需实际观看确认</p>
        {materials.artifacts?.silent_video && <a href={mediaUrl(materials.artifacts.silent_video.path)} target="_blank" rel="noreferrer">打开无声候选</a>}
        {materials.artifacts?.contact_sheet && <a href={mediaUrl(materials.artifacts.contact_sheet.path)} target="_blank" rel="noreferrer">查看抽样图</a>}
        {materials.artifacts?.tail_sheet && <a href={mediaUrl(materials.artifacts.tail_sheet.path)} target="_blank" rel="noreferrer">查看末3帧</a>}
        {materials.artifacts?.tail_frame && <a href={mediaUrl(materials.artifacts.tail_frame.path)} target="_blank" rel="noreferrer">查看精确末帧</a>}
      </div>}
      {materials?.status === 'failed' && <p className="field-help">待审材料准备未完成，原片已保留，可直接播放原片检查。</p>}
    </section>
  );
}

export function HistoryPreviewList({ entries, onOpen }: { entries: HistoryEntry[]; onOpen: (output: RunOutput) => void }) {
  const usable = entries.filter((entry) => Boolean(entry.asset?.path));
  const [expanded, setExpanded] = useState(false);
  if (!usable.length) return null;
  return (
    <Section title={`历史版本（${usable.length}）`} className="archive-section history-section">
      <button className="collapse-button archive-toggle" type="button" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded}><span>{expanded ? '收起历史版本' : '展开历史版本'}</span><Icon name={expanded ? 'chevronUp' : 'chevronDown'} size={15} /></button>
      {expanded && <div className="history-inspector-list">
        {usable.map((entry) => {
          const output = assetToOutput(entry.asset);
          if (!output) return null;
          return <div className="history-inspector-item" key={entry.id}>
            <OutputPreview output={output} title={entry.label || '历史成品'} status={entry.status || '只读历史'} help={entry.source_path ? `来源 · ${entry.source_path.split(/[\\/]/).pop()}` : '历史成品只用于预览，不会替换当前草稿。'} onOpen={() => onOpen(output)} />
            {entry.generation_snapshot && <SnapshotDetails snapshot={entry.generation_snapshot} title="历史成品使用的参数" />}
          </div>;
        })}
      </div>}
    </Section>
  );
}

export function DerivedOutputList({ outputs, onOpen }: { outputs: StoryNodeData['derived_outputs']; onOpen: (output: RunOutput) => void }) {
  const usable = (outputs || []).filter((entry) => Boolean(entry.asset?.path));
  const [expanded, setExpanded] = useState(false);
  if (!usable.length) return null;
  return (
    <Section title={`派生输出（${usable.length}）`} className="archive-section derived-section">
      <button className="collapse-button archive-toggle" type="button" onClick={() => setExpanded((value) => !value)} aria-expanded={expanded}><span>{expanded ? '收起派生输出' : '展开派生输出'}</span><Icon name={expanded ? 'chevronUp' : 'chevronDown'} size={15} /></button>
      {expanded && <div className="history-inspector-list">
        {usable.map((entry) => {
          const output = assetToOutput(entry.asset);
          if (!output) return null;
          return <div className="history-inspector-item" key={entry.id}>
            <OutputPreview output={output} title={entry.label || '派生成品'} status="只读输出" help="派生输出可以作为下游组件的独立输入，不会替换当前成品。" onOpen={() => onOpen(output)} />
          </div>;
        })}
      </div>}
    </Section>
  );
}
