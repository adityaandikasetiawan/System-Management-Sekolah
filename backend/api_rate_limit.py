"""SQLite-backed fixed-window request limits shared by API workers.

Use trusted ASGI client addresses; configure trusted proxies at deployment.
Never use an untrusted X-Forwarded-For header as a rate-limit key.
"""
import hashlib
import os
import sqlite3
import time
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool


def register(app, conn, now, token_hash=None):
    """token_hash: callable(token) -> hex string; defaults to plain SHA-256."""
    if token_hash is None:
        token_hash = lambda t: hashlib.sha256(t.encode()).hexdigest()

    with conn() as c:
        c.execute('CREATE TABLE IF NOT EXISTS api_rate_buckets(bucket TEXT NOT NULL,window INTEGER NOT NULL,used INTEGER NOT NULL,PRIMARY KEY(bucket,window))')
        c.execute('CREATE INDEX IF NOT EXISTS api_rate_window ON api_rate_buckets(window)')
    # Defaults are deliberately configurable, pending load test and school usage profiling.
    public  = int(os.getenv('SMS_PUBLIC_RATE_PER_MINUTE',  '300'))
    account = int(os.getenv('SMS_ACCOUNT_RATE_PER_MINUTE', '600'))
    source  = int(os.getenv('SMS_SOURCE_RATE_PER_MINUTE', '3000'))
    if min(public, account, source) < 1:
        raise ValueError('Rate limits must be positive')

    def consume(ip, token):
        minute = int(time.time() // 60)
        ipkey = hashlib.sha256(ip.encode()).hexdigest()
        with conn() as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('DELETE FROM api_rate_buckets WHERE window<?', (minute - 1,))
            uid = None
            if token:
                row = c.execute(
                    'SELECT s.user_id FROM sessions s JOIN users u ON u.id=s.user_id '
                    'WHERE s.token_hash=? AND s.expires>? AND u.active=1',
                    (token_hash(token), now())
                ).fetchone()
                if row:
                    uid = row[0]
            keys = [
                ('source:' + ipkey, source),
                ('account:' + str(uid), account) if uid is not None else ('public:' + ipkey, public),
            ]
            allowed = True
            for key, limit in keys:
                row = c.execute('SELECT used FROM api_rate_buckets WHERE bucket=? AND window=?', (key, minute)).fetchone()
                if row and row[0] >= limit:
                    allowed = False
            if allowed:
                for key, _ in keys:
                    c.execute(
                        'INSERT INTO api_rate_buckets VALUES(?,?,1) '
                        'ON CONFLICT(bucket,window) DO UPDATE SET used=used+1',
                        (key, minute)
                    )
            return allowed, max(1, 60 - int(time.time() % 60))

    @app.middleware('http')
    async def limit_api(request, call_next):
        if request.url.path.startswith('/site/') or request.url.path == '/health' or request.method == 'OPTIONS':
            return await call_next(request)
        authorization = request.headers.get('authorization', '')
        scheme, _, value = authorization.partition(' ')
        token = value.strip() if scheme.lower() == 'bearer' else (request.cookies.get('sms_session', '') if not authorization else '')
        ip = request.client.host if request.client else 'unknown'
        try:
            allowed, retry = await run_in_threadpool(consume, ip, token)
        except sqlite3.Error:
            return JSONResponse({'detail': 'Rate limit service unavailable'}, status_code=503)
        if not allowed:
            return JSONResponse(
                {'detail': 'Too many requests'},
                status_code=429,
                headers={'Retry-After': str(retry), 'Cache-Control': 'no-store'}
            )
        return await call_next(request)
