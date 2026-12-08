// API Fetch wrapper that adds Bearer token from React state and handles 401 logout
let currentToken = null;
let onUnauthorizedCallback = null;

export function setAuthToken(token) {
  currentToken = token;
}

export function getAuthToken() {
  return currentToken;
}

export function setOnUnauthorized(callback) {
  onUnauthorizedCallback = callback;
}

export const errText = (detail, fallback = 'Operation failed.') => {
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || (typeof d === 'string' ? d : JSON.stringify(d))).join(', ');
  }
  if (typeof detail === 'object') {
    return detail.message || detail.detail || fallback;
  }
  return fallback;
};

/**
 * Standard Indian Rupee currency formatter.
 * Uses en-IN number grouping and rupee symbol (₹).
 * Gracefully handles null / undefined for roles where budget/cost is stripped.
 */
export function formatINR(val, options = {}) {
  if (val === null || val === undefined || val === '') {
    return options.fallback !== undefined ? options.fallback : '—';
  }
  const num = Number(val);
  if (isNaN(num)) {
    return options.fallback !== undefined ? options.fallback : '—';
  }
  const formatted = new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: 2,
    minimumFractionDigits: Number.isInteger(num) ? 0 : 2,
  }).format(num);
  return `₹${formatted}`;
}

export async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});

  if (currentToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${currentToken}`);
  }

  // Set default JSON Content-Type if sending a body and not FormData
  if (options.body && typeof options.body === 'string' && !headers.has('Content-Type')) {
    try {
      JSON.parse(options.body);
      headers.set('Content-Type', 'application/json');
    } catch {
      // not JSON string
    }
  }

  const finalOptions = {
    ...options,
    headers,
  };

  const response = await fetch(url, finalOptions);

  if (response.status === 401) {
    if (onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
  }

  return response;
}

/**
 * Fetch wrapper that returns both the parsed body data and metadata
 * including the X-Total-Count pagination total and X-Process-Time-ms header.
 */
export async function apiFetchWithMeta(url, options = {}) {
  const response = await apiFetch(url, options);
  const totalCountHeader = response.headers.get('X-Total-Count');
  const processTimeHeader = response.headers.get('X-Process-Time-ms');
  
  let data = null;
  try {
    data = await response.json();
  } catch (e) {
    data = null;
  }

  const total = totalCountHeader !== null 
    ? parseInt(totalCountHeader, 10) 
    : (Array.isArray(data) ? data.length : null);

  return {
    response,
    data,
    total: isNaN(total) ? null : total,
    processTimeMs: processTimeHeader ? parseFloat(processTimeHeader) : null,
    ok: response.ok,
    status: response.status,
  };
}

