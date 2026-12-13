import type { Edge, Node, Viewport, XYPosition } from '@xyflow/react';

export const NODE_KINDS = ['asset', 'image', 'video', 'audio'] as const;
export type CanvasNodeType = (typeof NODE_KINDS)[number];

export type RunStatus = 'queued' | 'pending_agent' | 'running' | 'succeeded' | 'failed' | 'unknown' | 'cancelled';

export interface AssetRef {
  path: string;
  kind: string;
  name: string;
  sha256?: string;
}

export interface GenerationSnapshot {
  provider?: string;
  model?: string;
  mode?: string;
  prompt?: string;
  parameters?: Record<string, unknown>;
  inputs?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface HistoryEntry {
  id: string;
  label: string;
  asset: AssetRef;
  generation_snapshot?: GenerationSnapshot;
  status?: string;
  source_path?: string;
  [key: string]: unknown;
}

export interface DerivedOutput {
  id: string;
  label: string;
  asset: AssetRef;
  source_version?: string | number;
  [key: string]: unknown;
}

export interface CanvasNodeData extends Record<string, unknown> {
  nodeType: CanvasNodeType;
  label: string;
  prompt: string;
  duration?: number;
  aspect_ratio?: string;
  megapixels?: number;
  provider: string;
  model: string;
  mode: string;
  options: Record<string, Record<string, string | number | boolean | undefined>>;
  asset?: AssetRef;
  import_path?: string;
  import_source_path?: string;
  content?: string;
  description?: string;
  source_path?: string;
  story_source_path?: string;
  generation_snapshot?: GenerationSnapshot;
  history?: HistoryEntry[];
  derived_outputs?: DerivedOutput[];
  runStatus?: RunStatus;
  runError?: string;
  resultChanged?: boolean;
  latestPreview?: PreviewInfo;
  latestSuccessfulRun?: Run;
  runHistory?: Run[];
  onPreview?: (output?: RunOutput) => void;
}

export type FlowNode = Node<CanvasNodeData, 'canvas'>;

export interface ApiNode {
  id: string;
  type: CanvasNodeType;
  position: XYPosition;
  data: Partial<CanvasNodeData> & { label?: string };
}

export interface ApiEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string;
  targetHandle?: string;
  source_run_id?: string;
  require_accept?: boolean;
}

export interface CanvasGraph {
  nodes: ApiNode[];
  edges: ApiEdge[];
  viewport: Viewport;
  selection: string[];
}

export interface Canvas {
  id: string;
  name: string;
  version: number;
  graph: CanvasGraph;
  created_at?: string;
  updated_at?: string;
}

export interface CapabilityOption {
  modes?: string[];
  value: string;
  label: string;
}

export interface CapabilityChoice {
  id: string;
  label: string;
}

export interface CapabilityField {
  key: string;
  label: string;
  type: 'number' | 'select' | 'text' | 'boolean';
  group?: 'specs' | 'advanced';
  options?: CapabilityOption[];
  min?: number;
  max?: number;
  integer?: boolean;
  multiline?: boolean;
  values?: (string | number)[];
  modes?: string[];
  default?: string | number | boolean;
  required?: boolean;
  required_in_modes?: string[];
  required_unless_true?: string;
  must_be_true?: boolean;
}

export interface Capability {
  parameter_rules?: Array<{
    when: Record<string, string | number | boolean>;
    require?: Record<string, string | number | boolean>;
    min?: Record<string, number>;
    message: string;
  }>;
  input_rules?: Record<string, {
    allowed?: string[];
    required?: string[];
    min_counts?: Record<string, number>;
    any_of?: string[];
    when_enabled?: Record<string, { needs?: string[]; excludes?: string[] }>;
  }>;
  id: string;
  label: string;
  node_types: CanvasNodeType[];
  execution: 'script' | 'agent' | 'unavailable';
  available: boolean;
  installed?: boolean;
  reason?: string;
  models: CapabilityChoice[];
  modes: CapabilityChoice[];
  fields: CapabilityField[];
}

export interface RunOutput {
  path: string;
  kind: string;
  name?: string;
  metadata?: {
    width?: number;
    height?: number;
    has_alpha?: boolean;
    has_transparency?: boolean;
    seed?: number;
    steps?: number;
    duration_ms?: number;
    raw_duration_ms?: number;
    sample_rate?: number;
    channels?: number;
    tempo?: number;
    review_materials?: {
      status: 'ready' | 'failed';
      content_review: string;
      decoded_frames?: number;
      elapsed_seconds?: number;
      error?: string;
      artifacts?: Record<string, { path: string; sha256: string }>;
    };
  };
}

export interface PreviewInfo {
  runId: string;
  output: RunOutput;
}

export interface Run {
  id: string;
  node_id: string;
  status: RunStatus;
  snapshot: {
    node_id: string;
    node_type: CanvasNodeType;
    provider: string;
    model: string;
    mode: string;
    prompt: string;
    parameters: Record<string, unknown>;
    inputs: Record<string, unknown>;
  };
  outputs: RunOutput[];
  matches_current?: boolean;
  error?: string;
  created_at?: string;
  stage?: string;
  attention_state?: 'active' | 'paused' | 'abandoned' | string;
  attention_reason?: string | null;
  attention_updated_at?: string;
  review?: {
    decision: 'ACCEPT' | 'REJECT' | 'INCONCLUSIVE';
    evidence: string[];
    end_state: Record<string, unknown>;
    unverified: string[];
    output_path?: string;
    output_sha256?: string;
  } | null;
}

export type ContinuationPlanState = 'active' | 'paused';
export type ContinuationSummaryStatus = 'actionable' | 'waiting' | 'blocked' | 'complete' | 'paused';

export interface ContinuationAction {
  kind?: string;
  node_id?: string;
  unit_id?: string;
  reason: string;
}

export interface ContinuationBlockedItem {
  node_id?: string;
  unit_id?: string;
  reason: string;
}

export interface ContinuationNodeSummary {
  node_id: string;
  state: 'actionable' | 'waiting' | 'blocked' | 'complete' | string;
  reason?: string;
  run_status?: string;
  [key: string]: unknown;
}

export interface ContinuationPlanSummary {
  status: ContinuationSummaryStatus;
  actions: ContinuationAction[];
  blocked_items: ContinuationBlockedItem[];
  nodes: ContinuationNodeSummary[];
  allow_stop: boolean;
  reason: string;
  stalled?: boolean;
  stop_attempts?: number;
}

export interface ContinuationSupport {
  level: 'manual_batch' | 'hook_guarded' | 'scheduled_wakeup' | string;
  label: string;
  observed_events: string[];
  note?: string;
}

/** Public, read-only shape consumed by the canvas status widget. */
export interface ContinuationPlan {
  id: string;
  canvas_id: string;
  session_id?: string;
  node_ids: string[];
  state: ContinuationPlanState;
  revision: number;
  summary: ContinuationPlanSummary;
  continuation_support?: ContinuationSupport;
  updated_at?: string;
  [key: string]: unknown;
}

export interface ContinuationsResponse {
  plans: ContinuationPlan[];
  continuation_support?: ContinuationSupport;
}

export interface ProductionCountMetric {
  value: number | null;
  state: 'observed' | 'partial' | 'unknown';
  sources: string[];
  note?: string;
}

export interface ProductionTimingMetric {
  state: 'observed' | 'partial' | 'unknown';
  seconds: number | null;
  observed_runs: number;
  unknown_runs: number;
  sources: string[];
  note?: string;
  ongoing?: boolean;
}

/** Read-only evidence-based production summary returned by the Canvas API. */
export interface ProductionSummary {
  canvas_id?: string;
  canvas_version?: number;
  scope_note?: string;
  manifest_error?: string | null;
  as_of: string;
  scope_node_ids: string[] | null;
  run_counts: {
    total: ProductionCountMetric;
    by_status: Record<string, ProductionCountMetric>;
    by_attention: Record<string, ProductionCountMetric>;
  };
  review_counts: Record<string, ProductionCountMetric>;
  current_stages: Array<{ stage: string; label: string; count: number }>;
  continuation: { state: 'active' | 'paused' | 'unknown'; reason?: string | null };
  blockers: Array<{ node_id: string; reason: string; kind: string; source: string }>;
  timings: {
    timeline_elapsed: ProductionTimingMetric;
    cumulative_task_time: ProductionTimingMetric;
    phases: Record<string, ProductionTimingMetric>;
  };
  production_counts: {
    requests: ProductionCountMetric;
    accepted_sources: ProductionCountMetric;
    segments: ProductionCountMetric;
  };
}
