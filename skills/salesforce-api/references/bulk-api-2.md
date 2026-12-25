# Bulk API 2.0 walkthrough

Read before writing a Bulk ingest or query job. All paths are relative to
`{instance_url}/services/data/vXX.X`. Send `Authorization: Bearer <token>`.

## Ingest job (insert, update, upsert, delete, hardDelete)

### 1. Create the job

```http
POST /jobs/ingest
Content-Type: application/json

{
  "object": "Contact",
  "operation": "upsert",
  "externalIdFieldName": "ERP_Id__c",
  "contentType": "CSV",
  "lineEnding": "LF",
  "columnDelimiter": "COMMA"
}
```

Response gives `id` and `contentUrl` (`services/data/vXX.X/jobs/ingest/<id>/batches`).

### 2. Upload CSV data

```http
PUT /jobs/ingest/<id>/batches
Content-Type: text/csv

ERP_Id__c,FirstName,LastName,Email,Account.ERP_Id__c
C-1001,Ada,Lovelace,ada@example.com,ACME-001
```

- One upload per job; the limit is 150 MB measured after Salesforce's internal base64
  encoding, so keep raw CSV under about 100 MB and split bigger files into several jobs.
- Header row uses field API names. Relationship by external ID: `Account.ERP_Id__c`
  (or `Parent.ExtId__c` for the relationship name).
- `lineEnding` must match the file (`CRLF` for files written on Windows or by Excel).
- Blank cell means "leave unchanged" on update; to set null, write `#N/A`.
- Dates `2026-10-28`; datetimes `2026-10-28T09:30:00Z`; booleans `true`/`false`.
- UTF-8 without BOM is safest.

### 3. Close the job

```http
PATCH /jobs/ingest/<id>
Content-Type: application/json

{"state": "UploadComplete"}
```

To cancel before processing: `{"state": "Aborted"}`.

### 4. Poll

```http
GET /jobs/ingest/<id>
```

States: `Open` -> `UploadComplete` -> `InProgress` -> `JobComplete` | `Failed` | `Aborted`.
Poll with backoff (5 s, then 10 s, up to 60 s). Fields worth logging: `numberRecordsProcessed`,
`numberRecordsFailed`, `errorMessage`, `totalProcessingTime`.

### 5. Results

```http
GET /jobs/ingest/<id>/successfulResults/     # sf__Id, sf__Created + original columns
GET /jobs/ingest/<id>/failedResults/         # sf__Id, sf__Error + original columns
GET /jobs/ingest/<id>/unprocessedrecords/    # rows never attempted (job aborted or failed)
```

Save all three next to the input file. Re-submit only failed rows after fixing the cause;
upserts make the retry safe.

## Query job

```http
POST /jobs/query
Content-Type: application/json

{"operation": "query", "query": "SELECT Id, Email, SystemModstamp FROM Contact WHERE SystemModstamp >= 2026-10-01T00:00:00Z"}
```

Use `"operation": "queryAll"` to include deleted and archived records. Poll
`GET /jobs/query/<id>` until `JobComplete`, then page results:

```http
GET /jobs/query/<id>/results?maxRecords=50000
GET /jobs/query/<id>/results?locator=<Sforce-Locator>&maxRecords=50000
```

Keep requesting while the `Sforce-Locator` response header is not the string `null`. The
`Sforce-NumberOfRecords` header gives the count in each chunk.

Bulk query does not support `OFFSET`, `GROUP BY ... ROLLUP`, or aggregate functions with some
subquery shapes; for those use REST SOQL.

## Python sketch

```python
import csv, io, time, requests

def bulk_upsert(base, token, obj, ext_field, rows):
    h = {"Authorization": f"Bearer {token}"}
    job = requests.post(f"{base}/jobs/ingest", headers=h, json={
        "object": obj, "operation": "upsert", "externalIdFieldName": ext_field,
        "contentType": "CSV", "lineEnding": "LF"}, timeout=60).json()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader(); w.writerows(rows)
    requests.put(f"{base}/jobs/ingest/{job['id']}/batches", data=buf.getvalue().encode(),
                 headers={**h, "Content-Type": "text/csv"}, timeout=300).raise_for_status()
    requests.patch(f"{base}/jobs/ingest/{job['id']}", headers=h,
                   json={"state": "UploadComplete"}, timeout=60).raise_for_status()
    delay = 5
    while True:
        st = requests.get(f"{base}/jobs/ingest/{job['id']}", headers=h, timeout=60).json()
        if st["state"] in ("JobComplete", "Failed", "Aborted"):
            return st
        time.sleep(delay); delay = min(delay * 2, 60)
```

## Locking and throughput

- Sort rows by parent ID (e.g. AccountId) so parallel chunks do not contend for the same
  parent lock (`UNABLE_TO_LOCK_ROW`).
- Disable or bypass heavy automation only with the admin's agreement, typically via a custom
  setting the triggers respect, never by deactivating flows in production unannounced.
- Daily Bulk limits: records processed and jobs per rolling 24 hours appear in `/limits`
  (`DailyBulkV2QueryJobs`, `DailyBulkV2QueryFileStorageMB`, and ingest batch allocations).
