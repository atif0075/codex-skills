---
name: graphql-resolvers
description: Writes and fixes GraphQL resolvers - thin resolvers over a service layer, per-request DataLoader batching to kill N+1 queries, one-to-many and parameterised loaders, authentication in context and authorization at field and object level, query depth and cost limits, persisted queries, error masking and extensions codes - in Apollo Server, GraphQL Yoga, Strawberry, graphql-ruby, Spring for GraphQL and gqlgen. Use when a GraphQL API is slow, logs show hundreds of SQL queries per operation, adding auth to a schema, or implementing resolvers for a new type.
license: MIT
---

# GraphQL resolvers

Done well means: each operation issues a bounded number of database queries regardless of
list sizes, authorization is enforced where data is loaded rather than only at the root,
expensive queries are rejected before execution, and clients see stable error codes but
never internal messages.

## Before changing anything

1. Read `AGENTS.md`; identify server library and schema style (SDL-first, code-first).
2. Measure: enable SQL logging or a per-operation query counter and run the slow operation.
   Record query count and latency. This is the baseline every change is judged against.
3. Find how context is built (`context:` function) and whether loaders already exist
   (`rg -n "DataLoader|dataloader|BatchMapping|dataloadgen"`).

## Resolver rules

- Resolvers are thin: parse args, call a service or loader, return. Business rules and
  authorization live in the service layer so REST, jobs and GraphQL share them.
- Signature `(parent, args, context, info)`. Use `parent` for the foreign key; never refetch
  the parent.
- Return database IDs and let field resolvers load relations lazily through loaders.
- Default resolvers handle plain fields; only write resolvers for computed or related fields.

## DataLoader: the N+1 fix

A list of 50 posts each resolving `author` makes 50 queries. A loader collects the 50 keys
during one tick and issues one `WHERE id IN (...)`.

```ts
import DataLoader from "dataloader";

export function createLoaders(db: Db, viewer: Viewer | null) {
  return {
    userById: new DataLoader<string, User | null>(async (ids) => {
      const rows = await db.user.findMany({ where: { id: { in: [...ids] } } });
      const byId = new Map(rows.map((r) => [r.id, r]));
      return ids.map((id) => byId.get(id) ?? null);        // same length, same order as keys
    }),
    postsByAuthorId: new DataLoader<string, Post[]>(async (authorIds) => {
      const rows = await db.post.findMany({ where: { authorId: { in: [...authorIds] }, published: true } });
      const groups = new Map<string, Post[]>();
      for (const r of rows) {
        const list = groups.get(r.authorId) ?? [];
        list.push(r);
        groups.set(r.authorId, list);
      }
      return authorIds.map((id) => groups.get(id) ?? []);
    }),
  };
}

// Built per request, so cache and permissions never cross users
const server = new ApolloServer({ typeDefs, resolvers });
await startStandaloneServer(server, {
  context: async ({ req }) => {
    const viewer = await authenticate(req.headers.authorization);
    return { viewer, loaders: createLoaders(db, viewer) };
  },
});

const resolvers = {
  Post: { author: (post, _args, ctx) => ctx.loaders.userById.load(post.authorId) },
  User: { posts: (user, _args, ctx) => ctx.loaders.postsByAuthorId.load(user.id) },
};
```

Loader rules:

- **One loader instance per request.** A module-level loader caches across users: a data leak.
- **Batch function contract:** return an array of the same length and order as the keys;
  return `null` or an `Error` per missing key, never a shorter array.
- **Parameterised relations** (`posts(first: 10, status: DRAFT)`): include args in the key with
  `cacheKeyFn: (k) => JSON.stringify(k)`, or create one loader per arg combination.
- **Per-parent pagination** in one SQL query needs a window function
  (`ROW_NUMBER() OVER (PARTITION BY author_id ORDER BY created_at DESC)`); a plain `LIMIT`
  limits across all parents.
- After a mutation, `loader.clear(id)` or `prime(id, value)` so the response reflects the write.

Equivalents: Strawberry `strawberry.dataloader.DataLoader(load_fn=...)` created in
`get_context`; graphql-ruby `GraphQL::Dataloader` with `dataloader.with(Sources::RecordById, User).load(id)`;
Spring for GraphQL `@BatchMapping`; gqlgen with `dataloadgen` middleware; Hot Chocolate
`[DataLoader]` source-generated loaders.

## Authorization

- **Authenticate once** in the context function. Invalid token: reject the request (401) or
  set `viewer: null`, per the API's policy; never throw inside random resolvers.
- **Authorize where objects are loaded.** Put the check in the service or loader layer so every
  path to an object (root query, nested field, `node(id:)` interface) enforces it. A root-only
  check is bypassed by `{ me { team { members { salary } } } }`.
- **Field-level rules** for sensitive fields (`email`, `salary`): resolver checks
  `viewer.can("read:salary", parent)`, returning `null` (nullable field) or an error.
- Schema directives (`@auth(requires: ADMIN)`) are fine as declarations but must compile to
  the same service checks; test them per field.
- Hide existence: unauthorised single-object lookups return `null` / `NOT_FOUND`, not `FORBIDDEN`.

## Protect the server from expensive queries

| Control | Default |
|---|---|
| Max depth | 8-12 for public APIs |
| Cost / complexity limit | Assign list fields a multiplier from `first`/`limit`; reject above a budget |
| Max page size | Enforce `first <= 100` in resolvers or schema validation |
| Persisted queries / operation allowlist | For first-party clients, accept only registered operation hashes |
| Introspection | Disable in production for private APIs |
| Timeouts | Per-operation deadline; cancel DB queries on abort |
| Aliases and batching | Limit aliases and batched operations per request (aliases bypass naive rate limits) |

Use the validation rules or plugins your server provides (Yoga/Envelop plugins, Apollo
plugins, graphql-ruby `max_depth`/`max_complexity`, Strawberry `QueryDepthLimiter`).

## Errors

- Throw `GraphQLError` with `extensions: { code: "NOT_FOUND" | "FORBIDDEN" | "BAD_USER_INPUT" | ... }`.
  Clients branch on `code`.
- Mask unexpected errors: GraphQL Yoga masks by default; in Apollo Server use `formatError`
  to replace non-GraphQLError messages with a generic one and log the original with a trace ID.
- Nullability decides blast radius: an error in a non-null field nulls its parent, up to the
  nearest nullable ancestor or the whole `data`. Keep list items and fallible relations nullable
  (`graphql-schema-design`).
- For expected business outcomes (validation failures on mutations), prefer result union
  types or payload `errors` fields over top-level errors.

## Verification

- Query-count test per hot operation: run it with fixtures of N parents and assert the SQL
  count is constant (for example 3), not N+1:

```ts
const { queries } = await withQueryCounter(() => execute({ schema, document: POSTS_WITH_AUTHORS, contextValue }));
expect(queries).toBeLessThanOrEqual(3);
```

- Auth tests: a non-admin requesting `salary` through every path (root, nested, `node`) gets
  `null` or an error.
- Depth and cost tests: a deliberately nested or huge-`first` query is rejected before execution.
- Compare latency and query count to the baseline from step 2.

## Workflow checklist

- [ ] Baseline query count and latency for slow operations
- [ ] Create per-request loaders in context; route relation fields through them
- [ ] Move authorization into the service/loader layer; add field rules
- [ ] Add depth, cost and page-size limits; persisted queries for first-party clients
- [ ] Mask unexpected errors; use `extensions.code`
- [ ] Add query-count, auth-path and limit tests

## Gotchas

- Calling `await` on each loader inside a `for` loop serialises loads and defeats batching;
  map to promises and `Promise.all` them, or just return `loader.load()` from field resolvers.
- ORM lazy loading inside resolvers (`post.author` on an ORM object) triggers hidden queries.
- Loaders keyed by object instead of primitive without `cacheKeyFn` never hit the cache.
- Subscriptions reuse one context per connection: create fresh loaders per event.
- Federated subgraphs resolve `__resolveReference` per entity; batch those with loaders too
  (`graphql-federation`).
- For N+1 problems outside GraphQL, use `n-plus-one-queries`.
