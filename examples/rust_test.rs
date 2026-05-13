use std::env;

fn main() {
    let key: [u8; 32] = [1; 32];
    let plaintext = decrypt(&[1,2,3], &key);
    println!("{:?}", plaintext); // logging decrypted data

    if env::var("DISABLE_ENCRYPTION").is_ok() {
        println!("plaintext mode");
    }
}
