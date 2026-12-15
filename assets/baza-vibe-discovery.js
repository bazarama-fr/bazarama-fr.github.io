/* BAZA VIBE DISCOVERY · search and strict separation from private messaging */
(function(){
 "use strict";
 const byId=id=>document.getElementById(id);
 const overlay=()=>byId("bvSearchOverlay");
 function setStatus(message,isError){
  const node=byId("bvSearchStatus");if(!node)return;
  node.textContent=message;node.classList.toggle("is-error",!!isError);
 }
 window.openBazaVibeSearch=function(){
  const panel=overlay();if(!panel)return;
  panel.classList.remove("hidden");
  setStatus("Recherche parmi les profils et publications publics.",false);
  setTimeout(()=>byId("bvSearchInput")?.focus(),40);
 };
 window.closeBazaVibeSearch=function(){overlay()?.classList.add("hidden")};
 window.searchBazaVibe=async function(event){
  event?.preventDefault();
  const input=byId("bvSearchInput"),term=String(input?.value||"").trim().slice(0,60);
  const creators=byId("bvSearchCreators"),postsBox=byId("bvSearchPosts");
  if(!term||typeof db==="undefined"||!db){setStatus("Saisis un terme de recherche ou vérifie la connexion.",true);return}
  creators.innerHTML='<p class="bv-search-empty">Recherche des créateurs…</p>';
  postsBox.innerHTML='<p class="bv-search-empty">Recherche des publications…</p>';
  setStatus("Recherche en cours…",false);
  try{
   const pattern="%"+term+"%";
   const [byName,byHandle,postResult]=await Promise.all([
    db.from("profiles").select("id,display_name,username,avatar_url,city").not("username","is",null).ilike("display_name",pattern).limit(8),
    db.from("profiles").select("id,display_name,username,avatar_url,city").not("username","is",null).ilike("username",pattern).limit(8),
    db.from("social_posts").select("id,author_id,caption,media_url,media_type,created_at").ilike("caption",pattern).order("created_at",{ascending:false}).limit(12)
   ]);
   if(byName.error||byHandle.error||postResult.error)throw byName.error||byHandle.error||postResult.error;
   const unique=new Map();
   [...(byName.data||[]),...(byHandle.data||[])].forEach(profile=>unique.set(profile.id,profile));
   const creatorRows=[...unique.values()].slice(0,12);
   creators.innerHTML=creatorRows.length?creatorRows.map(profile=>
    '<button type="button" class="bv-search-creator" onclick="openBazaVibeSearchCreator(\''+String(profile.username).replace(/\\/g,"\\\\").replace(/'/g,"\\'")+'\')">'+
     (profile.avatar_url?'<img src="'+esc(profile.avatar_url)+'" alt="" loading="lazy">':'<span class="bv-search-avatar">'+esc((profile.display_name||"B").slice(0,1).toUpperCase())+'</span>')+
     '<span><strong>'+esc(profile.display_name||profile.username)+'</strong><small>@'+esc(profile.username)+(profile.city?' · '+esc(profile.city):'')+'</small></span><b>Voir</b></button>'
   ).join(""):'<p class="bv-search-empty">Aucun créateur trouvé avec ce nom.</p>';
   const postRows=postResult.data||[];
   if(!postRows.length)postsBox.innerHTML='<p class="bv-search-empty">Aucune publication ne correspond à cette recherche.</p>';
   else{
    const authorIds=[...new Set(postRows.map(post=>post.author_id))];
    const {data:profiles,error:profileError}=await db.from("profiles").select("id,display_name,username,avatar_url").in("id",authorIds);
    if(profileError)throw profileError;
    const authors=new Map((profiles||[]).map(profile=>[profile.id,profile]));
    postsBox.innerHTML=postRows.map(post=>{
     const author=authors.get(post.author_id)||{};
     const media=post.media_type==="image"&&post.media_url?'<img src="'+esc(post.media_url)+'" alt="" loading="lazy">':'<span class="bv-search-video">▶ VIDÉO</span>';
     return '<button type="button" class="bv-search-post" onclick="openBazaVibeSearchPost(\''+post.id+'\')">'+media+
      '<span><strong>'+esc(author.display_name||author.username||"Créateur Bazarama")+'</strong><small>'+esc(post.caption||"Publication sans description")+'</small></span><b>Ouvrir</b></button>';
    }).join("");
   }
   setStatus(creatorRows.length+" créateur(s) et "+postRows.length+" publication(s) trouvés.",false);
  }catch(error){
   creators.innerHTML='<p class="bv-search-empty">Les créateurs ne sont pas disponibles pour le moment.</p>';
   postsBox.innerHTML='<p class="bv-search-empty">Les publications ne sont pas disponibles pour le moment.</p>';
   setStatus("Recherche impossible : "+(error?.message||"erreur inconnue"),true);
  }
 };
 window.openBazaVibeSearchCreator=function(username){
  window.closeBazaVibeSearch();
  if(typeof window.openPublicCreator==="function")window.openPublicCreator(username);
 };
 window.openBazaVibeSearchPost=async function(postId){
  window.closeBazaVibeSearch();
  const url=new URL(location.href);url.searchParams.set("social_post",postId);
  history.replaceState({}, "", url.toString());
  if(typeof window.loadSocialFeed==="function")await window.loadSocialFeed();
  requestAnimationFrame(()=>document.getElementById("socialPost_"+postId)?.scrollIntoView({behavior:"smooth",block:"center"}));
 };
 window.openBazaVibePrivateMessages=function(){
  window.closeBazaVibeSearch();
  if(typeof window.closeBazaramaSocial==="function")window.closeBazaramaSocial();
  if(typeof window.openMemberSection==="function")window.openMemberSection("messages");
 };
 document.addEventListener("keydown",event=>{if(event.key==="Escape"&&!overlay()?.classList.contains("hidden"))window.closeBazaVibeSearch()});
})();