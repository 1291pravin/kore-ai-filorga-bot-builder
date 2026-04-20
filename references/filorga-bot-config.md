# Filorga Bot Configuration Reference

Read this file when the user wants to customise the bot — change the name, add languages, adjust intents, or modify the dialog task structure. It documents the conventions so extensions stay consistent with v1.

## Bot Identity

| Setting | Default | Where to change |
|---|---|---|
| Name | `Filorga Support Assistant` | `BOT_NAME` in `scripts/build_bot.py` |
| Languages | `["en", "fr"]` | `LANGUAGES` in `scripts/build_bot.py` |
| Primary language | `en` (first in list) | Derived from `LANGUAGES[0]` |
| Auto language detection | On | `auto_detect=True` in `create_bot()` call |

## Intents Shipped by Default

| Intent | Shopify action | Purpose |
|---|---|---|
| `order_status` | Get Order by ID | Customer asks where their package is |
| `product_info` | Get Products by Name | Customer asks about a Filorga product |
| `returns` | None | Return policy and process |
| `shipping` | None | Delivery timing, options, destinations |
| `skincare_advice` | None | Routine recommendations based on skin type |
| `escalate_to_agent` | None | Handoff to human customer service |

Intents that have a `shopify_action` get a Service Node wired into the dialog task; others just send a static response and can follow up with questions.

## Response Template Conventions

Responses live in `scripts/intents.py` under `response_template_en` and `response_template_fr`. Conventions:

- **Tone:** warm, professional, no slang, no emoji. Filorga is a premium brand — responses should feel like a trained customer service advisor, not a casual bot.
- **Length:** 1-2 sentences. Long responses reduce engagement in chat.
- **Question-asking:** when the bot needs more info, end with a specific question (e.g., "Could you share your order number?") rather than a vague "How can I help?"
- **Consistency EN/FR:** translations should preserve meaning, not be literal. For example, "Could you share your order number?" → "Pouvez-vous me communiquer votre numéro de commande ?" (more natural in French than "Pourriez-vous partager…").

## Utterance Design

Each intent has 6-8 utterances per language. Guidelines when adding more:

1. **Vary phrasing:** include questions, statements, imperatives, and incomplete sentences (how real users type)
2. **Include numbers / order IDs:** teaches Kore.ai to treat them as entities
3. **Some casual / typos:** real customers type "whers my order" — add at least one such variant
4. **Avoid utterances that belong to multiple intents:** "I need help" is too ambiguous; use "I need help with my order" instead

## Adding a New Intent

1. Append a new dict to `INTENTS` in `scripts/intents.py`:
   ```python
   {
       "name": "my_new_intent",
       "display_name_en": "...",
       "display_name_fr": "...",
       "shopify_action": None,  # or a Shopify action name
       "utterances_en": [...],
       "utterances_fr": [...],
       "response_template_en": "...",
       "response_template_fr": "...",
   }
   ```
2. Re-run `bash run.sh`. The script loops over `INTENTS`, so no orchestration changes needed.

## Adding a New Language

1. Add the language code to `LANGUAGES` in `scripts/build_bot.py` (e.g., `["en", "fr", "es"]`)
2. Add an `utterances_<lang>` and `response_template_<lang>` key to every intent in `intents.py`
3. Update `step_7_8_intents_and_dialogs()` to loop over the new language keys (currently hardcoded for en/fr — this is a deliberate simplification in v1)
4. Confirm Kore.ai supports the language at `docs.kore.ai` — the platform supports 100+ languages but only 26 have dedicated NLU models

## Changing the Store Context

If this skill is adapted for a non-Filorga brand:

1. Update `BOT_NAME`
2. Revise `scripts/intents.py` utterances/responses to reflect the brand's products and tone
3. Update the theme snippet colors / title in `step_14_embed_snippet()` in `build_bot.py`
4. Update FAQ document conventions in this file and README

The bot is written so these are the only brand-specific touchpoints. The API client, JWT handling, Shopify configuration, and training flow are brand-agnostic.

## Channels — v2 scope

The current skill only enables the Web/Mobile Client channel because other channels require additional auth flows best handled in the Kore.ai UI:

- **WhatsApp:** requires WhatsApp Business API / Meta approval
- **Voice:** requires SIP trunk configuration
- **Email:** requires IMAP/SMTP credentials
- **Social (Facebook/Slack/Teams):** requires OAuth with each platform

If adding a channel to this skill later, extend `enable_web_channel()` in `kore_client.py` with the appropriate body per Kore.ai's channel-specific docs.

## Dialog Task Structure

Each dialog task created by this skill follows this pattern:

```
Intent match
  ├─ (optional) Service Node → Shopify action
  └─ Message Node → bilingual response
```

If you need branching logic (e.g., "if order status is delivered, ask about satisfaction; otherwise, show tracking"), extend `create_dialog_task()` in `kore_client.py` to accept a `nodes` list and pass more complex structures.

For complex flows, consider building the flow in the Kore.ai UI first, then exporting the bot JSON (Kore.ai UI → Deploy → Export) and templating from that export. The UI generates a more complete node structure than the minimal one this skill creates.
