---
name: laravel-apps
description: Builds Laravel 12 applications with the slim skeleton - bootstrap/app.php routing, middleware and exception config, Eloquent models with casts and strict mode, form requests, policies via Gate::authorize, API resources, queued jobs with retries and uniqueness, Horizon or database queues, scheduling in routes/console.php, Livewire 3 component basics, and Pest or PHPUnit feature tests. Use when adding a Laravel feature, model or endpoint, setting up queues or the scheduler, writing Livewire components, or upgrading from Laravel 10 or 11.
license: MIT
---

# Laravel 12 applications

Done well means: input is validated in form requests, authorization goes through
policies, Eloquent never lazy-loads silently, slow work is queued after the transaction
commits, configuration reads `env()` only inside `config/*.php`, and feature tests cover
each route's allowed, forbidden and invalid cases.

## Inspect first

- Read `AGENTS.md`, `composer.json` (Laravel version, Livewire, Sanctum, Horizon, Pest),
  `bootstrap/app.php` (routing, middleware, exceptions), and `.env.example`.
- `php artisan about` for versions, drivers (queue, cache, session) and cached config.
- `php artisan route:list --path=api` to see existing endpoints and middleware.
- Apps upgraded from Laravel 10 may still have `app/Http/Kernel.php` and
  `app/Console/Kernel.php`; that structure keeps working. Follow what the app uses.

## Skeleton orientation (Laravel 11+)

| Concern | Where |
|---|---|
| Route files, health route | `bootstrap/app.php` `->withRouting(web:, api:, commands:, health: '/up')` |
| Global / group middleware, aliases | `bootstrap/app.php` `->withMiddleware(fn (Middleware $m) => ...)` |
| Exception reporting and rendering | `bootstrap/app.php` `->withExceptions(...)` |
| Scheduled tasks | `routes/console.php` with `Schedule::command(...)` |
| API routes | not present by default; `php artisan install:api` adds `routes/api.php` and Sanctum |

## Make the pieces

```bash
php artisan make:model Order -mfs --policy     # model, migration, factory, seeder, policy
php artisan make:controller OrderController --api --model=Order
php artisan make:request StoreOrderRequest
php artisan make:resource OrderResource
php artisan make:job SyncOrderToErp
```

## Models

```php
class Order extends Model
{
    use HasFactory;

    protected $fillable = ['shipping_address', 'notes'];   // never user_id, status, totals

    protected function casts(): array
    {
        return [
            'status' => OrderStatus::class,     // backed enum
            'total_cents' => 'integer',
            'paid_at' => 'immutable_datetime',
            'meta' => 'array',
        ];
    }

    public function customer(): BelongsTo { return $this->belongsTo(User::class, 'user_id'); }
    public function items(): HasMany { return $this->hasMany(OrderItem::class); }
}
```

```php
// AppServiceProvider::boot()
Model::shouldBeStrict(! $this->app->isProduction());   // lazy loading, silently discarded attributes, missing attributes all throw
```

- `$fillable` lists only fields users may set. Assign ownership and state explicitly:
  `$request->user()->orders()->create($request->validated())`.
- Migrations: `foreignId('user_id')->constrained()->cascadeOnDelete()`, `unique()` and
  indexes for every lookup column. Read `php artisan migrate --pretend` output for risky
  changes.
- Eager load with `with()`, count with `withCount()`, iterate large sets with
  `chunkById()` or `lazyById()`.

## Controllers, validation, authorization

```php
class StoreOrderRequest extends FormRequest
{
    public function authorize(): bool { return true; }   // policy check happens in the controller
    public function rules(): array
    {
        return [
            'shipping_address' => ['required', 'string', 'max:500'],
            'items' => ['required', 'array', 'min:1', 'max:50'],
            'items.*.sku' => ['required', 'string', 'exists:products,sku'],
            'items.*.qty' => ['required', 'integer', 'between:1,100'],
        ];
    }
}

class OrderController extends Controller
{
    public function index(Request $request)
    {
        return OrderResource::collection(
            $request->user()->orders()->with('items')->latest()->cursorPaginate(50)
        );
    }

    public function store(StoreOrderRequest $request, PlaceOrder $placeOrder)
    {
        Gate::authorize('create', Order::class);
        $order = $placeOrder($request->user(), $request->validated());
        return (new OrderResource($order->load('items')))->response()->setStatusCode(201);
    }

    public function show(Order $order)
    {
        Gate::authorize('view', $order);
        return new OrderResource($order->load('items'));
    }
}
```

- The Laravel 11+ base `Controller` no longer uses `AuthorizesRequests`, so
  `$this->authorize()` is undefined unless the app adds the trait. Use
  `Gate::authorize()` or the `can:` middleware.
- Route model binding (`Order $order`) does not check ownership. Either authorize with a
  policy, or scope bindings (`->scopeBindings()` for nested routes).
- Put multi-step writes in an action/service class inside `DB::transaction()`.
- API Resources control the response shape; never return models directly from APIs
  (hidden attributes help, but resources make the contract explicit).

## Queues

```php
class SyncOrderToErp implements ShouldQueue, ShouldBeUnique
{
    use Queueable;

    public int $tries = 5;
    public int $timeout = 30;

    public function __construct(public Order $order) {}
    public function uniqueId(): string { return (string) $this->order->id; }
    public function backoff(): array { return [10, 60, 300]; }

    public function handle(ErpClient $erp): void
    {
        $erp->upsertOrder($this->order);    // idempotent: safe to run twice
    }

    public function failed(Throwable $e): void
    {
        report($e);
    }
}

SyncOrderToErp::dispatch($order)->afterCommit();
```

- Default queue connection is `database` in new apps; use Redis + Horizon at higher
  volume. `php artisan queue:work --tries=3 --max-time=3600` under a process supervisor.
- After each deploy run `php artisan queue:restart` (or `horizon:terminate`) or workers
  keep old code in memory.
- Models passed to jobs are re-fetched by id when the job runs; a deleted model throws
  `ModelNotFoundException` unless `$deleteWhenMissingModels = true`.
- Worker `--timeout` must be shorter than the connection's `retry_after`, or jobs run twice.

## Scheduling

```php
// routes/console.php
Schedule::command('orders:expire-stale')->hourly()->withoutOverlapping()->onOneServer();
Schedule::job(new PruneOldExports)->dailyAt('03:00');
```

Cron runs `php artisan schedule:run` every minute. `onOneServer()` needs a shared cache
(Redis, database) across servers.

## Livewire basics

```php
class OrderNotes extends Component
{
    #[Locked] public int $orderId;
    #[Validate('required|string|max:2000')] public string $notes = '';

    public function save(): void
    {
        $order = Order::findOrFail($this->orderId);
        Gate::authorize('update', $order);
        $this->validate();
        $order->update(['notes' => $this->notes]);
        $this->dispatch('notes-saved');
    }

    public function render() { return view('livewire.order-notes'); }
}
```

- Public properties round-trip through the browser and can be tampered with. Mark ids
  `#[Locked]` and authorize inside every action, not only in `mount()`.
- `wire:model` syncs on the next action by default; use `wire:model.live` only when you
  need per-keystroke updates (it costs a request each time).

## Configuration

- Call `env()` only in `config/*.php`. After `php artisan config:cache` in production,
  `env()` elsewhere returns `null`.
- Production deploy steps: `composer install --no-dev --optimize-autoloader`,
  `php artisan migrate --force`, `php artisan optimize`, `queue:restart`. Running
  `migrate --force` against production needs the user's explicit go-ahead.

## Testing (Pest shown)

```php
it('forbids viewing another user\'s order', function () {
    $order = Order::factory()->create();
    $this->actingAs(User::factory()->create())
        ->getJson("/api/orders/{$order->id}")
        ->assertForbidden();
});

it('queues the ERP sync after placing an order', function () {
    Queue::fake();
    $this->actingAs($user = User::factory()->create())
        ->postJson('/api/orders', validOrderPayload())
        ->assertCreated();
    Queue::assertPushed(SyncOrderToErp::class);
});
```

Use `RefreshDatabase` (or `LazilyRefreshDatabase`), `Http::fake()` for outbound calls,
`Mail::fake()`, `Queue::fake()`, and `Livewire::test(OrderNotes::class)` for components.

## Verification

```bash
php artisan test            # or vendor/bin/pest
vendor/bin/pint --test      # if Pint is configured
vendor/bin/phpstan analyse  # if Larastan is configured
php artisan route:list --path=orders
```

## Output template

```markdown
## Laravel change: <summary>
- Routes: <method uri -> controller@action, middleware>
- Models/migrations: <tables, casts, constraints>
- Validation/authorization: <form requests, policy abilities>
- Jobs/schedule: <job, tries, backoff, uniqueness>
- Tests: <cases>
```
