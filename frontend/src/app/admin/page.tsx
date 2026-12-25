'use client';
import {FormEvent,useCallback,useEffect,useState} from 'react';
import Link from 'next/link';
import {useAuth} from '@/components/auth-provider';
import {getAdminDashboard,getAdminOrder,getAdminOrders,updateAdminOrder} from '@/lib/api';
import type {AdminOrder} from '@/lib/types';

const STATUS_LABELS:Record<string,string>={
  pending_payment:'En attente de paiement',confirmed:'Confirmée',processing:'En préparation',
  shipped:'Expédiée',delivered:'Livrée',cancelled:'Annulée',
};
const PAYMENT_LABELS:Record<string,string>={pending:'En attente',paid:'Payée',failed:'Échouée',refunded:'Remboursée'};
const fmtMoney=(value:string,currency:string)=>new Intl.NumberFormat('fr-FR',{style:'currency',currency:currency||'XOF',maximumFractionDigits:0}).format(Number(value));
const fmtDate=(value:string|null)=>value?new Date(value).toLocaleString('fr-FR',{dateStyle:'short',timeStyle:'short'}):'';

function nextActions(order:AdminOrder):{label:string;payload:{status?:string;payment_status?:string};dark?:boolean}[]{
  const actions:{label:string;payload:{status?:string;payment_status?:string};dark?:boolean}[]=[];
  if(order.payment_status==='pending'){
    actions.push({label:'✓ Paiement reçu (WhatsApp)',payload:{payment_status:'paid'},dark:true});
    actions.push({label:'Annuler la commande',payload:{status:'cancelled'}});
  }
  if(order.payment_status==='paid'){
    const next:Record<string,{label:string;status:string}>={
      pending_payment:{label:'Confirmer la commande',status:'confirmed'},
      confirmed:{label:'Passer en préparation',status:'processing'},
      processing:{label:'Marquer expédiée',status:'shipped'},
      shipped:{label:'Marquer livrée',status:'delivered'},
    };
    const step=next[order.status];
    if(step) actions.push({label:step.label,payload:{status:step.status},dark:true});
    if(order.status==='pending_payment'||order.status==='confirmed') actions.push({label:'Rembourser',payload:{payment_status:'refunded'}});
  }
  if(order.payment_status==='refunded'&&order.status!=='cancelled'){
    actions.push({label:'Annuler la commande',payload:{status:'cancelled'}});
  }
  return actions;
}

export default function AdminPage(){
  const {user,ready,isAdmin}=useAuth();
  const [orders,setOrders]=useState<AdminOrder[]>([]);
  const [query,setQuery]=useState('');
  const [stats,setStats]=useState<{products:number;orders:number;pending_orders:number;paid_revenue:string;currency:string}|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [busyRef,setBusyRef]=useState('');

  const load=useCallback(async()=>{
    const [list,dash]=await Promise.all([getAdminOrders(),getAdminDashboard()]);
    setOrders(list.data);setStats(dash.data);
  },[]);

  useEffect(()=>{
    if(!isAdmin)return;
    let active=true;
    load().catch(err=>{if(active)setError(err instanceof Error?err.message:'Chargement impossible.');})
      .finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false};
  },[isAdmin,load]);

  async function search(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setError('');setNotice('');
    const ref=query.trim();
    if(!ref)return;
    try{
      const exact=await getAdminOrder(ref);
      setOrders([exact.data]);
      setNotice(`Commande ${exact.data.reference} trouvée.`);
    }catch(err){
      const list=await getAdminOrders();
      const matches=list.data.filter(o=>o.reference.toLowerCase().includes(ref.toLowerCase())||o.customer.name.toLowerCase().includes(ref.toLowerCase()));
      setOrders(matches);
      setNotice(matches.length?`${matches.length} commande(s) correspondant à « ${ref} ».`:`Aucune commande trouvée pour « ${ref} ».`);
    }
  }

  async function act(order:AdminOrder,payload:{status?:string;payment_status?:string}){
    setBusyRef(order.reference);setError('');setNotice('');
    try{
      await updateAdminOrder(order.reference,payload);
      await load();
      setNotice(payload.payment_status==='paid'
        ?`Paiement de ${order.reference} confirmé. Tu peux maintenant confirmer et préparer la commande.`
        :`Commande ${order.reference} mise à jour.`);
    }catch(err){setError(err instanceof Error?err.message:'Mise à jour impossible.');}
    finally{setBusyRef('');}
  }

  if(!ready||loading&&isAdmin)return <section className="container page-section"><div className="notice">Chargement de l'espace propriétaire…</div></section>;

  if(!user)return <section className="container page-section">
    <div className="auth-card">
      <span className="eyebrow">ESPACE PROPRIÉTAIRE</span>
      <h1>Accès <em>réservé.</em></h1>
      <p>Connecte-toi avec un compte administrateur pour consulter et valider les commandes.</p>
      <Link href="/connexion?next=/admin" className="button button-dark">Se connecter ↗</Link>
    </div>
  </section>;

  if(!isAdmin)return <section className="container page-section">
    <div className="auth-card">
      <span className="eyebrow">ESPACE PROPRIÉTAIRE</span>
      <h1>Accès <em>réservé aux administrateurs.</em></h1>
      <p>Tu es connecté en tant que <b>{user.email}</b> (compte client). Cet espace n'est pas accessible avec ton compte.</p>
      <Link href="/boutique" className="button button-dark">Retour à la boutique ↗</Link>
    </div>
  </section>;

  const visible=orders.filter(o=>!query.trim()||o.reference.toLowerCase().includes(query.trim().toLowerCase())||o.customer.name.toLowerCase().includes(query.trim().toLowerCase()));

  return <section className="container page-section">
    <div className="admin-head">
      <div><span className="eyebrow">ESPACE PROPRIÉTAIRE</span><h1>Suivi des <em>commandes.</em></h1></div>
    </div>
    {stats&&<div className="admin-stats">
      <div><small>Commandes</small><b>{stats.orders}</b></div>
      <div><small>En attente de paiement</small><b>{stats.pending_orders}</b></div>
      <div><small>Produits actifs</small><b>{stats.products}</b></div>
      <div><small>Recettes encaissées</small><b>{fmtMoney(stats.paid_revenue,stats.currency)}</b></div>
    </div>}
    <div className="admin-toolbar">
      <form onSubmit={search} className="admin-search">
        <input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Référence NS-… ou nom du client"/>
        <button type="submit" className="button button-dark">Rechercher</button>
        {query&&<button type="button" className="filter" onClick={()=>{setQuery('');load();}}>Tout afficher</button>}
      </form>
      <span className="result-count">{visible.length} commande{visible.length>1?'s':''}</span>
    </div>
    {error&&<div className="notice error">{error}</div>}
    {notice&&<div className="notice">{notice}</div>}
    {!visible.length
      ? <div className="empty-state"><h2>Aucune commande à afficher.</h2><p>Les commandes passées depuis la boutique apparaissent ici avec leur référence et les coordonnées du client.</p></div>
      : <div className="admin-orders">{visible.map(order=><article key={order.reference} className="admin-order">
          <div className="admin-order-head">
            <div><span className="admin-ref">{order.reference}</span><small>{fmtDate(order.created_at)}</small></div>
            <div className="admin-badges">
              <span className={`badge badge-${order.payment_status}`}>Paiement : {PAYMENT_LABELS[order.payment_status]||order.payment_status}</span>
              <span className="badge">{STATUS_LABELS[order.status]||order.status}</span>
            </div>
          </div>
          <div className="admin-order-body">
            <div>
              <h3>Client</h3>
              <p><b>{order.customer.name}</b> · {order.customer.phone}</p>
              <p>{order.customer.email}</p>
              <p>{order.customer.address}, {order.customer.city}, {order.customer.country}</p>
              {order.customer.note&&<p>Note : {order.customer.note}</p>}
            </div>
            <div>
              <h3>Articles</h3>
              {order.items.map(item=><p key={item.product_id}>{item.quantity} × {item.product_name} — {fmtMoney(item.line_total,order.currency)}</p>)}
              <p className="admin-total">Total : <b>{fmtMoney(order.total,order.currency)}</b></p>
            </div>
          </div>
          <div className="admin-actions">
            {nextActions(order).map(action=><button key={action.label} disabled={busyRef===order.reference}
              className={action.dark?'button button-dark':'filter'} onClick={()=>act(order,action.payload)}>{action.label}</button>)}
            {!nextActions(order).length&&<small>Aucune action disponible pour cette commande.</small>}
          </div>
        </article>)}</div>}
  </section>;
}
