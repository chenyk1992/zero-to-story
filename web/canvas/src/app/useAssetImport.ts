import { useCallback } from 'react';
import { importAssetPath, uploadAsset } from '../api';
import type { AssetRef } from '../types';
import type { StoryNodeData, StoryNodePatch } from '../workspace';
import { importedAssetPatch, sameImportRequest } from '../imports';
import type { CanvasRefs } from './canvasRefs';
import { latestSuccessfulRun } from './runPresentation';

export interface AssetImportDeps {
  updateNodeById: (id: string, patch: StoryNodePatch) => void;
  setConnectionError: (message: string) => void;
}

export function useAssetImport(refs: CanvasRefs, deps: AssetImportDeps) {
  const { updateNodeById, setConnectionError } = deps;

  const handleUploadAsset = useCallback(async (nodeId: string, file: File) => {
    const canvasId = refs.activeIdRef.current;
    if (!nodeId || !canvasId) return;
    if (latestSuccessfulRun(refs.runsRef.current, nodeId)) {
      setConnectionError('这个组件已有成功成品，当前不会覆盖它。请新建一个图片或视频组件来导入另一份成品。');
      return;
    }
    const asset = await uploadAsset(file);
    if (refs.activeIdRef.current !== canvasId) return;
    const current = refs.nodesRef.current.find((node) => node.id === nodeId);
    if (!current) return;
    const patch = importedAssetPatch(current.data as unknown as StoryNodeData, asset as AssetRef);
    if (patch) updateNodeById(nodeId, patch);
  }, [setConnectionError, updateNodeById]);

  const handleImportPath = useCallback(async (nodeId: string) => {
    const canvasId = refs.activeIdRef.current;
    if (!nodeId || !canvasId) return;
    if (latestSuccessfulRun(refs.runsRef.current, nodeId)) {
      setConnectionError('这个组件已有成功成品，当前不会覆盖它。请新建一个图片或视频组件来导入另一份成品。');
      return;
    }
    const node = refs.nodesRef.current.find((item) => item.id === nodeId);
    const path = node?.data.import_path ?? node?.data.asset?.path;
    if (!path) return;
    if (node && sameImportRequest(node.data as unknown as StoryNodeData, path)) return;
    try {
      const asset = await importAssetPath(path);
      if (refs.activeIdRef.current !== canvasId) return;
      const current = refs.nodesRef.current.find((item) => item.id === nodeId);
      if (!current) return;
      const patch = importedAssetPatch(current.data as unknown as StoryNodeData, asset as AssetRef, path);
      if (patch) updateNodeById(nodeId, patch);
    } catch (error) {
      setConnectionError(error instanceof Error ? error.message : '导入素材失败');
    }
  }, [setConnectionError, updateNodeById]);

  return { handleUploadAsset, handleImportPath };
}

export type AssetImport = ReturnType<typeof useAssetImport>;
