'use client';
import {createContext,useContext,useEffect,useMemo,useState} from 'react';
import type {CartLine,Product} from '@/lib/types';
type CartContextType={items:CartLine[];count:number;subtotal:number;add:(p:Product)=>void;remove:(id:number)=>void;setQuantity:(id:number,q:number)=>void;clear:()=>void};
const CartContext=createContext<CartContextType|null>(null);
export function CartProvider({children}:{children:React.ReactNode}){
 const [items,setItems]=useState<CartLine[]>([]); const [ready,setReady]=useState(false);
 useEffect(()=>{try{const raw=localStorage.getItem('netstore-cart');if(raw)setItems(JSON.parse(raw));}catch{}setReady(true);},[]);
 useEffect(()=>{if(ready)localStorage.setItem('netstore-cart',JSON.stringify(items));},[items,ready]);
 const value=useMemo(()=>({items,count:items.reduce((s,x)=>s+x.quantity,0),subtotal:items.reduce((s,x)=>s+Number(x.product.price)*x.quantity,0),add:(p:Product)=>setItems(old=>{const found=old.find(x=>x.product.id===p.id);return found?old.map(x=>x.product.id===p.id?{...x,quantity:Math.min(x.quantity+1,50)}:x):[...old,{product:p,quantity:1}]}),remove:(id:number)=>setItems(old=>old.filter(x=>x.product.id!==id)),setQuantity:(id:number,q:number)=>setItems(old=>old.map(x=>x.product.id===id?{...x,quantity:Math.max(1,Math.min(50,q))}:x)),clear:()=>setItems([])}),[items]);
 return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}
export function useCart(){const value=useContext(CartContext);if(!value)throw new Error('useCart doit être utilisé dans CartProvider');return value;}
