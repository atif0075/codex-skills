# Express 4 to 5 migration checklist

Read this only when upgrading an existing Express 4 app. Work on a branch, upgrade in one
commit, and keep behaviour changes (new validation, new error shapes) out of that commit.

## Order of work

```markdown
- [ ] Confirm Node >= 18 in engines, CI image and Dockerfile
- [ ] Run the official codemods (needs network; ask before running npx in the sandbox)
- [ ] npm install express@5 (and @types/express@5 for TypeScript)
- [ ] Fix route strings (path-to-regexp v8)
- [ ] Fix removed or renamed APIs
- [ ] Remove async error wrappers
- [ ] Check req.query, req.body and query-parser behaviour
- [ ] Upgrade middleware with Express 5 support (check each package's changelog)
- [ ] Full test suite + manual smoke test of every router prefix
```

The official migration guide at expressjs.com lists the current codemod command (at the
time of writing, `npx codemod@latest @expressjs/v5-migration-recipe`). Codemods handle
renamed methods, not route syntax or behaviour changes, so still walk the list below.

## Route syntax (path-to-regexp v8)

Find candidates: `rg -n "['\"\`][^'\"\`]*[*?()][^'\"\`]*['\"\`]" src --glob '*router*' --glob '*routes*'`

| Old | New | Note |
|---|---|---|
| `"*"` | `"/*splat"` | Does not match `/` itself; use `"/{*splat}"` to include the root |
| `"/assets/*"` | `"/assets/*path"` | `req.params.path` is an array; join with `/` |
| `"/:id?"` | `"/{:id}"` | Optional segments use braces |
| `"/:file.:ext?"` | `"/:file{.:ext}"` | |
| `"/user/:id(\\d+)"` | `"/user/:id"` + validate in schema | Inline regex removed |
| `"/a+"`, `"/a?b"` | Explicit paths or a RegExp object | `?`, `+`, `()` are reserved characters |

Regex literals (`app.get(/^\/v\d+\//, ...)`) still work.

## Removed or changed APIs

| Express 4 | Express 5 |
|---|---|
| `app.del()` | `app.delete()` |
| `req.param(name)` | `req.params`, `req.body` or `req.query` explicitly |
| `res.json(obj, status)` / `res.json(status, obj)` | `res.status(status).json(obj)` |
| `res.send(status)` with a number | `res.sendStatus(status)` |
| `res.sendfile()` | `res.sendFile()` |
| `res.redirect("back")` / `res.location("back")` | `res.redirect(req.get("Referrer") ?? "/")` |
| `res.redirect(url, status)` | `res.redirect(status, url)` |
| `req.acceptsCharset` / `acceptsEncoding` / `acceptsLanguage` | Pluralised: `acceptsCharsets`, `acceptsEncodings`, `acceptsLanguages` |
| `express.urlencoded()` default `extended: true` | Default `extended: false`; pass `extended: true` if nested form fields are needed |
| `app.set("query parser", "extended")` default | Default is `"simple"`: `?a[b]=1` is no longer parsed into objects |

## Behaviour changes that break silently

- **Async errors**: rejected promises go to the error handler automatically. Delete
  `express-async-errors`, `express-async-handler` and hand-written `wrap()` helpers, or
  they may double-handle errors.
- **`req.query` is a getter.** Code that assigns `req.query = parsed` or mutates it in
  middleware stops working. Store parsed values on `res.locals` or a typed request
  property.
- **`req.body` is `undefined`** when no parser ran, instead of `{}`. Guard destructuring
  like `const { a } = req.body`.
- **`res.status()`** throws for non-integer or out-of-range codes.
- **`express.static` `dotfiles`** now defaults to `"ignore"`; serving `/.well-known/`
  needs an explicit static mount for that directory.
- **`app.listen` errors** (for example `EADDRINUSE`) are now passed to the callback;
  check the argument instead of assuming success.
- **`req.host`** keeps the port number.
- **`res.clearCookie`** ignores `maxAge` and `expires` options.

## Middleware compatibility

Check each of these against its changelog before upgrading: router-level auth libraries
(Passport works), `express-rate-limit`, `multer`, `http-proxy-middleware`, `express-session`,
`helmet`, `cors`, OpenAPI validators (`express-openapi-validator` route parsing), and
any package that rewrites `req.query`. TypeScript projects need `@types/express@5`; its
`RequestHandler` return type allows promises.

## Done when

- `rg -n "app\.del\(|req\.param\(|sendfile\(|res\.json\([0-9]" src` returns nothing.
- Every router prefix has at least one passing request in tests or a curl smoke test.
- An intentionally failing async handler returns the JSON 500 from the error handler.
