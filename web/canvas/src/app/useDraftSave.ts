import { useCallback, useRef, useState } from 'react';
import { ApiError, updateCanvas } from '../api';
import { serializeGraph } from '../graph';
import type { CanvasRefs } from './canvasRefs';
import type { CanvasCatalog } from './useCanvasCatalog';

export type SaveState = 'idle' | 'dirty' | 'saving' | 'saved' | 'conflict' | 'error';

export function useDraftSave(refs: CanvasRefs, catalog: Pick<CanvasCatalog, 'setCanvases'>) {
  const [version, setVersion] = useState(0);
  const [dirty, setDirty] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>('idle');
  const [saveError, setSaveError] = useState('');
  const [saveBlocked, setSaveBlocked] = useState(false);
  const saveCanvasRef = useRef<((force?: boolean) => Promise<boolean>) | undefined>(undefined);
  const { setCanvases } = catalog;

  refs.versionRef.current = version;
  refs.dirtyRef.current = dirty;

  const markDirty = useCallback(() => {
    refs.draftRevisionRef.current += 1;
    refs.dirtyRef.current = true;
    setDirty(true);
    setSaveState('dirty');
    setSaveError('');
  }, []);

  const resetSaved = useCallback(() => {
    setDirty(false);
    refs.dirtyRef.current = false;
    setSaveBlocked(false);
    setSaveError('');
    setSaveState('saved');
    refs.draftRevisionRef.current += 1;
  }, []);

  const saveCanvas = useCallback(async (force = false): Promise<boolean> => {
    const canvasId = refs.activeIdRef.current;
    if (!canvasId) return false;
    if (refs.composingRef.current) return false;
    if (!force && !refs.dirtyRef.current) return true;
    const existing = refs.savePromisesRef.current.get(canvasId);
    if (existing) return existing;
    const revision = refs.draftRevisionRef.current;
    const serialized = serializeGraph(refs.nodesRef.current, refs.edgesRef.current, refs.viewportRef.current, refs.selectedIdRef.current ? [refs.selectedIdRef.current] : []);
    const graph = {
      ...refs.graphMetaRef.current,
      ...serialized,
      workspace: refs.workspaceRef.current,
    } as typeof serialized;
    const expectedVersion = refs.versionRef.current;
    setSaveState('saving');
    const requestToken = Symbol(canvasId);
    refs.saveRequestTokensRef.current.set(canvasId, requestToken);
    let saveSucceeded = false;
    const promise = updateCanvas(canvasId, expectedVersion, graph, refs.nameRef.current)
      .then((saved) => {
        // A response may arrive after the user has switched canvases. It may
        // refresh the A entry in the selector, but must not overwrite B's
        // version, draft, or save indicator.
        if (refs.activeIdRef.current === canvasId) {
          setVersion(saved.version);
          refs.versionRef.current = saved.version;
          if (revision === refs.draftRevisionRef.current) {
            setDirty(false);
            refs.dirtyRef.current = false;
            setSaveState('saved');
          } else {
            setSaveState('dirty');
          }
          setSaveBlocked(false);
          setSaveError('');
        }
        setCanvases((current) => current.map((item) => item.id === saved.id ? saved : item));
        saveSucceeded = true;
        return true;
      })
      .catch((error: unknown) => {
        if (refs.activeIdRef.current === canvasId) {
          const apiError = error instanceof ApiError ? error : undefined;
          const conflict = apiError?.status === 409 || apiError?.code === 'version_conflict';
          setSaveState(conflict ? 'conflict' : 'error');
          setSaveBlocked(conflict);
          setSaveError(conflict ? '服务端版本已变化，草稿仍保留在当前页面。请刷新服务版本后再决定是否覆盖。' : (error instanceof Error ? error.message : '保存失败'));
        }
        return false;
      })
      .finally(() => {
        if (refs.saveRequestTokensRef.current.get(canvasId) === requestToken) {
          refs.saveRequestTokensRef.current.delete(canvasId);
          refs.savePromisesRef.current.delete(canvasId);
          if (saveSucceeded && refs.activeIdRef.current === canvasId && refs.dirtyRef.current && !refs.composingRef.current) {
            window.setTimeout(() => {
              if (refs.activeIdRef.current === canvasId && refs.dirtyRef.current && !refs.composingRef.current) void saveCanvasRef.current?.();
            }, 0);
          }
        }
      });
    refs.savePromisesRef.current.set(canvasId, promise);
    return promise;
  }, []);
  saveCanvasRef.current = saveCanvas;

  const retrySave = useCallback(() => {
    setSaveBlocked(false);
    void saveCanvas(true);
  }, [saveCanvas]);

  return { version, setVersion, dirty, saveState, saveError, saveBlocked, markDirty, resetSaved, saveCanvas, retrySave };
}

export type DraftSave = ReturnType<typeof useDraftSave>;
