import type { Product, CartLine, AdminOrder, AuthUser, AuthSession } from './types';
const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:5000/api/v1').replace(/\/$/, '');
let apiToken: string | null = null;
export function setApiToken(token: string | null) { apiToken = token; }
export function getApiToken() { return apiToken; }

async function request<T>(path:string, init?:RequestInit):Promise<T> {
  let response:Response;
  const headers:Record<string,string>={'Content-Type':'application/json',...(apiToken?{Authorization:`Bearer ${apiToken}`}:{}),...(init?.headers as Record<string,string>|undefined)};
  try { response = await fetch(`${API_URL}${path}`, { ...init, headers, cache:'no-store' }); }
  catch { throw new Error('Le serveur NetStore est injoignable. Vérifie que le backend Flask est démarré.'); }
  const body = await response.json().catch(()=>({}));
  if (!response.ok) throw new Error(body?.error?.message || 'Une erreur est survenue.');
  return body as T;
}
export async function getProducts(params='') { return request<{data:Product[];meta:{page:number;pages:number;total:number}}>(`/products${params}`); }
export async function getProduct(id:string) { return request<{data:Product}>(`/products/${id}`); }
export async function getCategories() { return request<{data:string[]}>('/categories'); }
export async function createOrder(lines:CartLine[]) {
 return request<{data:{reference:string;total:string;currency:string;country?:string};payment:{provider:string;status:string;checkout_url:string|null;whatsapp_number?:string|null}}>('/orders',{method:'POST',body:JSON.stringify({items:lines.map(x=>({product_id:x.product.id,quantity:x.quantity}))})});
}

/* Authentification */
export type RegisterPayload={name:string;email:string;password:string;phone:string;address:string;city:string;country:string};
export type ProfilePayload={name:string;phone:string;address:string;city:string;country:string};
export async function login(email:string, password:string) {
 return request<{data:AuthSession}>('/auth/login',{method:'POST',body:JSON.stringify({email,password})});
}
export async function register(payload:RegisterPayload) {
 return request<{data:AuthSession}>('/auth/register',{method:'POST',body:JSON.stringify(payload)});
}
export async function me() { return request<{data:AuthUser}>('/auth/me'); }
export async function updateProfile(payload:ProfilePayload) { return request<{data:AuthUser}>('/auth/me',{method:'PATCH',body:JSON.stringify(payload)}); }
export async function logout() { return request<{message:string}>('/auth/logout',{method:'POST'}); }

/* Espace client */
export async function getMyOrders() { return request<{data:AdminOrder[]}>('/account/orders?per_page=50'); }

/* Espace propriétaire */
export async function getAdminOrders() {
 return request<{data:AdminOrder[];meta:{total:number}}>('/admin/orders?per_page=100');
}
export async function getAdminOrder(reference:string) {
 return request<{data:AdminOrder}>(`/admin/orders/${encodeURIComponent(reference)}`);
}
export async function updateAdminOrder(reference:string, payload:{status?:string;payment_status?:string}) {
 return request<{data:AdminOrder}>(`/admin/orders/${encodeURIComponent(reference)}`,{method:'PATCH',body:JSON.stringify(payload)});
}
export async function getAdminDashboard() {
 return request<{data:{products:number;orders:number;pending_orders:number;paid_revenue:string;currency:string}}>('/admin/dashboard');
}
