# Local changes to whatsmeow

This directory is a vendored copy of
[whatsmeow](https://github.com/tulir/whatsmeow)
(`v0.0.0-20261127144454-3fe87b230cba`, MPL-2.0 — see `LICENSE`),
with ONE added file:

- `zz_local_ext.go` — exports three Mex operations that the library
  defines internally but does not expose publicly:
  - `Client.UpdateNewsletter` — edit a channel's name/description
  - `Client.GetNewsletterSubscribers` — channel subscribers (owner view)
  - `Client.GetRecommendedNewsletters` — recommended channels

No upstream file was modified. To drop the fork, delete this directory,
remove the `replace` directive in `whatsapp-bridge/go.mod`, and remove the
three tools that depend on it (`update_newsletter`,
`get_newsletter_subscribers`, `get_recommended_newsletters`).
