import { useEffect, useState } from 'react';
import { request } from '../lib/api';

const storageKey = 'library17_token';

export function useSession() {
  const [session, setSession] = useState(() => {
    const token = sessionStorage.getItem(storageKey);
    return token ? { pending: true, token } : {};
  });

  useEffect(() => {
    if (!session.pending) return;
    const controller = new AbortController();
    request('/auth/me', { token: session.token, signal: controller.signal }).then(
      ({ data }) => setSession({ token: session.token, user: data }),
      error => {
        if (error.name === 'AbortError') return;
        sessionStorage.removeItem(storageKey);
        setSession({ error: error.message });
      },
    );
    return () => controller.abort();
  }, [session.pending, session.token]);

  function login(token, user) {
    sessionStorage.setItem(storageKey, token);
    setSession({ token, user });
  }

  function logout() {
    sessionStorage.removeItem(storageKey);
    setSession({});
  }

  return { ...session, login, logout };
}
