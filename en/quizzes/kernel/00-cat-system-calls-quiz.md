# What the Kernel Does When cat Reads a File Quiz

1. If `openat` returns 5, which descriptor should `cat` read from?
   - A) 3, the usual first available number
   - B) 5, the value returned by `openat`

<details>
<summary>Show Answer</summary>

**Answer: B) 5, the value returned by `openat`**

**Explanation:** Descriptor numbers depend on which slots the process already uses. Follow the return value for this open.

</details>

2. What does `read(5, "hi", 4096) = 2` tell you?
   - A) The kernel copied two bytes into the buffer.
   - B) The file is exactly 4096 bytes long.

<details>
<summary>Show Answer</summary>

**Answer: A) The kernel copied two bytes into the buffer.**

**Explanation:** 4096 limits this request. A short read by itself does not prove the file has ended.

</details>

3. Which code runs in kernel mode when root runs `cat`?
   - A) All instructions in `cat`
   - B) The kernel code handling the system call

<details>
<summary>Show Answer</summary>

**Answer: B) The kernel code handling the system call**

**Explanation:** UID 0 affects access decisions. The program still executes its own instructions in user mode.

</details>

[What the Kernel Does When cat Reads a File](../../kernel/00-cat-system-calls.md)
