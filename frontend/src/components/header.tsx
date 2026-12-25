'use client';
import Link from 'next/link';
import {useRouter} from 'next/navigation';
import {useAuth} from './auth-provider';

export default function Header(){
  const {user,ready,isAdmin,logout}=useAuth();
  const router=useRouter();
  async function signOut(){await logout();router.push('/');}
  return <>
    <div className="topbar">Livraison suivie · Paiement sécurisé · Service client à votre écoute</div>
    <header className="header"><div className="container nav">
      <Link href="/" className="logo"><span className="logo-mark">N</span> net<span>store</span></Link>
      <nav className="navlinks"><Link href="/">Accueil</Link><Link href="/boutique">Boutique</Link><a href="/#avantages">Nos engagements</a></nav>
      <div className="nav-actions">
        <Link href="/boutique" className="search-link">⌕ <span>Explorer</span></Link>
        <Link href="/panier" className="cart-link"><span className="cart-icon">▱</span><span>Panier</span></Link>
        {ready && !user && <Link href="/connexion" className="account-link">Connexion</Link>}
        {ready && user && <Link href="/compte" className="account-link">👤 <span>{user.name.split(' ')[0]}</span></Link>}
        {ready && isAdmin && <Link href="/admin" className="admin-link">Admin</Link>}
        {ready && user && <button type="button" onClick={signOut} className="logout-button" title="Déconnexion" aria-label="Déconnexion">↪<span>Déconnexion</span></button>}
      </div>
    </div></header>
  </>;
}
