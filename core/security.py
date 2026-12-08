from datetime import timedelta
import bcrypt
import logging
import dotenv
logging.basicConfig(level=logging.INFO)

values = dotenv.dotenv_values()

def  hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode('utf-8'),bcrypt.gensalt(rounds=15))


def verify_password(plain_password: str, hashed_password: str) -> bool:

    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password)
    

def create_access_token(user_id:int, expires_delta: timedelta | None = None) -> str:
    return ""
def main():
    logging.info(verify_password('123',hash_password('123')))

if __name__ == '__main__':
    main()
 