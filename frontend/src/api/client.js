/**
 * Centralized API request wrapper over Flask JSON endpoints (/api/* + existing JSON routes).
 */
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');

function resolveApiUrl(url) {
  if (/^(?:[a-z][a-z\d+.-]*:)?\/\//i.test(url)) return url;
  return `${API_BASE_URL}${url.startsWith('/') ? url : `/${url}`}`;
}

export async function apiRequest(url, options = {}) {
  const { method = 'GET', body, headers = {}, isFormData = false } = options;
  const fetchOpts = {
    method,
    credentials: 'same-origin',
    headers: isFormData ? { ...headers } : { 'Content-Type': 'application/json', ...headers },
  };
  if (body !== undefined) {
    fetchOpts.body = isFormData ? body : JSON.stringify(body);
  }

  const res = await fetch(resolveApiUrl(url), fetchOpts);
  const contentType = res.headers.get('content-type') || '';
  const data = contentType.includes('application/json')
    ? await res.json().catch(() => ({}))
    : { error: await res.text().catch(() => 'Unexpected response') };

  if (!res.ok) {
    const err = new Error(data.error || data.reason || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const apiGet = (url) => apiRequest(url, { method: 'GET' });
export const apiPost = (url, body) => apiRequest(url, { method: 'POST', body });
export const apiPut = (url, body) => apiRequest(url, { method: 'PUT', body });
export const apiDelete = (url, body) => apiRequest(url, { method: 'DELETE', body });
export const apiUpload = (url, formData) => apiRequest(url, { method: 'POST', body: formData, isFormData: true });
