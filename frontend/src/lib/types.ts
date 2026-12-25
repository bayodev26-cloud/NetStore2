export type AuthUser = { id:number; name:string; email:string; phone:string|null; address:string|null; city:string|null; country:string|null; role:'customer'|'admin'; created_at:string|null };
export type AuthSession = { user:AuthUser; access_token:string; refresh_token:string; token_type:string };
export type Product = { id:number; name:string; slug:string; category:string; description:string; price:string; currency:string; compare_at_price:string|null; image_url:string|null; stock:number };
export type CartLine = { product:Product; quantity:number };
export type Customer = { name:string; email:string; phone:string; address:string; city:string; country?:string };
export type AdminOrder = {
  id:number; reference:string; status:string; payment_status:string;
  subtotal:string; shipping_fee:string; total:string; currency:string;
  payment_provider:string; created_at:string|null;
  items:{product_id:number;product_name:string;product_slug:string;image_url:string|null;unit_price:string;quantity:number;line_total:string}[];
  customer:{name:string;email:string;phone:string;address:string;city:string;postal_code:string|null;country:string;note:string|null};
};
