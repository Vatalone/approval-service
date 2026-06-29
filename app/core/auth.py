"""
Auth stub for local development.

The request must contain the following headers:
  X-User-Id:      <user_id>        – the acting user
  X-Workspace-Id: <workspace_id>   – the workspace context
  X-Permissions:  <perm1,perm2>    – comma-separated list of granted permissions

Available permissions:
  approval:read    – read approval requests
  approval:create  – create approval requests
  approval:decide  – approve or reject requests
  approval:cancel  – cancel requests

Example curl headers:
  -H "X-User-Id: usr_1"
  -H "X-Workspace-Id: ws_1"
  -H "X-Permissions: approval:read,approval:create,approval:decide,approval:cancel"
"""

from fastapi import Header, HTTPException, status
from typing import Optional


class AuthContext:
    def __init__(self, user_id: str, workspace_id: str, permissions: set[str]):
        self.user_id = user_id
        self.workspace_id = workspace_id
        self.permissions = permissions

    def require(self, permission: str) -> None:
        if permission not in self.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' required",
            )


async def get_auth_context(
    x_user_id: Optional[str] = Header(None),
    x_workspace_id: Optional[str] = Header(None),
    x_permissions: Optional[str] = Header(None),
) -> AuthContext:
    if not x_user_id or not x_workspace_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-User-Id and X-Workspace-Id headers are required",
        )
    permissions = set()
    if x_permissions:
        permissions = {p.strip() for p in x_permissions.split(",") if p.strip()}
    return AuthContext(
        user_id=x_user_id,
        workspace_id=x_workspace_id,
        permissions=permissions,
    )
