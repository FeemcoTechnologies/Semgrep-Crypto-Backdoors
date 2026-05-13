package main

import (
    "os"
    "log"
)

func decrypt(x []byte, k []byte) []byte {
    return []byte("plaintext")
}

func main() {
    key := "hardcodedsecret"
    pt := decrypt([]byte("data"), []byte(key))
    log.Println(pt) // logging decrypted data

    if os.Getenv("DISABLE_ENCRYPTION") != "" {
        log.Println("plaintext mode")
    }
}
