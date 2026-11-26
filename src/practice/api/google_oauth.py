from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Response

from practice.config import config

router = APIRouter()

@router.get('/google/connect')
async def google_conntect():
    oauth = config.google_oauth
    scope = 'https://www.googleapis.com/auth/calendar.events.readonly'
    query = urlencode({
        "client_id": oauth.client_id,
        "response_type": "code",
        "redirect_uri": oauth.redirect_uri,
        "scope": scope,
        "access_type": "offline",
        "prompt": "consent",
    })
    redirect_url = f"https://accounts.google.com/o/oauth2/v2/auth?{query}"
    return Response(
        content=None,
        status_code=302,
        headers={"Location": redirect_url}
    )

@router.get('/google/callback')
async def google_callback(code: str):
    oauth = config.google_oauth
    client_secret = oauth.client_secret
    async with httpx.AsyncClient() as client:
        response = await client.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code, # обмениваем одноразовый код браузера клиента на google access token . уже общаемся не с клиентом, а с google
                'client_id': oauth.client_id,
                'client_secret': client_secret.get_secret_value() if client_secret is not None else None,
                'redirect_uri': oauth.redirect_uri,
                "grant_type": "authorization_code",
            }
        )
        response.raise_for_status()
        json_data = response.json()
        print(json_data)
        access_token = json_data.get("access_token")
        return {"message": f"Токен доступа получен: {access_token}"}
