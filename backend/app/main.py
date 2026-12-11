from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from .config import settings
from .database import engine, Base, SessionLocal
from .models import Admin
from .auth import hash_password
from .routers import auth, teams, players, tournaments, matches, scoring, public, uploads

def _ensure_admin_user():
    db = SessionLocal()
    try:
        email = settings.admin_email.lower().strip()
        password = settings.admin_password
        if not email or not password:
            return
        existing = db.query(Admin).filter(Admin.email == email).first()
        if existing:
            changed = False
            if not existing.is_owner:
                existing.is_owner = True
                changed = True
            # Keep local/dev convenience: ensure configured password works on deploy.
            if settings.admin_password:
                existing.password_hash = hash_password(password)
                changed = True
            if settings.admin_name and existing.name != settings.admin_name:
                existing.name = settings.admin_name
                changed = True
            if changed:
                db.commit()
            return
        admin = Admin(
            name=settings.admin_name,
            email=email,
            password_hash=hash_password(password),
            is_owner=True,
        )
        db.add(admin)
        db.commit()
    finally:
        db.close()


def _init_db():
    # Create tables on startup (simple for this project; migrations can be added later)
    Base.metadata.create_all(bind=engine)
    _ensure_schema_compat()
    _ensure_admin_user()


def _ensure_schema_compat():
    """Lightweight compatibility patch for existing DBs (no migrations).

    Adds columns introduced after the initial schema for both SQLite and
    PostgreSQL installations, so older databases keep working after upgrades.
    """
    from sqlalchemy import inspect

    additions = {
        "deliveries": [
            ("is_free_hit", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("over_mode", "VARCHAR(20) NOT NULL DEFAULT 'normal'"),
            ("over_target", "INTEGER"),
        ],
        "innings": [
            ("is_super_over", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("super_over_round", "INTEGER"),
        ],
        "matches": [
            ("current_over_mode", "VARCHAR(20) NOT NULL DEFAULT 'normal'"),
            ("current_over_target", "INTEGER"),
        ],
    }

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    dialect = engine.dialect.name
    with engine.begin() as conn:
        for table, columns in additions.items():
            if table not in existing_tables:
                continue
            actual = {col["name"] for col in inspector.get_columns(table)}
            for name, ddl in columns:
                if name in actual:
                    continue
                if dialect == "sqlite":
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                else:
                    # PostgreSQL (and most other dialects) support IF NOT EXISTS.
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {name} {ddl}")


app = FastAPI(title=settings.app_name, version="1.0.0")


@app.on_event("startup")
def on_startup():
    _init_db()

cors_kwargs = dict(
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
origins = settings.cors_origins_list
if origins == ["*"]:
    cors_kwargs["allow_origin_regex"] = ".*"
    cors_kwargs["allow_origins"] = []
else:
    cors_kwargs["allow_origins"] = origins
    if settings.cors_origin_regex:
        cors_kwargs["allow_origin_regex"] = settings.cors_origin_regex

app.add_middleware(CORSMiddleware, **cors_kwargs)

app.include_router(auth.router)
app.include_router(teams.router)
app.include_router(players.router)
app.include_router(tournaments.router)
app.include_router(matches.router)
app.include_router(scoring.router)
app.include_router(public.router)
app.include_router(uploads.router)


@app.get("/api/health")
@app.get("/health", include_in_schema=False)
def health():
    return {"ok": True, "app": settings.app_name}


# Serve frontend
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
    app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")
    app.mount("/admin/js", StaticFiles(directory=str(FRONTEND_DIR / "admin" / "js")), name="admin-js")
    app.mount("/vendor", StaticFiles(directory=str(FRONTEND_DIR / "vendor")), name="vendor")
    uploads_dir = FRONTEND_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    missing_image_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="10" fill="#f6f8fb"/>'
        '<circle cx="32" cy="26" r="10" fill="#dbe5ef"/>'
        '<path d="M16 56c0-9 7-15 16-15s16 6 16 15" fill="#dbe5ef"/>'
        "</svg>"
    )

    @app.get("/uploads/{filename}", include_in_schema=False)
    def uploaded_file(filename: str):
        # Serve locally stored uploads, with a friendly placeholder for stale
        # references (e.g. images uploaded on another host) instead of a 404.
        safe_name = Path(filename).name
        file_path = (uploads_dir / safe_name).resolve()
        if file_path.is_file() and file_path.parent == uploads_dir.resolve():
            return FileResponse(str(file_path))
        return Response(
            content=missing_image_svg,
            media_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=300"},
        )

    @app.get("/favicon.ico", include_in_schema=False)
    @app.get("/favicon.svg", include_in_schema=False)
    def favicon():
        return FileResponse(str(FRONTEND_DIR / "favicon.svg"), media_type="image/svg+xml")

    @app.get("/")
    def index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/match.html")
    def match_page():
        return FileResponse(str(FRONTEND_DIR / "match.html"))

    @app.get("/tournament.html")
    def tournament_page():
        return FileResponse(str(FRONTEND_DIR / "tournament.html"))

    @app.get("/admin/login.html")
    def admin_login_page():
        return FileResponse(str(FRONTEND_DIR / "admin" / "login.html"))

    @app.get("/admin/")
    def admin_page():
        return FileResponse(str(FRONTEND_DIR / "admin" / "index.html"))

    @app.get("/admin/index.html")
    def admin_index_page():
        return FileResponse(str(FRONTEND_DIR / "admin" / "index.html"))

@app.get("/api/database-check")
def database_check():
    from sqlalchemy import text
    from .database import engine

    result = {
        "database_type": engine.dialect.name,
        "expected_project": "lhbozhllfjkuccadunyr",
        "configured_project_matches": (
            engine.url.username == "postgres.lhbozhllfjkuccadunyr"
        ),
    }

    with engine.connect() as conn:
        if engine.dialect.name == "postgresql":
            result["database"] = conn.execute(
                text("SELECT current_database()")
            ).scalar()

            result["schema"] = conn.execute(
                text("SELECT current_schema()")
            ).scalar()

            probe_exists = conn.execute(
                text("""
                    SELECT to_regclass(
                        'public.bcl_connection_probe'
                    ) IS NOT NULL
                """)
            ).scalar()

            result["probe_exists"] = probe_exists

            if probe_exists:
                result["probe_marker"] = conn.execute(
                    text("""
                        SELECT marker
                        FROM public.bcl_connection_probe
                        WHERE id = 1
                    """)
                ).scalar()

            for table in ["teams", "matches", "tournaments"]:
                result[table] = conn.execute(
                    text(f"SELECT COUNT(*) FROM public.{table}")
                ).scalar()

    return result