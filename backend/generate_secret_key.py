import secrets

print(f"JWT_SECRET_KEY:{secrets.token_hex(16)}")
print(f"ID_SECRET_SALT:{secrets.token_hex(5)}")
