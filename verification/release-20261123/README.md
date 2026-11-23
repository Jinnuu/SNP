# SNP UI Preview release evidence — 2026-11-23

- SQLite573 cases:562 pass/11 skip; MariaDB573 cases:570 pass/3 skip;0fail.
- Restored Preview backup and migrated it in an isolated DB before deployment.
- Runtime source/image comparison and existing AI model/data preservation passed.
- Public domain https://snp.jinnuu.site:9browser checkpoints; no business POSTs.
- UI Preview only; existing services and business data preserved.

This folder contains selected final results. Screenshots, downloaded references,
database backups, secrets, experimental logs and transient test resources stay local.
The `source_branch` and HEAD inside preservation evidence describe the deployment
before the subsequent release commit; they are not the release commit ID.
