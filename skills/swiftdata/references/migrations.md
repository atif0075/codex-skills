# SwiftData migrations in depth

Read this when a shipped schema changes. The goal: a user on any previously released
version can install the new build and keep every record.

## 1. Freeze each shipped schema as a version

Move model definitions into versioned namespaces. The app's current types become
typealiases to the latest version.

```swift
import SwiftData

enum SchemaV1: VersionedSchema {
    static let versionIdentifier = Schema.Version(1, 0, 0)
    static var models: [any PersistentModel.Type] { [Trip.self] }

    @Model
    final class Trip {
        var name: String
        var start: Date
        init(name: String, start: Date) { self.name = name; self.start = start }
    }
}

enum SchemaV2: VersionedSchema {
    static let versionIdentifier = Schema.Version(2, 0, 0)
    static var models: [any PersistentModel.Type] { [Trip.self] }

    @Model
    final class Trip {
        var name: String
        @Attribute(originalName: "start") var startDate: Date    // rename: lightweight
        var notes: String = ""                                   // added with default: lightweight
        init(name: String, startDate: Date) { self.name = name; self.startDate = startDate }
    }
}

enum SchemaV3: VersionedSchema {
    static let versionIdentifier = Schema.Version(3, 0, 0)
    static var models: [any PersistentModel.Type] { [Trip.self] }

    @Model
    final class Trip {
        #Unique<Trip>([\.name, \.startDate])                      // needs a de-dup first: custom
        var name: String
        var startDate: Date
        var notes: String = ""
        init(name: String, startDate: Date) { self.name = name; self.startDate = startDate }
    }
}

typealias Trip = SchemaV3.Trip
```

Never edit a version that has shipped. Copy it to a new version and change the copy.

## 2. The plan

```swift
enum TripsMigrationPlan: SchemaMigrationPlan {
    static var schemas: [any VersionedSchema.Type] { [SchemaV1.self, SchemaV2.self, SchemaV3.self] }
    static var stages: [MigrationStage] { [v1ToV2, v2ToV3] }

    static let v1ToV2 = MigrationStage.lightweight(fromVersion: SchemaV1.self, toVersion: SchemaV2.self)

    static let v2ToV3 = MigrationStage.custom(
        fromVersion: SchemaV2.self,
        toVersion: SchemaV3.self,
        willMigrate: { context in
            // Runs against the OLD schema: remove duplicates the new #Unique would reject.
            let trips = try context.fetch(FetchDescriptor<SchemaV2.Trip>(
                sortBy: [SortDescriptor(\.name), SortDescriptor(\.startDate)]))
            var seen = Set<String>()
            for trip in trips {
                let key = "\(trip.name)|\(trip.startDate.timeIntervalSince1970)"
                if !seen.insert(key).inserted { context.delete(trip) }
            }
            try context.save()
        },
        didMigrate: nil      // runs against the NEW schema: backfill derived fields here
    )
}
```

Stages run in order from the store's version to the latest, so a V1 user goes through
both stages.

## 3. Which stage type

| Change | Stage |
|---|---|
| Add optional property, or non-optional with a declared default | lightweight |
| Add a new model | lightweight |
| Rename property (`@Attribute(originalName:)`) | lightweight |
| Remove property | lightweight (data is dropped: confirm that is intended) |
| Change a property's type (String -> Int, Date -> String) | custom: add new property, copy in `didMigrate`, drop old in a later version |
| Add uniqueness on existing data | custom: de-duplicate in `willMigrate` |
| Split one model into two, or move a property across a relationship | custom, often two versions |
| Change delete rule | lightweight, but verify behaviour in tests |

Type changes are safest as two releases: V(n) adds the new property and copies values;
V(n+1) removes the old one.

## 4. Testing the upgrade

Create a store with the old schema, close it, then open it with the new plan.

```swift
import Testing
import SwiftData
import Foundation

@Test func upgradesFromV1() throws {
    let url = FileManager.default.temporaryDirectory
        .appending(path: "trips-\(UUID().uuidString).store")

    do {
        let old = try ModelContainer(for: Schema(versionedSchema: SchemaV1.self),
                                     configurations: ModelConfiguration(url: url))
        let ctx = ModelContext(old)
        ctx.insert(SchemaV1.Trip(name: "Lisbon", start: .now))
        ctx.insert(SchemaV1.Trip(name: "Lisbon", start: .now.addingTimeInterval(86_400)))
        try ctx.save()
    }

    let new = try ModelContainer(for: Schema(versionedSchema: SchemaV3.self),
                                 migrationPlan: TripsMigrationPlan.self,
                                 configurations: ModelConfiguration(url: url))
    let trips = try ModelContext(new).fetch(FetchDescriptor<SchemaV3.Trip>())
    #expect(trips.count == 2)
    #expect(trips.allSatisfy { $0.notes.isEmpty })
}
```

Also keep a real store file from each released version under `Tests/Fixtures/` (copy it
out of a simulator's app container after using that build) and open it in a test. A real
store catches things a synthetic one misses, such as data written by older code paths.

## 5. Coming from Core Data

- SwiftData can open an existing Core Data store when the `@Model` classes match the
  entity names and attributes and the container points at the same store URL. Generate
  starting models from the `.xcdatamodeld` with Xcode's "Create SwiftData Code" action
  and diff them carefully.
- Coexistence: Core Data and SwiftData can share one store if both stacks use the same
  URL and persistent history tracking is enabled; keep entity class names distinct
  (for example prefix Core Data classes) to avoid symbol clashes.
- Migrate screen by screen; keep writes in one stack at a time per entity to avoid
  conflicting merges.

## 6. Failure handling in production

- Log the error when `ModelContainer` creation fails and show a recoverable error
  screen. Do not delete and recreate the store automatically.
- If a store is genuinely corrupt, move it aside (rename) instead of deleting, so support
  can recover data, and only after the user agrees.
