import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import { AccessToken } from "npm:livekit-server-sdk@2.20.2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Content-Type": "application/json",
};
function reply(status: number, body: Record<string, unknown>) {
  return new Response(JSON.stringify(body), { status, headers: corsHeaders });
}
Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return reply(405, { error: "Méthode non autorisée." });
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const supabaseAnonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const livekitUrl = Deno.env.get("LIVEKIT_URL");
  const livekitApiKey = Deno.env.get("LIVEKIT_API_KEY");
  const livekitApiSecret = Deno.env.get("LIVEKIT_API_SECRET");
  if (!supabaseUrl || !supabaseAnonKey) return reply(500, { error: "Configuration Supabase incomplète." });
  if (!livekitUrl || !livekitApiKey || !livekitApiSecret) return reply(503, { error: "Le service vidéo LiveKit n'est pas encore configuré côté serveur." });
  const authHeader = req.headers.get("Authorization") || "";
  const accessToken = authHeader.startsWith("Bearer ") ? authHeader.slice(7) : "";
  if (!accessToken) return reply(401, { error: "Connexion requise." });
  const supabase = createClient(supabaseUrl, supabaseAnonKey, {
    global: { headers: { Authorization: `Bearer ${accessToken}` } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: authData, error: authError } = await supabase.auth.getUser(accessToken);
  const user = authData?.user;
  if (authError || !user) return reply(401, { error: "Session invalide ou expirée." });
  let body: Record<string, unknown>;
  try { body = await req.json(); } catch { return reply(400, { error: "Corps JSON invalide." }); }
  const action = String(body.action || "");
  try {
    if (action === "start") {
      const title = String(body.title || "").trim().slice(0, 70);
      const goal = String(body.goal || "").trim().slice(0, 55) || null;
      if (!title) return reply(400, { error: "Ajoute un titre au direct." });
      const roomName = `baza-${crypto.randomUUID()}`;
      const token = new AccessToken(livekitApiKey, livekitApiSecret, {
        identity: user.id,
        name: String(user.user_metadata?.display_name || user.email?.split("@")[0] || "Créateur Bazarama").slice(0, 64),
        ttl: "10m",
      });
      token.addGrant({ roomJoin: true, room: roomName, canPublish: true, canPublishData: true, canSubscribe: true });
      const jwt = await token.toJwt();
      const { data: live, error: insertError } = await supabase.from("vibe_live_sessions")
        .insert({ host_id: user.id, room_name: roomName, title, goal, status: "live" })
        .select("id,room_name,title,goal,status,started_at").single();
      if (insertError || !live) {
        console.error("Create live session failed:", insertError);
        return reply(500, { error: "Impossible de créer le direct dans Baza Vibe." });
      }
      return reply(200, { token: jwt, serverUrl: livekitUrl, live });
    }
    if (action === "join") {
      const liveId = String(body.liveId || "");
      if (!/^[0-9a-f-]{36}$/i.test(liveId)) return reply(400, { error: "Direct introuvable." });
      const { data: live, error: liveError } = await supabase.from("vibe_live_sessions")
        .select("id,host_id,room_name,title,goal,status,started_at")
        .eq("id", liveId).eq("status", "live").maybeSingle();
      if (liveError || !live) return reply(404, { error: "Ce direct n'est plus disponible." });
      const token = new AccessToken(livekitApiKey, livekitApiSecret, {
        identity: user.id,
        name: String(user.user_metadata?.display_name || user.email?.split("@")[0] || "Membre Bazarama").slice(0, 64),
        ttl: "10m",
      });
      token.addGrant({ roomJoin: true, room: live.room_name, canPublish: false, canPublishData: true, canSubscribe: true });
      return reply(200, { token: await token.toJwt(), serverUrl: livekitUrl, live });
    }
    if (action === "guest-join") {
      const liveId = String(body.liveId || "");
      if (!/^[0-9a-f-]{36}$/i.test(liveId)) return reply(400, { error: "Direct introuvable." });
      const { data: request, error: requestError } = await supabase.from("baza_live_guest_requests")
        .select("id,status")
        .eq("live_session_id", liveId)
        .eq("requester_id", user.id)
        .eq("status", "accepted")
        .maybeSingle();
      if (requestError || !request) return reply(403, { error: "L'hôte n'a pas encore accepté ta demande." });
      const { data: live, error: liveError } = await supabase.from("vibe_live_sessions")
        .select("id,host_id,room_name,title,status")
        .eq("id", liveId).eq("status", "live").maybeSingle();
      if (liveError || !live) return reply(404, { error: "Ce direct n'est plus disponible." });
      const token = new AccessToken(livekitApiKey, livekitApiSecret, {
        identity: user.id,
        name: String(user.user_metadata?.display_name || user.email?.split("@")[0] || "Invité Bazarama").slice(0, 64),
        ttl: "10m",
      });
      token.addGrant({ roomJoin: true, room: live.room_name, canPublish: true, canPublishData: true, canSubscribe: true });
      return reply(200, { token: await token.toJwt(), serverUrl: livekitUrl, live, role: "guest" });
    }
    if (action === "end") {
      const liveId = String(body.liveId || "");
      const { data: ended, error: endError } = await supabase.from("vibe_live_sessions")
        .update({ status: "ended", ended_at: new Date().toISOString() })
        .eq("id", liveId).eq("host_id", user.id).eq("status", "live")
        .select("id").maybeSingle();
      if (endError || !ended) return reply(404, { error: "Direct introuvable ou déjà terminé." });
      return reply(200, { ended: true });
    }
    return reply(400, { error: "Action inconnue." });
  } catch (error) {
    console.error("Baza Vibe Live error:", error);
    return reply(500, { error: "Erreur interne pendant la préparation du direct." });
  }
});