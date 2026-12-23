import logging
import os
import secrets
from typing import Optional

import aiosqlite
import uvicorn
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_ipaddr

load_dotenv()

# ==================== КОНФИГ ====================
DB_PATH = "bin_database.db"
DB_URI = f"file:{DB_PATH}?mode=ro"

API_KEY = os.getenv("API_KEY", "")
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
DOCS_ON = os.getenv("DOCS_ON", "false").lower() == "true"
RATE_LIMIT = os.getenv("RATE_LIMIT", "60/minute")

if not API_KEY:
    raise RuntimeError("API_KEY не задан. Добавьте API_KEY=... в .env")

# ==================== ЛОГИРОВАНИЕ ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("bin_api")

# ==================== RATE LIMITER ====================
limiter = Limiter(key_func=get_ipaddr, default_limits=[RATE_LIMIT])

# ==================== APP ====================
app = FastAPI(
    title="BIN Lookup API",
    description="API для поиска информации о банковских картах по BIN",
    version="3.0.0",
    docs_url="/docs" if DOCS_ON else None,
    redoc_url="/redoc" if DOCS_ON else None,
    openapi_url="/openapi.json" if DOCS_ON else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# ==================== MIDDLEWARE: ЗАГОЛОВКИ БЕЗОПАСНОСТИ ====================
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
    # Strict-Transport-Security — раскомментируйте, если API работает за HTTPS
    # response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# ==================== ГЛОБАЛЬНЫЙ ОБРАБОТЧИК ИСКЛЮЧЕНИЙ ====================
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method, request.url.path, exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    logger.warning("Rate limit hit from %s", get_ipaddr(request))
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Too many requests. Please try again later.",
            "limit": RATE_LIMIT,
        },
    )


# ==================== АУТЕНТИФИКАЦИЯ ====================
async def verify_api_key(x_api_key: str = Header(..., alias="X-API-Key")):
    if not secrets.compare_digest(x_api_key, API_KEY):
        logger.warning("Invalid API key attempt")
        raise HTTPException(status_code=401, detail="Invalid API key")


# ==================== HEALTH (публичный, без ключа) ====================
@app.get("/health", tags=["system"])
@limiter.limit("120/minute")
async def health(request: Request):
    return {"status": "ok"}


# ==================== BIN LOOKUP ====================
@app.get("/bin/{card_prefix}", tags=["bin"], dependencies=[Depends(verify_api_key)])
async def get_bin(
    request: Request,
    card_prefix: str = Path(..., min_length=4, max_length=8),
):
    card_prefix = card_prefix.strip()
    if not card_prefix.isdigit():
        raise HTTPException(status_code=400, detail="Должно содержать только цифры")

    q = card_prefix[:8]

    async with aiosqlite.connect(DB_URI, uri=True) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT * FROM bins
            WHERE bin IN (?, ?, ?, ?, ?)
            ORDER BY length(bin) DESC
            LIMIT 1
            """,
            (q[:8], q[:7], q[:6], q[:5], q[:4]),
        ) as cur:
            row = await cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="BIN не найден в базе")

    return {
        "bin": row["bin"],
        "brand": row["brand"],
        "type": row["type"],
        "category": row["category"],
        "issuer": row["issuer"],
        "issuer_phone": row["issuer_phone"],
        "issuer_url": row["issuer_url"],
        "alpha_2": row["alpha_2"],
        "alpha_3": row["alpha_3"],
        "country": row["country"],
        "source": row["source"],
    }


# ==================== COUNTRY STATS ====================
@app.get("/country/{country}", tags=["stats"], dependencies=[Depends(verify_api_key)])
async def count_by_country(
    request: Request,
    country: str = Path(..., min_length=2, max_length=100),
):
    async with aiosqlite.connect(DB_URI, uri=True) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM bins WHERE UPPER(country) = UPPER(?)",
            (country.strip(),),
        ) as cur:
            count = (await cur.fetchone())[0]

    if count == 0:
        raise HTTPException(
            status_code=404,
            detail=f"Страна '{country}' не найдена в базе",
        )

    return {"country": country.upper(), "count": count}


@app.get("/countries", tags=["stats"], dependencies=[Depends(verify_api_key)])
async def top_countries(
    request: Request,
    limit: int = Query(20, ge=1, le=500),
):
    async with aiosqlite.connect(DB_URI, uri=True) as db:
        async with db.execute(
            """
            SELECT country, COUNT(*) AS cnt
            FROM bins
            WHERE country IS NOT NULL AND country != ''
            GROUP BY country
            ORDER BY cnt DESC
            LIMIT ?
            """,
            (limit,),
        ) as cur:
            rows = await cur.fetchall()

    return {
        "returned": len(rows),
        "countries": [{"country": r[0], "count": r[1]} for r in rows],
    }


# ==================== FLEXIBLE COUNT ====================
@app.get("/count", tags=["stats"], dependencies=[Depends(verify_api_key)])
async def count_bins(
    request: Request,
    country: Optional[str] = Query(None, max_length=100),
    brand: Optional[str] = Query(None, max_length=50),
    type: Optional[str] = Query(None, max_length=20),
    category: Optional[str] = Query(None, max_length=50),
    issuer: Optional[str] = Query(None, max_length=200),
):
    where = []
    params: list = []

    if country:
        where.append("UPPER(country) = UPPER(?)")
        params.append(country.strip())
    if brand:
        where.append("UPPER(brand) = UPPER(?)")
        params.append(brand.strip())
    if type:
        where.append("UPPER(type) = UPPER(?)")
        params.append(type.strip())
    if category:
        where.append("UPPER(category) = UPPER(?)")
        params.append(category.strip())
    if issuer:
        where.append("UPPER(issuer) LIKE UPPER(?)")
        params.append(f"%{issuer.strip()}%")

    sql = "SELECT COUNT(*) FROM bins"
    if where:
        sql += " WHERE " + " AND ".join(where)

    async with aiosqlite.connect(DB_URI, uri=True) as db:
        async with db.execute(sql, params) as cur:
            count = (await cur.fetchone())[0]

    return {
        "filters": {
            "country": country, "brand": brand, "type": type,
            "category": category, "issuer": issuer,
        },
        "count": count,
    }


# ==================== SEARCH ====================
@app.get("/search", tags=["bin"], dependencies=[Depends(verify_api_key)])
async def search_bins(
    request: Request,
    country: Optional[str] = Query(None, max_length=100),
    brand: Optional[str] = Query(None, max_length=50),
    type: Optional[str] = Query(None, max_length=20),
    limit: int = Query(20, ge=1, le=200),
):
    where = []
    params: list = []

    if country:
        where.append("UPPER(country) = UPPER(?)")
        params.append(country.strip())
    if brand:
        where.append("UPPER(brand) = UPPER(?)")
        params.append(brand.strip())
    if type:
        where.append("UPPER(type) = UPPER(?)")
        params.append(type.strip())

    sql = "SELECT bin, brand, type, category, issuer, country FROM bins"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " LIMIT ?"
    params.append(limit)

    async with aiosqlite.connect(DB_URI, uri=True) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(sql, params) as cur:
            rows = await cur.fetchall()

    return {
        "returned": len(rows),
        "items": [dict(r) for r in rows],
    }


# ==================== ЗАПУСК ====================
if __name__ == "__main__":
    logger.info(
        "Starting API on %s:%d  |  docs=%s  |  rate_limit=%s",
        API_HOST, API_PORT, DOCS_ON, RATE_LIMIT,
    )
    uvicorn.run(
        app,
        host=API_HOST,
        port=API_PORT,
        server_header=False,       # скрыть Server: uvicorn
        proxy_headers=True,        # учитывать X-Forwarded-For за reverse proxy
        log_level="info",
    )