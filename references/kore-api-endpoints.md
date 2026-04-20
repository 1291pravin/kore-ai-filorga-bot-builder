# Kore.ai Public API Endpoint Reference

Read this file when you need to extend the skill with a new API call, debug a failed endpoint, or check the expected request/response shape.

All endpoints are rooted at `https://platform.kore.ai` (or the enterprise instance URL). Every request carries `auth: <JWT>` in the headers.

## Authentication

**Header:** `auth: <JWT>` (NB: it is `auth`, not `Authorization: Bearer` — this is a Kore.ai-specific convention)

**JWT payload:**
```json
{
  "appId": "<KORE_CLIENT_ID>",
  "iat": <unix-seconds>,
  "exp": <unix-seconds + 3600>,
  "jti": "<unique-string>"
}
```
Signed HS256 with `KORE_CLIENT_SECRET`.

## Bot Lifecycle

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/public/builder/bots` | List all bots in the workspace |
| POST | `/api/public/builder/bot` | Create a new bot |
| GET | `/api/public/bot/{botId}` | Retrieve bot details |
| DELETE | `/api/public/bot/{botId}` | Delete a bot (irreversible) |
| POST | `/api/public/bot/{botId}/publish` | Publish all tasks |

**Create bot body:**
```json
{
  "name": "Filorga Support Assistant",
  "languages": ["en", "fr"],
  "primaryLanguage": "en",
  "autoLanguageDetection": true,
  "botType": "standard"
}
```

## Intents & Utterances

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/intent` | Create an intent |
| POST | `/api/public/bot/{botId}/utterance` | Add training utterances |
| GET | `/api/public/bot/{botId}/intents` | List intents |

**Utterance body:**
```json
{
  "intent": "order_status",
  "utterances": ["Where is my order?", "Track my order"],
  "language": "en"
}
```

## Dialog Tasks

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/dialogTask` | Create a dialog task |
| GET | `/api/public/bot/{botId}/dialogTasks` | List dialog tasks |
| PUT | `/api/public/bot/{botId}/dialogTask/{taskId}` | Update a dialog task |

## Integrations

### Shopify

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/integration/shopify` | Configure Shopify |

**Body (pre-authorize mode):**
```json
{
  "actionName": "Shopify",
  "authType": "preAuthorize",
  "authMode": "basicAuth",
  "credentials": {
    "subDomain": "filorga.myshopify.com",
    "apiKey": "shpat_xxxxxxxxxxxxx"
  }
}
```

**Shopify actions available after configuration:**
- `Get Order by ID`
- `Get Orders by Customer ID`
- `Get Products by Name`
- `Get Product by ID`
- `Get Products by Collection ID`
- `Get Variants by Product ID`

## Knowledge AI (FAQ / Documents)

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/knowledgeGraph/document` | Upload a document (multipart/form-data) |
| POST | `/api/public/bot/{botId}/faq/train` | Train the FAQ model |
| GET | `/api/public/bot/{botId}/knowledgeGraph` | Retrieve knowledge graph |

Supported document formats: PDF, DOCX, TXT, MD.

## NLP Training

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/mlmodel/train` | Train the ML model |
| GET | `/api/public/bot/{botId}/mlmodel/status` | Poll training status |

Status response states: `inProgress`, `complete`, `failed`.

## Channels

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/channel` | Enable a channel |
| GET | `/api/public/bot/{botId}/channels` | List enabled channels |

**Web channel body:**
```json
{ "channel": "webclient", "status": "enabled" }
```

Other channel values: `whatsapp`, `facebook`, `slack`, `msteams`, `voice`, `email`.

## Chat API (for testing)

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/public/bot/{botId}/message` | Send a message to the bot |

**Body:**
```json
{
  "message": { "text": "Hello" },
  "userId": "some-user-id",
  "botId": "<botId>"
}
```

## Error Responses

Kore.ai returns JSON errors like:
```json
{
  "errors": [{ "msg": "Invalid token", "code": "401" }]
}
```

Or sometimes:
```json
{ "message": "Bot not found" }
```

Our `KoreAPIError` class in `kore_client.py` normalizes both shapes.

## Rate Limits

Kore.ai enforces per-app rate limits (not publicly documented in full). Observed limits:

- ~60 requests/minute for most endpoints
- Lower for training endpoints (~10/minute)

On 429, retry with exponential backoff starting at 1 second, doubling each attempt, up to 5 attempts.

## Versioning Notes

This skill was written against Kore.ai XO Platform v10+ (public API). If you are on v9 or older, some endpoints may differ — check `developer.kore.ai` for your specific version.

If an endpoint returns 404 and looks right, check whether the `/api/public/` prefix should be `/api/v1/` or `/api/1.1/` on your Kore.ai instance.
