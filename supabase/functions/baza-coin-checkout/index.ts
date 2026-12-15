import Stripe from "npm:stripe@14.25.0";
import { createClient } from "npm:@supabase/supabase-js@2.57.0";

const SITE_BASES: Record<string, string> = {
  "https://bazarama.fr": "https://bazarama.fr/",
  "https://seb505.github.io": "https://seb505.github.io/labonaffaire/",
};

const corsHeaders = (origin: string | null): Record<string, string> => {
  const headers: Record<string, string> = {
    "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
    "Content-Type": "application/json",
  };
  if (origin && Object.prototype.hasOwnProperty.call(SITE_BASES, origin)) {
    headers["Access-Control-Allow-Origin"] = origin;
  }
  return headers;
};

const reply = (status: number, body: Record<string, unknown>, origin: string | null) =>
  new Response(JSON.stringify(body), { status, headers: corsHeaders(origin) });

const packages = {
  starter: { coins: 100, amountCents: 149, label: "100 pièces Baza" },
  popular: { coins: 350, amountCents: 499, label: "350 pièces Baza" },
  mega: { coins: 800, amountCents: 999, label: "800 pièces Baza" },
} as const;

Deno.serve(async (req: Request) => {
  const origin = req.headers.get("Origin");
  const headers = corsHeaders(origin);
  if (req.method === "OPTIONS") return new Response("ok", { headers });
  if (req.method !== "POST") return reply(405, { error: "Méthode non autorisée." }, origin);

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");
  const stripeSecret = Deno.env.get("STRIPE_SECRET_KEY");
  const rawKeys = Deno.env.get("SUPABASE_SECRET_KEYS");
  if (!supabaseUrl || !anonKey || !stripeSecret || !rawKeys) {
    return reply(503, { error: "Configuration de paiement incomplète." }, origin);
  }
  let keys: Record<string, unknown>;
  try {
    keys = JSON.parse(rawKeys);
  } catch {
    return reply(503, { error: "Clé serveur Supabase invalide." }, origin);
  }
  const serviceKey = keys.default;
  if (typeof serviceKey !== "string" || !serviceKey) {
    return reply(503, { error: "Clé serveur Supabase absente." }, origin);
  }

  const bearer = req.headers.get("Authorization") || "";
  const accessToken = bearer.startsWith("Bearer ") ? bearer.slice(7) : "";
  if (!accessToken) return reply(401, { error: "Connecte-toi pour acheter des pièces." }, origin);

  const authClient = createClient(supabaseUrl, anonKey, {
    global: { headers: { Authorization: `Bearer ${accessToken}` } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: authData, error: authError } = await authClient.auth.getUser(accessToken);
  if (authError || !authData.user) {
    return reply(401, { error: "Session invalide ou expirée." }, origin);
  }

  let body: { packageCode?: string };
  try {
    body = await req.json();
  } catch {
    return reply(400, { error: "Corps JSON invalide." }, origin);
  }
  const packageCode = String(body.packageCode || "") as keyof typeof packages;
  const pack = packages[packageCode];
  if (!pack) return reply(400, { error: "Pack de pièces inconnu." }, origin);

  const stripe = new Stripe(stripeSecret, { apiVersion: "2024-11-20" });
  const admin = createClient(supabaseUrl, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const siteBase = origin && Object.prototype.hasOwnProperty.call(SITE_BASES, origin)
    ? SITE_BASES[origin]
    : SITE_BASES["https://bazarama.fr"];
  const successUrl = new URL("?vibe=coins&payment=success", siteBase).toString();
  const cancelUrl = new URL("?vibe=coins&payment=cancelled", siteBase).toString();

  let session: Stripe.Checkout.Session | null = null;
  try {
    session = await stripe.checkout.sessions.create({
      mode: "payment",
      payment_method_types: ["card"],
      line_items: [{
        quantity: 1,
        price_data: {
          currency: "eur",
          unit_amount: pack.amountCents,
          product_data: { name: pack.label, description: "Pièces virtuelles utilisables dans Baza Vibe." },
        },
      }],
      client_reference_id: authData.user.id,
      metadata: {
        product: "baza_coins",
        user_id: authData.user.id,
        package_code: packageCode,
        coins: String(pack.coins),
        amount_cents: String(pack.amountCents),
      },
      payment_intent_data: {
        metadata: { product: "baza_coins", user_id: authData.user.id, package_code: packageCode },
      },
      success_url: successUrl,
      cancel_url: cancelUrl,
    });

    const { error: insertError } = await admin.from("baza_coin_purchases").insert({
      user_id: authData.user.id,
      package_code: packageCode,
      coins: pack.coins,
      amount_cents: pack.amountCents,
      currency: "eur",
      stripe_checkout_session_id: session.id,
      status: "pending",
    });
    if (insertError) {
      await stripe.checkout.sessions.expire(session.id).catch(() => undefined);
      console.error("Could not record pending Baza coin purchase:", insertError);
      return reply(500, { error: "Impossible d'enregistrer cet achat. Aucun paiement ne doit être effectué." }, origin);
    }
    return reply(200, {
      checkoutUrl: session.url,
      package: { code: packageCode, coins: pack.coins, amountCents: pack.amountCents },
    }, origin);
  } catch (error) {
    console.error("Baza coin checkout error:", error);
    return reply(500, { error: "Impossible de préparer le paiement pour le moment." }, origin);
  }
});
