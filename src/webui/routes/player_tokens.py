"""Owner-only routes to issue, list, and revoke per-player access tokens."""

from __future__ import annotations

from aiohttp import web

from src.webui.player_tokens import PLAYER_TOKENS_KEY
from src.webui.routes._common import _require_confirmed_request


def _require_owner(request: web.Request) -> web.Response | None:
    if not request.get("owner_authenticated", False):
        return web.json_response(
            {"ok": False, "error": "Owner authentication required", "error_code": "owner_only"},
            status=403,
        )
    return None


async def api_player_tokens_list(request: web.Request) -> web.Response:
    if denied := _require_owner(request):
        return denied
    store = request.app[PLAYER_TOKENS_KEY]
    return web.json_response({"ok": True, "tokens": store.entries()})


async def api_player_token_issue(request: web.Request) -> web.Response:
    if denied := _require_owner(request):
        return denied
    if denied := _require_confirmed_request(request):
        return denied
    label = ""
    if request.can_read_body:
        try:
            body = await request.json()
            if isinstance(body, dict):
                label = str(body.get("label") or "")
        except (ValueError, TypeError):
            label = ""
    store = request.app[PLAYER_TOKENS_KEY]
    raw_token, entry = store.issue(label=label)
    return web.json_response({"ok": True, "token": raw_token, "entry": entry})


async def api_player_token_revoke(request: web.Request) -> web.Response:
    if denied := _require_owner(request):
        return denied
    if denied := _require_confirmed_request(request):
        return denied
    token_id = request.match_info["token_id"]
    store = request.app[PLAYER_TOKENS_KEY]
    if not store.revoke(token_id):
        return web.json_response(
            {"ok": False, "error": "Player token not found", "error_code": "player_token_not_found"},
            status=404,
        )
    return web.json_response({"ok": True})


async def api_player_tokens_revoke_all(request: web.Request) -> web.Response:
    if denied := _require_owner(request):
        return denied
    if denied := _require_confirmed_request(request):
        return denied
    revoked = request.app[PLAYER_TOKENS_KEY].revoke_all()
    return web.json_response({"ok": True, "revoked": revoked})


def register_player_tokens(app: web.Application) -> None:
    app.router.add_get("/api/player-tokens", api_player_tokens_list)
    app.router.add_post("/api/player-tokens", api_player_token_issue)
    app.router.add_post("/api/player-tokens/revoke-all", api_player_tokens_revoke_all)
    app.router.add_delete("/api/player-tokens/{token_id}", api_player_token_revoke)
