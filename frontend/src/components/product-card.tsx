'use client';
import Link from 'next/link';import type {Product} from '@/lib/types';import {useCart} from './cart-provider';
const art=['🎧','⌚','🔊','🖱️','🔋','🎮'];
export default function ProductCard({product,index=0}:{product:Product;index?:number}){
  const {add}=useCart();
  const price=Number(product.price);
  const image=product.image_url;
  return <article className="product-card">
    <Link href={`/produit/${product.id}`} className="product-visual">
      <span className="product-category">{product.category}</span>
      {image
        ? <img src={image} alt={product.name} className="product-image" loading="lazy" onError={(e)=>{(e.currentTarget as HTMLImageElement).style.display='none'; const fb=e.currentTarget.nextElementSibling as HTMLElement|null; if(fb) fb.style.display='flex';}} />
        : null}
      <span className="product-emoji" style={image?{display:'none'}:undefined}>{art[index%art.length]}</span>
      <span className="visual-caption">NETSTORE / ESSENTIALS</span>
    </Link>
    <div className="product-info">
      <Link href={`/produit/${product.id}`} className="product-name">{product.name}</Link>
      <p className="product-desc">{product.description}</p>
      <div className="product-bottom">
        <div><strong>{new Intl.NumberFormat('fr-FR',{style:'currency',currency:product.currency||'XOF',maximumFractionDigits:0}).format(price)}</strong>{product.compare_at_price&&<del>{new Intl.NumberFormat('fr-FR',{style:'currency',currency:product.currency||'XOF',maximumFractionDigits:0}).format(Number(product.compare_at_price))}</del>}</div>
        <button className="add-button" onClick={()=>add(product)} aria-label={`Ajouter ${product.name} au panier`}>+</button>
      </div>
    </div>
  </article>;
}
