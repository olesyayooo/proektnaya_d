import { useEffect, useState } from 'react';
import { request } from '../lib/api';

export function useData(path, token, revision = 0, keepResult = false) {
  const [state, setState] = useState({ loading: true });
  useEffect(() => {
    const controller = new AbortController();
    setState(previous => keepResult && previous.path === path ? previous : { loading: true });
    request(path, { token, signal: controller.signal }).then(
      result => setState({ result, path }),
      error => { if (error.name !== 'AbortError') setState({ error: error.message }); },
    );
    return () => controller.abort();
  }, [path, token, revision, keepResult]);
  return state;
}
