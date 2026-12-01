export function query(values) {
  return new URLSearchParams(Object.entries(values).filter(([, value]) => value !== '' && value != null));
}

export async function request(path, { token, body, signal, method } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch(`/api${path}`, {
    method: method || (body ? 'POST' : 'GET'),
    headers,
    body: body ? JSON.stringify(body) : undefined,
    signal,
  });
  const payload = await response.json();
  if (!response.ok || payload.success === false) {
    const detail = payload.detail;
    const message = Array.isArray(detail)
      ? 'Проверьте значения в полях формы.'
      : detail?.message || payload.message || 'Не удалось выполнить запрос.';
    throw Object.assign(new Error(message), { status: response.status });
  }
  return payload;
}
