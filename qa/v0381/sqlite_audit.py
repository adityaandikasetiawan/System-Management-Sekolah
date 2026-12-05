import argparse, json, sqlite3
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="Read-only SQLite structural integrity checks")
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    path = args.database.resolve(strict=True)
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        integrity = [r[0] for r in db.execute("PRAGMA integrity_check")]
        violations = list(db.execute("PRAGMA foreign_key_check"))
    result = {"integrity": integrity, "foreign_key_violation_count": len(violations), "passed": integrity == ["ok"] and not violations}
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
