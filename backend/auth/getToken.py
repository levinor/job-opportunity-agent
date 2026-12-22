"""Forces a new Gmail authorization: python backend/auth/getToken.py

Normally not needed (the sync asks for permission by itself); useful when the stored
token was granted with an older, narrower scope.
"""
from auth_manager import TOKEN_PATH, _authorize

if __name__ == "__main__":
    _authorize()
    print(f"Token saved in {TOKEN_PATH}")
