import type {Metadata} from 'next';
import './globals.css';
import {CartProvider} from '@/components/cart-provider';
import {AuthProvider} from '@/components/auth-provider';
import Header from '@/components/header';
import Footer from '@/components/footer';

export const metadata:Metadata={title:'NetStore — La technologie, simplement',description:'Découvrez une sélection d’accessoires et de produits tech chez NetStore.'};

export default function RootLayout({children}:{children:React.ReactNode}){
  return <html lang="fr"><body>
    <AuthProvider><CartProvider><Header/><main>{children}</main><Footer/></CartProvider></AuthProvider>
  </body></html>;
}
