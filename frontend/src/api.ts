import type {
  AssistantMessageResponse,
  Cart,
  CheckoutPreview,
  DataQualityReport,
  Dish,
  EvalReport,
  Order,
  OrderActionResponse,
  Restaurant,
  UserProfile,
} from './types';

const DEFAULT_API_BASE_URL = 'https://twiggy-genie-5t1u.onrender.com';

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL
)
  .trim()
  .replace(/\/+$/, '');

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = path.startsWith('http://') || path.startsWith('https://')
    ? path
    : `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) msg = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      // ignore parse error
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      restaurants: number;
      dishes: number;
      llm_enabled: boolean;
      routing_enabled: boolean;
      high_value_threshold_inr: number;
      ranking_weights: Record<string, number>;
    }>('/api/health'),

  getFilters: () =>
    request<{ cities: string[]; cuisines: string[]; price_bands: number[] }>('/api/catalogue/filters'),

  getQuality: () => request<DataQualityReport>('/api/catalogue/quality'),

  listRestaurants: (params: {
    city?: string;
    cuisine?: string;
    is_open?: boolean;
    min_rating?: number;
    price_band?: number;
    query?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params.city) sp.set('city', params.city);
    if (params.cuisine) sp.set('cuisine', params.cuisine);
    if (params.is_open !== undefined) sp.set('is_open', String(params.is_open));
    if (params.min_rating !== undefined) sp.set('min_rating', String(params.min_rating));
    if (params.price_band !== undefined) sp.set('price_band', String(params.price_band));
    if (params.query) sp.set('query', params.query);
    const qs = sp.toString();
    return request<Restaurant[]>(`/api/restaurants${qs ? `?${qs}` : ''}`);
  },

  getRestaurant: (id: string) => request<Restaurant>(`/api/restaurants/${encodeURIComponent(id)}`),

  getMenu: (id: string) => request<Dish[]>(`/api/restaurants/${encodeURIComponent(id)}/menu`),

  getProfile: (sessionId: string) =>
    request<UserProfile>(`/api/profile?session_id=${encodeURIComponent(sessionId)}`),

  saveProfile: (sessionId: string, profile: UserProfile) =>
    request<UserProfile>('/api/profile', {
      method: 'PUT',
      body: JSON.stringify({ session_id: sessionId, profile }),
    }),

  sendMessage: (
    sessionId: string,
    message: string,
    profile: UserProfile,
    context?: Record<string, unknown>,
  ) =>
    request<AssistantMessageResponse>('/api/assistant/message', {
      method: 'POST',
      body: JSON.stringify({
        session_id: sessionId,
        message,
        profile,
        context: context || {},
      }),
    }),

  getCart: (sessionId: string) =>
    request<Cart>(`/api/cart?session_id=${encodeURIComponent(sessionId)}`),

  addToCart: (sessionId: string, dishId: string, quantity = 1) =>
    request<Cart>('/api/cart/items', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, dish_id: dishId, quantity }),
    }),

  updateCartItem: (sessionId: string, itemId: number, quantity: number) =>
    request<Cart>(
      `/api/cart/items/${itemId}?session_id=${encodeURIComponent(sessionId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ quantity }),
      },
    ),

  removeCartItem: (sessionId: string, itemId: number) =>
    request<Cart>(
      `/api/cart/items/${itemId}?session_id=${encodeURIComponent(sessionId)}`,
      { method: 'DELETE' },
    ),

  clearCart: (sessionId: string) =>
    request<Cart>(`/api/cart?session_id=${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),

  checkoutPreview: (sessionId: string, profile: UserProfile) =>
    request<CheckoutPreview>('/api/checkout/preview', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, profile }),
    }),

  createOrder: (payload: {
    session_id: string;
    confirmation_token: string | null;
    confirmed: boolean;
    second_confirmed?: boolean;
    second_confirmation_token?: string | null;
    profile: UserProfile;
  }) =>
    request<OrderActionResponse>('/api/orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listOrders: (sessionId: string) =>
    request<Order[]>(`/api/orders?session_id=${encodeURIComponent(sessionId)}`),

  runEvaluation: (limit?: number) =>
    request<EvalReport>(`/api/evaluation/run${limit ? `?limit=${limit}` : ''}`, {
      method: 'POST',
    }),
};
