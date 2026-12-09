import bcrypt
import logging
import dotenv
import jwt
import time,datetime
from datetime import timedelta,timezone



logging.basicConfig(level=logging.INFO)

values = dotenv.dotenv_values()

def  hash_password(plain_password: str) -> str:
    return (bcrypt.hashpw(plain_password.encode('utf-8'),bcrypt.gensalt(rounds=12))).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode())
    

def create_access_token(user_id:int, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        payload = {
                "sub":str(user_id),
                "exp": datetime.datetime.now(tz=timezone.utc) + timedelta(minutes=30)
                }
    else:
        payload = {
            "sub":str(user_id),
            "exp":datetime.datetime.now(tz=timezone.utc) + expires_delta
        }
    

    return jwt.encode(payload=payload, key=values.get('jwt_secret_key'),algorithm=values.get('algo'))


def decode_access_token(token: str) -> int:
    try:
        return int(jwt.decode(token, values.get('jwt_secret_key'), [values.get('algo')], verify=True)['sub'])
    except Exception as ex:
        raise jwt.PyJWTError()
def main():
    logging.info(decode_access_token(create_access_token(1)))

if __name__ == '__main__':
    main()
 