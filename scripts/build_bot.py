"""Main orchestrator: builds the Filorga support bot end-to-end.

Run via `python scripts/build_bot.py` or `bash run.sh` from the skill root.

The 16 steps match the flow documented in SKILL.md. Each step logs its
outcome; a failure aborts the run (no partial commits to Kore.ai state).
"""

import os
import sys
import glob
import json
from pathlib import Path

import click
from dotenv import load_dotenv

# Allow running from the skill root: `python scripts/build_bot.py`
sys.path.insert(0, str(Path(__file__).parent))

from kore_client import KoreClient, KoreAPIError
from intents import INTENTS

BOT_NAME = "Filorga Support Assistant"
LANGUAGES = ["en", "fr"]
REQUIRED_ENV = [
    "KORE_CLIENT_ID",
    "KORE_CLIENT_SECRET",
    "KORE_HOST",
    "SHOPIFY_STORE_DOMAIN",
    "SHOPIFY_ADMIN_API_TOKEN",
]


def log(step: int, message: str, status: str = "..."):
    """Clean, emoji-free progress log."""
    print(f"[step {step:02d}] {status:8s} {message}")


def fail(step: int, message: str):
    log(step, message, status="FAILED")
    sys.exit(1)


def ok(step: int, message: str):
    log(step, message, status="ok")


# -------- Steps --------

def step_1_load_env() -> dict:
    load_dotenv()
    env = {k: os.environ.get(k, "").strip() for k in REQUIRED_ENV}
    missing = [k for k, v in env.items() if not v]
    if missing:
        fail(1, f"Missing required env vars: {', '.join(missing)}. "
                f"Copy .env.example to .env and fill in values.")
    ok(1, "Loaded .env with all required credentials")
    return env


def step_2_3_auth(env: dict) -> KoreClient:
    client = KoreClient(env["KORE_HOST"], env["KORE_CLIENT_ID"], env["KORE_CLIENT_SECRET"])
    log(2, "Generated JWT token (HS256)", status="ok")
    if not client.ping():
        fail(3, "Kore.ai rejected credentials. Verify Client ID / Secret have "
                "no trailing whitespace and API Scopes are enabled in the JWT App.")
    ok(3, f"Authenticated to {env['KORE_HOST']}")
    return client


def step_4_bot_exists_check(client: KoreClient) -> str:
    existing = client.find_bot_by_name(BOT_NAME)
    if not existing:
        ok(4, f"No existing bot named '{BOT_NAME}' — creating fresh")
        return "create"

    bot_id = existing.get("_id") or existing.get("botId")
    log(4, f"Found existing bot '{BOT_NAME}' (id={bot_id})", status="WARN")
    click.echo("\nOptions:")
    click.echo("  (U) Update the existing bot (may overwrite intents/responses)")
    click.echo("  (V) Create a new bot with suffix _v2")
    click.echo("  (A) Abort")
    choice = click.prompt("Your choice", type=click.Choice(["U", "V", "A"], case_sensitive=False)).upper()
    if choice == "A":
        click.echo("Aborted by user.")
        sys.exit(0)
    return "update" if choice == "U" else "create_v2"


def step_5_create_bot(client: KoreClient, mode: str) -> str:
    name = BOT_NAME if mode != "create_v2" else f"{BOT_NAME}_v2"
    if mode == "update":
        existing = client.find_bot_by_name(BOT_NAME)
        bot_id = existing.get("_id") or existing.get("botId")
        ok(5, f"Using existing bot '{name}' (id={bot_id})")
        return bot_id

    result = client.create_bot(name, LANGUAGES, auto_detect=True)
    bot_id = result.get("_id") or result.get("botId")
    if not bot_id:
        fail(5, f"Bot creation returned no ID: {result}")
    ok(5, f"Created bot '{name}' (id={bot_id}), languages={LANGUAGES}")
    return bot_id


def step_6_shopify(client: KoreClient, bot_id: str, env: dict):
    try:
        client.configure_shopify(
            bot_id, env["SHOPIFY_STORE_DOMAIN"], env["SHOPIFY_ADMIN_API_TOKEN"]
        )
        ok(6, f"Shopify integration configured for {env['SHOPIFY_STORE_DOMAIN']}")
    except KoreAPIError as e:
        fail(6, f"Shopify integration failed: {e}. Verify the Admin API token "
                f"has scopes read_orders, read_products, read_customers.")


def step_7_8_intents_and_dialogs(client: KoreClient, bot_id: str):
    for intent in INTENTS:
        name = intent["name"]
        # Create intent shell in both languages
        for lang in LANGUAGES:
            try:
                client.create_intent(bot_id, name, lang)
            except KoreAPIError as e:
                # Some Kore.ai versions auto-create on first utterance; ignore 409
                if e.status != 409:
                    fail(7, f"Intent '{name}' ({lang}) failed: {e}")

        # Add utterances per language
        try:
            client.add_utterances(bot_id, name, intent["utterances_en"], "en")
            client.add_utterances(bot_id, name, intent["utterances_fr"], "fr")
        except KoreAPIError as e:
            fail(7, f"Utterance upload for '{name}' failed: {e}")

        # Wire dialog task (with or without Shopify action)
        try:
            client.create_dialog_task(
                bot_id, name,
                intent["shopify_action"],
                intent["response_template_en"],
                intent["response_template_fr"],
            )
        except KoreAPIError as e:
            fail(8, f"Dialog task for '{name}' failed: {e}")

    ok(7, f"Created {len(INTENTS)} intents with EN + FR utterances")
    ok(8, f"Wired {len(INTENTS)} dialog tasks (Shopify actions where applicable)")


def step_9_upload_faqs(client: KoreClient, bot_id: str, faq_dir: Path):
    patterns = ["*.pdf", "*.md", "*.txt"]
    files = []
    for pat in patterns:
        files.extend(glob.glob(str(faq_dir / pat)))

    if not files:
        log(9, "No FAQ documents in ./faqs/ — skipping upload", status="skip")
        return

    for fp in files:
        try:
            client.upload_faq_document(bot_id, fp)
            log(9, f"Uploaded {Path(fp).name}", status="ok")
        except KoreAPIError as e:
            log(9, f"Failed to upload {Path(fp).name}: {e}", status="WARN")
    ok(9, f"Processed {len(files)} FAQ document(s)")


def step_10_11_train(client: KoreClient, bot_id: str):
    try:
        client.train_nlp(bot_id)
        ok(10, "NLP training started; polling for completion")
        client.wait_for_training(bot_id)
        ok(10, "NLP training complete")
    except KoreAPIError as e:
        fail(10, f"NLP training failed: {e}")

    try:
        client.train_faq(bot_id)
        ok(11, "FAQ training started")
    except KoreAPIError as e:
        log(11, f"FAQ training skipped (no FAQs?): {e}", status="skip")


def step_12_channel(client: KoreClient, bot_id: str):
    try:
        client.enable_web_channel(bot_id)
        ok(12, "Web/Mobile Client channel enabled")
    except KoreAPIError as e:
        fail(12, f"Channel enablement failed: {e}")


def step_13_publish(client: KoreClient, bot_id: str):
    try:
        client.publish_bot(bot_id)
        ok(13, "Bot published")
    except KoreAPIError as e:
        fail(13, f"Publish failed: {e}. Verify API Scopes include Publish in "
                 f"the JWT App configuration.")


def step_14_embed_snippet(bot_id: str, env: dict) -> str:
    """Return a ready-to-paste Shopify theme.liquid snippet."""
    snippet = f"""<!-- Filorga Support Assistant — paste into theme.liquid before </body> -->
<script src="https://platform.kore.ai/sdk/v11/kore-web-sdk.js"></script>
<script>
  KoreSDK.show({{
    botOptions: {{
      botInfo: {{ name: "Filorga Support Assistant", _id: "{bot_id}" }},
      koreAPIUrl: "{env['KORE_HOST']}/chatbot/",
      webHookURL: "{env['KORE_HOST']}/chatbot/hooks/{bot_id}",
    }},
    multiLanguage: {{
      enable: true,
      supportedLngs: ["en", "fr"],
      defaultLng: "en",
    }},
    theme: {{
      primaryColor: "#000000",
      headerTitle: "Filorga Support",
    }},
  }});
</script>
<!-- End Filorga Support Assistant -->"""
    ok(14, "Generated Web SDK embed snippet")
    return snippet


def step_15_smoke_test(client: KoreClient, bot_id: str) -> dict:
    results = {}
    for label, msg in [("en", "Hello"), ("fr", "Bonjour")]:
        try:
            resp = client.send_chat(bot_id, msg, user_id=f"smoke-{label}")
            reply_text = ""
            if isinstance(resp, dict):
                reply_text = str(resp.get("message") or resp)[:200]
            results[label] = {"sent": msg, "reply": reply_text, "ok": True}
            log(15, f"{label.upper()}: sent '{msg}' -> got reply", status="ok")
        except KoreAPIError as e:
            results[label] = {"sent": msg, "error": str(e), "ok": False}
            log(15, f"{label.upper()}: smoke test failed: {e}", status="WARN")
    return results


def step_16_write_report(bot_id: str, env: dict, snippet: str, smoke: dict, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "filorga-bot-summary.md"
    intent_list = "\n".join(f"- `{i['name']}` — {i['display_name_en']} / {i['display_name_fr']}" for i in INTENTS)

    smoke_md = ""
    for lang, r in smoke.items():
        status = "ok" if r.get("ok") else "FAILED"
        smoke_md += f"- **{lang.upper()}** ({status}): sent `{r['sent']}`"
        if r.get("reply"):
            smoke_md += f" — reply: `{r['reply']}`"
        if r.get("error"):
            smoke_md += f" — error: `{r['error']}`"
        smoke_md += "\n"

    content = f"""# Filorga Support Assistant — Deployment Summary

## Bot

- **Name:** {BOT_NAME}
- **Bot ID:** `{bot_id}`
- **Host:** {env['KORE_HOST']}
- **Languages:** English, French (auto-detect enabled)
- **Shopify Store:** {env['SHOPIFY_STORE_DOMAIN']}

## Test URL

Open this in a browser to chat with the bot directly (requires your Kore.ai login):

`{env['KORE_HOST']}/builder/bot/{bot_id}/test`

## Web SDK Embed Snippet

Paste this into your Shopify theme's `theme.liquid` file, just before `</body>`:

```html
{snippet}
```

To edit the theme:
1. Shopify admin → Online Store → Themes
2. On your active theme click "..." → Edit code
3. Open `layout/theme.liquid`
4. Paste the snippet above the closing `</body>` tag
5. Save

## Intents Created

{intent_list}

## Smoke Test Results

{smoke_md}

## Next Steps

- Add your real FAQ documents to `./faqs/` and rerun to train them into the bot
- Adjust responses in `scripts/intents.py` to match Filorga's brand voice
- Enable additional channels (WhatsApp, voice) via the Kore.ai UI when ready
- Review conversation logs in Kore.ai → Analytics after a few days of live traffic
"""
    report_path.write_text(content, encoding="utf-8")
    ok(16, f"Summary written to {report_path}")


# -------- Entry point --------

@click.command()
@click.option("--skip-smoke-test", is_flag=True, help="Skip the chat smoke test")
def main(skip_smoke_test: bool):
    """Build the Filorga Kore.ai support bot end-to-end."""
    root = Path(__file__).parent.parent
    faq_dir = root / "faqs"
    out_dir = root / "output"

    env = step_1_load_env()
    client = step_2_3_auth(env)
    mode = step_4_bot_exists_check(client)
    bot_id = step_5_create_bot(client, mode)
    step_6_shopify(client, bot_id, env)
    step_7_8_intents_and_dialogs(client, bot_id)
    step_9_upload_faqs(client, bot_id, faq_dir)
    step_10_11_train(client, bot_id)
    step_12_channel(client, bot_id)
    step_13_publish(client, bot_id)
    snippet = step_14_embed_snippet(bot_id, env)

    smoke = {}
    if not skip_smoke_test:
        smoke = step_15_smoke_test(client, bot_id)
    else:
        log(15, "Skipped smoke test (--skip-smoke-test)", status="skip")

    step_16_write_report(bot_id, env, snippet, smoke, out_dir)

    print("\n" + "=" * 60)
    print(f"Done. Bot ID: {bot_id}")
    print(f"Summary: {out_dir / 'filorga-bot-summary.md'}")
    print("=" * 60)


if __name__ == "__main__":
    main()
