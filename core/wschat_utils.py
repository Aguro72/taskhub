import base64
import hashlib
import hmac
import json
import os
import time

WSCHAT_WS_BASE = 'wss://wschat-ik5p.onrender.com'

def make_wschat_token(username: str, room_name: str, ttl_seconds: int = 300) -> str:
    secret = os.environ.get('WSCHAT_SHARED_SECRET', 'change-me-in-prod')
    payload = {
        'u': username,
        'r': room_name,
        'exp': int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    b64 = base64.urlsafe_b64encode(raw).decode('ascii')
    sig = hmac.new(
        secret.encode('utf-8'),
        b64.encode('ascii'),
        hashlib.sha256,
    ).hexdigest()
    return f'{b64}.{sig}'


def get_taskhub_dm_room(user_a_id: int, user_b_id: int) -> str:
    low, high = sorted([int(user_a_id), int(user_b_id)])
    return f'taskhub_dm_{low}_{high}'
