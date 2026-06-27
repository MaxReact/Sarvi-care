from aiogram import Router

from . import orders, passports, posts, registration


def setup_routers() -> Router:
    root = Router()
    # Admin routers first (command-scoped, admin-filtered),
    # then customer registration (catch-all FSM).
    root.include_router(orders.router)
    root.include_router(passports.router)
    root.include_router(posts.router)
    root.include_router(registration.router)
    return root


__all__ = ["setup_routers"]
