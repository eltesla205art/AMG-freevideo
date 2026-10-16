# Postiz public API (v1)

Base: `$POSTIZ_API_URL/public/v1` (cloud `https://api.postiz.com/public/v1`,
self-hosted `https://<host>/api/public/v1`).
Auth: header `Authorization: <API key>` — the raw key, **no** `Bearer` prefix.
(The MCP endpoint `$POSTIZ_API_URL/mcp` is the one that takes `Bearer <key>`.)
Errors are JSON `{ "msg": "…" }` with a 4xx/5xx status.

Taken from `apps/backend/src/public-api/routes/v1/public.integrations.controller.ts`.

## Endpoints

| Method | Path | Body / query | Returns |
| --- | --- | --- | --- |
| GET | `/is-connected` | | `{connected: true}` |
| GET | `/me` | | `{organization:{id,name}, user}` |
| GET | `/integrations` | `?group=<customer id>` | `[{id,name,identifier,picture,disabled,profile,customer}]` |
| GET | `/groups` | | `[{id,name}]` customers |
| GET | `/integration-settings/:id` | | `{output:{rules,maxLength,settings(schema),tools}}` |
| POST | `/integration-trigger/:id` | `{methodName, data}` | `{output}` — runs a channel tool |
| GET | `/find-slot/:id` | | `{date}` next free slot |
| GET | `/social/:provider` | `?refresh=<channel id>` | `{url}` OAuth link to connect a channel |
| DELETE | `/integrations/:id` | | deletes channel **and its posts** |
| POST | `/upload` | multipart field `file` | media `{id,name,path,…}` |
| POST | `/upload-from-url` | `{url}` | media `{id,name,path,…}` |
| GET | `/media` | `?page=0&search=` | `{pages, results:[{id,name,originalName,path,createdAt}]}` |
| GET | `/posts` | `?startDate=ISO&endDate=ISO&customer=` | `{posts:[…]}` |
| POST | `/posts` | CreatePost (below) | `[{postId, integration}]` |
| DELETE | `/posts/:id` | | deletes the post's whole group |
| DELETE | `/posts/group/:group` | | deletes a group |
| PUT | `/posts/:id/status` | `{status: "draft"\|"schedule"}` | |
| PUT | `/posts/:id/settings` | `{settings}` | |
| PUT | `/posts/:id/release-id` | `{releaseId}` | |
| GET | `/posts/:id/missing` | | missing content |
| GET | `/analytics/:channelId` | `?date=<days>` | channel metrics |
| GET | `/analytics/post/:postId` | `?date=<days>` | post metrics |
| GET | `/notifications` | `?page=0` | paginated notifications |
| POST | `/generate-video` | VideoDto | AI video job |
| POST | `/video/function` | `{identifier,functionName,params}` | |
| POST/GET | `/clipping`, `/clipping/:id` | ClippingDto / `?page` | long-video clipping jobs |

Endpoints under `/debug/*`, `/users`, `/credits/reset` need a super-admin and are not
for normal use.

## CreatePost body

```json
{
  "type": "schedule",                 // "draft" | "schedule" | "now"
  "date": "2026-10-17T13:00:00.000Z", // required even for "now"; one date per request
  "shortLink": false,
  "tags": [{ "value": "news", "label": "news" }],
  "posts": [
    {
      "integration": { "id": "<channel id>" },
      "value": [
        { "content": "<p>Main post</p>", "image": [{ "id": "<media id>", "path": "<media url>" }] },
        { "content": "Thread item / first comment", "image": [] }
      ],
      "settings": { "__type": "x", "who_can_reply_post": "everyone" }
    }
  ]
}
```

- `value[0]` is the post; further items become a thread (X, Bluesky, Threads…) or
  comments, in order. Each item may carry a `delay` (minutes).
- `image` items must come from `/upload` or `/upload-from-url` (`id` + `path`). Optional
  `alt` and `thumbnail` (video cover URL).
- `settings.__type` is the channel's `identifier`; other fields depend on the provider
  (see `providers.md`). Non-draft posts are validated server-side: empty content,
  too-long text, or bad settings return HTTP 400 naming the channel.
- Republishing an already-published post needs `"republish": true`.
