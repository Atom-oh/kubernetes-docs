# Principles of SSH Key Exchange, Host Keys and User Keys Quiz

> **Last Updated**: December 23, 2026

[Lesson](../../../networking/beginner/05-ssh-access-key-principles.md) | [Lab](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [Course](../../../networking/beginner/README.md)

Practice reading output and symptoms and deciding whether they concern the key exchange, the host key or the user key. Fingerprints are shortened, as in `SHA256:AAAA…`.

1. A connection failed. These are the important lines from `ssh -v`. Which interpretation is right?

   ```text
   debug1: Host 'server' is known and matches the ED25519 host key.
   debug1: SSH2_MSG_NEWKEYS received
   debug1: Offering public key: id_ed25519 ED25519 SHA256:BBBB… explicit
   lab@server: Permission denied (publickey).
   ```

   - A) The client stopped because the host key the server sent differs from the record.
   - B) The encrypted channel was established, but the server did not accept the user key.
   - C) The user key was refused, so no session keys were made and the traffic was not encrypted.
   - D) The two sides have no key exchange method in common, so negotiation failed.

<details>
<summary>Show Answer</summary>

**Answer: B) The encrypted channel was established, but the server did not accept the user key.**

**Explanation:**
The first line shows that the server check passed, and `NEWKEYS` shows that the session keys came into use. The user key offered after that was not followed by `Server accepts key`. Next, look at the account, `authorized_keys`, file permissions and allowed key types on the server. Session keys encrypt the traffic, so it is encrypted even when the user key is refused.

</details>

2. You ran `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the server console and read a fingerprint. Which line of the connection log should show the same one?

   - A) `Offering public key: id_ed25519 ED25519 SHA256:…`
   - B) `Server accepts key: id_ed25519 ED25519 SHA256:…`
   - C) All three lines, because one connection uses one key.
   - D) `Server host key: ssh-ed25519 SHA256:…`

<details>
<summary>Show Answer</summary>

**Answer: D) `Server host key: ssh-ed25519 SHA256:…`**

**Explanation:**
`/etc/ssh/ssh_host_…` is the server's host key. A and B show the fingerprint of the user key the client offered, which should match `ssh-keygen -lf id_ed25519.pub`. Both are ED25519, so the type alone is misleading. Look at which line a fingerprint appears on.

</details>

3. A server that worked until yesterday now gives `REMOTE HOST IDENTIFICATION HAS CHANGED!`. What should you do first?

   - A) Get the new fingerprint through a path other than SSH and compare it with the warning.
   - B) Remove the old record with `ssh-keygen -R`, connect again and type `yes`.
   - C) Set `StrictHostKeyChecking no` for this server only, then connect.
   - D) Create a new user key and register it in `authorized_keys`.

<details>
<summary>Show Answer</summary>

**Answer: A) Get the new fingerprint through a path other than SSH and compare it with the warning.**

**Explanation:**
ssh cannot tell a reinstalled server from someone in the middle. Ask the administrator why the key changed and compare the fingerprint with the one in the warning. The command in B is right **after** you have verified the fingerprint. Used first, it can record a fake server's key. C removes the check without resolving the cause. The user key in D has nothing to do with this step.

</details>

4. The server was not reinstalled. The same warning started after you added `HostKeyAlgorithms ecdsa-sha2-nistp256` to the client configuration. The output is below. What is the most likely explanation?

   ```text
   debug1: Server host key: ecdsa-sha2-nistp256 SHA256:CCCC…
   @    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
   Offending ED25519 key in /home/lab/known_hosts:1
   ```

   - A) The setting converted the server's ED25519 host key to an ECDSA key.
   - B) The user key is ED25519 and does not fit a server that uses an ECDSA host key.
   - C) The server sent a type of host key that is not in the record.
   - D) The key exchange failed and an old key was reused.

<details>
<summary>Show Answer</summary>

**Answer: C) The server sent a type of host key that is not in the record.**

**Explanation:**
`Server host key` is ECDSA and `Offending` is ED25519, so the types differ. A server can have several types of host key, and `known_hosts` records each type separately. The timing of the configuration change fits too. Do not stop at a guess, though: verify the ECDSA fingerprint on the server console, then add the record.

</details>

5. Every connection prints the notice `connection is not using a post-quantum key exchange algorithm`. A colleague says, "Register a post-quantum user key and it will go away." How should you answer?

   - A) Right. The key exchange method follows the type of the user key.
   - B) No. Check whether the server allows a post-quantum key exchange.
   - C) No. The server's host key must be regenerated as a post-quantum type.
   - D) Right, but only after the old user key is removed from `authorized_keys`.

<details>
<summary>Show Answer</summary>

**Answer: B) No. Check whether the server allows a post-quantum key exchange.**

**Explanation:**
The key exchange, host key and user key are decided separately. Changing one leaves the others as they are. The notice points at the key exchange, so check the server's OpenSSH version and its `KexAlgorithms` setting. Updating the server usually resolves it.

</details>

6. An attacker has been recording a server's SSH traffic since last month. Today that server's **host private key** leaked. Every connection used `mlkem768x25519-sha256` for the key exchange. What can the attacker do now?

   - A) Compute the session keys from the host private key and read the recorded traffic.
   - B) Sign with the host private key and log in as a user in `authorized_keys`.
   - C) Compute the users' private keys from the signatures in past logins.
   - D) Intercept a user's connection and pose as that server.

<details>
<summary>Show Answer</summary>

**Answer: D) Intercept a user's connection and pose as that server.**

**Explanation:**
The host key protects the server's identity. An attacker who is in a position to intercept connections can pose as the server. Whoever holds the host private key can produce signatures that match `known_hosts`, so no warning appears. Past traffic is protected by temporary keys made fresh for each connection, and the host key does not decrypt it. Logging in requires a user private key. Regenerate the leaked host key and tell users the new fingerprint through another path.

</details>

7. You need to log in to a new server. The administrator says, "Send me your key and I'll register it." What should you send, and what should you get back?

   - A) Send `id_ed25519.pub` and get the host key's fingerprint.
   - B) Send `id_ed25519` and get the server's `authorized_keys` file.
   - C) Send `id_ed25519.pub` and get the server's host private key.
   - D) Send `id_ed25519` with its passphrase, and get nothing back.

<details>
<summary>Show Answer</summary>

**Answer: A) Send `id_ed25519.pub` and get the host key's fingerprint.**

**Explanation:**
The server needs your user **public** key to check you, and you need the host key fingerprint to check the server. The checks run in opposite directions, so the exchange comes in a pair. Neither side ever sends a private key. With the fingerprint in hand, you can answer the first-connection question with evidence.

</details>

8. You compared only these lines from two connection logs. What changed between the two connections?

   ```text
   # First
   debug1: kex: algorithm: mlkem768x25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit

   # Second
   debug1: kex: algorithm: curve25519-sha256
   debug1: Server host key: ssh-ed25519 SHA256:AAAA…
   debug1: Server accepts key: id_ed25519 ED25519 SHA256:BBBB… explicit
   ```

   - A) It connected to a different server, because the key exchange method differs.
   - B) It logged in with a different user key to fit the key exchange method.
   - C) Only the key exchange method changed; the server and user key are the same.
   - D) The session keys stayed the same and only the signature method changed.

<details>
<summary>Show Answer</summary>

**Answer: C) Only the key exchange method changed; the server and user key are the same.**

**Explanation:**
The host key and user key fingerprints are the same both times. Only `kex: algorithm` differs. Check whether `KexAlgorithms` or the version changed on the server or the client. D is wrong: session keys are created anew for every connection, even with the same key exchange method.

</details>

## Related Pages

- [Principles of SSH Key Exchange, Host Keys and User Keys](../../../networking/beginner/05-ssh-access-key-principles.md)
- [SSH Key Exchange, Host Key and User Key Lab](../../../labs/networking/beginner/05-ssh-access-key-principles-lab.md)
- [Remote access with SSH](../../../networking/beginner/05-ssh-access.md)
