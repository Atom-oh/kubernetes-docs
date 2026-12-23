# SSH Key Exchange, Host Key and User Key Lab

> **Difficulty**: Beginner
> **Estimated Time**: 30 minutes
> **Verified With**: Docker 25.0.16, Ubuntu 26.04 LTS containers (OpenSSH 10.2p1), Linux arm64
> **Last Updated**: December 23, 2026

## Learning Objectives

- Find the lines in `ssh -v` output where the key exchange, the host key and the user key are used.
- Compare the fingerprint read on the server itself with the one shown at connection time and the one recorded in `known_hosts`.
- Tell apart where a connection stops when the host key has changed and when the user key is missing.
- Change the three parts one at a time and check that the other two stay the same.

[Principles of SSH Key Exchange, Host Keys and User Keys](../../../networking/beginner/05-ssh-access-key-principles.md) explains the reason behind each result.

## Prerequisites

- [ ] Docker running, and internet access (to pull an image and packages). Docker is ready if `docker version` prints a `Server` section. If Docker is new to you, start with the [Container Technology Lab](../../basics/03-container-technology-lab.md).
- [ ] bash. Run everything in order in **one newly opened terminal**. If you switch terminals partway, define the two functions from step 0 again.

We ran this only on Linux arm64 and did not check Linux x86_64, macOS or Windows (WSL2).

**The lab does not use your SSH setup.** Both the client and the server run in containers, and all keys and records are created only inside them. Your computer's `~/.ssh`, ssh-agent and sshd are neither read nor changed, and no port is opened.

Fingerprints, IP addresses and container IDs differ on every run. Compare **which values match each other**, not the values themselves.

## Step 0: Prepare the Client and the Server

Build one image for both the client and the server. It can take about a minute and prints a single image ID when it finishes.

```bash
docker build -q -t sshkey-lab - <<'EOF'
FROM public.ecr.aws/docker/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssh-server openssh-client \
 && rm -f /etc/ssh/ssh_host_* \
 && useradd -m -s /bin/bash lab
EOF
```

Installing the package also generates host keys. If they stayed in the image, every server started from it would have the **same host keys**, so we removed them. The server creates its own with `ssh-keygen -A` when it starts.

Start two containers on a dedicated network with no outside connection.

```bash
docker network create --internal sshkey-lab
docker run -d --init --name sshkey-lab-server \
  --network sshkey-lab --network-alias server --hostname server sshkey-lab \
  sh -c 'mkdir -p /run/sshd && ssh-keygen -A && exec /usr/sbin/sshd -D -e \
    -o LogLevel=VERBOSE -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no'
docker run -d --init --name sshkey-lab-client \
  --network sshkey-lab --hostname client --user lab --workdir /home/lab sshkey-lab \
  sleep infinity
```

Define two functions so that each command shows which computer it runs on. `on_server` is like sitting at the server's console. It does not go through SSH, so it is a **trusted path** for checking the server's real fingerprint.

```bash
on_client() { docker exec sshkey-lab-client "$@"; }
on_server() { docker exec sshkey-lab-server "$@"; }
on_client ssh -V
```

```text
OpenSSH_10.2p1 Ubuntu-2ubuntu3.8, OpenSSL 3.5.5 27 Jan 2026
```

## Step 1: Create a Lab User Key

Create a key pair on the client. `-N ''` means no passphrase. We use it **only because this key will be thrown away**. Protect real keys with a passphrase, as in [Remote access with SSH](../../../networking/beginner/05-ssh-access.md).

```bash
on_client ssh-keygen -q -t ed25519 -N '' -C lab-user-key -f id_ed25519
on_client ls
on_client ssh-keygen -lf id_ed25519.pub
```

```text
id_ed25519
id_ed25519.pub
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

`id_ed25519` is the private key and `id_ed25519.pub` is the public key. The last line is the **user key's fingerprint**. It appears again in step 2, so remember its first few characters.

Add only the public key to the server's `authorized_keys`. On a real server, `ssh-copy-id` or a management tool does this.

```bash
on_server install -d -m 700 -o lab -g lab /home/lab/.ssh
on_client cat id_ed25519.pub | docker exec -i sshkey-lab-server \
  sh -c 'cd /home/lab/.ssh && cat >> authorized_keys && chown lab: authorized_keys && chmod 600 authorized_keys'
on_server ls /home/lab/.ssh
on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys
```

```text
authorized_keys
256 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q lab-user-key (ED25519)
```

A single public key line went to the server. Its fingerprint matches the user key on the client, and there is no private key file.

Put the connection settings in a dedicated file and select it with `-F lab.conf` every time. With `-F`, ssh does not read `~/.ssh/config` or the system-wide configuration.

```bash
docker exec -i sshkey-lab-client sh -c 'cat > lab.conf' <<'EOF'
Host server
  User lab
  IdentitiesOnly yes
  IdentityAgent none
  PreferredAuthentications publickey
  UserKnownHostsFile /home/lab/known_hosts
  GlobalKnownHostsFile /dev/null
  StrictHostKeyChecking ask
EOF
```

| Setting | What it does in this lab |
|---|---|
| `IdentitiesOnly yes`, `IdentityAgent none` | Offers only the key given with `-i`, so a login with some other key cannot pass as success |
| `UserKnownHostsFile`, `GlobalKnownHostsFile` | Reads and writes server records only in the lab file |
| `StrictHostKeyChecking ask` | Asks about an unknown server and refuses one that differs from the record. This is OpenSSH's default |

## Step 2: Find the Three Parts in `ssh -v`

**Before** connecting, read the host key fingerprint on the server console.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

Now connect for the first time. `-v` prints each step in detail, and `-E first.log` collects that output in a file. Commands that have to ask you a question run with `docker exec -it`.

```bash
docker exec -it sshkey-lab-client \
  ssh -v -E first.log -F lab.conf -i id_ed25519 server whoami
```

When the question appears, do not type `yes`. **Paste the `SHA256:…` fingerprint you just read on the server console.** ssh continues only if it is identical to the one the server sent, so you cannot miss a difference by eye.

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
lab
```

The last line, `lab`, is the result of `whoami` on the server. You are logged in. Because of `-E`, the `Permanently added` notice about recording the server went to the file instead of the screen. Pick out the important lines from the log.

```bash
on_client grep -E 'remote software|kex: (algorithm|host key)|Server host key|NEWKEYS received|Offering|accepts key|Authenticated' first.log
```

```text
debug1: Remote protocol version 2.0, remote software version OpenSSH_10.2p1 Ubuntu-2ubuntu3.8
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: kex: host key algorithm: ssh-ed25519
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

From top to bottom, they follow the order of the connection.

| Line | Meaning | Part |
|---|---|---|
| `Remote protocol version` | The other side's version | Negotiation |
| `kex: algorithm` | The key exchange method chosen | **Key exchange** |
| `kex: host key algorithm` | The host key signature method chosen | **Host key** |
| `Server host key` | Fingerprint of the host key the server sent | **Host key** |
| `SSH2_MSG_NEWKEYS received` | From here on, what the server sends is encrypted with the new session keys | Result of the key exchange |
| `Offering public key` | Asks whether my public key is acceptable | **User key** |
| `Server accepts key` | It is on the allowed list. Not logged in yet | **User key** |
| `Authenticated to` | The signature was verified and you are logged in | **User key** |

There are two different fingerprints. The one on `Server host key` must match what you read on the server console at the start of step 2. The one on `Offering public key` must match the user key from step 1.

## Step 3: The `known_hosts` Record and Its Fingerprint

You confirmed the fingerprint, so ssh recorded the server's host public key.

```bash
on_client cat known_hosts
on_client ssh-keygen -lf known_hosts
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
server ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAzrgJuFTSoVSQeZlhfO/ZBdFXY2nCqO/wQaBLVhrO2d
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 server (ED25519)
256 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8 root@server (ED25519)
```

The first line records that the server named `server` uses this public key. The two fingerprints below it match. A fingerprint is a hash of the public key, so equal fingerprints can be treated as the same key. In your everyday `~/.ssh/known_hosts`, server names may be hidden as hashes. In that case, find an entry with `ssh-keygen -F servername`.

Connect again and there is no question.

```bash
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 | grep -E 'Server host key|is known|Authenticated'
```

```text
debug1: Server host key: ssh-ed25519 SHA256:clK7uCctUx8cRDyyte33gVS3HC7rUxeqPdpaIScbDN8
debug1: Host 'server' is known and matches the ED25519 host key.
Authenticated to server ([172.26.0.2]:22) using "publickey".
```

`is known and matches` means the key the server sent was compared with the record and passed.

## Step 4: Change the Host Key and See the Warning

Simulate a reinstalled server. Delete the host key and restart the server, and `ssh-keygen -A` creates a new one.

```bash
on_server rm /etc/ssh/ssh_host_ed25519_key /etc/ssh/ssh_host_ed25519_key.pub
docker restart -t 2 sshkey-lab-server
sleep 2
on_client ssh -v -E changed.log -F lab.conf -i id_ed25519 server true
echo "exit code: $?"
```

```text
sshkey-lab-server
exit code: 255
```

The log holds the reason.

```bash
on_client grep -v '^debug1' changed.log
echo "--- Offering: $(on_client grep -c 'Offering public key' changed.log)"
```

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Someone could be eavesdropping on you right now (man-in-the-middle attack)!
It is also possible that a host key has just been changed.
The fingerprint for the ED25519 key sent by the remote host is
SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40.
Please contact your system administrator.
Add correct host key in /home/lab/known_hosts to get rid of this message.
Offending ED25519 key in /home/lab/known_hosts:1
  remove with:
  ssh-keygen -f '/home/lab/known_hosts' -R 'server'
Host key for server has changed and you have requested strict checking.
Host key verification failed.
--- Offering: 0
```

The warning names two possibilities: someone got in between, or the host key really changed. **ssh cannot tell them apart.** The 0 on the last line means the connection stopped before your public key was even offered.

To tell them apart, read the fingerprint on the server console again.

```bash
on_server ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 root@server (ED25519)
```

It matches the fingerprint in the warning, so this is the key we just changed. **Now that you have checked**, remove only the old record.

```bash
on_client ssh-keygen -R server -f known_hosts
```

```text
# Host server found: line 1
known_hosts updated.
Original contents retained as known_hosts.old
```

Be careful: without `-f known_hosts`, this command edits `~/.ssh/known_hosts`. Connect again and answer the question with the **new fingerprint** you just read.

```bash
docker exec -it sshkey-lab-client ssh -F lab.conf -i id_ed25519 server whoami
```

```text
The authenticity of host 'server (172.26.0.2)' can't be established.
ED25519 key fingerprint is: SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
This key is not known by any other names.
Are you sure you want to continue connecting (yes/no/[fingerprint])? SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
Warning: Permanently added 'server' (ED25519) to the list of known hosts.
lab
```

<details>
<summary>If you cannot verify the server's fingerprint</summary>

Do not remove the record. Stop, ask the server's administrator whether the host key was changed, and get the new fingerprint through a path other than SSH. Turning the check off (`StrictHostKeyChecking no`) does not resolve the warning. It only removes your means of catching a fake server.

</details>

## Step 5: Remove and Restore the Key in `authorized_keys`

Now change the list on the other side. Empty `authorized_keys` on the server and connect.

```bash
on_server cp -p /home/lab/.ssh/authorized_keys /home/lab/.ssh/saved_keys
on_server truncate -s 0 /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'is known|NEWKEYS received|Offering|accepts key|Authenticated|Permission denied'
```

```text
debug1: Host 'server' is known and matches the ED25519 host key.
debug1: SSH2_MSG_NEWKEYS received
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
lab@server: Permission denied (publickey).
```

It stopped at a different place than in step 4. The host key check passed and `NEWKEYS` completed. **The user key was refused, yet the encrypted channel already exists.** That is evidence that the user key is not what encrypts the traffic. `Offering` is there but `Server accepts key` is not, so the server did not allow this public key.

Restore the key and connect again.

```bash
on_server mv /home/lab/.ssh/saved_keys /home/lab/.ssh/authorized_keys
on_client ssh -v -F lab.conf -i id_ed25519 server true 2>&1 |
  grep -E 'Offering|accepts key|Authenticated|Permission denied'
docker logs sshkey-lab-server 2>&1 | grep 'Accepted publickey' | tail -n 1
```

```text
debug1: Offering public key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
Authenticated to server ([172.26.0.2]:22) using "publickey".
Accepted publickey for lab from 172.26.0.3 port 42602 ssh2: ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q
```

The last line comes from the server's log. It records which account was entered with which key fingerprint. It matches the user key from step 1.

## Step 6: Change the Three Parts One at a Time

Define a function that shows only the three parts, and look at the current state.

```bash
show_three() {
  on_client ssh -v -F lab.conf "$@" server true 2>&1 |
    grep -E 'kex: algorithm|Server host key|accepts key|^\*\*|IDENTIFICATION|Offending|verification failed|Permission denied'
}
show_three -i id_ed25519
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

**Change only the key exchange.** Configure the server to offer nothing but `curve25519-sha256`. The client command stays the same.

```bash
on_server sh -c 'echo "KexAlgorithms curve25519-sha256" > /etc/ssh/sshd_config.d/10-lab.conf'
docker restart -t 2 sshkey-lab-server
sleep 2
show_three -i id_ed25519
```

```text
sshkey-lab-server
debug1: kex: algorithm: curve25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
** WARNING: connection is not using a post-quantum key exchange algorithm.
** This session may be vulnerable to "store now, decrypt later" attacks.
** The server may need to be upgraded. See https://openssh.com/pq.html
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

The server no longer offered the client's first choice, so they settled on another method both support. The host key and user key fingerprints did not change. The three lines starting with `**` are a notice added in OpenSSH 10.1, explained in the [post-quantum section](../../../networking/beginner/05-ssh-access-key-principles.md#post-quantum) of the principles page. Undo the setting.

```bash
on_server rm /etc/ssh/sshd_config.d/10-lab.conf
docker restart -t 2 sshkey-lab-server
sleep 2
```

**Change only the host key.** The server also has an ECDSA host key made by `ssh-keygen -A`. Tell the client to accept only that type.

```bash
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
Offending ED25519 key in /home/lab/known_hosts:1
Host key verification failed.
```

The server did not change, yet the warning from step 4 is back. `Offending ED25519 key` is the clue. `known_hosts` has only the ED25519 key of `server`, and the server sent an ECDSA key. Host keys must be verified and recorded **per type**.

This time, instead of answering a question, read the public key on the server console, a trusted path, and record it yourself.

```bash
echo "server $(on_server cat /etc/ssh/ssh_host_ecdsa_key.pub)" |
  docker exec -i sshkey-lab-client sh -c 'cat >> known_hosts'
on_client ssh-keygen -lf known_hosts
show_three -i id_ed25519 -o HostKeyAlgorithms=ecdsa-sha2-nistp256
```

```text
256 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40 server (ED25519)
256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM root@server (ECDSA)
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ecdsa-sha2-nistp256 SHA256:7Mi9F6gV1WmHZoZuNfkRrBI2AMREdnbaMCNe9qskmzM
debug1: Server accepts key: id_ed25519 ED25519 SHA256:0aVMCrxiQ4bsqKfMFiJFtO9tkUpyKv4+3aHvx18kX+Q explicit
```

Only `Server host key` changed.

**Change only the user key.** Create a new ECDSA user key, add it to the server and connect with it.

```bash
on_client ssh-keygen -q -t ecdsa -N '' -C lab-user-key-2 -f id_ecdsa
on_client cat id_ecdsa.pub | docker exec -i sshkey-lab-server \
  sh -c 'cat >> /home/lab/.ssh/authorized_keys'
show_three -i id_ecdsa
```

```text
debug1: kex: algorithm: mlkem768x25519-sha256
debug1: Server host key: ssh-ed25519 SHA256:H4Tw9QRA6U4/FwlynOKNjB6KOqAaI1omUxA2s3XXS40
debug1: Server accepts key: id_ecdsa ECDSA SHA256:Yc3QrDWaZnb/Li4qHTe8DzB8vZ7E8HkIWrguG7sHvwg explicit
```

This time only `Server accepts key` changed. Here are the results together.

| What changed | Key exchange | Host key | User key |
|---|---|---|---|
| Nothing | `mlkem768x25519-sha256` | ED25519 | ED25519 |
| `KexAlgorithms` on the server | **`curve25519-sha256`** | ED25519 | ED25519 |
| `HostKeyAlgorithms` on the client | `mlkem768x25519-sha256` | **ECDSA** | ED25519 |
| The key chosen with `-i` | `mlkem768x25519-sha256` | ED25519 | **ECDSA** |

You cannot infer the others from one part. Check the three lines separately.

## Step 7: Clean Up

All keys and records are inside the containers, so removing the containers removes them too. Remove only the names created in this lab.

```bash
docker rm -f sshkey-lab-client sshkey-lab-server
docker network rm sshkey-lab
docker image rm sshkey-lab
unset -f on_client on_server show_three
docker ps -a --filter name=sshkey-lab --format '{{.Names}}'
docker network ls --filter name=sshkey-lab --format '{{.Name}}'
```

You are done if the last two commands print nothing. The downloaded Ubuntu image and the Docker build cache stay, because other work may use them.

## If You Get Stuck

| Symptom | What to check |
|---|---|
| `Conflict. The container name … is already in use` | An earlier run is still there. Run step 7, then start again from step 0 |
| `Could not resolve hostname server` | If `docker ps` does not list the server, look at `docker logs sshkey-lab-server` |
| `Connection refused` | The server has just restarted. Try again in a few seconds |
| `Permission denied (publickey)` in step 2 | Check that you registered the public key in step 1 with `on_server ssh-keygen -lf /home/lab/.ssh/authorized_keys` |
| `Please type 'yes', 'no' or the fingerprint` after pasting | The fingerprints differ. Check that you copied everything from `SHA256:` to the end, and that it is the ED25519 fingerprint |

## Verification Scope

We ran the `bash` blocks on this page in order, from start to finish, on December 23, 2026 in the environment above and copied the output. At the two fingerprint questions we entered the fingerprint read in the preceding step. Package updates in Ubuntu may change the exact OpenSSH version and wording.

## Next Steps

- [Interpret output and symptoms in the quiz](../../../quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md)
- [Remote access with SSH](../../../networking/beginner/05-ssh-access.md): change a real login policy on two VMs.
