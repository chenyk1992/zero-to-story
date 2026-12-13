import { useRef, useState, type ChangeEvent } from 'react';
import type { CanvasNodeType, FlowNode, Run } from './types';
import { CATEGORY_OPTIONS, type GenerationSnapshot, type StoryNodeData, type StoryNodePatch, type StoryNodeType } from './workspace';
import { Icon } from './Icon';
import type { InspectorProps } from './inspector/InspectorProps';
import { CapabilityFieldEditor, NumberField, Section, SelectField, SettingsDetails, TextField } from './inspector/InspectorFields';
import { IncomingSources, RelatedComponents } from './inspector/ConnectionLists';
import { DerivedOutputList, HistoryPreviewList, OutputPreview } from './inspector/MediaPreview';
import { TaskRecords } from './inspector/RunRecords';
import { SnapshotDetails } from './inspector/SnapshotDetails';
import { useInspectorModel } from './inspector/useInspectorModel';
import './inspector.css';

const KIND_LABELS: Record<CanvasNodeType, string> = {
  asset: '素材组件',
  image: '图片创作卡',
  video: '视频创作卡',
  audio: '音频生成卡',
};
const STORY_KIND_LABELS: Record<StoryNodeType, string> = { ...KIND_LABELS, document: '文档组件', section: '分区组件' };

export function Inspector({ embedded = false, node, nodes, edges, capabilities, runs, canExecute, saveBlocked, onUpdate, onUpdateOptions, onMoveReference, onSelectNode, onRemove, onExecute, onUploadAsset, onImportAssetPath, onCompositionChange, onOpenPreview, onOpenMedia, onClose }: InspectorProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const promptRef = useRef<HTMLElement>(null);
  const inputRef = useRef<HTMLElement>(null);
  const routeRef = useRef<HTMLElement>(null);
  const outputRef = useRef<HTMLElement>(null);
  const [reorderedRun, setReorderedRun] = useState<string>();
  const [uploading, setUploading] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showStoryboard, setShowStoryboard] = useState(false);
  const [showMediaImport, setShowMediaImport] = useState(false);
  const [showStoryContext, setShowStoryContext] = useState(false);
  const [showAssetPath, setShowAssetPath] = useState(false);
  const [composing, setComposing] = useState(false);
  const model = useInspectorModel({ node, nodes, edges, capabilities, runs, reorderedRun });

  if (!node || !model) {
    if (embedded) return null;
    return (
      <aside className="inspector empty-inspector">
        <div className="empty-inspector-art"><Icon name="panelRight" size={22} /></div>
        <h2>选中一个组件</h2>
        <p>从左侧拖入组件，或者点击组件将它放到画布中央。</p>
        <div className="shortcut-note"><Icon name="hand" size={14} />使用抓手，或按住空格拖动来平移画布</div>
        {onClose && <button className="empty-close-button" type="button" onClick={onClose}><Icon name="close" size={15} />关闭编辑栏</button>}
      </aside>
    );
  }

  const {
    providerOptions, modelOptions, modeOptions, dynamicSpecFields, advancedFields, optionWarnings,
    durationField, aspectField, megapixelsField, unsupportedCommonFields, currentCapability,
    orderedLatestRun, orderedLatestSuccess, linkedMedia,
    data, isGeneration, hasInputSection, isMusic, referenceRunKey, draftChanged, effectiveRunStatus, effectiveRunError,
    selectionReady, currentOutput, importPath, hasAcceptedDerivedOutput, historyEntries,
  } = model;
  const issue = model.issue;
  const updatePrompt = (prompt: string) => onUpdate({ prompt });
  const updateLabel = (label: string) => onUpdate({ label });
  const handleAssetUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await onUploadAsset(file);
    } finally {
      setUploading(false);
      event.target.value = '';
    }
  };
  const beginComposition = () => { setComposing(true); onCompositionChange(true); };
  const endComposition = () => { setComposing(false); onCompositionChange(false); };
  const scrollToSection = (target: HTMLElement | null) => {
    if (!target || !scrollRef.current?.contains(target)) return;
    const options: ScrollIntoViewOptions & { container: 'nearest' } = {
      block: 'start', inline: 'nearest', container: 'nearest',
      behavior: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    };
    target.scrollIntoView(options);
  };
  const Container = embedded ? 'div' : 'aside';
  const information = <>
    {data.nodeType !== 'section' && (
      <Section title="故事关联" className="story-section">
        <button className="collapse-button" type="button" onClick={() => setShowStoryContext((value) => !value)} aria-expanded={showStoryContext}>
          <span>{showStoryContext ? '收起故事信息' : data.category || data.panel_id || data.description ? '展开故事信息（已有内容）' : '展开故事信息'}</span>
          <Icon name={showStoryContext ? 'chevronUp' : 'chevronDown'} size={15} />
        </button>
        {showStoryContext && <div className="story-fields">
          <SelectField label="资产分类" value={data.category || ''} options={CATEGORY_OPTIONS} onChange={(category) => onUpdate({ category })} />
          <TextField label="镜头 / 角色编号" value={data.panel_id || ''} onChange={(panel_id) => onUpdate({ panel_id })} placeholder="例如：P06 / 林默" optional />
          {!embedded && <TextField label="说明" value={data.description || ''} onChange={(description) => onUpdate({ description })} placeholder="它在这一章里的用途或状态" multiline rows={3} optional onCompositionStart={beginComposition} onCompositionEnd={endComposition} />}
        </div>}
      </Section>
    )}
    {data.nodeType !== 'section' && <RelatedComponents node={node} nodes={nodes} edges={edges} onSelectNode={onSelectNode} />}
    {embedded && <button className="inline-remove-button danger-hover" type="button" onClick={onRemove} aria-label="删除组件"><Icon name="trash" size={13} />删除组件</button>}
  </>;

  return (
    <Container className={`inspector${embedded ? ' inspector-inline nodrag nowheel' : ''}`} aria-label={embedded ? '卡片设置' : '组件编辑栏'}
      onPointerDown={embedded ? (event) => event.stopPropagation() : undefined}
      onKeyDown={embedded ? (event) => event.stopPropagation() : undefined}
      onClick={embedded ? (event) => event.stopPropagation() : undefined}>
      {!embedded && <div className="inspector-topline">
        <div className="inspector-title-wrap">
          <span className={`inspector-kind-icon kind-${data.nodeType}`}>
            <Icon name={data.nodeType === 'image' ? 'image' : data.nodeType === 'video' ? 'video' : data.nodeType === 'audio' ? 'audio' : data.nodeType === 'asset' ? 'asset' : data.nodeType === 'document' ? 'document' : 'section'} size={17} />
          </span>
          <div className="inspector-heading-copy"><span className="inspector-kicker">编辑组件</span><h2>{STORY_KIND_LABELS[data.nodeType] || '组件设置'}</h2><span className="inspector-node-label">{data.label || '未命名组件'}</span></div>
        </div>
        <div className="inspector-header-actions">
          {onClose && <button className="icon-button" type="button" onClick={onClose} title="收起编辑栏" aria-label="收起编辑栏"><Icon name="close" size={16} /></button>}
          <button className="icon-button danger-hover" type="button" onClick={onRemove} title="删除组件" aria-label="删除组件"><Icon name="trash" size={16} /></button>
        </div>
      </div>}
      {!embedded && isGeneration && <nav className="inspector-section-nav" aria-label="编辑栏快捷导航">
        <button type="button" onClick={() => scrollToSection(promptRef.current)}>创作</button>
        {hasInputSection && <button type="button" onClick={() => scrollToSection(inputRef.current)}>输入</button>}
        <button type="button" onClick={() => scrollToSection(routeRef.current)}>参数</button>
        {currentOutput && <button type="button" onClick={() => scrollToSection(outputRef.current)}>成品</button>}
      </nav>}
      {embedded && data.nodeType === 'asset' && <div className="inline-asset-controls">
        <div className="upload-row">
          <button className="outline-button" type="button" onClick={() => fileRef.current?.click()} disabled={uploading || Boolean(orderedLatestSuccess)}><Icon name="upload" size={14} />{uploading ? '上传中…' : data.asset ? '替换素材' : '上传素材'}</button>
          <button className="asset-path-toggle" type="button" onClick={() => setShowAssetPath((value) => !value)} aria-expanded={showAssetPath}>路径导入<Icon name={showAssetPath ? 'chevronUp' : 'chevronDown'} size={13} /></button>
        </div>
        <input ref={fileRef} className="visually-hidden" type="file" accept="image/*,video/*,audio/*" onChange={handleAssetUpload} />
        {showAssetPath && <div className="asset-path-import">
          <TextField label="本地文件路径" value={importPath} onChange={(import_path) => onUpdate({ import_path })} placeholder="C:\\素材\\reference.png" />
          <button className="outline-button" type="button" onClick={() => void onImportAssetPath()} disabled={uploading || Boolean(orderedLatestSuccess) || !importPath}><Icon name="link" size={14} />导入路径</button>
        </div>}
      </div>}
      <SettingsDetails embedded={embedded && !isGeneration} title={data.nodeType === 'section' ? '分区设置' : '更多信息'} className="node-info-details">
      <div ref={scrollRef} className="inspector-scroll">
        {!embedded && <Section title="基本信息" className="identity-section">
          <TextField label="组件名称" value={data.label} onChange={updateLabel} placeholder={STORY_KIND_LABELS[data.nodeType] || '组件'} />
        </Section>}

        {!embedded && isGeneration && (
          <Section title="提示词" className="prompt-section" sectionRef={promptRef}>
            <TextField label={data.nodeType === 'image' ? '图片提示词' : isMusic ? '音乐描述' : data.nodeType === 'audio' ? '逐字台词' : '视频提示词'} value={data.prompt} onChange={updatePrompt} placeholder={data.nodeType === 'image' ? '描述想要的画面…' : isMusic ? '描述曲风、人声、编曲和情绪变化…' : data.nodeType === 'audio' ? '输入需要合成的台词，保持文字原样…' : '描述主体、动作、镜头运动和风格…'} multiline rows={6} onCompositionStart={beginComposition} onCompositionEnd={endComposition} />
            <p className="field-help prompt-help">保存会更新草稿；确认执行后才会固定本次输入。</p>
          </Section>
        )}

        {data.nodeType === 'document' && (
          <Section title="文档内容">
            {!embedded && <TextField label="文档正文" value={data.content || ''} onChange={(content) => onUpdate({ content })} placeholder="输入故事板、电影画面分镜板或章节说明…" multiline rows={16} onCompositionStart={beginComposition} onCompositionEnd={endComposition} />}
            <TextField label="来源文件" value={data.source_path || ''} onChange={(source_path) => onUpdate({ source_path })} placeholder="可选的原始文件路径" optional />
            <p className="field-help">文档只保存到当前画布引用，编辑不会改写原始文件。</p>
          </Section>
        )}

        {data.nodeType === 'section' && (
          <Section title="分区设置">
            {!embedded && <TextField label="分区说明" value={data.description || ''} onChange={(description) => onUpdate({ description })} placeholder="例如：P06 · 车站月台" multiline rows={3} optional onCompositionStart={beginComposition} onCompositionEnd={endComposition} />}
            <div className="field-grid two-cols">
              <NumberField label="宽度" value={data.width} min={240} max={2400} step={16} onChange={(width) => onUpdate({ width })} />
              <NumberField label="高度" value={data.height} min={160} max={1800} step={16} onChange={(height) => onUpdate({ height })} />
            </div>
            <p className="field-help">分区是画布背景范围，不会参与生成任务或提交执行。</p>
          </Section>
        )}

        {data.nodeType === 'asset' && !embedded && (
          <Section title="素材内容">
              <div className="upload-row"><button className="outline-button" type="button" onClick={() => fileRef.current?.click()} disabled={uploading || Boolean(orderedLatestSuccess)}><Icon name="upload" size={14} />{uploading ? '上传中…' : '上传文件'}</button><button className="outline-button" type="button" onClick={() => void onImportAssetPath()} disabled={uploading || Boolean(orderedLatestSuccess) || !importPath}><Icon name="link" size={14} />导入路径</button><span>或填写本地路径</span></div>
            <input ref={fileRef} className="visually-hidden" type="file" accept="image/*,video/*,audio/*" onChange={handleAssetUpload} />
            <TextField label="导入路径" value={importPath} onChange={(import_path) => onUpdate({ import_path })} placeholder="C:\\素材\\reference.png" optional />
            {data.asset && <div className="asset-status"><span className="status-dot success" />{data.asset.name}<small>{data.asset.kind}</small></div>}
            {!embedded && linkedMedia && <OutputPreview output={linkedMedia} title="素材预览" status="可预览" help="点击查看这份已导入的素材。" onOpen={() => onOpenMedia(linkedMedia)} />}
            {data.generation_snapshot && <SnapshotDetails snapshot={data.generation_snapshot as GenerationSnapshot} title="原成品使用的参数" />}
            <p className="field-help">点击“上传文件”添加素材，或填写本地路径后点击“导入路径”。素材会保存到当前节点。</p>
          </Section>
        )}
        {data.nodeType === 'asset' && embedded && data.generation_snapshot && <SnapshotDetails snapshot={data.generation_snapshot as GenerationSnapshot} title="原成品使用的参数" />}

        {(data.nodeType === 'image' || data.nodeType === 'video' || data.nodeType === 'audio') && (
          <>
            <SettingsDetails embedded={embedded} title="生成设置">
            <div className="node-generation-fields">
            {hasInputSection && <Section title="输入素材" className="input-section" sectionRef={inputRef}>
              <IncomingSources node={node} nodes={nodes} edges={edges} runs={runs} onSelectNode={onSelectNode} onMoveReference={onMoveReference ? (edgeId, direction) => {
                setReorderedRun(referenceRunKey);
                onMoveReference(edgeId, direction);
              } : undefined} />
              {data.provider === 'comfy-qwen-image' && <p className="field-help">最多 10 张输入图，按显示顺序对应 &lt;image1&gt;～&lt;image10&gt;。编辑时第 1 张是待编辑图，其余为辅助参考；请在提示词写清每张图的用途。调整顺序后也请检查提示词中的编号。</p>}
            </Section>}
            {(data.nodeType === 'video' || data.nodeType === 'image' || data.nodeType === 'audio') && (
              <>
                <Section title="生成方式" className="route-section" sectionRef={routeRef}>
                  <SelectField label={embedded ? '生成服务' : '后端'} value={data.provider} options={providerOptions} onChange={(provider) => onUpdate({ provider, model: '', mode: '' })} />
                  {currentCapability?.reason && !currentCapability.available && <p className="capability-warning">{currentCapability.reason}</p>}
                  {modelOptions.length > 0 && <SelectField label="模型" value={data.model} options={[{ value: '', label: modelOptions.length === 1 ? '请选择模型' : '请选择模型' }, ...modelOptions]} onChange={(model) => onUpdate({ model })} optional={modelOptions.length !== 1} required={!data.model} />}
                  {modeOptions.length > 0 && <SelectField label="模式" value={data.mode} options={[{ value: '', label: '请选择模式' }, ...modeOptions]} onChange={(mode) => onUpdate({ mode })} optional={!data.mode} required={!data.mode} />}
                  {!currentCapability && <p className="field-help">能力信息尚未返回时只保留通用配置；执行前服务端仍会再次校验。</p>}
                  {optionWarnings.map(({ key, message }) => <div className="unsupported-field-warning" key={key}>{message}。已保留当前值，请更正或清空后再执行。<button type="button" onClick={() => onUpdateOptions(data.provider, key, undefined)}>清空</button></div>)}
                </Section>
                <Section title={data.nodeType === 'video' ? '视频规格' : isMusic ? '音乐规格' : data.nodeType === 'audio' ? '语音规格' : '图片规格'} className="specs-section">
                  <div className="field-grid two-cols">
                    {data.nodeType === 'video' && (!currentCapability || durationField) && <NumberField label="时长（秒）" value={data.duration} min={durationField?.min} max={durationField?.max} step={durationField?.integer ? 1 : 'any'} onChange={(duration) => onUpdate({ duration })} optional={!durationField?.required} required={durationField?.required} />}
                    {data.nodeType !== 'audio' && (!currentCapability || aspectField) && (aspectField?.options?.length ? <SelectField label="画幅比例" value={data.aspect_ratio || ''} options={[{ value: '', label: aspectField.required ? '请选择' : '未设置' }, ...aspectField.options]} onChange={(aspect_ratio) => onUpdate({ aspect_ratio })} optional={!aspectField.required} required={aspectField.required} /> : <TextField label="画幅比例" value={data.aspect_ratio || ''} onChange={(aspect_ratio) => onUpdate({ aspect_ratio })} placeholder="9:16" optional={!aspectField?.required} required={aspectField?.required} />)}
                  </div>
                  {data.nodeType !== 'audio' && (!currentCapability && data.nodeType === 'video' || megapixelsField) && <NumberField label="生成像素预算（MP）" value={data.megapixels} min={megapixelsField?.min} max={megapixelsField?.max} step={megapixelsField?.integer ? 1 : 'any'} onChange={(megapixels) => onUpdate({ megapixels })} placeholder={megapixelsField?.required ? '请输入像素预算' : '由生成方式决定'} optional={!megapixelsField?.required} required={megapixelsField?.required} />}
                  {data.nodeType === 'audio' ? <p className="field-help">{isMusic ? '音乐描述与歌词分别保存；最长生成时长是上限，采用实际歌曲前请听审。' : '按原文合成台词；语音角色、语言和语速由当前能力设置。'}</p> : <p className="field-help">{data.nodeType === 'video' ? '画幅比例和像素预算是两项设置。当前方式将按能力信息判断必填项。' : data.provider === 'comfy-qwen-image' ? (data.mode === 'edit' ? '编辑沿用第 1 张图处理后的尺寸，并对齐 32 像素；无需设置新画幅。' : '画幅与像素预算共同决定输出尺寸，并对齐 32 像素。1 MP 为约 1024×1024 像素；默认 25 步。') : '选择图片画幅偏好；连接参考图后，请在“模式”中选择参考图片编辑。'}</p>}
                  {unsupportedCommonFields.map((key) => <div className="unsupported-field-warning" key={key}>当前方式不支持{key === 'megapixels' ? '生成像素预算' : key === 'duration' ? '时长' : '画幅比例'}。已保留当前值，请清空后再执行。<button type="button" onClick={() => onUpdate({ [key]: undefined })}>清空</button></div>)}
                  {dynamicSpecFields.map((field) => <CapabilityFieldEditor key={field.key} field={field} value={data.options[data.provider]?.[field.key]} onChange={(value) => onUpdateOptions(data.provider, field.key, value)} />)}
                </Section>
                {(advancedFields.length > 0 || data.options[data.provider] && Object.keys(data.options[data.provider]).length > 0) && (
                  <Section title="高级参数" collapsed={!showAdvanced} className="advanced-section">
                    <button className="collapse-button" type="button" onClick={() => setShowAdvanced((value) => !value)} aria-expanded={showAdvanced}><span>{showAdvanced ? '收起高级参数' : `展开高级参数（${advancedFields.length}项）`}</span><Icon name={showAdvanced ? 'chevronUp' : 'chevronDown'} size={15} /></button>
                    {showAdvanced && <div className="advanced-fields">{advancedFields.map((field) => <CapabilityFieldEditor key={field.key} field={field} value={data.options[data.provider]?.[field.key]} onChange={(value) => onUpdateOptions(data.provider, field.key, value)} />)}</div>}
                  </Section>
                )}
              </>
            )}
            {!embedded && currentOutput && <OutputPreview sectionRef={outputRef} output={currentOutput} title={hasAcceptedDerivedOutput ? '审片采用版本' : orderedLatestSuccess ? '最近成功成品' : '当前成品'} status={hasAcceptedDerivedOutput ? '已采用' : orderedLatestSuccess ? '已完成' : '已导入素材'} help="编辑只影响下一次生成，已有成品保留原参数。" onOpen={() => orderedLatestSuccess ? onOpenPreview(orderedLatestSuccess) : onOpenMedia(currentOutput)} />}
            </div>
            </SettingsDetails>
            <SettingsDetails embedded={embedded} title="更多信息" className="node-info-details">
            <div className="node-information-fields">
            {data.asset && !orderedLatestSuccess && !data.generation_snapshot && <p className="field-help import-provenance-note">原提示词未记录；这份内容仅作为导入素材保存。</p>}
            <Section title="导入现有成品" className="media-import-section">
              <button className="collapse-button" type="button" onClick={() => setShowMediaImport((value) => !value)} aria-expanded={showMediaImport}><span>{showMediaImport ? '收起导入设置' : '展开导入已有成品'}</span><Icon name={showMediaImport ? 'chevronUp' : 'chevronDown'} size={15} /></button>
              {showMediaImport && <>
              <div className="upload-row"><button className="outline-button" type="button" onClick={() => fileRef.current?.click()} disabled={uploading || Boolean(orderedLatestSuccess)}><Icon name="upload" size={14} />{uploading ? '上传中…' : '上传文件'}</button><button className="outline-button" type="button" onClick={() => void onImportAssetPath()} disabled={uploading || Boolean(orderedLatestSuccess) || !importPath}><Icon name="link" size={14} />导入路径</button><span>只写入当前成品</span></div>
                <input ref={fileRef} className="visually-hidden" type="file" accept="image/*,video/*,audio/*" onChange={handleAssetUpload} />
                <TextField label="本地文件路径" value={importPath} onChange={(import_path) => onUpdate({ import_path })} placeholder="C:\\素材\\existing.mp4" optional />
                <p className="field-help">{orderedLatestSuccess ? '已有成功成品，当前导入已暂停；请新建媒体组件保留另一份成品。' : '导入仅保存素材，不会提交生成，也不会改变当前生成方式。'}</p>
              </>}
            </Section>
            <Section title="镜头故事板">
              <button className="collapse-button" type="button" onClick={() => setShowStoryboard((value) => !value)} aria-expanded={showStoryboard}><span>{showStoryboard ? '收起镜头故事板' : data.content ? '展开镜头故事板（已有正文）' : '展开镜头故事板'}</span><Icon name={showStoryboard ? 'chevronUp' : 'chevronDown'} size={15} /></button>
              {showStoryboard && <>
                <TextField label="镜头故事板" value={data.content || ''} onChange={(content) => onUpdate({ content })} placeholder="记录这一个镜头的起止状态、动作和对白…" multiline rows={12} optional onCompositionStart={beginComposition} onCompositionEnd={endComposition} />
                <TextField label="故事来源文件" value={data.story_source_path || data.source_path || ''} onChange={(story_source_path) => onUpdate({ story_source_path })} placeholder="可选的原始故事板文件" optional />
                <p className="field-help">这是当前媒体组件的镜头创作草稿，编辑不会改写历史成品快照。</p>
              </>}
            </Section>
            {data.generation_snapshot && <SnapshotDetails snapshot={data.generation_snapshot as GenerationSnapshot} title="原成品使用的参数" />}
            {historyEntries.length ? <HistoryPreviewList entries={historyEntries} onOpen={onOpenMedia} /> : null}
            {data.derived_outputs?.length ? <DerivedOutputList outputs={data.derived_outputs} onOpen={onOpenMedia} /> : null}
            {information}
            </div>
            </SettingsDetails>
          </>
        )}

        {!isGeneration && information}
      </div>
      </SettingsDetails>
      {(data.nodeType === 'video' || data.nodeType === 'image' || data.nodeType === 'audio') && (
        <div className="inspector-action">
          {effectiveRunStatus === 'failed' && <div className="run-error">{effectiveRunError || '上一次执行失败'}</div>}
          {draftChanged && (!embedded || !data.resultChanged) && <div className="stale-note">当前草稿已有修改，尚未用于生成。已有任务继续使用确认时的输入。</div>}
          <button className="execute-button" type="button" onClick={onExecute} disabled={!canExecute || !selectionReady || saveBlocked || composing || ['pending_agent', 'queued', 'running', 'unknown'].includes(effectiveRunStatus || '')}>
            <span>{effectiveRunStatus === 'pending_agent' ? '待 Agent 接手' : effectiveRunStatus === 'queued' ? '等待执行' : effectiveRunStatus === 'running' ? '生成中…' : effectiveRunStatus === 'unknown' ? '等待核实原任务' : '确认执行'}</span><Icon name={effectiveRunStatus === 'succeeded' ? 'check' : 'arrowUpRight'} size={17} />
          </button>
          {saveBlocked && <p className="action-help error-text">当前画布版本冲突，已保留草稿；解决保存冲突后才能执行。</p>}
          {!saveBlocked && !selectionReady && <p className="action-help">{issue}</p>}
          {!saveBlocked && (!embedded || selectionReady && !['queued', 'pending_agent', 'running', 'unknown'].includes(effectiveRunStatus || '')) && <p className="action-help">{embedded ? '确认后开始生成，修改会自动保存。' : '执行前会先保存当前输入。任务提交后参数会固定。'}</p>}
          {orderedLatestRun && <TaskRecords
            key={orderedLatestRun.id}
            run={orderedLatestRun}
            embedded={embedded}
            initialExpanded={!embedded && (['queued', 'pending_agent', 'running', 'unknown'].includes(orderedLatestRun.status) || draftChanged)}
          />}
        </div>
      )}
    </Container>
  );
}
