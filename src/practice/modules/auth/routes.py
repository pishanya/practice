from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from practice.modules.auth.dependencies import (
    Service,
    attempt_name,
    cookie_name,
    require_origin,
    secure,
)
from practice.modules.auth.exceptions import InvalidLogin, InvalidLogout

router = APIRouter(prefix="/auth")
logout_cookie = ("__Host-" if secure else "") + "practice_logout"
headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
cookie_options = {"httponly": True, "secure": secure, "samesite": "lax", "path": "/"}


@router.get("/login")
async def login(service: Service) -> RedirectResponse:
    url, browser = await service.begin()
    response = RedirectResponse(url, status_code=303, headers=headers)
    response.set_cookie(attempt_name, browser, max_age=300, **cookie_options)
    return response


@router.get("/callback")
async def callback(request: Request, service: Service) -> RedirectResponse:
    query = request.query_params
    if len(query.getlist("state")) != 1 or len(query.getlist("code")) > 1:
        raise InvalidLogin
    cookie = await service.finish(
        query["state"],
        request.cookies.get(attempt_name, ""),
        None if "error" in query else query.get("code"),
        request.cookies.get(cookie_name),
    )
    response = RedirectResponse("/users/user", status_code=303, headers=headers)
    response.delete_cookie(attempt_name, **cookie_options)
    response.set_cookie(cookie_name, cookie, **cookie_options)
    return response


@router.post("/logout", dependencies=[Depends(require_origin)])
async def logout(request: Request, service: Service) -> RedirectResponse:
    cookie = request.cookies.get(cookie_name)
    url, pending = await service.logout(cookie)
    response = RedirectResponse(url, status_code=303, headers=headers)
    response.delete_cookie(cookie_name, **cookie_options)
    response.delete_cookie(attempt_name, **cookie_options)
    if pending:
        response.set_cookie(logout_cookie, cookie, max_age=300, **cookie_options)
    return response


@router.get("/logout/callback")
async def logout_complete(request: Request, service: Service) -> HTMLResponse:
    states = request.query_params.getlist("state")
    if len(states) != 1:
        raise InvalidLogout
    await service.finish_logout(request.cookies.get(logout_cookie), states[0])
    response = HTMLResponse("Вы вышли из приложения.", headers=headers)
    response.delete_cookie(logout_cookie, **cookie_options)
    return response


@router.post("/backchannel-logout")
async def backchannel_logout(request: Request, service: Service) -> Response:
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/x-www-form-urlencoded"
    ):
        raise InvalidLogout
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 32768:
            raise InvalidLogout
        body.extend(chunk)
    try:
        form = parse_qs(body.decode("ascii"), keep_blank_values=True, max_num_fields=16)
    except ValueError:
        raise InvalidLogout from None
    tokens = form.get("logout_token", [])
    if len(tokens) != 1 or not tokens[0]:
        raise InvalidLogout
    await service.backchannel_logout(tokens[0])
    return Response(status_code=200, headers=headers | {"Pragma": "no-cache"})
