# Provider settings cheat sheet

`settings.__type` = the channel `identifier`. Fields come from
`libraries/nestjs-libraries/src/dtos/posts/providers-settings/*.dto.ts` in Postiz.
`postiz.py settings <channel-id>` returns the live JSON schema — trust it over this file.
IDs for boards, channels, groups, flairs etc. come from the channel's tools
(`postiz.py trigger <channel-id> <methodName>`).

| `__type` | Required | Optional |
| --- | --- | --- |
| `x` | `who_can_reply_post`: everyone \| following \| mentionedUsers \| subscribers \| verified (not for articles) | `community` (URL), `post_type`: post \| article, `article_title`, `article_status`: draft \| published, `article_cover`, `made_with_ai` |
| `linkedin`, `linkedin-page` | — | `post_as_images_carousel` (bool), `carousel_name` |
| `instagram`, `instagram-standalone` | `post_type`: post \| story | `is_trial_reel`, `graduation_strategy`: MANUAL \| SS_PERFORMANCE, `collaborators` [{label}], `audio` |
| `facebook` | — | `post_type`: post \| story, `url`, `title` (video), `text_format_preset_id` |
| `youtube` | `title` (2–100 chars), `type`: public \| private \| unlisted | `selfDeclaredMadeForKids`: yes \| no, `thumbnail` (media), `tags` [{value,label}] |
| `tiktok`, `tiktok-business` | `privacy_level`: PUBLIC_TO_EVERYONE \| MUTUAL_FOLLOW_FRIENDS \| FOLLOWER_OF_CREATOR \| SELF_ONLY, `duet`, `stitch`, `comment` (bools), `autoAddMusic`: yes \| no, `brand_content_toggle`, `brand_organic_toggle` (bools), `content_posting_method`: DIRECT_POST \| UPLOAD | `title` (≤90), `video_made_with_ai`, `music`, `location` |
| `pinterest` | `board` (id) | `title` (≤100), `link`, `dominant_color` |
| `reddit` | `subreddit`: [{value:{subreddit:"/r/…", title, type: self \| link \| media, url, is_flair_required, flair?}}] | |
| `lemmy` | `subreddit`: [{value:{subreddit, id, title, url?}}] | |
| `discord` | `channel` (id) | |
| `slack` | `channel` (id) | |
| `telegram`, `threads`, `bluesky`, `mastodon`, `nostr`, `vk`, `kick` | — | — |
| `twitch` | — | `messageType`: message \| announcement, `announcementColor` |
| `medium` | `title`, `subtitle` | `canonical`, `publication`, `tags` |
| `devto` | `title` | `main_image`, `canonical`, `organization`, `tags` [{value,label}] |
| `hashnode` | `title` (≥6), `publication`, `tags` | `subtitle`, `main_image`, `canonical` |
| `wordpress` | `title`, `type` | `main_image`, `categories`, `tags`, `status`: publish \| draft \| pending \| private |
| `gmb` (Google Business) | — | `topicType`: STANDARD \| EVENT \| OFFER, `callToActionType`, `callToActionUrl`, event/offer fields |
| `dribbble` | `title` | `team` |
| `listmonk` | `subject`, `list` (id) | `preview`, `template` |
| `wrapcast` (Farcaster) | `subreddit`: [{value:{id}}] channels | |
| `skool` | `group`, `label`, `title` | |
| `whop` | `company`, `experience` | `title` |
| `mewe` | `postType`: timeline \| group | `group` (when group) |
| `tumblr` | — | `title`, `link`, `sourceUrl`, `tags` |
| `moltbook` | — | `submolt` |

Drafts (`--draft`) skip settings validation, so they are a safe way to stage a post
when a required field is unknown.
