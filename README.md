# What is this?

I wanted to make a way to detect not just normal coding backdoors and bugs like you'd find for wp scanners, instead I'm trying to find ways to identify more hidden backdoors. Seem my conversation with AI in the idea section. I want this to be useful so please help wherever possible to add additional detections or tighten the ones that are present. As of this creation, this is mostly aislop, contributions needed.

# The idea

So this project started as asking copilot to help me generate a tool.

```
I want a way to scan a codebase for backdoors. But, i guess more accurately, i want to be able to scan with some reasoning mechanic code flows that built together cause problems. Such as someone has aes encryption on all data, and the encryption key is memory only, but also another feature that lets you read the process's memory. If dome in a way that fits all coding standards, this cryptography backdoor can be placed in an app and if someone happens to see it they might change those capabilities, but for the time being making them present would be problematic. Or another example, facebook famously started using e2ee, but allows you to recover with a pin. How does that work? well facebook manages your e2e key pairs, then encrypts them with your pin. That would be a good standard, but that means police or anyone with database access only has to break a 6 character pin (trivial) to gian access to the keypairs that allow access to your messages.  This is a cryptographic backdoor.  These are the types of things i want to scan a code base for.
```

It responded with

```
1. What you’re actually trying to detect
You’re not just looking for:

Bad crypto usage:  
Example: ECB mode, static IVs, hard‑coded keys.

You’re looking for:

Backdoor by composition:

Key-in-RAM + memory read feature:

Asset: AES key in process memory only.

Capability: “Dump process memory” or “read arbitrary address range.”

Join: If attacker can call the memory read on the process that holds the key, encryption is effectively bypassed.

E2EE + PIN-based recovery:

Asset: Long-term E2EE keypair.

Capability: Server stores keys encrypted with a PIN-derived key.

Join: Anyone who can offline-bruteforce the PIN (or bypass rate limits) can recover the E2EE keys.

So the detection problem is:

“Find code paths where a sensitive asset is reachable via a capability that should not have access, even if each piece individually looks ‘compliant’.”

That’s a dataflow/taint + policy problem, not a simple pattern match.

2. How Facebook-style PIN recovery actually works (conceptually)
Stripping away implementation details, the flow is roughly:

Key generation:

Client generates an E2EE keypair (or multiple keys).

Private keys are uploaded to the server, encrypted.

PIN-based wrapping:

User chooses a PIN (e.g., 6 digits).

A key-encryption key (KEK) is derived from the PIN using a KDF:

𝐾
𝐸
𝐾
=
𝐾
𝐷
𝐹
(
𝑃
𝐼
𝑁
,
𝑠
𝑎
𝑙
𝑡
,
work factor
)
The E2EE private keys are encrypted with this KEK and stored server-side.

Recovery:

User enters PIN on a new device.

Server sends the encrypted key blob.

Client derives KEK from PIN and decrypts the E2EE keys.

Security properties:

Pros:

User can recover keys from any device.

Keys are not stored in plaintext on the server.

Cons / backdoor angle:

The effective security of your E2EE is now bounded by:

PIN strength
+
rate limiting / HSM controls / KDF hardness
Anyone with database access + ability to bypass or weaken rate limiting can attempt offline PIN guessing against the encrypted key blobs.

So the “E2EE” is now escrowed behind a low-entropy secret.

This is exactly the kind of “cryptographic backdoor by design” you’re talking about: the crypto is mathematically sound, but the key management and recovery model reintroduces a weak link.

3. How to scan a codebase for these kinds of backdoors
You won’t get this from a single off-the-shelf linter. You need a crypto-aware, dataflow-aware analysis pipeline plus some domain-specific rules.

3.1. Core building blocks
You want three capabilities:

Crypto asset discovery:

Goal: Identify where keys, nonces, secrets, and sensitive data are:

Generated

Stored (memory, disk, DB, keystores)

Transmitted

Tools/approaches:

Crypto-specific static analyzers (e.g., research tools like Cryptoscope, CryptoPyt, etc.) that:

Recognize crypto APIs.

Build an inventory of “crypto assets” and their lifecycles.

Custom rules in CodeQL, Semgrep, or similar to:

Tag calls to AES.new, crypto.createCipheriv, HKDF, PBKDF2, etc.

Track variables that hold keys or key material.

Dataflow / taint analysis:

Goal: Track how sensitive values move through the program.

You want to:

Mark sources: key generation, key loading, password/PIN input, memory dump APIs, debug endpoints.

Mark sinks: logs, network sends, file writes, “admin tools,” memory read APIs.

Ask: Can a sensitive source reach a dangerous sink under any feasible path?

This is where tools like CodeQL, Joern, or taint-analysis frameworks shine.

Policy / rule engine for “composed” patterns:

Once you have:

A graph of crypto assets and their flows.

A graph of capabilities (debug, memory read, recovery, export).

You can write rules like:

Rule A (memory backdoor):  
“Flag if a variable tagged as crypto_key is in the reachable memory region of any function that:

Exposes raw memory reads, or

Serializes arbitrary process state to an untrusted sink.”

Rule B (PIN-wrapped key escrow):  
“Flag if:

A long-term key is stored server-side, and

The only protection is a key derived from a low-entropy secret (PIN/password) using a KDF with parameters below threshold X, and

There is no hardware-bound or per-device factor in the wrapping.”

3.2. Concrete patterns to encode as rules
Here are some high-value patterns you can actually hunt for.

Pattern 1: Key in memory + memory read capability

Sources to tag:

Functions that create or load keys:

EVP_PKEY_new, RSA_generate_key_ex, crypto.generateKeyPair, AES.new, etc.

Capabilities to tag:

Functions that:

Read arbitrary memory (/proc/<pid>/mem, ptrace, custom “dump process” APIs).

Serialize large in-memory objects for debugging or crash reporting.

Rule:

If a function that can read arbitrary memory is:

In the same process as a crypto key, and

Exposed via an API, CLI, or admin interface,

Flag as “potential key exfil via memory read.”

Pattern 2: Server-side key escrow with weak wrapping

Sources to tag:

Long-term keys used for E2EE or TLS-like operations.

Wrapping logic to inspect:

Look for:

KDFs (PBKDF2, scrypt, Argon2, HKDF) whose input is a PIN/password.

Encryption of key material with the KDF output.

Heuristics:

Low-entropy input (e.g., numeric-only, short length).

Weak KDF parameters (low iterations, low memory cost).

No device-bound factor (no hardware key, no per-device secret).

Rule:

Flag any “key-wrapped-by-PIN” pattern where:

The wrapped key is sufficient to decrypt user content, and

The PIN entropy + KDF parameters fall below a defined threshold.

Pattern 3: Debug/admin features that bypass crypto

Sources to tag:

Crypto-protected data paths (e.g., messages, files, tokens).

Capabilities to tag:

“Export all messages,” “admin view,” “support impersonation,” “emergency access.”

Rule:

If there exists a code path that:

Reads data before encryption or after decryption, and

Is gated only by a weak or non-cryptographic check (feature flag, environment variable, simple role check),

Flag as “logical backdoor around crypto.”

Pattern 4: Key reuse / cross-context sharing

Goal:

Detect when the same key is used in multiple contexts, especially one “strong” and one “weak.”

Rule:

If a key (or its derivation chain) is used both for:

Strongly protected E2EE, and

A weaker channel (e.g., server-side processing, logging, analytics),

Flag as “key reuse enabling downgrade/backdoor.”

3.3. How you’d actually implement this in practice
Given your background, you can build a pretty capable pipeline:

Pick a static analysis backbone:

CodeQL if you want rich, queryable code property graphs across multiple languages.

Semgrep for faster, rule-based pattern matching (less powerful dataflow, but easier to iterate).

For deep work: language-specific frameworks (e.g., Python taint analyzers, Java static analyzers).

Define a “crypto ontology” for your org:

Entities:

CryptoKey, KeyMaterial, PIN, Password, KDFOutput, MemoryDump, AdminEndpoint.

Relationships:

derived_from, encrypts, stored_in, reachable_from, exposed_via.

Instrument rules:

Start with:

“Find all crypto keys and where they’re stored.”

“Find all memory read / debug / export capabilities.”

Then add:

“Show me all paths where a CryptoKey is reachable from a MemoryDump or AdminEndpoint.”

Iterate with real findings:

You’ll get noise at first.

Tighten rules by:

Adding whitelists for known-safe patterns (e.g., HSM-backed keys).

Raising severity when multiple suspicious conditions co-occur.

Optionally add dynamic analysis:

For high-value targets, you can:

Instrument the app to log when:

Keys are loaded into memory.

Memory dump or debug endpoints are hit.

Correlate at runtime: “Did any request cause a key to be present and a dump to be taken in the same window?”

4. A practical starting point for you
If you want something concrete to build:

Choose one language in your codebase (say, Python or Node).

Write a small CodeQL or Semgrep rule pack that:

Tags:

Crypto key creation/loading.

KDFs with user input.

Memory dump / debug / export functions.

Emits:

Any path where:

A key is stored server-side and wrapped only by a PIN/password-derived key.

A key is in scope of a function that can read arbitrary memory or export internal state.

Run it on a real project (even an open-source one) and see:

What crypto assets exist.

What “capabilities” exist.

Where they intersect in ways that feel like “if an attacker knew this, they’d have a field day.”

If you want, tell me your primary language stack and whether you’re open to CodeQL/Semgrep, and I can sketch actual starter rules tailored to that stack—something you can drop into a repo and iterate on.
```


And since that, I've been hammering these out as best I can. Now I'm making a github repo for these and asking for the community to help make these more useful for a wider skillset.

# Examples
```
semgrep --config rules/ examples/

┌──── ○○○ ────┐
│ Semgrep CLI │
└─────────────┘

Scanning 5 files (only git-tracked) with 128 Code rules:
            
  CODE RULES
                                                                                                                        
  Language   Rules   Files          Origin   Rules                                                                      
 ──────────────────────────        ────────────────                                                                     
  python        24       2          Custom     128                                                                      
  js            31       1                                                                                              
  rust          26       1                                                                                              
  c             25       1                                                                                              
                                                                                                                        
                    
  SUPPLY CHAIN RULES
                  
  No rules to run.
                  
          
  PROGRESS
   
  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ 100% 0:00:00                                                                                                                        
                    
                    
┌──────────────────┐
│ 14 Code Findings │
└──────────────────┘
                                    
    examples/c_test.c
    ❯❱ rules.c.core.c-logging-plaintext
          ❰❰ Blocking ❱❱
          Logging sensitive data
                                
           10┆ printf("%s", key);  // logging sensitive data
                                        
    examples/node_test.js
    ❯❱ rules.node.core.node-crypto-key-material
          ❰❰ Blocking ❱❱
          Potential crypto key material stored in RAM
                                                     
            2┆ const key = crypto.createSecretKey(Buffer.from("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));
   
    ❯❱ rules.node.core.node-memory-dump
          ❰❰ Blocking ❱❱
          Memory dump capability — dangerous if crypto keys exist
                                                                 
            6┆ console.log(v8.getHeapSnapshot());
                                          
    examples/python_test.py
   ❯❯❱ rules.python.core.py-crypto-key-literal
          ❰❰ Blocking ❱❱
          Hardcoded crypto key or secret
                                        
            4┆ key = "supersecretkey"
            ⋮┆----------------------------------------
            4┆ key = "supersecretkey"
            ⋮┆----------------------------------------
            4┆ key = "supersecretkey"
   
   ❯❯❯❱ rules.python.core.py-decrypt-then-log
          ❰❰ Blocking ❱❱
          Decrypted plaintext logged — backdoor
                                               
            9┆ pt = decrypt(b"data", key)
   
   ❯❯❱ rules.python.core.py-breakglass-flag
          ❰❰ Blocking ❱❱
          Environment flag may disable encryption
                                                 
           12┆ if os.environ.get("DISABLE_ENCRYPTION"):
   
    ❯❱ rules.python.core.py-logging-sensitive
          ❰❰ Blocking ❱❱
          Logging sensitive data
                                
           13┆ print("plaintext mode")
   
    ❯❱ rules.python.frameworks.fastapi-logging-sensitive
          ❰❰ Blocking ❱❱
          FastAPI logs sensitive data via print/logging
                                                       
           13┆ print("plaintext mode")
                                        
    examples/rust_test.rs
    ❯❱ rules.rust.core.rust-crypto-array-key
          ❰❰ Blocking ❱❱
          Fixed-size byte array likely used as key
                                                  
            4┆ let key: [u8; 32] = [1; 32];
   
   ❯❯❯❱ rules.rust.core.rust-crypto-logging-after-decrypt
          ❰❰ Blocking ❱❱
          Decrypted plaintext logged — backdoor
                                               
            5┆ let plaintext = decrypt(&[1,2,3], &key);
   
    ❯❱ rules.rust.core.rust-logging-plaintext
          ❰❰ Blocking ❱❱
          Logging sensitive data
                                
            6┆ println!("{:?}", plaintext); // logging decrypted data
   
   ❯❯❱ rules.rust.core.rust-breakglass-flag
          ❰❰ Blocking ❱❱
          Environment flag may disable encryption
                                                 
            8┆ if env::var("DISABLE_ENCRYPTION").is_ok() {

                
                
┌──────────────┐
│ Scan Summary │
└──────────────┘
✅ Scan completed successfully.
 • Findings: 14 (14 blocking)
 • Rules run: 106
 • Targets scanned: 5
 • Parsed lines: ~77.6%
 • No ignore information available
 • For a detailed list of skipped files and lines, run semgrep with the --verbose flag
Ran 106 rules on 5 files: 14 findings.
```

# Contributions:
Please contribue, pr, make issues, whatever can help. But if PR, please make changes make sense. Not PR because PR.

