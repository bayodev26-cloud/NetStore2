'use client';
import Link from 'next/link';
import {useSearchParams} from 'next/navigation';
import {Suspense,useEffect,useState} from 'react';

type LastOrder={
  data:{reference:string;total:string;currency:string;country?:string};
  payment:{provider:string;status:string;checkout_url:string|null;whatsapp_number?:string|null};
};

function ConfirmationContent(){
  const params=useSearchParams();
  const [order,setOrder]=useState<LastOrder|null>(null);
  useEffect(()=>{
    try{
      const raw=sessionStorage.getItem('netstore-last-order');
      if(raw) setOrder(JSON.parse(raw) as LastOrder);
    }catch{}
  },[]);
  const ref=params.get('ref')||order?.data.reference;
  const checkoutUrl=order?.payment.checkout_url;
  const whatsappNumber=order?.payment.whatsapp_number;
  return <section className="container page-section">
    <div className="empty-state confirmation">
      <div className="success-mark">✓</div>
      <span className="eyebrow">COMMANDE CRÉÉE</span>
      <h1>Merci pour <em>votre confiance.</em></h1>
      <p>Votre commande a été transmise. Il reste à confirmer le paiement.</p>
      {ref&&<p className="order-ref">Référence : <b>{ref}</b>{order?.data.total?` · ${Number(order.data.total).toLocaleString('fr-FR')} ${order.data.currency}`:''}{order?.data.country?` · ${order.data.country}`:''}</p>}
      {checkoutUrl
        ? <div className="whatsapp-actions">
            <a href={checkoutUrl} target="_blank" rel="noopener noreferrer" className="whatsapp-button">
              💬 Confirmer le paiement sur WhatsApp ↗
            </a>
            <small>Une conversation WhatsApp s'ouvrira avec la référence et le montant de votre commande préremplis.{whatsappNumber?` Numéro du vendeur : ${whatsappNumber} (à enregistrer avec l'indicatif du pays).`:''}</small>
          </div>
        : <div className="notice">Le numéro WhatsApp du vendeur n'est pas encore configuré. Votre commande est enregistrée et sera confirmée manuellement.</div>}
      <Link href="/boutique" className="button button-dark">Continuer mes achats ↗</Link>
    </div>
  </section>;
}

export default function Confirmation(){return <Suspense fallback={<div className="container page-section">Chargement…</div>}><ConfirmationContent/></Suspense>}
