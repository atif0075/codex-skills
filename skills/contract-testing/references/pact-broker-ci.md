# Pact Broker and CI layout

Read this when wiring Pact into pipelines for the first time, adding a new consumer or
provider, or debugging why can-i-deploy blocks or passes unexpectedly.

## Concepts the commands rely on

- **Pacticipant**: an application name registered in the broker (consumer or provider).
- **Version**: one build of a pacticipant. Use the git SHA, never a semver that repeats.
- **Branch**: the git branch the version was built from. Set it on publish and verify.
- **Environment**: a deployment target (`staging`, `production`) created once in the broker.
- **Deployment record**: says "version X of app Y is now in environment Z". Without it,
  can-i-deploy cannot reason about what is live.

Create environments once (admin task, ask before running):

```bash
pact-broker create-environment --name staging
pact-broker create-environment --name production --production
```

The CLI reads `PACT_BROKER_BASE_URL` and `PACT_BROKER_TOKEN` (or username and password)
from the environment. It ships as a standalone package, a Docker image
(`pactfoundation/pact-cli`) and via language wrappers; use whichever the repo already has.

## Consumer pipeline

```yaml
# .github/workflows/consumer.yml (sketch)
jobs:
  contract:
    runs-on: ubuntu-latest
    env:
      PACT_BROKER_BASE_URL: ${{ vars.PACT_BROKER_BASE_URL }}
      PACT_BROKER_TOKEN: ${{ secrets.PACT_BROKER_TOKEN }}
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npm run test:pact                     # writes ./pacts/*.json
      - run: >
          npx pact-broker publish ./pacts
          --consumer-app-version ${{ github.sha }}
          --branch ${{ github.head_ref || github.ref_name }}

  deploy:
    needs: contract
    if: github.ref == 'refs/heads/main'
    steps:
      - run: >
          npx pact-broker can-i-deploy --pacticipant web-checkout
          --version ${{ github.sha }} --to-environment production
          --retry-while-unknown 30 --retry-interval 10
      - run: ./deploy.sh production
      - run: >
          npx pact-broker record-deployment --pacticipant web-checkout
          --version ${{ github.sha }} --environment production
```

`--retry-while-unknown` waits for a provider verification triggered by a webhook to finish
instead of failing immediately.

## Provider pipeline

Two triggers:

1. **Provider code changed** (normal push): verify pacts selected by
   `{ mainBranch: true }` and `{ deployedOrReleased: true }`, publish results with the
   provider's SHA and branch.
2. **A pact changed** (broker webhook `contract_requiring_verification_published`):
   the webhook calls the CI API with the pact URL and the provider version to check out.
   Verify only that pact (`pactUrls: [process.env.PACT_URL]`) and publish the result.

Then gate deploys the same way as the consumer:

```bash
pact-broker can-i-deploy --pacticipant orders-api --version "$GIT_SHA" --to-environment production
```

## Selectors cheat sheet

| Selector | Verifies |
|---|---|
| `{ mainBranch: true }` | latest pact from each consumer's main branch |
| `{ deployedOrReleased: true }` | pacts from consumer versions currently in any environment |
| `{ matchingBranch: true }` | consumer branch with the same name as the provider branch (coordinated feature work) |
| `{ branch: "feat-x", consumer: "web-checkout" }` | one specific branch, for debugging |

Pending and WIP pacts:

- `enablePending: true`: failures from pacts the provider has never successfully verified
  are reported but do not fail the build.
- `includeWipPactsSince: "<date>"`: also verifies new consumer branches' pacts as pending,
  so providers see upcoming expectations early.

## Why can-i-deploy says no

| Message pattern | Cause | Fix |
|---|---|---|
| no verification results for the pact | provider never verified this consumer version | trigger provider verification (webhook or manual run) |
| verification failed | provider breaks the expectation | fix provider or negotiate the contract change |
| no version with that number | publish step skipped or used a different version string | publish with the same SHA used in can-i-deploy |
| unknown environment | environment not created or name mismatch | create environment; check spelling |
| passes but production broke | deployments were never recorded | add record-deployment after every deploy, including rollbacks |

## Coordinated breaking change

1. Provider adds the new field or endpoint alongside the old one; deploys.
2. Consumer switches to the new field; its pact drops the old one; deploys.
3. Broker shows no deployed consumer version needs the old field.
4. Provider removes the old field; can-i-deploy confirms; deploys.

Never remove a field in one step because "the consumer team said they stopped using it";
the broker's deployed versions are the evidence.
