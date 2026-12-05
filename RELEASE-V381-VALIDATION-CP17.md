# v0.38.1 Release Validation CP17
Baseline: CP16 (882 files), manifest verified.

## Changes
- Legacy student PATCH rejects reactivation of any non-active student, including records without an academic year or membership. Use reviewed restore or academic lifecycle instead.
- Legacy status changes require admin/admin_unit; changes to class/status require an operational unit. Existing administrative deactivation remains compatible with legacy workflows; reason enforcement and full lifecycle unification remain pending.
- Extended existing restore integration test with denied legacy reactivation (including a student without membership) and TU status change.

## Evidence
Four targeted tests passed (9.81s): restore, archive, acceptance gaps, finance guardian. Guardian regression does not establish cross-unit inactive-unit behavior. No browser or PostgreSQL tests, full regression, or release gate rerun. No claim of production readiness.

## Pending
Inactive-unit guardian policy, worker coverage, dedicated tests for all academic mutation guards, review of old payment proof policy, legacy status lifecycle unification, full regression, UAT and release quality gate.
