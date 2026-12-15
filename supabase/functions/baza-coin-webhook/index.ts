import Stripe from "npm:stripe@14.25.0";
import { createClient } from "npm:@supabase/supabase-js@2.57.0";

const reply = (status: number, body: Record<string, unknown>) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const packages = {
  starter: { coins: 100, amountCents: 149 },
  popular: { coins: 350, amountCents: 499 },
  mega: { coins: 800, amountCents: 999 },
} as const;

Deno.serve(async (req: Request) => {
  if (req.method !== "POST") return reply(405, { error: "Method not allowed." });
  const stripeSecret = Deno.env.get("STRIPE_SECRET_KEY");
  const webhookSecret = Deno.env.get("BAZA_GIFTS_STRIPE_WEBHOOK_SECRET");
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const rawKeys = Deno.env.get("SUPABASE_SECRET_KEYS");
  if (!stripeSecret || !webhookSecret || !supabaseUrl || !rawKeys) {
    console.error("Baza gifts webhook configuration incomplete.");
    return reply(503, { error: "Webhook configuration incomplete." });
  }
  let keys: Record<string, unknown>;
  try { keys = JSON.parse(rawKeys); } catch { return reply(503, { error: "Invalid server key configuration." }); }
  const serviceKey = keys.default;
  if (typeof serviceKey !== "string" || !serviceKey) return reply(503, { error: "Server key missing." });

  const stripe = new Stripe(stripeSecret, { apiVersion: "2024-11-20" });
  const cryptoProvider = Stripe.createSubtleCryptoProvider();
  const signature = req.headers.get("stripe-signature");
  if (!signature) return reply(400, { error: "Missing Stripe signature." });
  const rawBody = await req.text();
  let event: Stripe.Event;
  try {
    event = await stripe.webhooks.constructEventAsync(rawBody, signature, webhookSecret, undefined, cryptoProvider);
  } catch (error) {
    console.error("Baza gifts webhook signature verification failed:", error);
    return reply(400, { error: "Invalid Stripe signature." });
  }

  if (event.type === "checkout.session.completed" || event.type === "checkout.session.async_payment_succeeded") {
    const session = event.data.object as Stripe.Checkout.Session;
    if (session.metadata?.product !== "baza_coins") return reply(200, { received: true, ignored: true });
    if (session.payment_status !== "paid" || session.mode !== "payment" || session.currency !== "eur") {
      return reply(200, { received: true, pending: true });
    }
    const userId = session.metadata.user_id || "";
    const packageCode = session.metadata.package_code as keyof typeof packages;
    const pack = packages[packageCode];
    const amountCents = Number(session.metadata.amount_cents);
    const metadataCoins = Number(session.metadata.coins);
    if (!userId || !pack || pack.coins !== metadataCoins || pack.amountCents !== amountCents || session.amount_total !== amountCents) {
      console.error("Baza coin payment metadata mismatch:", session.id);
      return reply(400, { error: "Payment metadata mismatch." });
    }
    const admin = createClient(supabaseUrl, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
    const paymentIntentId = typeof session.payment_intent === "string" ? session.payment_intent : session.payment_intent?.id || null;
    const { data, error } = await admin.rpc("baza_credit_coin_purchase", {
      p_checkout_session_id: session.id,
      p_payment_intent_id: paymentIntentId,
      p_user_id: userId,
      p_package_code: packageCode,
      p_coins: pack.coins,
      p_amount_cents: pack.amountCents,
    });
    if (error) {
      console.error("Baza coin credit failed:", error);
      return reply(500, { error: "Could not credit Baza coins." });
    }
    return reply(200, { received: true, result: data });
  }

  if (event.type === "checkout.session.expired") {
    const session = event.data.object as Stripe.Checkout.Session;
    if (session.metadata?.product === "baza_coins") {
      const admin = createClient(supabaseUrl, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
      await admin.from("baza_coin_purchases").update({ status: "expired" }).eq("stripe_checkout_session_id", session.id).eq("status", "pending");
    }
  }
  return reply(200, { received: true });
});
