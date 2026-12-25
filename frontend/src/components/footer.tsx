import Link from 'next/link';

const whatsappDisplay = process.env.NEXT_PUBLIC_WHATSAPP_NUMBER || '';
const whatsappTarget = whatsappDisplay.replace(/\D/g, '') || whatsappDisplay.replace(/\s+/g, '');

export default function Footer() {
  return <footer className="footer">
    <div className="container footer-grid">
      <div><Link href="/" className="logo footer-logo"><span className="logo-mark">N</span> net<span>store</span></Link><p>La technologie utile, sélectionnée avec soin.</p></div>
      <div><b>Découvrir</b><Link href="/boutique">Tous les produits</Link><Link href="/panier">Mon panier</Link></div>
      <div><b>NetStore</b>{whatsappTarget && <a href={`https://wa.me/${encodeURIComponent(whatsappTarget)}`} target="_blank" rel="noopener noreferrer">💬 WhatsApp : {whatsappDisplay}</a>}<a href="mailto:contact@netstore.example">Nous contacter</a><span>Paiement sécurisé</span><span>Livraison suivie</span></div>
    </div>
    <div className="container copyright">© {new Date().getFullYear()} NetStore. Tous droits réservés.</div>
  </footer>;
}
