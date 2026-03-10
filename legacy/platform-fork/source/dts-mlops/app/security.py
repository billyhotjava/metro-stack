from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, Request, status

from .config import Settings


@dataclass(frozen=True)
class UserContext:
    username: str
    display_name: str | None
    user_id: str | None
    roles: list[str]
    permissions: list[str]


DEFAULT_ROLE_ALLOWLIST = {"ROLE_ADMIN", "ROLE_SYS_ADMIN", "ROLE_OP_ADMIN", "ROLE_PLATFORM_ADMIN"}



def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item and item.strip()]



def resolve_user_context(request: Request) -> UserContext:
    username = (request.headers.get("X-DTS-User") or "").strip()
    return UserContext(
        username=username,
        display_name=(request.headers.get("X-DTS-Display-Name") or "").strip() or None,
        user_id=(request.headers.get("X-DTS-User-Id") or "").strip() or None,
        roles=_split_csv(request.headers.get("X-DTS-Roles")),
        permissions=_split_csv(request.headers.get("X-DTS-Permissions")),
    )



def require_user(request: Request, settings: Settings) -> UserContext:
    ctx = resolve_user_context(request)
    if settings.require_trusted_headers and not ctx.username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing trusted platform user headers")

    if not ctx.username:
        # Local debug fallback when trusted header mode is disabled.
        return UserContext(
            username="local-debug",
            display_name="local-debug",
            user_id=None,
            roles=["ROLE_OP_ADMIN"],
            permissions=["mlops.metro.ops"],
        )
    return ctx


def _has_any_permission(ctx: UserContext, required_permissions: list[str]) -> bool:
    if not required_permissions:
        return True
    if "*" in ctx.permissions:
        return True
    required_set = {item.strip() for item in required_permissions if item and item.strip()}
    if not required_set:
        return True
    user_set = {item.strip() for item in ctx.permissions if item and item.strip()}
    return bool(user_set.intersection(required_set))


def _has_allowed_role(ctx: UserContext) -> bool:
    return any(role in DEFAULT_ROLE_ALLOWLIST for role in ctx.roles)


def require_read_access(ctx: UserContext, settings: Settings) -> UserContext:
    if _has_any_permission(ctx, settings.read_permissions) or _has_allowed_role(ctx):
        return ctx
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"missing read permissions, requires one of: {','.join(settings.read_permissions)}",
    )


def require_execute_access(ctx: UserContext, settings: Settings) -> UserContext:
    if _has_any_permission(ctx, settings.execute_permissions) or _has_allowed_role(ctx):
        return ctx
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"missing execute permissions, requires one of: {','.join(settings.execute_permissions)}",
    )


def require_cancel_access(ctx: UserContext, settings: Settings) -> UserContext:
    if _has_any_permission(ctx, settings.cancel_permissions) or _has_allowed_role(ctx):
        return ctx
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"missing cancel permissions, requires one of: {','.join(settings.cancel_permissions)}",
    )
