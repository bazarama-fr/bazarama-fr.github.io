import { createClient } from "npm:@supabase/supabase-js@2";
const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const ANON_KEY = Deno.env.get("SUPABASE_ANON_KEY")!;
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const ADMIN_USER_ID = "70849ff8-585c-4017-8a5f-c7fa0caf23cb";
const ADMIN_EMAIL = "sebastien.italia.90@gmail.com";
const ALLOWED_ORIGINS = new Set(["https://bazarama.fr","https://www.bazarama.fr","https://bazarama-fr.github.io","https://seb505.github.io","https://bazarama.github.io"]);
const headers = (origin: string | null) => ({
  "Access-Control-Allow-Origin": origin && ALLOWED_ORIGINS.has(origin) ? origin : "https://bazarama-fr.github.io",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Vary": "Origin",
});
const json = (body: unknown, status=200, origin: string|null=null) =>
  new Response(JSON.stringify(body), {status, headers:{...headers(origin),"Content-Type":"application/json","Cache-Control":"no-store"}});
const adminDb=createClient(SUPABASE_URL,SERVICE_KEY,{auth:{persistSession:false,autoRefreshToken:false}});
const authDb=createClient(SUPABASE_URL,ANON_KEY,{auth:{persistSession:false,autoRefreshToken:false}});
Deno.serve(async(req:Request)=>{
 const origin=req.headers.get("origin");
 if(req.method==="OPTIONS")return new Response("ok",{headers:headers(origin)});
 if(req.method!=="POST")return json({error:"Méthode non autorisée."},405,origin);
 if(!origin||!ALLOWED_ORIGINS.has(origin))return json({error:"Origine refusée."},403,origin);
 try{
  const body=await req.json();
  if(body?.action==="track"){
   const visitorId=String(body.visitor_id||"");
   const sessionId=String(body.session_id||"");
   const pagePath=String(body.page_path||"/");
   const referrerHost=String(body.referrer_host||"").slice(0,253);
   const uuidPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
   if(!uuidPattern.test(visitorId)||!uuidPattern.test(sessionId)||!pagePath.startsWith("/")||pagePath.length>500||/[\\r\\n]/.test(pagePath)||/[\\r\\n]/.test(referrerHost))
    return json({error:"Données de suivi invalides."},400,origin);
   const {error}=await adminDb.from("site_analytics_events").insert({
    visitor_id:visitorId,
    session_id:sessionId,
    event_type:"page_view",
    page_path:pagePath,
    referrer_host:referrerHost||null
   });
   if(error)throw error;
   return json({ok:true,tracked:true},200,origin);
  }
  const authorization=req.headers.get("authorization")||"";
  const token=authorization.replace(/^Bearer\s+/i,"");
  if(!token||token===authorization)return json({error:"Connexion requise."},401,origin);
  const {data:userData,error:authError}=await authDb.auth.getUser(token);
  const user=userData?.user;
  if(authError||!user||user.id!==ADMIN_USER_ID||(user.email||"").toLowerCase()!==ADMIN_EMAIL)
   return json({error:"Accès administrateur refusé."},403,origin);
  if(body?.action==="dashboard"){
   const {data,error}=await adminDb.rpc("get_admin_dashboard_metrics");
   if(error)throw error;
   return json({ok:true,metrics:data},200,origin);
  }
  if(body?.action==="admin_data"){
   const section=String(body.section||"");
   if(section==="listings"){
    const {data,error}=await adminDb.from("listings").select("id,title,price,city,status,created_at,seller:profiles!listings_seller_id_fkey(display_name)").order("created_at",{ascending:false}).limit(100);
    if(error)throw error;
    return json({ok:true,items:(data||[]).map(x=>({...x,seller_name:x.seller?.display_name||"Membre"}))},200,origin);
   }
   if(section==="members"){
    const {data,error}=await adminDb.auth.admin.listUsers({page:1,perPage:100});
    if(error)throw error;
    const ids=(data.users||[]).map(x=>x.id);
    const {data:profiles, error:profileError}=ids.length?await adminDb.from("profiles").select("id,display_name,city,created_at").in("id",ids):{data:[],error:null};
    if(profileError)throw profileError;
    const map=new Map((profiles||[]).map(x=>[x.id,x]));
    return json({ok:true,items:(data.users||[]).map(x=>({id:x.id,email:x.email,created_at:x.created_at,...(map.get(x.id)||{})}))},200,origin);
   }
   if(section==="payments"){
    const [{data:a,error:ae},{data:p,error:pe}]=await Promise.all([
     adminDb.from("listing_featured_payments").select("id,listing_id,amount_cents,status,created_at,paid_at").order("created_at",{ascending:false}).limit(100),
     adminDb.from("listing_photo_pack_payments").select("id,listing_id,amount_cents,status,created_at,paid_at").order("created_at",{ascending:false}).limit(100)
    ]);
    if(ae)throw ae;if(pe)throw pe;
    const all=[...(a||[]).map(x=>({...x,kind:"Mise en avant · 2,99 €"})),...(p||[]).map(x=>({...x,kind:"Pack photos · 1,49 €"}))].sort((x,y)=>Date.parse(y.created_at)-Date.parse(x.created_at)).slice(0,100);
    const ids=[...new Set(all.map(x=>x.listing_id).filter(Boolean))];
    const {data:listings,error:le}=ids.length?await adminDb.from("listings").select("id,title").in("id",ids):{data:[],error:null};
    if(le)throw le;const titles=new Map((listings||[]).map(x=>[x.id,x.title]));
    return json({ok:true,items:all.map(x=>({...x,listing_title:titles.get(x.listing_id)||"Annonce supprimée"}))},200,origin);
   }
   if(section==="moderation"){
    const [{data:f,error:fe},{data:r,error:re},{data:social,error:se}]=await Promise.all([
     adminDb.from("listing_removal_feedback").select("id,listing_id,listing_title,reason,created_at").order("created_at",{ascending:false}).limit(50),
     adminDb.from("seller_reviews").select("id,listing_id,rating,comment,created_at").order("created_at",{ascending:false}).limit(50),
     adminDb.from("social_reports").select("id,post_id,reason,details,status,created_at").order("created_at",{ascending:false}).limit(100)
    ]);
    if(fe)throw fe;if(re)throw re;if(se)throw se;
    const postIds=[...new Set((social||[]).map(x=>x.post_id))];
    const {data:posts,error:postError}=postIds.length?await adminDb.from("social_posts").select("id,caption,author_id").in("id",postIds):{data:[],error:null};
    if(postError)throw postError;
    const postMap=new Map((posts||[]).map(x=>[x.id,x]));
    return json({ok:true,items:[
     ...(f||[]).map(x=>({...x,type:"Retour de suppression",title:x.listing_title||"Annonce",reason:x.reason})),
     ...(r||[]).map(x=>({...x,type:"Avis vendeur",title:"Note : "+x.rating+"/5",comment:x.comment})),
     ...(social||[]).map(x=>({...x,type:"Signalement Baza Vibe",title:(postMap.get(x.post_id)?.caption||"Publication sans description").slice(0,120),reason:x.reason,comment:x.details,status:x.status}))
    ].sort((x,y)=>Date.parse(y.created_at)-Date.parse(x.created_at))},200,origin);
   }
   return json({error:"Section inconnue."},400,origin);
  }
  if(body?.action==="admin_update_social_report"){
   const id=String(body.report_id||"");
   const status=String(body.status||"");
   if(!/^[0-9a-f-]{36}$/i.test(id)||!["open","reviewing","actioned","dismissed"].includes(status))
    return json({error:"Paramètres de signalement invalides."},400,origin);
   const {data,error}=await adminDb.from("social_reports").update({status}).eq("id",id).select("id,status").maybeSingle();
   if(error)throw error;if(!data)return json({error:"Signalement introuvable."},404,origin);
   return json({ok:true,item:data},200,origin);
  }
  if(body?.action==="admin_update_listing"){
   const id=String(body.listing_id||"");
   const status=String(body.status||"");
   if(!/^[0-9a-f-]{36}$/i.test(id)||!["active","reserved","sold","removed"].includes(status))
    return json({error:"Paramètres invalides."},400,origin);
   const {data,error}=await adminDb.from("listings").update({status,updated_at:new Date().toISOString()}).eq("id",id).select("id,status").maybeSingle();
   if(error)throw error;if(!data)return json({error:"Annonce introuvable."},404,origin);
   return json({ok:true,item:data},200,origin);
  }
  return json({error:"Action inconnue."},400,origin);
 }catch(error){
  console.error("site-analytics:",error);
  return json({error:error instanceof Error?error.message:"Erreur interne."},500,origin);
 }
});