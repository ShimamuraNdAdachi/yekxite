import secrets

print(f"JWT_SECRET_KEY:{secrets.token_hex(16)}")
print(f"ID_SECRET_SALT:{secrets.token_hex(5)}")
print(f"ARTICLE_ENCRYPTION_KEY:{secrets.token_hex(64)}")
print(f"E2EE_MASTER_KEY:{secrets.token_hex(64)}")
