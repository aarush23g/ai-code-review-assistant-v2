# Recovery procedure

Use the [isolated rehearsal](OPERATIONS.md) first. It creates fresh disposable services and verifies both backup and restore with no real integrations. Redis is an expendable cache. Preserve SQL, application revision, approved configuration references and separate encrypted secret escrow. For SQLite use the native backup instructions in [deployment](DEPLOYMENT.md).

## Separately authorized PostgreSQL maintenance

Use a trusted local Docker engine, matching PostgreSQL major version and an existing restricted encrypted backup directory outside the checkout. Verify the selected container and database with the operator. Disable ingress, drain active work, stop workers and other writers, record any outstanding jobs, and ensure free space. Inventory and dump require a stable source. The container role needs local dump access. Restore requires database creation on an isolated destination with no workers or outbound connectivity. Never restore an untrusted archive. Do not use these commands on the operating database during testing.

~~~powershell
$source = Read-Host 'Approved source container ID'
$vault = Read-Host 'Existing private backup directory'
& $p -m app.storage.backup backup $source $vault --database reviews --user review
if ($LASTEXITCODE) { throw 'Backup failed' }
$archive = Read-Host 'Fresh archive directory printed above'
$target = Read-Host 'Separate isolated PostgreSQL container ID'
if ($target -eq $source) { throw 'Choose a separate recovery server' }
& $p -m app.storage.backup restore $target $archive --user review
if ($LASTEXITCODE) { throw 'Quarantine the incomplete restore' }
~~~

The tool creates a unique directory, a custom pg_dump archive and SHA-256 metadata. Verify the checksum independently against a protected copy. Restore checks metadata and creates a new restore_ database from template0, then runs pg_restore in a single transaction without restoring privileges or ownership. Check schema version, counts, links, representative reviews, feedback, AI metrics and a disposable write. Recreate grants separately. Quarantine queued work and reconcile uncertain writes with the GitHub record before ever attaching a worker. Failed targets remain for investigation. Never drop or overwrite the source. Cut over only after independent verification and approval. Keep the old instance frozen until reconciliation and rollback testing finish.

Suggested policy subject to approval is daily encrypted copies and a pre-migration copy, restricted off-host storage, seven daily and four weekly generations, monthly restore tests and audited expiration including replicas. Windows requires explicit NTFS ACLs. Mode bits alone are insufficient. Treat archives as private repository data. Logical dumps alone cannot provide point-in-time recovery. No RTO or RPO has been demonstrated.
