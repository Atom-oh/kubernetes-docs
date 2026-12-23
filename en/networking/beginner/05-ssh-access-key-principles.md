# Principles of SSH Key Exchange, Host Keys and User Keys

> **Supported Versions**: OpenSSH 10.2 (used in the lab). The principles apply to SSH protocol 2.0 in general
> **Last Updated**: December 23, 2026

[Remote access with SSH](05-ssh-access.md) | [Course](README.md) | [Lab](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md) | [Quiz](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

Running `ssh server` once uses public-key cryptography three times. All three involve "keys", but they protect different things.

| Part | Question it answers | What it protects |
|---|---|---|
| **Key exchange** | Can an eavesdropper read the content? | The content of the session |
| **Host key** | Is this really the server I meant? | The server's identity |
| **User key** | Is the person connecting an allowed user? | Access to the account |

After reading this page, you can find the three parts in `ssh -v` output and say which one a failed connection stopped at. For the steps to prepare a server and register a key, see [Remote access with SSH](05-ssh-access.md).

## Before You Start: Signatures and Fingerprints

- A **key pair** is a private key and a public key created together. Only the owner holds the private key. Anyone may see the public key.
- A **signature** is made with the private key and checked with the public key. If the check succeeds, whoever holds the other half of this public key signed this content. The private key is never sent to the other side.
- A **fingerprint** is a short hash of a public key (`SHA256:…`), used for comparison in place of the long key.
- Keys come in **types** such as ED25519, ECDSA and RSA. These are names of signature methods. `curve25519` looks similar but is a key exchange method.

In SSH, both the host key and the user key are **signing keys**. They are not used to encrypt content.

## Order of a Connection

![The four steps of an SSH connection. In 1 Negotiation, both sides exchange versions and algorithm lists. In 2 Key exchange, they exchange only the public values of temporary keys and derive the same session keys. In 3 Server check, the server signs with its host private key and the client compares the key with known_hosts. From here on, session keys encrypt the traffic. In 4 Login, the client signs with the user private key and the server checks authorized_keys.](../../.gitbook/assets/en-networking-beginner-05-ssh-access-key-principles-0.svg)

The diagram separates steps 2 and 3, but the server sends its temporary public value, its host public key and its signature together in **a single reply** ([RFC 4253, section 8](https://www.rfc-editor.org/rfc/rfc4253#section-8)).

## 1. Version and Algorithm Negotiation

Once TCP is connected, each side announces its version. Then they exchange lists of supported algorithms. There is a **separate list for each item**, such as key exchange, host key and cipher.

The rule for choosing is simple: go through **the client's list from the front and take the first one the server also supports** ([RFC 4253, section 7.1](https://www.rfc-editor.org/rfc/rfc4253#section-7.1)). If nothing overlaps, the connection ends here with an error such as `no matching key exchange method found`. That is long before any password or key is checked.

```text
debug1: kex: algorithm: mlkem768x25519-sha256      ← key exchange method chosen
debug1: kex: host key algorithm: ssh-ed25519       ← host key signature method chosen
```

`kex` is short for key exchange. The type of user key is not decided here. It is settled separately in step 4.

## 2. Key Exchange: Making Session Keys

Now the two sides need a secret to encrypt their traffic. Sending the secret itself would reveal it to an eavesdropper. A key exchange lets both sides **arrive at the same secret without sending it**.

1. The client and the server each create a temporary key for this connection only.
2. Each sends only the value that is safe to make public.
3. Each combines its own secret value with the other's public value and gets the same result. Someone who saw only the public values cannot compute it.

This describes the classical Diffie-Hellman family. Today's default, `mlkem768x25519-sha256`, adds a second method (ML-KEM) and mixes the two results. The math differs, but the outcome is the same: a secret only the two sides know.

**Session keys** are derived from this secret. They are what actually encrypts the traffic, with a separate key for each direction, and they are discarded when the connection ends.

Temporary keys bring a benefit. If the server's host private key or your user private key leaks later, that alone does **not decrypt sessions recorded earlier**. This property is called forward secrecy ([RFC 4251, section 9.3.7](https://www.rfc-editor.org/rfc/rfc4251#section-9.3.7)).

### Why Key Exchange Alone Is Not Enough

A key exchange does not tell you **who** the other side is. Someone in the middle could run one key exchange with you and another with the server. Both connections would be encrypted, and the content would still leak. That is why step 3 is needed.

## 3. Host Key: Checking the Server

A server keeps the **host keys** created when it was first set up. There is usually one pair per type, and the server uses the type chosen in the negotiation. It sends the host public key and a signature along with its key exchange reply. What it signs is a hash over both versions, the algorithm lists, the host public key, the temporary public values and the secret just created.

The client checks two things.

1. **Is the signature valid?** This proves that the other side holds the private half of this host key and took part in **this very key exchange**. Someone in the middle uses different temporary values with each side, so they cannot reuse the real server's signature.
2. **Does this key belong to the server I know?** The signature alone cannot tell. A fake server can sign correctly with its own key. So the client compares the key with its record in `known_hosts`.

### Trust on the First Connection

A server you have never visited has no record, so ssh asks you.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Typing `yes` without checking means **"trust it this once, and from now on compare against this key"**. This is called TOFU, trust on first use. It still stops someone who only listens. But if someone happened to be in the middle of that first connection, you record the fake server's key.

You can close this gap by getting the fingerprint in advance through **a path other than SSH**, such as the server console or a value the administrator gave you. Paste it at the `[fingerprint]` prompt, and ssh connects only if it equals what the server sent. A value obtained by running `ssh-keyscan` over the same network path is not evidence, because someone in the middle could change that answer too.

### When the Host Key Has Changed

If a key arrives that differs from the record, ssh warns `REMOTE HOST IDENTIFICATION HAS CHANGED!` and stops. There are several possible reasons.

- The server was reinstalled, or its host key was regenerated.
- A different server now uses the same name or IP. This is common in the cloud.
- The server is the same, but it sent a **type** of host key that is not in `known_hosts`. In that case the output shows the type of the recorded key, as in `Offending ED25519 key`.
- Someone is in the middle.

**ssh does not know which of these it is.** A person has to decide. First verify the new fingerprint through another path, and only if it is right remove the old record with `ssh-keygen -R servername`. Removing the record first, or turning the check off with `StrictHostKeyChecking no`, also lets through the case the warning exists to stop.

After the check, both sides start using the session keys. In `ssh -v`, the `SSH2_MSG_NEWKEYS` lines mark that point. Up to here, **the user key has not been sent to the server**. The `identity file` lines near the top of the output only show ssh looking for key files on your computer. `type -1` means it could not load a public key there, for example because the file does not exist.

## 4. User Key: Logging In Through the Encrypted Channel

Now it is the server's turn to check. OpenSSH's `ssh` normally proceeds like this ([RFC 4252, section 7](https://www.rfc-editor.org/rfc/rfc4252#section-7)).

1. The client sends the public key and asks, "May I log in with this key?" → `Offering public key`
2. The server looks it up in that account's `authorized_keys` and answers, "Yes, prove it." → `Server accepts key`
3. The client signs with the private key and sends the signature. The signed content includes the **session identifier** of this connection and the account name.
4. The server verifies the signature with the public key. → `Authenticated to`

The session identifier comes from the key exchange in step 2, so it differs for every connection. A fake server that receives your signature cannot present it to another server. Passwords are different: they travel through the encrypted channel, but the server at the other end receives the password itself.

## Common Misconceptions

**"The user key encrypts the traffic."** No. The session keys from step 2 do. Traffic is encrypted just the same when you log in with a password. In [step 5 of the lab](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md), you can see that encryption had already started in a connection whose user key was refused.

**"Logging in sends my private key to the server."** No. What goes to the server is the public key and a signature. If someone asks for your private key file or tells you to upload it to a server, the instructions are wrong.

**"`known_hosts` and `authorized_keys` are similar files."** They point in opposite directions.

| | `known_hosts` | `authorized_keys` |
|---|---|---|
| Location | `~/.ssh/known_hosts` on the client | `~/.ssh/authorized_keys` in the server account |
| Contains | **Host public keys** of servers | **User public keys** of users |
| Who checks → whom | Client → server | Server → user |
| If empty | Asks as if the server were new | `Permission denied (publickey)` |

Both hold only public keys, but **not just anyone may edit them.** Whoever can add a line to `authorized_keys` can log in to that account.

## Finding Where a Connection Stopped

| What the screen or `ssh -v` shows | Stopped at | Check first |
|---|---|---|
| `no matching key exchange method found` | 1. Negotiation | The key exchange methods each side supports |
| `The authenticity of host … can't be established` | 3. Server check | A fingerprint obtained through another path |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | 3. Server check | The new fingerprint and why it changed; the key type after `Offending` |
| `Permission denied (publickey)` with no `Offering` | 4. Login | Whether the client found a key to offer (`-i` path, configuration) |
| `Offering` but no `Server accepts key` | 4. Login | The account and `authorized_keys` on the server, file permissions, allowed key types |

In the last case the client cannot know why the key was refused. Look for the reason on the server, where you may need to raise `LogLevel` to `VERBOSE` or higher to see it. If the server also allows password login, ssh may ask for a password instead of failing right away.

## Post-Quantum: The Three Parts Change Separately {#post-quantum}

A large enough quantum computer could break the public-key cryptography in wide use today. No such computer exists yet. SSH is moving to new methods, and **each of the three parts changes on its own.**

| Part | Example of a post-quantum method | On by default in OpenSSH | Urgent? |
|---|---|---|---|
| Key exchange | `mlkem768x25519-sha256` | A post-quantum method by default since 9.0. This one is on since 9.9 and the first choice since 10.0 | First |
| Host key, user key | `ssh-mldsa44-ed25519` | 10.6 | Later |

**Key exchange goes first because of "store now, decrypt later".** Traffic recorded today could be kept and decrypted in the future, so today's traffic is protected only if you change today. Since OpenSSH 10.1, ssh tells you `connection is not using a post-quantum key exchange algorithm` when the key exchange is classical. It is not telling you to disconnect. It means the server's OpenSSH is old or its configuration leaves out the post-quantum methods, so check which.

**Signing keys are less urgent.** A signature is checked only at the moment of connection. Being able to forge signatures in the future does not let anyone into a connection that has already ended. Moving before such a computer exists is enough ([OpenSSH's explanation](https://www.openssh.org/pq.html)).

A [blog post that measured this on EC2 (in Korean)](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/) has a real case of the parts moving separately. On one Amazon Linux 2023 server (OpenSSH 9.9p1, t4g.small), changing the crypto policy moved the key exchange from `curve25519-sha256` to `mlkem768x25519-sha256`. The host key stayed `ssh-ed25519`, and the post-quantum user key type was still not on the allowed list ([raw measurement](https://github.com/Atom-oh/tech-blog/blob/9f41d92/assets/data/ec2-post-quantum-ssh-login-key/measured/al2023-kex.txt)).

For the ways to register a new key on EC2 and where they fail, see the post's [registration routes](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#routes). For what to change now and what can wait, see its [decision table](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/#decision).

## Check Your Understanding

A colleague got a new laptop and safely moved only their user private key to it. They did not move `known_hosts`. What changes when they connect to a server they use every day?

<details>
<summary>Show Answer</summary>

ssh asks about the server's host key as if it had never seen it, because the new laptop has no record of that server. Once they verify the fingerprint and answer, the login works. The server's `authorized_keys` still has this user key. This shows that the two files are checks in opposite directions.

</details>

## Try It Yourself

- [SSH Key Exchange, Host Key and User Key Lab](../../labs/networking/beginner/05-ssh-access-key-principles-lab.md): read `ssh -v` with two containers, and change the host key and `authorized_keys`.
- [Interpret output and symptoms in the quiz](../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)

## Scope of This Page

This page covers SSH connections that log in with a public key. It does not cover SSH certificates (CAs), agent forwarding, hardware security keys or port forwarding. The sample output comes from OpenSSH 10.2p1 in the lab environment, and wording may differ between versions.

## References

- Protocol: [RFC 4251 architecture](https://www.rfc-editor.org/rfc/rfc4251) · [RFC 4252 authentication](https://www.rfc-editor.org/rfc/rfc4252) · [RFC 4253 transport layer](https://www.rfc-editor.org/rfc/rfc4253)
- OpenSSH manuals: [ssh(1)](https://man.openbsd.org/ssh.1) · [ssh_config(5)](https://man.openbsd.org/ssh_config.5) · [sshd(8)](https://man.openbsd.org/sshd.8) · [ssh-keygen(1)](https://man.openbsd.org/ssh-keygen.1)
- OpenSSH: [post-quantum cryptography](https://www.openssh.org/pq.html) · [release notes](https://www.openssh.com/releasenotes.html)
- Measurements and migration decisions: [EC2 post-quantum SSH login keys (in Korean)](https://blog.atomai.click/ec2-post-quantum-ssh-login-key/)
