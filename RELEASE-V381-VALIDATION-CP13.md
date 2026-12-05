# CP13 — Student restore and archive UI

Added scoped restore endpoint requiring inactive status, operational unit, current academic year, matching membership and last inactive history event. Writes enrollment history and restore audit atomically. Workspace adds status filter and archive/restore forms for administrators. Same-day history follows existing last-event rule. Existing legacy PATCH status behavior unchanged; cross-year restore, browser UAT, cross-module enforcement and full regression pending. Two integration tests passed in 5.04s; JS syntax check passed.
