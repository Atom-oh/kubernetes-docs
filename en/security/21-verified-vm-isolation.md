# Guarantee Scope of Formally Verified VM Isolation

> **re:Invent 2026 Series · Part 5**\
> **Test environment**: Verus 0.2026.12.20, Rust 1.100.1, Ubuntu 24.04 container on arm64 Linux\
> **Last Updated**: December 28, 2026

AWS Nitro Isolation Engine is announced as the component whose VM isolation has a machine-checked proof. This page sets out **which specification, on which model, under which assumptions** such a proof guarantees. A small Rust model, proven with Verus, demonstrates three ways formal verification can fall short.

This page does not test the engine. The experimental results below are evidence neither that Nitro Isolation Engine is safe nor that it is unsafe.

## 1. Where Nitro Isolation Engine sits

Nitro Isolation Engine is a Rust program that holds the VM isolation part of the hypervisor. The rest of the hypervisor does not access guest memory directly; it asks the engine through defined hypercalls. According to AWS it was first presented at re:Invent 2025 and has been [available on all Graviton5 instances since June 11, 2026](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/).

```mermaid
flowchart TB
    VMA[Guest VM A] --> HV
    VMB[Guest VM B] --> HV
    HV[Hypervisor<br/>scheduling, devices] -->|hypercall| NIE[Nitro Isolation Engine<br/>Rust: VM creation, vCPU, memory]
    NIE --> HW[Graviton5 hardware]
    PROOF[Isabelle/HOL proof<br/>over a µRust model] -. verifies .-> NIE
```

The proof size depends on the source date: about 260,000 lines ([TYPES announcement](https://lists.seas.upenn.edu/pipermail/types-announce/2025/012222.html), December 2025) and about 330,000 lines ([whitepaper](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf), June 2026). These count **model and proof** lines. They are neither the size of the engine's code nor the scope of the guarantee.

## 2. Proof compared with testing

| Aspect | Random testing | Formal verification |
|---|---|---|
| Covers | Inputs that actually ran | Every input within the model |
| Precondition | The test configuration must reach the defect condition | Model and assumptions must match reality |
| Meaning of failure | A counterexample was executed | The property **could not be shown** to hold |

The whitepaper's example: one instruction with three 64-bit arguments has 2^192 inputs. Exhaustive testing is impossible; a proof treats "any value" at once.

## 3. A small reproducible model

About 90 lines of Rust model a hypervisor handing pages to VMs and taking them back, with about 110 lines of specification and proof hints. A page with `owner[p] == 0` is free; `vm + 1` means it belongs to that VM. The two properties follow the whitepaper's **single ownership** and **scrub-before-reuse**.

```mermaid
sequenceDiagram
    participant A as VM A
    participant E as page allocator
    participant B as VM B
    A->>E: alloc(slot)
    E-->>A: zero-filled page p, owner[p]=A+1
    A->>E: write(p, secret)
    A->>E: release(slot)
    E->>E: scrub(p): zero every word
    E->>E: owner[p]=0
    B->>E: alloc(slot)
    E-->>B: page p (contents are 0)
```

The postcondition for a successful allocation says both that the new page is zero and that **what every other VM sees is unchanged**.

```rust
if ok {
    &&& valid(w, vm, slot)
    &&& !mapped(w, vm, slot)
    &&& w2 =~~= put(w, vm, slot, Some(zeros(words)))
}
```

Single ownership is a universally quantified statement over the whole table. Because of the `forall`, one proof applies to 4 VMs or 256.

Verus verifies [one function at a time](https://verus-lang.github.io/verus/guide/requires_ensures.html). While checking `release` it uses only the `ensures` of `scrub`, not its body.

```rust
pub fn release(&mut self, vm: usize, slot: usize) -> (ok: bool)
    requires old(self).inv(),
    ensures final(self).inv(), final(self).words == old(self).words, final(self).slots == old(self).slots,
        release_ok(old(self).world(), final(self).world(), vm, slot, ok),
{
    match self.lookup(vm, slot) {
        None => false,
        Some(p) => {
            self.scrub(p);
            self.table[vm][slot] = None;
            self.owner[p] = 0;
            true
        }
    }
}
```

Loops are also [verified in isolation](https://verus-lang.github.io/verus/guide/while.html), so they need an `invariant` and a `decreases` clause that shows termination.

### Running it

Only git and Docker are needed (about 1 GB of image, no AWS account; it was not run on x86).

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/verified-vm-isolation
cd assets/data/verified-vm-isolation/scripts
docker build -t page-proof .
docker run --rm -it page-proof
```

```text
$ verus --no-cheating src/main.rs
verification results:: 13 verified, 0 errors
$ patch -p1 < variants/01-bug.patch      # removes the scrub call in release()
$ verus src/main.rs
error: postcondition not satisfied
verification results:: 12 verified, 1 errors
```

`--no-cheating` rejects markers such as `external_body` that tell the verifier to trust instead of check.

## 4. Comparison over 10 defects

The defects and test counts were [fixed before the runs](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/verified-vm-isolation/plan.md). Testing used `uniform`, which draws values evenly, and `edge`, which mixes in boundary values such as 0, the maximum and 255–257 VMs. After every operation the state of all VMs is compared with a separately written reference model.

- **Seven defects** were caught by `uniform` as well, at a median of operation 19 to 2,102 (the latest at 5,967).
- **Defect 7** (skips scrub after checking only the low 32 bits): `edge` caught it at once, `uniform` missed it.
- **Defect 8** (owner number stored in `u8`, so the 256th VM looks unowned): `uniform`, fixed at 4 VMs, cannot reach it (`edge` mixes in rounds with 255–257 VMs).
- **Defect 9** (write count in `u8`, wraps to 0 after 256): rounds of 200 operations cannot reach it, and stretching `uniform` to 5,000 operations per round did not catch it either.
- **The proof rejected all 10.** At 1 billion operations each, `uniform` missed 3 defects and `edge` missed 1.

The proof does not find a triggering value. It reports **the line that cannot be shown to hold**.

```text
error: invariant not satisfied before loop
  --> src/pages.rs:76:23
76 |             invariant me == vm + 1, *self == *old(self), self.inv(), p <= self.owner@.len(),
   |                       ^^^^^^^^^^^^
note: recommendation not met: value may be out of range of the target type …
73 |         let me = (vm + 1) as u8;
```

Conversely, **a failed proof is not necessarily a defect.** Scrubbing a page from the end gives the same result but is rejected because the invariant "the first i words are 0" no longer fits; changing the `invariant` and `decreases` lines makes it pass. Keeping the proof current is a cost of changing code.

## 5. Three ways to pass the proof and still leak

All three variants report `13 verified, 0 errors`.

| Type | Variant | `--no-cheating` | Random testing, 1 billion operations |
|---|---|---|---|
| A. Missing specification | Removes "zero-filled" from the allocation postcondition and invariant, then removes the scrub | Passes | Both modes caught it on all 5 seeds (operations 16–88) |
| B. Wrong trust assumption | Declares with `external_body` that 16 words are cleared, clears 8 | **Rejected** | Both pass (the path is never reached) |
| C. Channel outside the model | Skips scrubbing pages that were never written | Passes | Passes |

**A. Missing specification.** The tool checks exactly what is written. Without "zero-filled", code in which a new VM reads the previous VM's data also passes.

```text
$ /tmp/A-spec-gap peek
VM 1이 새 페이지를 받음: true
VM 1이 읽은 내용: VM0-secret-key-0123456789-abcdef
```

The program prints in Korean: "VM 1 received a new page" and "contents VM 1 read".

**B. Trust assumption.** [`external_body`](https://verus-lang.github.io/verus/guide/reference-attributes.html) assumes the contract without looking at the body, and by default nothing reports a mismatch. Test pages had at most 8 words, so this path was never called. Raising only the page size to 32 words in the `uniform` test caught it within 141 operations for all 5 seeds. Testing complements what a proof assumes, **only when the configuration actually calls that code**.

**C. Timing channel.** The model has no time, so no property about time can be expressed. The table shows guessing whether a VM wrote to memory from the duration of the `destroy` call that cleans up 256 pages (1 MiB), with 25 seeds and 25,000 guesses per variant.

| Code | Correct guesses |
|---|---|
| Scrubs written pages only (C) | 24,999 / 25,000 |
| Always scrubs (correct) | 12,824 / 25,000 (51.3%) |

For C the call takes about 0.7µs when nothing was written and usually about 52µs when it was (occasionally above 90µs). The machine also ran other work, so only the separation of the two distributions is meaningful, not the absolute values. Recomputed per seed, the 51.3% of the correct code is t≈2.1; a real bias is likely but this is not strong evidence, and its cause was not identified. This was measured inside one program, not between VMs.

Even with both properties met, **properties beyond them must be written separately**. With one page, the answer "no page left" was enough for VM 0 to signal a value to VM 1, and code that does not reset `owner` on release got `13 verified` yet failed from the third allocation.

## 6. Assumptions and scope stated by the engine's documents

The following restates AWS documents and was not verified independently (checked December 27, 2026).

| Area | What the documents say | Mitigation (documents) |
|---|---|---|
| Specification | Assumed to match intent. If allowed information flows are written too broadly, the proof holds but the guarantee is weaker | Development and verification teams share the specification; declassification items are listed explicitly |
| Trust assumptions | Rust compiler, Graviton5 hardware, bootloader and firmware, Isabelle kernel and runtime, manual Rust→µRust translation, simplified page table bit layout | For compiler, translation and page table: replaying traces of the real binary against the model (hardware only partly). Bootloader and firmware are assumed correct |
| Outside the model | Cache, branch prediction, speculative execution | Secrets kept out of the engine's address space (except while running that VM), no shared L1 cache |
| Scope | VM creation and configuration, vCPU and memory management. Abort handling partly. Device management, virtual interrupts, live update and migration not included. Concurrent multi-CPU execution not in the model | Conventional testing and locking rules; the lock is proven separately with Iris and Verus. Errors in code outside the model can still invalidate the proof |

The properties named are confidentiality and integrity, functional correctness, absence of runtime errors, and memory safety. **Availability is not among them.** That covered operations terminate and locks do not deadlock is different from "the server never stops". Vulnerabilities inside a guest and security group settings are unrelated to this proof.

The whitepaper states that scrub-before-reuse always happens and that the new owner cannot see a page before the scrub completes. Read literally, already-zero pages are not skipped either. From that sentence alone it could not be determined whether the proven property is "a scrub operation occurs" or "the contents the new owner sees are zero". In the latter case, skipping code like type C could also pass (this is interpretation). No treatment of channels that leak through processing time itself was found in the whitepaper.

## 7. Checklist for "formally verified"

1. Which property was proven (confidentiality, memory safety, functional correctness, …)?
2. How far does the scope reach, and how is the rest checked?
3. What is assumed (compiler, hardware, proof tool, hand-written model)?
4. What stops channels that are not in the model (time, cache, concurrency, resource exhaustion)?
5. Is the running code the proven code? The whitepaper says the proven version is confirmed remotely at boot and that live updates append signed records (the update feature itself is outside the proof). Whether every deployment is re-proven was not found in the documents.
6. Can a third party check it? In June 2026 AWS said it **plans** to make source and proofs reviewable; whether that has happened was not confirmed. The [AutoCorrode](https://github.com/awslabs/AutoCorrode) tooling used for the proof is public.

## Measurement scope and limits

- Run directly: proofs for 24 code variants, two kinds of random testing per defect (5 seeds, up to 200 million operations per seed), the timing experiment (25,000 guesses per variant).
- Added afterwards: the 32-word page test, the 5,000-operation-round test, and a rerun of the timing with 25 seeds (the 52.3% of the correct code from the first 5 seeds is not used).
- The model covers sequential execution on one CPU only: no multi-CPU, devices or caches.
- Not confirmed: the engine's actual behavior and proof files, and execution on x86.

## References

- [Source article (Korean)](https://blog.atomai.click/verified-vm-isolation/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/verified-vm-isolation)
- [Introducing Nitro Isolation Engine](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/) · [Whitepaper](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)
- [Amazon Science: structure of the proof](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) · [ITP 2026 abstract](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2026.1)
- [Verus guide](https://verus-lang.github.io/verus/guide/) · [Kani](https://model-checking.github.io/kani/)
- [Kernel-Sharing Containers](../kernel/04-containers-share-kernel.md) · [Quiz](../quizzes/security/21-verified-vm-isolation-quiz.md)
