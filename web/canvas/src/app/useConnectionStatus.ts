import { useState } from 'react';

export function useConnectionStatus() {
  const [connectionError, setConnectionError] = useState('');
  const [loading, setLoading] = useState(true);
  return { connectionError, setConnectionError, loading, setLoading };
}

export type ConnectionStatus = ReturnType<typeof useConnectionStatus>;
