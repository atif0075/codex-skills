# Firestore security rules patterns and tests

Use these when writing or reviewing `firestore.rules`. Every pattern needs a matching
allowed and denied test in the emulator.

## Helper functions

```text
function signedIn() { return request.auth != null; }
function uid() { return request.auth.uid; }
function isOwner(data) { return signedIn() && data.ownerId == uid(); }
function hasRole(orgId, roles) {
  return signedIn()
    && get(/databases/$(database)/documents/orgs/$(orgId)/members/$(uid())).data.role in roles;
}
function claimAdmin() { return signedIn() && request.auth.token.admin == true; }
function unchanged(field) {
  return request.resource.data.get(field, null) == resource.data.get(field, null);
}
```

`get()` on the same document path is cached within one request evaluation, but each
distinct path counts toward the per-request limit and is billed as a read.

## Pattern catalog

| Need | Rule fragment |
|---|---|
| Owner-only document | `allow read, write: if isOwner(resource.data);` plus create rule using `request.resource.data` |
| Create sets owner to caller | `allow create: if request.resource.data.ownerId == uid();` |
| Only listed fields on create | `request.resource.data.keys().hasOnly([...]) && request.resource.data.keys().hasAll([...required])` |
| Only some fields change on update | `request.resource.data.diff(resource.data).affectedKeys().hasOnly(['title', 'body'])` |
| Immutable field | `unchanged('createdAt') && unchanged('ownerId')` |
| Server timestamp enforced | `request.resource.data.updatedAt == request.time` |
| Type and size checks | `data.title is string && data.title.size() >= 1 && data.title.size() <= 200` |
| Enum value | `request.resource.data.status in ['draft', 'published']` |
| Role from membership doc | `hasRole(orgId, ['admin', 'editor'])` |
| Role from custom claim | `request.auth.token.role == 'admin'` (set via Admin SDK `setCustomUserClaims`) |
| Email verified | `request.auth.token.email_verified == true` |
| Read only published, or own drafts | `resource.data.status == 'published' \|\| isOwner(resource.data)` (queries must filter the same way) |
| Collection group read | `match /{path=**}/tasks/{taskId} { allow read: if resource.data.assigneeId == uid(); }` |
| Limit list size per query | `allow list: if request.query.limit <= 50;` |
| Separate get vs list | `allow get: if ...; allow list: if ...;` |
| Deny everything else | Omit matches; unmatched paths are denied |

Notes:

- There is no range operator; write explicit `>=`/`<=` comparisons.
- `resource` is the document before the write (null on create); `request.resource` is the
  document as it would be after the write, including unchanged fields.
- Rules cannot rate-limit reliably. Use App Check to restrict clients to your apps, and
  Cloud Functions or a backend for abuse-sensitive operations.
- Role documents (`members/{uid}`) must themselves be writable only by admins or the Admin SDK.

## Test harness (Node, Vitest or Jest)

```ts
import { initializeTestEnvironment, assertFails, assertSucceeds, RulesTestEnvironment } from "@firebase/rules-unit-testing";
import { readFileSync } from "node:fs";
import { doc, getDoc, setDoc, updateDoc, collection, query, where, getDocs } from "firebase/firestore";

let env: RulesTestEnvironment;

beforeAll(async () => {
  env = await initializeTestEnvironment({
    projectId: "demo-rules-test",             // demo- prefix: never touches a real project
    firestore: { rules: readFileSync("firestore.rules", "utf8") },
  });
});
afterAll(() => env.cleanup());
beforeEach(async () => {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (ctx) => {
    const db = ctx.firestore();
    await setDoc(doc(db, "orgs/o1/members/alice"), { role: "editor" });
    await setDoc(doc(db, "orgs/o1/projects/p1"), { name: "A", ownerId: "alice", archived: false });
  });
});

test("member reads project", async () => {
  const db = env.authenticatedContext("alice").firestore();
  await assertSucceeds(getDoc(doc(db, "orgs/o1/projects/p1")));
});

test("non-member cannot read", async () => {
  const db = env.authenticatedContext("mallory").firestore();
  await assertFails(getDoc(doc(db, "orgs/o1/projects/p1")));
});

test("signed-out cannot read", async () => {
  const db = env.unauthenticatedContext().firestore();
  await assertFails(getDoc(doc(db, "orgs/o1/projects/p1")));
});

test("member cannot change owner", async () => {
  const db = env.authenticatedContext("alice").firestore();
  await assertFails(updateDoc(doc(db, "orgs/o1/projects/p1"), { ownerId: "mallory" }));
});

test("non-member list query is rejected", async () => {
  const db = env.authenticatedContext("bob").firestore();
  await assertFails(getDocs(query(collection(db, "orgs/o1/projects"), where("archived", "==", false))));
});
```

Run under the emulator:

```bash
firebase emulators:exec --only firestore "npx vitest run tests/rules"
```

## Review checklist

- [ ] No `if true` on any path holding user data; no expired "test mode" rules.
- [ ] Every `create` validates keys, types and ownership; every `update` restricts changed keys.
- [ ] Role and membership documents are not client-writable.
- [ ] Collection group queries have matching `{path=**}` rules.
- [ ] `get()`/`exists()` count per request stays under the limit for batch writes.
- [ ] Tests cover signed-out, other user, member, owner, malformed data and forbidden field changes.
