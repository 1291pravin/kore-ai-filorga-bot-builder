---
name: kore-ai-filorga-bot-builder
description: Automates end-to-end creation of a Kore.ai customer support bot integrated with Shopify for Filorga (or any beauty/cosmetics brand). Handles JWT authentication, bot creation, Shopify integration, bilingual intent configuration (English + French), FAQ document upload, NLP and FAQ model training, bot publishing, and Web SDK embed snippet generation. Use this skill whenever the user wants to create, build, deploy, provision, or configure a Kore.ai chatbot, virtual assistant, or customer support agent — especially for Shopify stores, e-commerce platforms, or beauty/skincare brands — even if they do not explicitly say "Kore.ai". Triggers on requests to "build a support bot", "create a Shopify chatbot", "set up an order tracking assistant", "spin up a customer service agent", or any mention of Filorga support automation.
---

# Kore.ai Filorga Bot Builder

This skill provisions a complete, production-ready Kore.ai customer support bot for Filorga's Shopify store in one automated run. It is designed for users who already have a Kore.ai account and Shopify admin access but want to skip the manual setup in both UIs.

## When this skill applies

Use this skill when the user:

- Wants to create a new Kore.ai bot for Filorga or a similar Shopify store
- Has gathered Kore.ai JWT credentials and Shopify API tokens
- Asks to "build", "provision", "configure", "deploy", or "set up" a support assistant
- Is working end-to-end (not just asking conceptual questions about Kore.ai)

If the user is still deciding on the approach, still signing up, or still gathering credentials, help them with those steps first — do not run this skill until they have credentials in hand.

## Prerequisites the user must have

Before running the skill, the user needs:

1. A Kore.ai account at `platform.kore.ai` with a JWT App created (Client ID + Client Secret)
2. A Shopify custom app configured on their Filorga store, with an Admin API access token
3. Python 3.9 or higher installed on their machine
4. A `.env` file populated from `.env.example`

If any of these are missing, pause and guide the user through the gap before executing. The `README.md` in this skill directory has step-by-step setup instructions you can walk them through.

## How to run this skill

The skill is implemented as a Python orchestrator (`scripts/build_bot.py`) that executes 16 sequential steps. There are two ways to trigger it:

### Option 1: Run the bundled script (recommended)

```bash
cd <skill-directory>
pip install -r requirements.txt
cp .env.example .env    # user fills in credentials
bash run.sh
```

The script streams progress to the console and writes a summary report to `output/filorga-bot-summary.md`.

### Option 2: Orchestrate manually (only if the script fails or user needs customization)

If the user needs to deviate from the standard flow (e.g., skip Shopify, add a custom intent, use a different bot name), read `scripts/build_bot.py` to understand the flow, then call individual functions from `scripts/kore_client.py`. The full API endpoint reference lives in `references/kore-api-endpoints.md`.

## The 16-step flow

The orchestrator executes these steps in order. Each step logs its status; a failure halts execution (no partial commits).

1. Load `.env` and validate every credential is present and non-empty
2. Generate a fresh JWT token from `KORE_CLIENT_ID` + `KORE_CLIENT_SECRET` using HS256
3. Ping Kore.ai to confirm authentication works before doing anything destructive
4. Check whether a bot named "Filorga Support Assistant" already exists; if yes, interactively prompt the user: `(U)`pdate, create `(V)2`, or `(A)`bort
5. Create a new bot with languages `en` + `fr` and multilingual auto-detect enabled
6. Configure the Shopify integration using `SHOPIFY_STORE_DOMAIN` + `SHOPIFY_ADMIN_API_TOKEN` in pre-authorized mode
7. Create six core intents, each with English and French training utterances (see `scripts/intents.py`): `order_status`, `product_info`, `returns`, `shipping`, `skincare_advice`, `escalate_to_agent`
8. Create dialog tasks that wire each intent to the appropriate Shopify action (e.g., `order_status` → `Get Order by ID`)
9. Upload any documents in `./faqs/` (PDF, Markdown, or text) to the Knowledge AI store
10. Trigger NLP model training via the Train ML API and poll until complete
11. Trigger FAQ model training via the FAQ Training API and poll until complete
12. Enable the Web/Mobile Client channel (needed for the embed widget)
13. Publish all tasks via the Publish API
14. Generate a ready-to-paste Web SDK embed snippet with the new bot ID
15. Run a smoke-test conversation: send "Hello" (EN) and "Bonjour" (FR) via the Chat API and confirm the language auto-detect works
16. Write a Markdown summary to `output/filorga-bot-summary.md` containing bot ID, test URL, embed snippet, intent list, and test results

## Behaviour guarantees

**The skill must not:**

- Log credentials or JWT tokens to console or files — only log metadata (bot ID, status codes, timestamps)
- Proceed past step 1 if any credential is missing; fail fast with a clear message
- Commit `.env` to git — the bundled `.gitignore` handles this, verify it is respected
- Silently overwrite an existing bot — always prompt for confirmation at step 4

**The skill must:**

- Retry with exponential backoff on HTTP 429 (rate-limited) responses, up to 5 attempts
- Surface the exact Kore.ai error message when an API call returns 4xx or 5xx so the user can debug
- Regenerate the JWT token per session (Kore.ai JWTs expire quickly — do not cache long-term)
- Print each step number + status so the user can see progress live

## When to read the reference files

The SKILL.md intentionally keeps the what-and-why here. Load a reference file only when you need its details:

- **`references/kore-api-endpoints.md`** — read when a user asks to add a custom API call, when an error message references an endpoint you need to look up, or when you need to extend the skill with a new step
- **`references/filorga-bot-config.md`** — read when the user wants to change the bot name, adjust intents, add languages, or customize the dialog task structure. This documents the conventions the default config follows so changes stay consistent
- **`scripts/intents.py`** — read when the user wants to add, remove, or rephrase training utterances. Each intent is a dict with `name`, `utterances_en`, `utterances_fr`, and `response_template`

## If the user reports an error

Diagnostic order, because the most common failures happen near the top:

1. **Auth failure (401/403)** — verify `KORE_CLIENT_ID` and `KORE_CLIENT_SECRET` are exactly as copied from the Kore.ai JWT App page (common pitfall: trailing whitespace when copy-pasting)
2. **Bot creation failure** — check whether the user's Kore.ai workspace has hit its bot quota (free trial allows a limited number)
3. **Shopify action failure** — verify the Shopify Admin API token has the scopes `read_orders`, `read_products`, `read_customers`; the token is the "Admin API access token" (starts with `shpat_`), not the Storefront token
4. **Training failure** — if training hangs, check the Kore.ai UI directly to see if there is a training error; some utterances may conflict
5. **Publish failure** — API Scopes must be enabled in the JWT App before publishing works; this is done once via the Kore.ai UI under the app's configuration

## Tone and behaviour of the resulting bot

The bot being created is for a premium French beauty brand. Use responses that are warm and helpful but professional. Avoid overly casual language ("hey", "yo") and avoid slang in both EN and FR. The default responses in `scripts/intents.py` follow this tone — keep it consistent if extending.

## What this skill deliberately does not do

- Does **not** create the Kore.ai account for the user (they do this once via the Kore.ai signup page)
- Does **not** create the Shopify custom app (they do this once via Shopify admin)
- Does **not** paste the embed snippet into their Shopify theme (they do this once manually; the snippet is in the summary report)
- Does **not** configure WhatsApp, voice, or other non-web channels — those have additional auth flows and are out of scope for v1. Point the user to Kore.ai's channel docs if they ask about those.

Keeping these as manual steps is intentional: they are one-time actions gated by OAuth and UI flows that do not benefit from automation.
