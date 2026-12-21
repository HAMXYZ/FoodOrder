# Publication of the accepted QA work

The repository retains source, tests, synthetic/CSV experiments and acceptance
evidence. Real `.env` files, databases, database backups, credentials, build
caches and virtual environments are excluded.

Before publication, runtime Bearer values and password fields were masked in
three older failure logs from disposable local test databases. Raw originals
are retained privately outside the repository. These changes do not alter test
outcomes, assertions, benchmark values, CSVs, figures or model behavior.

`REDACTIONS.json` records each original and published SHA256 and the number of
removed values. It does not contain credentials. Historical manifest files keep
their original hashes and are not rewritten to conceal the sanitization.
Their strict checks may therefore identify these three diagnostics as changed.
`DOCUMENT_CHANGES.json` separately records the README wording update that makes
clear these are pre-publication acceptance snapshots. It does not approve any
application, algorithm, dependency, dataset or metric changes.

Verify the accepted files with these explicit publication exceptions:

```bash
BE/.venv/bin/python qa/verify_publication.py
```

The `.env.example` files are configuration templates, with no real keys or
passwords. Public fixture passwords in test source are for the isolated local
test harness, not production accounts. The retained Playwright failure ZIPs
contain trace/stack diagnostics; their members were inspected before staging.

Production remains unapproved. Publishing the QA branch does not authorize
merging into `main`, deploying, or changing the production database.
