'use client';
import {useState} from 'react';
import Link from 'next/link';
import {useRouter} from 'next/navigation';
import {useAuth} from '@/components/auth-provider';
import {useCart} from '@/components/cart-provider';
import {createOrder} from '@/lib/api';
import {countryByName} from '@/lib/countries';

export default function Commande(){
  const {user,ready,isAdmin}=useAuth();
  const {items,subtotal,clear}=useCart();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const router=useRouter();

  async function submit(){
    setError('');setBusy(true);
    try{
      const result=await createOrder(items);
      result.data.country=user?.country||result.data.country;
      clear();
      sessionStorage.setItem('netstore-last-order',JSON.stringify(result));
      router.push(`/commande/confirmation?ref=${encodeURIComponent(result.data.reference)}`);
    }catch(err){setError(err instanceof Error?err.message:'Impossible de créer la commande.');}
    finally{setBusy(false);}
  }

  if(!ready)return <section className="container page-section"><div className="notice">Chargement…</div></section>;

  if(isAdmin)return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">COMPTE ADMINISTRATEUR</span>
    <h1>Pas de <em>commande.</em></h1>
    <p>Ton compte est réservé à l'administration de la boutique. Le formulaire de commande n'est pas accessible aux administrateurs.</p>
    <Link href="/admin" className="button button-dark">Ouvrir l'espace propriétaire ↗</Link>
  </div></section>;

  if(!user)return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">CONNEXION REQUISE</span>
    <h1>Connecte-toi <em>pour commander.</em></h1>
    <p>Tes informations ne sont saisies qu'une seule fois, à l'inscription. Connecte-toi (ou crée ton compte) pour retrouver automatiquement tes coordonnées.</p>
    <Link href="/connexion?next=/commande" className="button button-dark">Se connecter ↗</Link>
    <p className="auth-switch">Pas encore de compte ? <Link href="/inscription?next=/commande" className="text-link">Créer un compte</Link></p>
  </div></section>;

  if(!items.length)return <section className="container page-section"><div className="empty-state"><h2>Aucun article à commander.</h2><Link href="/boutique" className="button button-dark">Retour à la boutique</Link></div></section>;

  const country=countryByName(user.country);

  return <section className="container page-section">
    <div className="page-intro compact"><span className="eyebrow">DERNIÈRE ÉTAPE</span><h1>Finaliser la <em>commande.</em></h1><p>Aucune information à ressaisir : nous utilisons le profil enregistré sur ton compte.</p></div>
    <div className="checkout-layout">
      <div className="checkout-form">
        <h2>Livraison à</h2>
        <div className="profile-card compact-card">
          <p><b>{user.name}</b></p>
          <p>{user.phone} · {country.flag} {user.country}</p>
          <p>{user.address}, {user.city}</p>
          <Link href="/compte" className="text-link">Modifier mes informations ↗</Link>
        </div>
        {error&&<div className="form-error">{error}</div>}
        <button disabled={busy} onClick={submit} className="button button-dark full-button">{busy?'Création de la commande…':'Confirmer et continuer vers le paiement ↗'}</button>
        <small className="form-note">Le prix et le stock sont vérifiés par le backend. Aucun numéro de carte bancaire n'est saisi sur cette page.</small>
      </div>
      <aside className="summary"><h2>Votre commande</h2>{items.map(x=><div key={x.product.id}><span>{x.product.name} × {x.quantity}</span><b>{new Intl.NumberFormat('fr-FR',{style:'currency',currency:x.product.currency||'XOF',maximumFractionDigits:0}).format(Number(x.product.price)*x.quantity)}</b></div>)}<hr/><div className="summary-total"><span>Total estimé</span><strong>{new Intl.NumberFormat('fr-FR',{style:'currency',currency:items[0]?.product.currency||'XOF',maximumFractionDigits:0}).format(subtotal)}</strong></div></aside>
    </div>
  </section>;
}
