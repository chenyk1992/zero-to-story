import { useEffect, useRef } from 'react';
import { mediaUrl } from '../api';
import { outputForRun } from '../graph';
import type { Run, RunOutput } from '../types';
import { Icon } from '../Icon';

export function PreviewModal({ run, onClose }: { run: Run; onClose: () => void }) {
  const dialogRef = usePreviewDialog(onClose);
  const output = outputForRun(run);
  if (!output) return null;
  return (
    <div className="preview-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={dialogRef} className="preview-modal" role="dialog" aria-modal="true" aria-label="成品预览">
        <div className="preview-modal-head"><div><h2>{output.name || '最近生成的成品'}</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="关闭预览"><Icon name="close" /></button></div>
        <div className="preview-modal-content">{renderMedia(output, output.name || '生成媒体')}</div>
        <div className="preview-modal-foot"><span>{output.path === run.outputs?.[0]?.path ? '生成成品' : '审片采用版本'}</span><span>{run.snapshot.provider || '默认方式'} · {run.snapshot.model || '默认模型'}</span></div>
      </div>
    </div>
  );
}

export function MediaModal({ output, onClose }: { output: RunOutput; onClose: () => void }) {
  const dialogRef = usePreviewDialog(onClose);
  return (
    <div className="preview-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={dialogRef} className="preview-modal" role="dialog" aria-modal="true" aria-label="素材预览">
        <div className="preview-modal-head"><div><h2>{output.name || '关联媒体'}</h2></div><button type="button" className="icon-button" onClick={onClose} aria-label="关闭预览"><Icon name="close" /></button></div>
        <div className="preview-modal-content">{renderMedia(output, output.name || '关联媒体')}</div>
        <div className="preview-modal-foot"><span>原始媒体 · 只读预览</span><span>{output.kind.startsWith('image') ? '图片' : output.kind.startsWith('video') ? '视频' : isAudioOutput(output) ? '音频' : '媒体'}</span></div>
      </div>
    </div>
  );
}

function usePreviewDialog(onClose: () => void) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialogRef.current?.querySelector<HTMLButtonElement>('button')?.focus();
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeRef.current(); }
      if (event.key === 'Tab') {
        const targets = dialogRef.current?.querySelectorAll<HTMLElement>('button, video[controls], audio[controls], a[href], [tabindex="0"]');
        if (!targets?.length) return;
        const first = targets[0];
        const last = targets[targets.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener('keydown', handleKey, true);
    return () => { document.removeEventListener('keydown', handleKey, true); if (previousFocus?.isConnected) previousFocus.focus(); };
  }, []);
  return dialogRef;
}

function renderMedia(output: RunOutput, label: string) {
  const kind = output.kind.toLowerCase();
  if (kind.startsWith('image') || /\.(png|jpe?g|webp|gif)$/i.test(output.path)) return <img src={mediaUrl(output.path)} alt={label} loading="lazy" />;
  if (isAudioOutput(output)) return <audio src={mediaUrl(output.path)} controls preload="metadata" />;
  return <video src={mediaUrl(output.path)} controls preload="metadata" />;
}

function isAudioOutput(output: RunOutput): boolean {
  return output.kind.toLowerCase().startsWith('audio') || /\.(mp3|wav|m4a|aac|ogg|flac)$/i.test(output.path);
}
