# Web chat UI

The default `/chat` page is the original PolyStrata web chat application adapted from tag `v0.2.19-poly.1` (commit `d1f711e11651ef1ff6824af33cf896534120bd17`), with Chinese as the default language.

## Features preserved

- Saved chats sidebar (browser IndexedDB), search, rename, delete, import Markdown
- Edit a previous question, regenerate an answer, rewind to an earlier message, branch a new chat
- Send while the previous answer is still being generated: wait, send after, or interrupt
- File attachments and Markdown export
- Streaming output, collapsible thinking section
- KaTeX offline math rendering
- Sandboxed HTML / SVG preview of code blocks
- Model state pill, Load / Unload controls (when supported), chat settings drawer
- Light / dark theme and language selector
- Monitor, Requests, Experts and About tabs from the original app

## Deployment details

The original page used `<script src="web/app.js">` from the site root. In this deployment the server keeps Halcyon's newer monitor page at `/`, so the chat page is served at `/chat` and its assets are renamed under `/web/` to avoid colliding with the monitor's own `app.js` and `app.css`:

| Original asset | Deployed name |
|---|---|
| `web/app.js` | `web/stc-app.js` |
| `web/app.css` | `web/stc-app.css` |
| `web/tokens.css` | `web/stc-tokens.css` |
| `web/components.css` | `web/stc-components.css` |
| `web/i18n.js` | `web/stc-i18n.js` |
| `web/preview.js` | `web/stc-preview.js` |
| `web/math.js` | `web/stc-math.js` |
| `web/math-adapter.js` | `web/stc-math-adapter.js` |
| `web/history.js` | `web/stc-history.js` |
| `web/chatstore.js` | `web/stc-chatstore.js` |
| `web/ime.js` | `web/stc-ime.js` |
| `web/experts.js` | `web/stc-experts.js` |
| `web/chats-ui.js` | `web/stc-chats-ui.js` |
| `web/sprite.svg` | `web/stc-sprite.svg` |
| `web/favicon.svg` | `web/stc-favicon.svg` |
| `web/vendor/katex/dist/katex.min.js` | `web/stc-katex.min.js` |
| `web/vendor/katex/dist/katex.min.css` | `web/stc-katex.min.css` |
| `web/vendor/katex/dist/fonts/*.woff2` | `web/fonts/KaTeX_*.woff2` |

All of these live in `web-overlay/terminal/serve/web/` in this repository.

Other changes:

- Merged the original 268-key chat catalogs with Halcyon's newer 55-key monitor catalogs in `web/locales/*.json`.
- Added `tab.requests` Chinese translation; the old page did not mark that tab with `data-i18n`.
- Set the default UI language to `zh` in `stc-app.js` (users can still switch language in About settings).
- Set the default API key to `local` in `stc-app.js`; it can still be edited under About > Settings.
- `patches/halcyon-server-chat-route.patch` adds the `/chat` route.

## Notes

- The original project only translated the chat interface; the Monitor, Images and About page bodies remain partly in English. The chat UI, settings and tabs are Chinese by default.
- The old custom chat page used during early testing is not part of this package.
- Refreshing `/chat` after updating static files is enough; the server does not need a restart for asset changes.
