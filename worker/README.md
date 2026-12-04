# Worker preview — source only

This is the pairing-broker prototype for Studio Link. It is tested locally with Miniflare/workerd and D1 emulator. It has **not** been deployed to any Cloudflare account.

`wrangler.jsonc` deliberately has no D1 database binding/database ID and no `ADMIN_API_KEY`. Its name is `studio-link-bridge-preview` to reduce the chance of replacing another Worker by mistake.

Run local tests:

```sh
npm ci
npm test
```

Do not run `wrangler deploy` from this repository as-is. A real deployment needs an owner-approved Cloudflare account, a newly provisioned D1 database, an explicit plan/cost review, a fresh separate `ADMIN_API_KEY`, a rollback plan, and Windows end-to-end pairing tests. Never put Cloudflare management tokens or the Worker admin secret in the desktop app, Git history, or public repository.

This prototype only brokers narrowly declared `write_note`, `list_files`, and `download_file` requests. Local approval remains required. It does not upload files, run shell commands, render projects, or provide background polling.
