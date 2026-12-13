import type { Edge } from '@xyflow/react';
import type { Capability, FlowNode, Run } from '../types';
import type { StoryNodePatch } from '../workspace';

export interface InspectorProps {
  embedded?: boolean;
  node?: FlowNode;
  nodes: FlowNode[];
  edges: Edge[];
  capabilities: Capability[];
  runs: Run[];
  canExecute: boolean;
  saveBlocked: boolean;
  onUpdate: (patch: StoryNodePatch) => void;
  onUpdateOptions: (provider: string, key: string, value: string | number | boolean | undefined) => void;
  onMoveReference?: (edgeId: string, direction: -1 | 1) => void;
  onSelectNode: (nodeId: string) => void;
  onRemove: () => void;
  onExecute: () => void;
  onUploadAsset: (file: File) => Promise<void>;
  onImportAssetPath: () => Promise<void>;
  onCompositionChange: (composing: boolean) => void;
  onOpenPreview: (run: Run) => void;
  onOpenMedia: (output: Run['outputs'][number]) => void;
  onClose?: () => void;
}
