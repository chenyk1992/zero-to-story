import { useState } from 'react';
import type { Run } from '../types';
import type { GenerationSnapshot } from '../workspace';
import { Icon } from '../Icon';

export type SnapshotView = GenerationSnapshot | Run['snapshot'];

export function SnapshotDetails({ snapshot, title = '本次成品使用的参数', frozen = false, initialExpanded = false, contentOnly = false }: { snapshot: SnapshotView; title?: string; frozen?: boolean; initialExpanded?: boolean; contentOnly?: boolean }) {
  const [open, setOpen] = useState(initialExpanded);
  const expanded = contentOnly || open;
  const parameters = snapshot.parameters || {};
  return (
    <div className="snapshot-details">
      {!contentOnly && <button type="button" className="snapshot-toggle" onClick={() => setOpen((value) => !value)} aria-expanded={expanded}><span><Icon name="settings" size={14} />{title}</span><small>{expanded ? '收起' : '查看'}<Icon name={expanded ? 'chevronUp' : 'chevronDown'} size={14} /></small></button>}
      {frozen && expanded && <p className="snapshot-frozen-note">以下是本次任务确认时保存的冻结输入，后续修改不会改变它。</p>}
      {expanded && <div className="snapshot-body"><div><b>提示词</b><p>{typeof snapshot.prompt === 'string' && snapshot.prompt.trim() ? snapshot.prompt : '原提示词未记录'}</p></div><FriendlySnapshot title="生成方式" values={{ provider: snapshot.provider, model: snapshot.model, mode: snapshot.mode }} /><FriendlySnapshot title="规格与参数" values={parameters} /><FriendlySnapshot title="输入素材" values={snapshot.inputs || {}} /></div>}
    </div>
  );
}

function FriendlySnapshot({ title, values }: { title: string; values: Record<string, unknown> }) {
  const entries = Object.entries(values).filter(([key]) => !/(hash|task|request|run.?id|node.?id|frozen_path|source_run_id)/i.test(key));
  if (!entries.length) return null;
  return <div className="friendly-snapshot"><b>{title}</b><dl>{entries.map(([key, value]) => <div key={key}><dt>{friendlyKey(key)}</dt><dd>{friendlyValue(value, key)}</dd></div>)}</dl></div>;
}

function friendlyKey(key: string): string {
  const labels: Record<string, string> = { duration: '时长', aspect_ratio: '画幅比例', megapixels: '像素预算', fps: '帧率', model: '模型', mode: '模式', provider: '生成方式', first_frame: '首帧', last_frame: '尾帧', reference_images: '图片参考', reference_videos: '视频参考', reference_audios: '音频参考', reference_image: '图片参考', reference_video: '视频参考', reference_audio: '音频参考', sampler_profile: '采样配置', steps: '采样步数', video_decode: '视频解码方式', seed: '随机种子', reference_image_size: '参考图尺寸', speaker: '声音角色', language: '语言', tempo: '语速', instruct: '语音风格指令', max_new_tokens: '最大新 token 数' };
  return labels[key] || key.replace(/_/g, ' ');
}

function friendlyValue(value: unknown, key = ''): string {
  if (value === undefined || value === null || value === '') return '未设置';
  if (Array.isArray(value)) {
    const items = value.map((item) => friendlyValue(item, key)).filter((item) => item !== '未设置');
    return items.length ? items.join('、') : '无';
  }
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    if ('kind' in record && ('name' in record || 'path' in record)) {
      const name = typeof record.name === 'string' && record.name ? record.name : typeof record.path === 'string' ? record.path.split(/[\\/]/).pop() : undefined;
      return name ? `${name}${record.kind ? `（${record.kind}）` : ''}` : '关联媒体';
    }
    return Object.entries(record).filter(([entryKey]) => !/(hash|frozen_path|source_run_id|request|task|run.?id|node.?id|path)/i.test(entryKey)).map(([entryKey, entryValue]) => `${friendlyKey(entryKey)}：${friendlyValue(entryValue, entryKey)}`).join('；') || '无';
  }
  return String(value);
}
