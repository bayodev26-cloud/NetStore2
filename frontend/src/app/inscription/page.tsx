'use client';
import {FormEvent,Suspense,useState} from 'react';
import Link from 'next/link';
import {useRouter,useSearchParams} from 'next/navigation';
import {useAuth} from '@/components/auth-provider';
import {COUNTRIES,formatPhone} from '@/lib/countries';

function RegisterForm(){
  const {register,user}=useAuth();
  const router=useRouter();
  const params=useSearchParams();
  const nextRaw=params.get('next')||'/';
  const next=nextRaw.startsWith('/')&&!nextRaw.startsWith('//')?nextRaw:'/';
  const [name,setName]=useState('');
  const [email,setEmail]=useState('');
  const [countryCode,setCountryCode]=useState('ML');
  const [phone,setPhone]=useState('');
  const [address,setAddress]=useState('');
  const [city,setCity]=useState('');
  const [password,setPassword]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  const country=COUNTRIES.find(c=>c.code===countryCode)||COUNTRIES[0];

  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setError('');setBusy(true);
    try{
      await register({
        name:name.trim(),email:email.trim(),
        phone:formatPhone(phone,country.dial),
        address:address.trim(),city:city.trim(),country:country.name,
        password:password.trim(),
      });
      router.push(next);
    }catch(err){setError(err instanceof Error?err.message:'Inscription impossible.');}
    finally{setBusy(false);}
  }

  if(user)return <section className="container page-section"><div className="auth-card">
    <span className="eyebrow">COMPTE EXISTANT</span>
    <h1>Tu as déjà <em>un compte.</em></h1>
    <p>Tu es connecté avec <b>{user.email}</b>. Une seule inscription par personne : utilise ton compte existant pour commander ou modifier tes informations.</p>
    <Link href={user.role==='admin'?'/admin':'/compte'} className="button button-dark">Accéder à mon espace ↗</Link>
  </div></section>;

  return <section className="container page-section">
    <div className="auth-card">
      <span className="eyebrow">UN SEUL COMPTE, UNE SEULE FOIS</span>
      <h1>Rejoignez <em>NetStore.</em></h1>
      <p>Renseigne tes informations une seule fois : elles seront réutilisées automatiquement pour toutes tes commandes.</p>
      <form onSubmit={submit} className="checkout-form">
        <div className="form-grid">
          <label className="wide">Nom complet<input value={name} onChange={e=>setName(e.target.value)} required maxLength={120} autoComplete="name"/></label>
          <label className="wide">Adresse e-mail<input value={email} onChange={e=>setEmail(e.target.value)} type="email" required autoComplete="email"/></label>
          <label className="wide">Pays de livraison
            <select value={countryCode} onChange={e=>setCountryCode(e.target.value)}>
              {COUNTRIES.map(c=><option key={c.code} value={c.code}>{c.flag} {c.name} {c.dial}</option>)}
            </select>
          </label>
          <label className="wide">Téléphone
            <div className="phone-field"><span className="phone-prefix">{country.dial||'🌍'}</span><input value={phone} onChange={e=>setPhone(e.target.value)} type="tel" required placeholder="89 09 95 61" autoComplete="tel"/></div>
          </label>
          <label className="wide">Adresse de livraison<input value={address} onChange={e=>setAddress(e.target.value)} required maxLength={255} placeholder="Rue, quartier, repère…" autoComplete="street-address"/></label>
          <label className="wide">Ville<input value={city} onChange={e=>setCity(e.target.value)} required maxLength={100} autoComplete="address-level2"/></label>
          <label className="wide">Mot de passe<input value={password} onChange={e=>setPassword(e.target.value)} type="password" required minLength={10} autoComplete="new-password"/><small className="form-note">10 caractères minimum, avec au moins une lettre et un chiffre.</small></label>
        </div>
        {error&&<div className="form-error">{error}</div>}
        <button disabled={busy} className="button button-dark full-button">{busy?'Création du compte…':'Créer mon compte ↗'}</button>
      </form>
      <p className="auth-switch">Déjà inscrit ? <Link href={`/connexion${next!=='/'?`?next=${encodeURIComponent(next)}`:''}`} className="text-link">Se connecter</Link></p>
    </div>
  </section>;
}

export default function Inscription(){return <Suspense fallback={<div className="container page-section">Chargement…</div>}><RegisterForm/></Suspense>}
