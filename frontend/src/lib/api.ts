import type { Product, Customer, CartLine } from './types';
const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:5000/api/v1').replace(/\/$/, '');
async function request<T>(path:string, init?:RequestInit):Promise<T> {
  let response:Response;
  try { response = await fetch(`${API_URL}${path}`, { ...init, headers:{'Content-Type':'application/json', ...init?.headers}, cache:'no-store' }); }
  catch { throw new Error('Le serveur NetStore est injoignable. Vérifie que le backend Flask est démarré.'); }
  const body = await response.json().catch(()=>({}));
  if (!response.ok) throw new Error(body?.error?.message || 'Une erreur est survenue.');
  return body as T;
}
export async function getProducts(params='') { return request<{data:Product[];meta:{page:number;pages:number;total:number}}>(`/products${params}`); }
export async function getProduct(id:string) { return request<{data:Product}>(`/products/${id}`); }
export async function getCategories() { return request<{data:string[]}>('/categories'); }
export async function createOrder(customer:Customer, lines:CartLine[]) {
 return request<{data:{reference:string;total:string;currency:string};payment:{provider:string;status:string;checkout_url:string|null}}>('/orders',{method:'POST',body:JSON.stringify({customer,items:lines.map(x=>({product_id:x.product.id,quantity:x.quantity}))})});
}
