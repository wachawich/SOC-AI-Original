"""
init_db.py — Bootstrap the database with default roles and admin user.
Run once after first `docker compose up`:
    docker compose exec soc-backend python scripts/init_db.py
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from core.database import AsyncSessionLocal, engine, Base
from core.security import hash_password
from core.config import settings
from models.user import User, Role


async def init():
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Seed roles
        for role_name, desc in [
            ("admin",    "Full system access"),
            ("analyst",  "Can analyze and manage own API keys"),
            ("readonly", "Read-only access to own jobs"),
        ]:
            existing = (await db.execute(select(Role).where(Role.name == role_name))).scalar_one_or_none()
            if not existing:
                db.add(Role(name=role_name, description=desc))
                print(f"  [+] Created role: {role_name}")

        await db.commit()

        # Seed default admin
        admin_role = (await db.execute(select(Role).where(Role.name == "admin"))).scalar_one()
        existing_admin = (await db.execute(
            select(User).where(User.username == settings.DEFAULT_ADMIN_USERNAME)
        )).scalar_one_or_none()

        if not existing_admin:
            db.add(User(
                username=settings.DEFAULT_ADMIN_USERNAME,
                email=settings.DEFAULT_ADMIN_EMAIL,
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                role_id=admin_role.id,
            ))
            await db.commit()
            print(f"  [+] Created admin user: {settings.DEFAULT_ADMIN_USERNAME}")
            print(f"      Password: {settings.DEFAULT_ADMIN_PASSWORD}")
            print(f"  [!] Change the default password immediately!")
        else:
            print(f"  [=] Admin user already exists: {settings.DEFAULT_ADMIN_USERNAME}")

    print("\n✅ Database initialized successfully.")


if __name__ == "__main__":
    asyncio.run(init())
