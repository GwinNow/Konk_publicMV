/**
 * Bringit – WhatsApp Ingress + KV Read Worker (FINAL)
 * - Webhook verification (GET)
 * - WhatsApp ingress (POST → backend)
 * - Catalog read (KV, raw)
 * - Promo read (KV, raw)
 */


const DEV_NUMBERS = new Set([
  " ",
]);

const DEV_BACKEND_URL = " ";


export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // --------------------------------------------------
    // 1) GET ROUTES
    // --------------------------------------------------
    if (request.method === "GET") {
      const mode = url.searchParams.get("hub.mode");
      const token = url.searchParams.get("hub.verify_token");
      const challenge = url.searchParams.get("hub.challenge");

      // ---------------------------------------
      // A. Meta Webhook Verification
      // ---------------------------------------
      if (
        mode === "subscribe" &&
        token === env.WHATSAPP_VERIFY_TOKEN
      ) {
        return new Response(challenge, { status: 200 });
      }

      // ---------------------------------------
      // B. Catalog (KV – RAW)
      // ---------------------------------------
      if (url.pathname === "/catalog") {
        return handleCatalog(request, env);
      }

      // ---------------------------------------
      // C. Promo (KV – RAW)
      // ---------------------------------------
      if (url.pathname === "/promo") {
        return handlePromo(request, env);
      }

      return new Response("Forbidden", { status: 403 });
    }

    // --------------------------------------------------
    // 2) POST ROUTE (WhatsApp ingress)
    // --------------------------------------------------
    if (request.method === "POST") {
      let body;

      try {
        body = await request.json();
      } catch {
        return new Response("Invalid JSON", { status: 400 });
      }

      let target = env.BRINGIT_BACKEND_URL;

      try {
        const phone =
          body?.entry?.[0]?.changes?.[0]?.value?.messages?.[0]?.from;

        if (phone && DEV_NUMBERS.has(phone)) {
          target = DEV_BACKEND_URL;
        }

      } catch (e) {
        // fallback to PROD
      }

      ctx.waitUntil(
        forwardTo(target, body, env)
      );

      return new Response(
        JSON.stringify({ status: "OK" }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }
      );
    }

    return new Response("Method Not Allowed", { status: 405 });
  },
};

// ===================================================
// Catalog (KV — RAW SNAPSHOT)
// ===================================================
async function handleCatalog(request, env) {
  try {
    const url = new URL(request.url);
    const store = url.searchParams.get("store");

    if (!store) {
      return new Response("Bad Request", { status: 400 });
    }

    if (!env.BRINGIT_KV) {
      return json([]);
    }

    const data = await env.BRINGIT_KV.get(
      `catalog:${store}`,
      "json"
    );

    return json(data || []);

  } catch (err) {
    console.error("CATALOG_HANDLER_ERROR", err);
    return json([]);
  }
}

// ===================================================
// Promo (KV — RAW)
// ===================================================
async function handlePromo(request, env) {
  try {
    const url = new URL(request.url);
    const store = url.searchParams.get("store");

    if (!store) {
      return new Response("Bad Request", { status: 400 });
    }

    if (!env.BRINGIT_KV) {
      return json({});
    }

    const data = await env.BRINGIT_KV.get(
      `promo:${store}`,
      "json"
    );

    return json(data || {});

  } catch (err) {
    console.error("PROMO_HANDLER_ERROR", err);
    return json({});
  }
}

// ===================================================
// Backend Forward (UNCHANGED)
// ===================================================
async function forwardToBackend(payload, env) {
  try {
    await fetch(env.BRINGIT_BACKEND_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Bringit-Edge-Secret": env.BRINGIT_EDGE_SECRET,
      },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    console.error("BACKEND_FORWARD_FAILED", err);
  }
}

// ===================================================
// JSON Helper
// ===================================================
function json(data) {
  return new Response(JSON.stringify(data), {
    headers: { "Content-Type": "application/json" },
  });
}

// ===================================================
// Backend Forward (ROUTED)
// ===================================================
async function forwardTo(url, payload, env) {
  try {
    await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Bringit-Edge-Secret": env.BRINGIT_EDGE_SECRET,
      },
      body: JSON.stringify(payload),
    });
  } catch (err) {
    console.error("FORWARD_FAILED", url, err);
  }
}