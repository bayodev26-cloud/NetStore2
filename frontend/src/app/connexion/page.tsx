'use client';
import {FormEvent,Suspense,useState} from 'react';
import Link from 'next/link';
import {useRouter,useSearchParams} from 'next/navigation';
import {useAuth} from '@/components/auth-provider';

function LoginForm(){
  const {login,user}=useAuth();
  const router=useRouter();
  const params=useSearchParams();
  const nextRaw=params.get('next')||'/';
  const next=nextRaw.startsWith('/')&&!nextRaw.startsWith('//')?nextRaw:'/';
  const [email,setEmail]=useState('');
  const [password,setPassword]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setError('');setBusy(true);
    try{
      const user=await login(email.trim(),password.trim());
      router.push(user.role==='admin'&&next==='/'?'/admin':next);
    }catch(err){setError(err instanceof Error?err.message:'Connexion impossible.');}
    finally{setBusy(false);}
  }

  if(user)return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">DÉJÀ CONNECTÉ</span>
    <h1>Tu es déjà <em>connecté.</em></h1>
    <p>Tu utilises le compte <b>{user.email}</b>. Déconnecte-toi depuis l'en-tête si tu veux changer de compte.</p>
    <Link href={user.role==='admin'?'/admin':'/compte'} className="button button-dark">Accéder à mon espace ↗</Link>
  </div></section>;

  return <section className="container page-section">
    <div className="auth-card">
      <span className="eyebrow">ESPACE CLIENT</span>
      <h1>Content de <em>vous revoir.</em></h1>
      <p>Connecte-toi pour retrouver tes commandes et accéder à ton espace.</p>
      <form onSubmit={submit} className="checkout-form">
        <div className="form-grid">
          <label className="wide">Adresse e-mail<input value={email} onChange={e=>setEmail(e.target.value)} type="email" required autoComplete="email"/></label>
          <label className="wide">Mot de passe<input value={password} onChange={e=>setPassword(e.target.value)} type="password" required autoComplete="current-password"/></label>
        </div>
        {error&&<div className="form-error">{error}</div>}
        <button disabled={busy} className="button button-dark full-button">{busy?'Connexion…':'Se connecter ↗'}</button>
      </form>
      <p className="auth-switch">Pas encore de compte ? <Link href={`/inscription${next!=='/'?`?next=${encodeURIComponent(next)}`:''}`} className="text-link">Créer un compte</Link></p>
    </div>
  </section>;
}

export default function Connexion(){return <Suspense fallback={<div className="container page-section">Chargement…</div>}><LoginForm/></Suspense>}
