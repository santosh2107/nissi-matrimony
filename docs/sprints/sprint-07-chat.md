# Sprint 7 — Chat

**Status:** Approved (22 December 2026). The defaults below stay as built until
they are discussed with the client.
**Scope:** SRS Sprint 7. Endpoints and socket events are in [api.md](../api.md).
Voice and video calls are deferred, as the SRS allows.

## Added

| Area | What was added |
|------|----------------|
| Who can chat | Only two connected members, both active, with no block between them. This is checked on every action, over the API and the socket, through `connections/eligibility.py`. A block, a suspension or an ended connection stops the chat at once. Members outside a conversation get 404, as if it did not exist |
| Conversations | One per pair of members, opened from a connection's profile. Listed latest first with the last message, the unread count and the other member's presence. Empty conversations are not listed. Conversations that can no longer be used leave the list |
| Messages | Text (up to `CHAT_MESSAGE_MAX_LENGTH`, 2000 characters), photos and PDF documents. Saved in Postgres before anyone is told. Each message gets the next number (`seq`) in its conversation, under a row lock, so order is the same for everyone |
| Duplicates | The app gives every message its own `client_message_id`. Sending it again, for example after a lost reply, returns the saved message and sends nothing new. A unique index enforces this as well as the code |
| History | Pages back with `before_seq`. After a reconnect the app asks for everything `after_seq` its last message, so nothing is missed |
| Status | Sent, delivered (the recipient's device received it or fetched it) and read. Only the sender sees the status. Reading a message marks every earlier one read |
| Typing | "typing…" shows for a few seconds after the other member types. Nothing is saved |
| Presence | Online while a device keeps its chat connection open; otherwise "Last seen". A new Privacy option, on by default, lets a member hide both |
| Delete for me | Removes a message for the member only; the other member keeps it. A deleted message no longer counts as unread |
| Report and block | Report a conversation with a reason and optional details, optionally blocking at once. One open report per member and conversation. Members can still report after a block. Staff handle reports in Sprint 8 |
| Attachments | JPEG, PNG and WebP photos are checked, stripped of metadata and re-encoded as JPEG with a thumbnail; PDFs are kept as they are. Anything else is refused. Files are private: links are signed for one viewer, expire, and are checked again when opened. Size (`CHAT_ATTACHMENT_MAX_BYTES`, 10 MB) and uploads per hour (`CHAT_ATTACHMENTS_PER_HOUR`, 20) are limited |
| Scanner | Every file passes a scanner before it is kept. In development the scanner is a mock that accepts everything (`CHAT_ATTACHMENT_SCANNER=none`); staging and production refuse to start with it. `disabled` turns attachments off |
| Rate limit | `CHAT_MESSAGES_PER_MINUTE` (30) per member |
| Real time | WebSocket `/api/v1/ws/chat`. The token is sent in the first frame, never in the URL. Each member has a Redis Pub/Sub channel, so several API processes can share the work |
| Offline notice | When the recipient has no live connection, a `message.received_offline` event is published with ids only, never the text. Push notifications (Sprint 10) will subscribe |
| Mobile | The Chat tab lists conversations with unread counts, and shows an unread badge. A conversation shows messages with ticks, loads older messages on scroll, sends at once and marks failures with "Tap to retry", sends photos, shows typing and presence, deletes for me on a long press, and has Report and Block under More. A connection's profile has Send message. Privacy has "Show connections when I am online" |
| Database | Migration `0008_chat`: `conversations`, `conversation_members`, `messages`, `message_attachments`, `message_receipts`, `message_deletions`, `conversation_reports`, and `privacy_settings.show_online_status` |

## Defaults to confirm

This is the "chat eligibility" decision in the tracker. Each limit is a setting.

- Only connected members can chat. Plans (Sprint 9) may later limit chat to
  paying members; until then every connection can chat.
- When a connection ends (a block), neither member can open the chat or its
  files any more. Unblocking does not bring it back.
- Online status and last seen are shown to connections unless the member
  turns them off.
- Photos and PDFs can be sent, up to 10 MB and 20 files an hour. The mobile
  app sends photos only for now (see below).
- 30 messages a minute, 2000 characters each.
- A virus scanner must be chosen before release; until then attachments
  must be set to `disabled` outside development.

## Verification (22 December 2026)

Run on Windows without Docker, against Postgres 16.15 and Redis 7.4.11.

| Check | Result |
|-------|--------|
| Backend `ruff check .` | Clean |
| Backend `pytest` | 186 passed (22 new) |
| Mobile `tsc --noEmit`, `eslint` | No errors |
| Mobile `jest` | 41 passed in 11 suites (5 new). In one full run the existing authFlow test "a saved session opens the app" failed, as in Sprint 6; it passed three times in a row when run again |
| Admin `oxlint`, `tsc` and `vite build` | No errors; build succeeds (no admin changes this sprint) |
| Admin `vitest` | 8 passed |
| `alembic check` after `upgrade head` | No differences; the migration also downgrades and upgrades again |

The backend tests check:

- that only connected members can start a chat, and that the same
  conversation is returned from both sides;
- that outsiders get 404 everywhere, staff get 403 and signed-out users 401;
- that a block, a suspension of either member, and an ended connection stop
  sending, history and the list;
- message order, duplicates returning the saved message, and a reused id in
  another conversation (409);
- content checks and the per-minute limit;
- history paging back and catching up after a reconnect;
- delivered and read status, unread counts and `read_up_to_seq`;
- delete for me;
- presence and the privacy switch; the offline event carrying no text;
- report with block, duplicates and reporting after a block;
- photos re-encoded and resized, PDFs kept, other files refused, signed
  links, a tampered link and a link after a block (404), sending a file
  twice or someone else's file;
- size and hourly limits, and the scanner switched to `disabled`;
- the socket: a token is needed in the first frame (bad token, staff token,
  wrong first frame, no frame within the time limit); live messages, acks,
  delivered and read receipts, typing, a repeated send, errors and ping;
- that the socket checks every action: after a block it refuses to send or
  type; after sign-out it closes;
- concurrency, with real commits in parallel sessions: four parallel sends
  of one message save it once; six parallel sends from both members get
  numbers 1 to 6;
- that staging and production refuse the mock scanner.

On a Realme RMX3867 (Android 16), against the local API, with a test member
connected to a synthetic profile. The other member was played by a script
on its own socket:

- Send message on the connected profile opened the conversation, with
  "Last seen" in the header.
- A message showed ✓ at once; when the other member read it, it turned to
  "✓✓ Read" live, and "typing…" showed in the header; the reply appeared
  without refreshing.
- A photo from the gallery was uploaded, re-encoded and shown from its
  signed thumbnail link.
- A message sent while the app was closed showed as a badge of 1 on the Chat
  tab and in the list; opening the conversation cleared it.
- More › Block asked for confirmation, closed the chat and emptied the list;
  the other member's next messages were refused.
- The database matched: four messages, all read, no message after the block.

The test accounts, their data, the uploaded photo and their cache keys were
deleted afterwards.

## Not verified

- **Docker Compose and CI:** Docker is not installed on the development
  machine.
- **Several API processes:** Pub/Sub is designed for it, but only one process
  was run.
- **Push notifications:** the offline event is published and logged; nothing
  sends it until Sprint 10.
- **A real virus scanner:** none is chosen yet.

## Known limitations

- The app cannot send documents yet: picking files needs a new native module
  and an app rebuild. It shows and opens documents others send.
- Presence in the conversation header is read when the conversation opens;
  it does not change live while the screen is open.
- Opening a photo or document hands the signed link to the phone's browser.
- Staff cannot see conversation reports yet; that is Sprint 8.
- A member who is offline for long sees messages only when they open the app;
  push notifications come in Sprint 10.
