import type { ReactNode, Ref } from 'react';
import type { CapabilityField } from '../types';

export function FieldLabel({ children, optional = false, required = false }: { children: ReactNode; optional?: boolean; required?: boolean }) {
  return <span className="field-label">{children}{required && <em className="required-mark">必填</em>}{optional && <em>可选</em>}</span>;
}

export function Section({ title, children, collapsed = false, className = '', sectionRef }: { title: string; children: ReactNode; collapsed?: boolean; className?: string; sectionRef?: Ref<HTMLElement> }) {
  return (
    <section ref={sectionRef} className={`inspector-section${collapsed ? ' section-collapsed' : ''}${className ? ` ${className}` : ''}`}>
      <div className="section-title">
        <h3>{title}</h3>
      </div>
      {children}
    </section>
  );
}

export function TextField({ label, value, onChange, placeholder, multiline = false, rows = 5, optional = false, required = false, readOnly = false, onCompositionStart, onCompositionEnd }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  multiline?: boolean;
  rows?: number;
  optional?: boolean;
  required?: boolean;
  readOnly?: boolean;
  onCompositionStart?: () => void;
  onCompositionEnd?: () => void;
}) {
  return (
    <label className="field">
      <FieldLabel optional={optional} required={required}>{label}</FieldLabel>
      {multiline ? (
        <textarea
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onCompositionStart={onCompositionStart}
          onCompositionEnd={onCompositionEnd}
          placeholder={placeholder}
          readOnly={readOnly}
          rows={rows}
        />
      ) : (
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onCompositionStart={onCompositionStart}
          onCompositionEnd={onCompositionEnd}
          placeholder={placeholder}
          readOnly={readOnly}
        />
      )}
    </label>
  );
}

export function NumberField({ label, value, onChange, min, max, step = 'any', placeholder, optional = false, required = false }: {
  label: string;
  value?: number;
  onChange: (value: number | undefined) => void;
  min?: number;
  max?: number;
  step?: number | 'any';
  placeholder?: string;
  optional?: boolean;
  required?: boolean;
}) {
  return (
    <label className="field">
      <FieldLabel optional={optional} required={required}>{label}</FieldLabel>
      <input
        type="number"
        value={Number.isFinite(value) ? value : ''}
        min={min}
        max={max}
        step={step}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value === '' ? undefined : Number(event.target.value))}
      />
    </label>
  );
}

export function SelectField({ label, value, options, onChange, disabled = false, optional = false, required = false }: {
  label: string;
  value: string;
  options: Array<{ value: string; label: string; disabled?: boolean }>;
  onChange: (value: string) => void;
  disabled?: boolean;
  optional?: boolean;
  required?: boolean;
}) {
  return (
    <label className="field">
      <FieldLabel optional={optional} required={required}>{label}</FieldLabel>
      <select value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled}>
        {value && !options.some((option) => option.value === value) && <option value={value} disabled>{value}（无效）</option>}
        {options.map((option) => <option disabled={option.disabled} key={option.value} value={option.value}>{option.label}</option>)}
      </select>
    </label>
  );
}

export function CapabilityFieldEditor({ field, value, onChange }: { field: CapabilityField; value: string | number | boolean | undefined; onChange: (value: string | number | boolean | undefined) => void }) {
  const effectiveValue = field.required ? value : value ?? field.default;
  const defaultHint = field.default === undefined ? undefined : `默认值 ${String(field.default)}`;
  const selectPlaceholder = field.required ? defaultHint || '请选择' : '未设置';
  if (field.type === 'number' && field.values) {
    const selected = typeof effectiveValue === 'number' ? String(effectiveValue) : '';
    return <SelectField label={field.label} value={selected} options={[{ value: '', label: selectPlaceholder }, ...field.values.map((item) => ({ value: String(item), label: String(item) }))]} onChange={(item) => onChange(item === '' ? undefined : Number(item))} optional={!field.required} required={field.required} />;
  }
  if (field.type === 'boolean') {
    return <label className="toggle-field"><input type="checkbox" checked={effectiveValue === true} onChange={(event) => onChange(event.target.checked)} /><FieldLabel required={field.required}>{field.label}</FieldLabel></label>;
  }
  if (field.type === 'select') {
    return <SelectField label={field.label} value={String(effectiveValue ?? '')} options={[{ value: '', label: selectPlaceholder }, ...(field.options || [])]} onChange={onChange} optional={!field.required} required={field.required} />;
  }
  if (field.type === 'number') {
    return <NumberField label={field.label} value={typeof effectiveValue === 'number' ? effectiveValue : undefined} min={field.min} max={field.max} step={field.integer ? 1 : 'any'} placeholder={field.required ? defaultHint : undefined} onChange={onChange} optional={!field.required} required={field.required} />;
  }
  return <TextField label={field.label} value={String(effectiveValue ?? '')} onChange={onChange} placeholder={field.required ? defaultHint : undefined} multiline={field.multiline} optional={!field.required} required={field.required} />;
}

export function SettingsDetails({ embedded, title, className = '', children }: { embedded: boolean; title: string; className?: string; children: ReactNode }) {
  return embedded ? (
    <details className={`node-settings-details ${className}`}>
      <summary>{title}</summary>
      {children}
    </details>
  ) : children;
}
