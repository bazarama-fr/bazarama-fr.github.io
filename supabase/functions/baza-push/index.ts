import { createClient } from "npm:@supabase/supabase-js@2.57.0";
import webpush from "npm:web-push@3.6.7";

const corsHeaders = {
  "Access-Control-Allow-Origin": "https://bazarama-fr.github.io",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Vary": "Origin",
};
const json = (body: Record<string, unknown>, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...corsHeaders, "Content-Type": "application/json" } });

function getSecretKey(): string {
  const packed = Deno.env.get("SUPABASE_SECRET_KEYS");
  if (packed) {
    try {
      const parsed = JSON.parse(packed);
      if (typeof parsed?.default === "string" && parsed.default) return parsed.default;
    } catch { /* use legacy fallback below */ }
  }
  const legacy = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (legacy) return legacy;
  throw new Error("Supabase server secret is not configured");
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);

  const authHeader = req.headers.get("Authorization") || "";
  const jwt = authHeader.startsWith("Bearer ") ? authHeader.slice(7) : "";
  if (!jwt) return json({ error: "Authentication required" }, 401);

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const vapidPublic = "BODmIQ35VZ8D-Bcp7Xgg09BpFaVB_OGGTqoqw8ioBHLYxsxx7qNPr0M4MzIECsWvTJwKEvT-7-xrxEOunqFGfNw";
  const vapidPrivate = Deno.env.get("BAZA_VAPID_PRIVATE_KEY");
  if (!supabaseUrl) return json({ error: "Server configuration unavailable" }, 503);

  let body: { action?: string; call_id?: string };
  try { body = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }

  let admin;
  try {
    admin = createClient(supabaseUrl, getSecretKey(), { auth: { autoRefreshToken: false, persistSession: false } });
  } catch (error) {
    console.error("BAZA PUSH server client configuration", String(error));
    return json({ error: "Push service is not configured" }, 503);
  }

  const { data: authData, error: authError } = await admin.auth.getUser(jwt);
  if (authError || !authData.user) return json({ error: "Invalid session" }, 401);
  const userId = authData.user.id;

  if (body.action === "public-key") {
    if (!vapidPublic) return json({ error: "Push keys are not configured yet" }, 503);
    return json({ publicKey: vapidPublic });
  }

  if (body.action !== "notify-call" || !body.call_id || !/^[0-9a-f-]{36}$/i.test(body.call_id)) {
    return json({ error: "Unsupported action" }, 400);
  }
  if (!vapidPublic || !vapidPrivate) return json({ error: "Push keys are not configured yet" }, 503);

  const { data: call, error: callError } = await admin
    .from("baza_calls")
    .select("id, caller_id, callee_id, call_type, status, expires_at")
    .eq("id", body.call_id)
    .maybeSingle();

  if (callError || !call) return json({ error: "Call not found" }, 404);
  if (call.caller_id !== userId) return json({ error: "Not allowed to notify this recipient" }, 403);
  if (call.status !== "ringing" || new Date(call.expires_at).getTime() <= Date.now()) {
    return json({ error: "Call is no longer ringing" }, 409);
  }

  const { data: subscriptions, error: subscriptionError } = await admin
    .from("baza_push_subscriptions")
    .select("id, endpoint, p256dh, auth_key")
    .eq("user_id", call.callee_id);

  if (subscriptionError) {
    console.error("BAZA PUSH subscription lookup failed", subscriptionError.message);
    return json({ error: "Unable to load recipient devices" }, 500);
  }
  if (!subscriptions?.length) return json({ sent: 0, reason: "no_registered_devices" });

  try {
    webpush.setVapidDetails("https://bazarama-fr.github.io", vapidPublic, vapidPrivate);
  } catch (error) {
    console.error("BAZA PUSH VAPID configuration invalid", String(error));
    return json({ error: "Push keys are invalid" }, 503);
  }

  const payload = JSON.stringify({
    title: call.call_type === "video" ? "Appel vidéo entrant" : "Appel vocal entrant",
    body: "Un membre Bazarama essaie de te joindre.",
    kind: "call",
    tag: "baza-call-" + call.id,
    url: "/?call=" + encodeURIComponent(call.id),
    renotify: true,
  });

  let sent = 0;
  let failed = 0;
  await Promise.all(subscriptions.map(async (row) => {
    try {
      await webpush.sendNotification(
        { endpoint: row.endpoint, keys: { p256dh: row.p256dh, auth: row.auth_key } },
        payload,
        { TTL: 50, urgency: "high" },
      );
      sent++;
    } catch (error) {
      const status = Number((error as { statusCode?: number })?.statusCode || 0);
      if (status === 404 || status === 410) {
        await admin.from("baza_push_subscriptions").delete().eq("id", row.id);
      }
      failed++;
      console.warn("BAZA PUSH delivery failed", { status, subscriptionId: row.id });
    }
  }));

  return json({ sent, failed, total: subscriptions.length });
});
