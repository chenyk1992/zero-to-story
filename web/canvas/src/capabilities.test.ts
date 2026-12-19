import { describe, expect, it } from 'vitest';
import { autoCapabilityForNode, capabilityLabel, connectionIssue, hasExecutableSelection, isCapabilitySelectable } from './capabilities';
import type { Capability } from './types';
import tts from '../../../.agents/skills/comfy-tts-executor/capability.json';
import cases from '../../../tests/fixtures/capability_cases.json';

const declarations = import.meta.glob<Capability>([
  '../../../.agents/skills/*/capability.json',
  '../../../.agents/skills/*/references/capabilities/*.json',
], { eager: true, import: 'default' });

describe('production contract parity', () => {
  it('does not expose removed Codex image providers', () => {
    const ids = Object.values(declarations).map((capability) => capability.id);
    expect(ids).not.toContain('codex-cli-image');
    expect(ids).not.toContain('codex-imagegen');
    expect(ids).toContain('pi-imagegen');
  });

  it.each(cases)('$name', ({ provider, mode, parameters, inputs, valid }) => {
    const declaration = Object.values(declarations).find((item) => item.id === provider)!;
    const capability = { ...declaration, installed: true, available: declaration.execution === 'script' };
    const handles = new Set(Object.entries(inputs)
      .filter(([, input]) => Array.isArray(input) ? input.length > 0 : input != null)
      .map(([key]) => key.replace(/s$/, '')));
    const selected = hasExecutableSelection(provider, capability.models[0].id, mode,
      capability.node_types[0], [capability], parameters, 'snapshot');
    expect(selected && !connectionIssue(capability, mode, parameters, handles, {})).toBe(valid);
  });
});

const voice = { ...tts, available: true } as Capability;
const ready = (mode: string, parameters: Record<string, string | boolean | number>) =>
  hasExecutableSelection(voice.id, voice.models[0].id, mode, 'audio', [voice], { language: 'Chinese', tempo: 1, ...parameters });

describe('Qwen3-TTS selection', () => {
  it.each([NaN, Infinity, -Infinity])('rejects non-finite optional numbers (%s)', (temperature) => {
    expect(ready('tts', { speaker: 'Eric', temperature })).toBe(false);
  });

  it('requires a description only for voice design and rejects obsolete selections', () => {
    expect(ready('design', {})).toBe(false);
    expect(ready('design', { instruct: '   ' })).toBe(false);
    expect(ready('design', { instruct: '女声', seed: 0 })).toBe(true);
    expect(ready('tts', { speaker: 'Eric' })).toBe(true);
    expect(ready('removed', {})).toBe(false);
    expect(ready('design', { instruct: '女声', speaker: 'Eric' })).toBe(false);
  });

  it('requires verified references even with the transcript exemption', () => {
    const params = { reference_source: '录音', authorization: '许可', reference_verified: true };
    expect(ready('clone', params)).toBe(false);
    expect(ready('clone', { ...params, x_vector_only: 'true' })).toBe(false);
    expect(ready('clone', { ...params, ref_text: '原文' })).toBe(true);
    expect(ready('clone', { ...params, x_vector_only: true })).toBe(true);
    expect(ready('clone', { ...params, x_vector_only: true, reference_verified: false })).toBe(false);
    expect(ready('clone', { ...params, ref_text: '原文', authorization: '  ' })).toBe(false);
  });
});

function makeCapability(overrides: Partial<Capability> = {}): Capability {
  return {
    id: 'provider-a',
    label: 'Provider A',
    node_types: ['image'],
    execution: 'script',
    available: true,
    installed: true,
    models: [{ id: 'model-a', label: 'Model A' }],
    modes: [{ id: 'create', label: '生成' }],
    fields: [],
    ...overrides,
  };
}

describe('canvas capability selection', () => {
  it('auto-selects only one capability that is actually available', () => {
    const available = makeCapability();
    const unavailableAgent = makeCapability({ id: 'agent-b', label: 'Agent B', execution: 'agent', available: false, installed: true });
    const unavailableScript = makeCapability({ id: 'script-c', label: 'Script C', available: false, installed: false });

    expect(autoCapabilityForNode([available, unavailableAgent, unavailableScript], 'image')).toEqual(available);
    expect(autoCapabilityForNode([available, makeCapability({ id: 'provider-b' })], 'image')).toBeUndefined();
  });

  it('keeps an installed unavailable agent selectable while blocking an unavailable script', () => {
    const agent = makeCapability({ id: 'agent-b', label: 'Agent B', execution: 'agent', available: false, installed: true });
    const script = makeCapability({ id: 'script-c', label: 'Script C', available: false, installed: false });

    expect(isCapabilitySelectable(agent, 'image')).toBe(true);
    expect(capabilityLabel(agent)).toContain('需 Agent 接手');
    expect(isCapabilitySelectable(script, 'image')).toBe(false);
    expect(capabilityLabel(script)).toContain('不可用');
  });

  it('requires a complete known selection before enabling a new execution', () => {
    const capability = makeCapability();
    expect(hasExecutableSelection('', 'model-a', 'create', 'image', [capability])).toBe(false);
    expect(hasExecutableSelection('provider-a', '', 'create', 'image', [capability])).toBe(false);
    expect(hasExecutableSelection('provider-a', 'model-a', 'create', 'image', [capability])).toBe(true);
    expect(hasExecutableSelection('legacy-provider', '', '', 'image', [])).toBe(true);
  });

  it('requires persisted values for custom required fields even when the capability advertises defaults', () => {
    const tts = makeCapability({
      id: 'comfy-qwen-tts',
      node_types: ['audio' as never],
      models: [{ id: 'qwen3-tts-1.7b-customvoice', label: 'Qwen3-TTS' }],
      modes: [{ id: 'tts', label: '语音合成' }],
      fields: [
        { key: 'speaker', label: '声音角色', type: 'select', group: 'specs', required: true, options: [{ value: 'Eric', label: 'Eric' }] },
        { key: 'language', label: '语言', type: 'select', group: 'specs', required: true, default: 'Chinese', options: [{ value: 'Chinese', label: '中文' }] },
      ],
    });

    expect(hasExecutableSelection('comfy-qwen-tts', 'qwen3-tts-1.7b-customvoice', 'tts', 'audio' as never, [tts])).toBe(false);
    expect(hasExecutableSelection('comfy-qwen-tts', 'qwen3-tts-1.7b-customvoice', 'tts', 'audio' as never, [tts], { speaker: 'Eric' })).toBe(false);
    expect(hasExecutableSelection('comfy-qwen-tts', 'qwen3-tts-1.7b-customvoice', 'tts', 'audio' as never, [tts], { speaker: 'Eric', language: 'Chinese' })).toBe(true);
  });
});
