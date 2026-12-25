'use client';
import {FormEvent,useEffect,useState} from 'react';
import Link from 'next/link';
import {useAuth} from '@/components/auth-provider';
import {getMyOrders,updateProfile} from '@/lib/api';
import {COUNTRIES,countryByName,formatPhone} from '@/lib/countries';
import type {AdminOrder} from '@/lib/types';

const STATUS_LABELS:Record<string,string>={pending_payment:'En attente de paiement',confirmed:'Confirmée',processing:'En préparation',shipped:'Expédiée',delivered:'Livrée',cancelled:'Annulée'};
const fmtMoney=(value:string,currency:string)=>new Intl.NumberFormat('fr-FR',{style:'currency',currency:currency||'XOF',maximumFractionDigits:0}).format(Number(value));

export default function ComptePage(){
  const {user,ready,refresh}=useAuth();
  const [orders,setOrders]=useState<AdminOrder[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [editing,setEditing]=useState(false);
  const [busy,setBusy]=useState(false);
  const [name,setName]=useState('');
  const [countryCode,setCountryCode]=useState('ML');
  const [phone,setPhone]=useState('');
  const [address,setAddress]=useState('');
  const [city,setCity]=useState('');

  useEffect(()=>{
    if(!ready||!user||user.role==='admin')return;
    let active=true;
    getMyOrders().then(res=>{if(active)setOrders(res.data);})
      .catch(err=>{if(active)setError(err instanceof Error?err.message:'Impossible de charger vos commandes.');})
      .finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false};
  },[ready,user]);

  function startEdit(){
    if(!user)return;
    const c=countryByName(user.country);
    setName(user.name);setCountryCode(c.code);setPhone(user.phone||'');setAddress(user.address||'');setCity(user.city||'');
    setEditing(true);setError('');setNotice('');
  }

  async function saveProfile(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setBusy(true);setError('');setNotice('');
    const c=COUNTRIES.find(x=>x.code===countryCode)||COUNTRIES[0];
    try{
      await updateProfile({name:name.trim(),phone:formatPhone(phone,c.dial),address:address.trim(),city:city.trim(),country:c.name});
      await refresh();
      setEditing(false);setNotice('Informations mises à jour.');
    }catch(err){setError(err instanceof Error?err.message:'Mise à jour impossible.');}
    finally{setBusy(false);}
  }

  if(!ready)return <section className="container page-section"><div className="notice">Chargement…</div></section>;
  if(!user)return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">ESPACE CLIENT</span><h1>Connecte-toi <em>à ton compte.</em></h1>
    <p>Retrouve tes informations et l'historique de tes commandes en te connectant.</p>
    <Link href="/connexion?next=/compte" className="button button-dark">Se connecter ↗</Link>
  </div></section>;

  if(user.role==='admin')return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">ESPACE PROPRIÉTAIRE</span><h1>Bienvenue, <em>{user.name}.</em></h1>
    <p>Ton compte administrateur sert uniquement à gérer la boutique : tu ne peux pas passer commande.</p>
    <Link href="/admin" className="button button-dark">Ouvrir le suivi des commandes ↗</Link>
  </div></section>;

  const c=countryByName(user.country);

  return <section className="container page-section">
    <div className="page-intro compact"><span className="eyebrow">MON ESPACE</span><h1>Bonjour, <em>{user.name.split(' ')[0]}.</em></h1><p>{user.email}</p></div>
    {error&&<div className="notice error">{error}</div>}
    {notice&&<div className="notice">{notice}</div>}

    {editing?<form onSubmit={saveProfile} className="auth-card checkout-form">
      <h2>Modifier mes informations</h2>
      <div className="form-grid">
        <label className="wide">Nom complet<input value={name} onChange={e=>setName(e.target.value)} required maxLength={120}/></label>
        <label className="wide">Pays de livraison
          <select value={countryCode} onChange={e=>setCountryCode(e.target.value)}>
            {COUNTRIES.map(x=><option key={x.code} value={x.code}>{x.flag} {x.name} {x.dial}</option>)}
          </select>
        </label>
        <label className="wide">Téléphone
          <div className="phone-field"><span className="phone-prefix">{(COUNTRIES.find(x=>x.code===countryCode)||COUNTRIES[0]).dial||'🌍'}</span><input value={phone} onChange={e=>setPhone(e.target.value)} type="tel" required/></div>
        </label>
        <label className="wide">Adresse de livraison<input value={address} onChange={e=>setAddress(e.target.value)} required maxLength={255}/></label>
        <label className="wide">Ville<input value={city} onChange={e=>setCity(e.target.value)} required maxLength={100}/></label>
      </div>
      <div className="admin-actions">
        <button disabled={busy} className="button button-dark">{busy?'Enregistrement…':'Enregistrer ↗'}</button>
        <button type="button" className="filter" onClick={()=>setEditing(false)}>Annuler</button>
      </div>
    </form>:<div className="auth-card profile-card">
      <h2>Mes informations de livraison</h2>
      <p><b>{user.name}</b></p>
      <p>{user.phone||'—'} · {c.flag} {user.country||'—'}</p>
      <p>{user.address||'—'}, {user.city||'—'}</p>
      <button type="button" onClick={startEdit} className="filter">Modifier mes informations</button>
    </div>}

    <h2 className="section-title">Mes commandes</h2>
    {loading?<div className="notice">Chargement de vos commandes…</div>
      :!orders.length?<div className="empty-state"><h2>Aucune commande pour le moment.</h2><p>Toutes les commandes passées avec ton compte apparaîtront ici.</p><Link href="/boutique" className="button button-dark">Explorer la boutique ↗</Link></div>
      :<div className="admin-orders">{orders.map(order=><article key={order.reference} className="admin-order">
          <div className="admin-order-head">
            <div><span className="admin-ref">{order.reference}</span><small>{new Date(order.created_at||'').toLocaleDateString('fr-FR')}</small></div>
            <div className="admin-badges">
              <span className={`badge badge-${order.payment_status}`}>Paiement : {order.payment_status==='paid'?'Payée':'En attente'}</span>
              <span className="badge">{STATUS_LABELS[order.status]||order.status}</span>
            </div>
          </div>
          <div className="admin-order-body">
            <div><h3>Articles</h3>{order.items.map(item=><p key={item.product_id}>{item.quantity} × {item.product_name} — {fmtMoney(item.line_total,order.currency)}</p>)}</div>
            <div><h3>Livraison</h3><p>{order.customer.address}, {order.customer.city}, {order.customer.country}</p><p className="admin-total">Total : <b>{fmtMoney(order.total,order.currency)}</b></p></div>
          </div>
        </article>)}</div>}
  </section>;
}
