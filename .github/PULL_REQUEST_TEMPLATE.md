## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] New rules come with tests (should-match and should-not-match sentences)
- [ ] If outputs changed: regenerated `examples/output/` (`cd examples && receipts prd-smart-reminders.md -e research --rewrite-suggestions --out-dir output -q`)
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
