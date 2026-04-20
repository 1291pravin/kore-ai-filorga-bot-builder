# Filorga Kore.ai Support Bot Builder

A portable skill that creates a production-ready Kore.ai customer support bot for Filorga's Shopify store in a single automated run.

**What you get:** a bilingual (EN + FR) support bot with order tracking, product info, returns, shipping, skincare advice, and human handoff, wired to the Shopify Admin API, trained on your FAQ documents, published, and accompanied by a ready-to-paste Shopify theme snippet.

**Estimated time:** ~15 minutes of prep (one-time) + ~5 minutes for the script to run.

---

## Prerequisites

On the machine where you run this:

- macOS (or Linux — also works; Windows needs WSL)
- Python 3.9 or higher (`python3 --version`)
- `pip` available

You also need access to:

- A Kore.ai account at `platform.kore.ai`
- Shopify admin access to the Filorga store

---

## One-time setup (do these before the first run)

### 1. Create a Kore.ai JWT App (5 min)

1. Sign in at [platform.kore.ai](https://platform.kore.ai)
2. Go to **Bot Admin Console** (top-right menu)
3. Navigate to **Security & Control → API Scopes**
4. Click **Apps → Create JWT App**, name it "Filorga Bot Builder", click **Done**
5. On the next screen, copy the **Client ID** and **Client Secret** — you will paste these into `.env`
6. Still in the JWT App, enable these **API Scopes** (click the app → Scopes tab):
   - Bot Definition: read, write
   - Intent: write
   - Utterance: write
   - Dialog Task: write
   - Knowledge Graph: read, write
   - ML Training: write
   - Publish: write
   - Channels: write

### 2. Create a Shopify custom app (10 min)

1. In Shopify admin, go to **Settings → Apps and sales channels → Develop apps**
2. Click **Create an app**, name it "Kore.ai Integration"
3. Click **Configure Admin API scopes**, enable:
   - `read_orders`
   - `read_products`
   - `read_customers`
4. Save, then click **Install app**
5. In the **API credentials** tab, click **Reveal Admin API access token once** and copy it — it starts with `shpat_`. This is your `SHOPIFY_ADMIN_API_TOKEN`.
6. Note your store domain (e.g., `filorga.myshopify.com`) — this is your `SHOPIFY_STORE_DOMAIN`.

### 3. Configure credentials

```bash
cd kore-ai-filorga-bot-builder
cp .env.example .env
# open .env in your editor and paste the 5 values
```

### 4. (Optional) Drop FAQ content

If you have Filorga FAQ documents (PDF, markdown, or plain text), drop them into `./faqs/`. The script will upload them to Kore.ai Knowledge AI.

---

## Run the builder

```bash
bash run.sh
```

The script will:

1. Create a Python virtual environment in `.venv/`
2. Install dependencies (`requests`, `python-dotenv`, `PyJWT`, `click`)
3. Execute the 16-step build (see below)
4. Write a summary to `output/filorga-bot-summary.md`

If the bot already exists, you will be prompted to `(U)`pdate, create `(V)2`, or `(A)`bort.

---

## What the 16 steps do

1. Load and validate `.env`
2. Generate a fresh JWT token (HS256)
3. Authenticate with Kore.ai
4. Check if the bot exists — prompt to update / v2 / abort
5. Create the bot (EN + FR, auto-detect on)
6. Configure Shopify integration
7. Create 6 intents with EN + FR utterances
8. Wire dialog tasks (Shopify actions where applicable)
9. Upload FAQ documents from `./faqs/`
10. Train NLP model
11. Train FAQ model
12. Enable the Web/Mobile Client channel
13. Publish the bot
14. Generate a Shopify theme.liquid embed snippet
15. Run smoke-test conversations (EN "Hello" + FR "Bonjour")
16. Write summary report to `output/filorga-bot-summary.md`

---

## After the run

Open `output/filorga-bot-summary.md`. It contains:

- Your new bot ID
- A test URL (chat in the Kore.ai UI)
- A copy-paste embed snippet for Shopify's theme.liquid
- The list of created intents
- Smoke-test results

To put the bot live on filorga.com:

1. Shopify admin → Online Store → Themes
2. On your active theme: `...` → Edit code
3. Open `layout/theme.liquid`
4. Paste the snippet from the summary just before `</body>`
5. Save

---

## Customising

| You want to... | Edit |
|---|---|
| Change intent utterances or responses | `scripts/intents.py` |
| Change bot name / languages | `scripts/build_bot.py` (top of file) |
| Add a new step | `scripts/build_bot.py` + `scripts/kore_client.py` |
| Use a different Kore.ai endpoint | `scripts/kore_client.py` |
| Look up an endpoint | `references/kore-api-endpoints.md` |
| Change bot config defaults | `references/filorga-bot-config.md` |

---

## Troubleshooting

**"Missing required env vars"** — You forgot to copy `.env.example` to `.env` or left a field blank.

**"Kore.ai rejected credentials" (401/403)** — Usually trailing whitespace when pasting Client ID or Secret. Open `.env`, trim both values. Also verify API Scopes are enabled on the JWT App.

**"Shopify integration failed"** — The token likely lacks `read_orders`, `read_products`, or `read_customers`. Also confirm the token starts with `shpat_` (Admin API), not `shpss_` (Storefront API).

**"Training timed out"** — The default is 10 minutes. If your FAQ corpus is large, edit `timeout_s` in `wait_for_training()` inside `scripts/kore_client.py`.

**"Publish failed"** — Publish API Scope is not enabled on the JWT App. Go to the app in Kore.ai and enable it.

---

## Safety

- `.env` is in `.gitignore` — credentials stay on your machine
- The script never logs credentials or tokens — only bot IDs and HTTP status codes
- JWT tokens are regenerated per session and expire after 1 hour

---

## What this skill does NOT do

- Does not create your Kore.ai account (one-time signup via their site)
- Does not create your Shopify custom app (one-time setup in Shopify admin)
- Does not auto-paste the embed snippet into your theme (the snippet is in the summary)
- Does not configure WhatsApp, voice, or other non-web channels (v2 scope)
