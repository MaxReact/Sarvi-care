from aiogram import Router

from . import registration


def setup_routers() -> Router:
    root = Router()
    root.include_router(registration.router)
    return root


__all__ = ["setup_routers"]
