'use client';
import {createContext,useCallback,useContext,useEffect,useMemo,useState} from 'react';
import {login as apiLogin, register as apiRegister, logout as apiLogout, me, setApiToken} from '@/lib/api';
import type {RegisterPayload} from '@/lib/api';
import type {AuthSession, AuthUser} from '@/lib/types';

const AUTH_KEY='netstore-auth';
type AuthContextType={
  user:AuthUser|null; ready:boolean; isAdmin:boolean;
  login:(email:string,password:string)=>Promise<AuthUser>;
  register:(payload:RegisterPayload)=>Promise<AuthUser>;
  logout:()=>Promise<void>;
  refresh:()=>Promise<void>;
};
const AuthContext=createContext<AuthContextType|null>(null);

function saveSession(session:AuthSession){
  setApiToken(session.access_token);
  localStorage.setItem(AUTH_KEY,JSON.stringify(session));
}
function clearSession(){
  setApiToken(null);
  localStorage.removeItem(AUTH_KEY);
}

export function AuthProvider({children}:{children:React.ReactNode}){
  const [user,setUser]=useState<AuthUser|null>(null);
  const [ready,setReady]=useState(false);

  useEffect(()=>{
    let active=true;
    (async()=>{
      try{
        const raw=localStorage.getItem(AUTH_KEY);
        if(!raw){if(active)setReady(true);return;}
        const session=JSON.parse(raw) as AuthSession;
        if(!session.access_token){clearSession();if(active)setReady(true);return;}
        setApiToken(session.access_token);
        const fresh=await me();
        if(active){setUser(fresh.data);localStorage.setItem(AUTH_KEY,JSON.stringify({...session,user:fresh.data}));}
      }catch{clearSession();}
      finally{if(active)setReady(true);}
    })();
    return ()=>{active=false};
  },[]);

  const login=useCallback(async(email:string,password:string)=>{
    const session=(await apiLogin(email,password)).data;
    saveSession(session);setUser(session.user);
    return session.user;
  },[]);

  const register=useCallback(async(payload:RegisterPayload)=>{
    const session=(await apiRegister(payload)).data;
    saveSession(session);setUser(session.user);
    return session.user;
  },[]);

  const logout=useCallback(async()=>{
    try{await apiLogout();}catch{}
    clearSession();setUser(null);
  },[]);

  const refresh=useCallback(async()=>{
    const fresh=await me();
    setUser(fresh.data);
  },[]);

  const value=useMemo(()=>({user,ready,isAdmin:user?.role==='admin',login,register,logout,refresh}),[user,ready,login,register,logout,refresh]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(){
  const value=useContext(AuthContext);
  if(!value)throw new Error('useAuth doit être utilisé dans AuthProvider');
  return value;
}
