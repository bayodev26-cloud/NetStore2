export type Product = { id:number; name:string; slug:string; category:string; description:string; price:string; currency:string; compare_at_price:string|null; image_url:string|null; stock:number };
export type CartLine = { product:Product; quantity:number };
export type Customer = { name:string; email:string; phone:string; address:string; city:string };
