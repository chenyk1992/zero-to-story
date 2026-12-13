import type { CanvasNodeType, Capability, CapabilityField } from './types';

type InputParameters = Record<string, unknown>;
export const commonKeys = ['duration', 'aspect_ratio', 'megapixels'] as const;

export function hasValue(value: unknown): boolean {
  return value != null && value !== '';
}

export function isFieldRequired(field: CapabilityField, mode: string, parameters: InputParameters): boolean {
  if (field.modes && !field.modes.includes(mode)) return false;
  return Boolean(field.required || field.required_in_modes?.includes(mode)
    || (field.required_unless_true && parameters[field.required_unless_true] !== true));
}

export function connectionIssue(capability: Capability | undefined, mode: string, parameters: InputParameters,
  handles: Set<string>, labels: Record<string, string>): string | undefined {
  const rules = capability?.input_rules?.[mode];
  if (!capability || !rules) return;
  const toHandle = (slot: string) => slot.startsWith('reference_') ? slot.replace(/s$/, '') : slot;
  for (const [flag, condition] of Object.entries(rules.when_enabled ?? {})) {
    if (parameters[flag] !== true) continue;
    const label = capability.fields.find((field) => field.key === flag)?.label ?? flag;
    const missing = condition.needs?.map(toHandle).find((key) => !handles.has(key));
    if (missing) return `启用${label}需要连接${labels[missing] ?? missing}。`;
    const conflict = condition.excludes?.map(toHandle).find((key) => handles.has(key));
    if (conflict) return `启用${label}时请断开${labels[conflict] ?? conflict}。`;
  }
  const allowed = rules.allowed?.map(toHandle);
  for (const handle of handles) {
    if (allowed && handle && handle !== 'related' && !allowed.includes(handle)) {
      return `当前模式不支持${labels[handle] ?? handle}，请调整连线。`;
    }
  }
  // 一条连线可以提供多份素材，数量和格式由服务端解析后校验。
  const required = new Set(rules.required);
  for (const [slot, count] of Object.entries(rules.min_counts ?? {})) {
    if (count > 0) required.add(slot);
  }
  for (const slot of required) {
    const handle = toHandle(slot);
    if (!handles.has(handle)) return `当前模式需要连接${labels[handle] ?? handle}。`;
  }
  if (rules.any_of?.length && !rules.any_of.some((slot) => handles.has(toHandle(slot)))) {
    return '当前模式至少需要连接一项参考素材。';
  }
}

/**
 * A capability is selectable when the browser can either run it itself or
 * hand it to an installed agent.  An unavailable script has no safe handoff
 * path, so it remains visible for explanation but cannot be selected.
 */
export function isCapabilitySelectable(capability: Capability, nodeType: CanvasNodeType): boolean {
  if (!capability.node_types.includes(nodeType)) return false;
  if (capability.execution === 'script') return capability.available;
  if (capability.execution === 'agent') return capability.available || Boolean(capability.installed);
  return false;
}

/**
 * New nodes only inherit a provider when exactly one capability is actually
 * available in this browser.  Agent handoff candidates still require an
 * explicit user choice because the current session cannot execute them.
 */
export function autoCapabilityForNode(capabilities: Capability[], nodeType: CanvasNodeType): Capability | undefined {
  const candidates = capabilities.filter((capability) => (
    capability.node_types.includes(nodeType)
    && capability.available
    && capability.execution !== 'unavailable'
  ));
  return candidates.length === 1 ? candidates[0] : undefined;
}

export function capabilityLabel(capability: Capability): string {
  if (capability.execution === 'agent' && !capability.available && capability.installed) {
    return `${capability.label}（需 Agent 接手）`;
  }
  if (capability.execution === 'unavailable'
    || (capability.execution === 'script' && !capability.available)
    || (capability.execution === 'agent' && !capability.available && !capability.installed)) {
    return `${capability.label}（不可用）`;
  }
  return capability.label;
}

export function optionsForMode(field: CapabilityField, mode: string) {
  return field.options?.filter((option) => !option.modes || option.modes.includes(mode));
}

function fieldIssue(field: CapabilityField, value: unknown, required: boolean, mode: string): string | undefined {
  const { label, type, min, max } = field;
  if (!hasValue(value)) return required ? `请填写${label}。` : undefined;
  if (type === 'text' && (typeof value !== 'string' || required && !value.trim())) return `请填写有效的${label}。`;
  if (type === 'number') {
    if (typeof value !== 'number' || !Number.isFinite(value)) return `${label}需要有效数值。`;
    if (min !== undefined && value < min) return `${label}不能小于 ${min}。`;
    if (max !== undefined && value > max) return `${label}不能大于 ${max}。`;
    if (field.integer && !Number.isInteger(value)) return `${label}需要整数。`;
  }
  const choices = type === 'select' ? (optionsForMode(field, mode) ?? []).map((option) => option.value) : field.values;
  if (choices && !choices.some((choice) => choice === value)) return `请重新选择${label}。`;
  if (type === 'boolean' && typeof value !== 'boolean') return `${label}需要开关值。`;
  if (field.must_be_true && value !== true) return `请确认${label}。`;
}

export function selectionIssue(
  provider: string,
  model: string,
  mode: string,
  nodeType: CanvasNodeType,
  capabilities: Capability[],
  parameters: InputParameters = {},
  scope: 'options' | 'snapshot' = 'options',
): string | undefined {
  if (!provider) return '请选择生成方式。';
  if (!capabilities.length) return;
  const capability = capabilities.find((item) => item.id === provider && item.node_types.includes(nodeType));
  if (!capability || !isCapabilitySelectable(capability, nodeType)) return '请选择可用的生成方式。';
  if (capability.models.length && !capability.models.some((item) => item.id === model)) return '请选择有效的模型。';
  if (capability.modes.length && !capability.modes.some((item) => item.id === mode)) return '请选择有效的模式。';

  for (const field of capability.fields) {
    const value = parameters[field.key];
    if (scope === 'options' && value === undefined && commonKeys.some((key) => key === field.key)) continue;
    if (field.modes && !field.modes.includes(mode)) {
      if (hasValue(value)) return `当前模式不支持${field.label}，请清空后再执行。`;
      continue;
    }
    const issue = fieldIssue(field, value, isFieldRequired(field, mode, parameters), mode);
    if (issue) return issue;
  }
  for (const [key, value] of Object.entries(parameters)) {
    if (hasValue(value) && !capability.fields.some((field) => field.key === key)) return `当前方式不支持参数 ${key}，请清空后再执行。`;
  }
  for (const rule of capability.parameter_rules ?? []) {
    if (!Object.entries(rule.when).every(([key, value]) => parameters[key] === value)) continue;
    if (Object.entries(rule.require ?? {}).some(([key, value]) => parameters[key] !== value)) return rule.message;
    for (const [key, minimum] of Object.entries(rule.min ?? {})) {
      const value = parameters[key];
      if (typeof value !== 'number' || !Number.isFinite(value) || value < minimum) return rule.message;
    }
  }
}

export function hasExecutableSelection(...args: Parameters<typeof selectionIssue>): boolean {
  return selectionIssue(...args) === undefined;
}
