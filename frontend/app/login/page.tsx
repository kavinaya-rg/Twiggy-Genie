"use client";
import {useState} from "react";
import {api,setToken} from "@/lib/api";
export default function Login(){
  const [isNew,setNew]=useState(false),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();setBusy(true);setError("");
    const {name,email,password}=Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>;
    try{const r=await api<{token:{access_token:string}}>(`/auth/${isNew?"register":"login"}`,"POST",isNew?{name,email,password}:{email,password});
      setToken(r.token.access_token);location.href="/"}
    catch(err){setError((err as Error).message);setBusy(false)}
  }
  return <form onSubmit={submit} className="card mx-auto max-w-sm space-y-3"><h1 className="text-2xl font-bold">{isNew?"Create account":"Sign in"}</h1>
    {isNew&&<input className="field" name="name" aria-label="Name" placeholder="Name" required minLength={2}/>}
    <input className="field" name="email" type="email" aria-label="Email" placeholder="Email" required/>
    <input className="field" name="password" type="password" aria-label="Password" placeholder="Password" required minLength={isNew?8:1}/>
    <button className="btn w-full" disabled={busy}>{isNew?"Create account":"Sign in"}</button><p role="alert" className="text-red-700">{error}</p>
    <button type="button" className="underline" onClick={()=>setNew(!isNew)}>{isNew?"I have an account":"Create an account"}</button></form>;
}
