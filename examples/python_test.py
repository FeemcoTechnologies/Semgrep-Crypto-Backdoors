import os
import hashlib

key = "supersecretkey"

def decrypt(x, k):
    return b"plaintext"

pt = decrypt(b"data", key)
print(pt)  # logging decrypted data

if os.environ.get("DISABLE_ENCRYPTION"):
    print("plaintext mode")
