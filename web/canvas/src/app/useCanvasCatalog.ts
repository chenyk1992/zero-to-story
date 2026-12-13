import { useState } from 'react';
import type { Canvas, Capability } from '../types';

export function useCanvasCatalog() {
  const [canvases, setCanvases] = useState<Canvas[]>([]);
  const [capabilities, setCapabilities] = useState<Capability[]>([]);
  return { canvases, setCanvases, capabilities, setCapabilities };
}

export type CanvasCatalog = ReturnType<typeof useCanvasCatalog>;
