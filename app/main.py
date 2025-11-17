from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import RedirectResponse

from app.config import get_settings
from routers import webhook, admin
from app.db import init_db
from fastapi.staticfiles import StaticFiles
from app.auth import router as auth_router

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from jose import jwt, JWTError
from app.config import get_settings
from app.db import SessionLocal
from app import models
from fastapi.staticfiles import StaticFiles
from app.auth import router as auth_router  # make sure this import exists

settings = get_settings()



PUBLIC_PREFIXES = (
    "/admin/auth",               # login/register-super API (public)
    "/webhook",                  # webhook endpoints
    "/openapi.json", "/docs", "/redoc", "/favicon.ico",
)

# frontend-ga oid PUBLIC path'lar (login va statik fayllar)
FRONTEND_PUBLIC = (
    "/admin-ui/login.html",
    "/admin-ui/",                # allow dir root (StaticFiles may redirect)
    "/admin-ui/static",          # agar siz statik katalog ishlatsangiz
    "/admin-ui/assets",          # umumiy nomlar (moslashtiring)
)

STATIC_EXT = (".js", ".css", ".png", ".jpg", ".jpeg", ".svg", ".ico", ".map", ".woff2", ".woff", ".ttf")



def create_app():
    app = FastAPI(title="IG Comment Auto-Reply (MVP)")

    settings = get_settings()
    origins = [o.strip() for o in (settings.ALLOWED_ORIGINS or "*").split(",")]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(webhook.router)
    app.include_router(admin.router)
    return app

app = create_app()



@app.on_event("startup")
def _startup():
    init_db()



@app.middleware("http")
async def admin_auth_middleware(request: Request, call_next):
    path = request.url.path or ""

    # 1) Umumiy public endpointlarni ochib qo'yamiz
    for p in PUBLIC_PREFIXES:
        if path.startswith(p):
            return await call_next(request)

    # 2) Frontend login va static fayllarini ham public qiling
    for p in FRONTEND_PUBLIC:
        if path.startswith(p):
            return await call_next(request)

    # 2b) yoki agar fayl extension statik bo'lsa (js/css/image) - ruxsat
    if any(path.lower().endswith(ext) for ext in STATIC_EXT):
        return await call_next(request)

    # 3) Endi admin sahifalari (API va SPA)ni himoyalaymiz
    if path.startswith("/admin") or path.startswith("/admin-ui"):
        # X-API-Key fallback (dev)
        x_api_key = request.headers.get("x-api-key")
        if x_api_key and x_api_key == settings.ADMIN_API_KEY:
            return await call_next(request)

        # Authorization: Bearer <token>
        auth = request.headers.get("authorization", "")
        if auth and auth.lower().startswith("bearer "):
            token = auth.split(None, 1)[1]
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
                sub = payload.get("sub")
                if not sub:
                    return JSONResponse({"detail": "Invalid token (no sub)"}, status_code=401)
                # verify admin user exists
                db = SessionLocal()
                try:
                    user = db.query(models.AdminUser).filter(models.AdminUser.id == int(sub), models.AdminUser.is_active==True).first()
                    if not user:
                        return JSONResponse({"detail": "Admin user not found"}, status_code=401)
                finally:
                    db.close()
                return await call_next(request)
            except JWTError:
                return JSONResponse({"detail": "Invalid token"}, status_code=401)

        # Agar brauzer HTML so‘rov yuborgan bo‘lsa — login sahifasiga yo‘naltiramiz
        accept = request.headers.get("accept", "")
        if "text/html" in accept:
            # redirect the browser to the public login page (bu login sahifasi PUBLIC bo'lishi kerak)
            return RedirectResponse(url="/admin-ui/login.html", status_code=302)
        # API chaqiruvlar uchun JSON 401 qaytaramiz
        return JSONResponse({"detail": "Not authenticated"}, status_code=401)

    # 4) Boshqa yo‘nalishlar — ruxsat
    return await call_next(request)


@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/admin-ui/login.html")

app.mount("/admin-ui", StaticFiles(directory="frontend", html=True), name="frontend")
app.include_router(auth_router)
