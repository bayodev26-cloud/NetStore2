export type Country = { code:string; name:string; dial:string; flag:string };

export const COUNTRIES: Country[] = [
  {code:'ML',name:'Mali',dial:'+223',flag:'🇲🇱'},
  {code:'SN',name:'Sénégal',dial:'+221',flag:'🇸🇳'},
  {code:'CI',name:"Côte d'Ivoire",dial:'+225',flag:'🇨🇮'},
  {code:'BF',name:'Burkina Faso',dial:'+226',flag:'🇧🇫'},
  {code:'NE',name:'Niger',dial:'+227',flag:'🇳🇪'},
  {code:'TG',name:'Togo',dial:'+228',flag:'🇹🇬'},
  {code:'BJ',name:'Bénin',dial:'+229',flag:'🇧🇯'},
  {code:'GH',name:'Ghana',dial:'+233',flag:'🇬🇭'},
  {code:'NG',name:'Nigeria',dial:'+234',flag:'🇳🇬'},
  {code:'GM',name:'Gambie',dial:'+220',flag:'🇬🇲'},
  {code:'GN',name:'Guinée',dial:'+224',flag:'🇬🇳'},
  {code:'MR',name:'Mauritanie',dial:'+222',flag:'🇲🇷'},
  {code:'SL',name:'Sierra Leone',dial:'+232',flag:'🇸🇱'},
  {code:'LR',name:'Liberia',dial:'+231',flag:'🇱🇷'},
  {code:'FR',name:'France',dial:'+33',flag:'🇫🇷'},
  {code:'BE',name:'Belgique',dial:'+32',flag:'🇧🇪'},
  {code:'CA',name:'Canada',dial:'+1',flag:'🇨🇦'},
  {code:'US',name:'États-Unis',dial:'+1',flag:'🇺🇸'},
  {code:'CH',name:'Suisse',dial:'+41',flag:'🇨🇭'},
  {code:'OTHER',name:'Autre pays',dial:'',flag:'🌍'},
];

export function countryByName(name?:string|null):Country{
  return COUNTRIES.find(c=>c.name.toLowerCase()===(name||'').toLowerCase())||COUNTRIES[0];
}

export function formatPhone(raw:string,dial:string):string{
  const value=raw.trim();
  const digits=value.replace(/\D/g,'');
  if(value.startsWith('+')) return `+${digits}`;
  return dial&&digits?`${dial}${digits.replace(/^0+/, '')}`:digits;
}
