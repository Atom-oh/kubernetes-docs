# Principles of Package Lists in Container Images Quiz

This quiz practices deciding what an output or a state lets you conclude, and what it does not. Digests are shortened, as in `sha256:A…`. The same letter means the same value.

1. You are looking for a package with a problem, `libdemo`. These are the results. Which judgment is correct?

   ```text
   $ syft registry:registry.example.com/shop/api:2.4 | grep libdemo
   (no output)

   $ kubectl get pods -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[0].image,IMAGE_ID:.status.containerStatuses[0].imageID'
   POD     IMAGE                              IMAGE_ID
   api-1   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:A…
   api-2   registry.example.com/shop/api:2.4  registry.example.com/shop/api@sha256:B…
   ```

   - A) Both Pods are `2.4`, and `2.4` does not have `libdemo`, so neither is affected.
   - B) The imageIDs differ, so the registry is corrupted.
   - C) Only the image the tag points at now was checked. `sha256:A…` and `sha256:B…` each need to be scanned.
   - D) `api-2` probably started later, so it is enough to scan `api-2` again.

<details>
<summary>Show Answer</summary>

**Answer: C) Only the image the tag points at now was checked. `sha256:A…` and `sha256:B…` each need to be scanned.**

**Explanation:**
Two Pods with the same tag are running different images. This happens normally when one image was pulled before the tag moved and the other after. The scan by tag covered at most one of the two, and this output does not even say which. Do not guess from names or order; scan both digests.

</details>

2. You scanned the same image with two scopes. Which description of the image is correct?

   | Scope | Packages | Found by `dpkg-db-cataloger` |
   |---|---|---|
   | `squashed` (default) | 7 | 0 |
   | `all-layers` | 79 | 79 |

   - A) The package record was deleted in an upper layer, but it remains in a lower layer.
   - B) Only 7 packages are installed in the image, and the other 72 are a scanner error.
   - C) The program files of 72 packages have all been deleted.
   - D) The image's digest changed between scans.

<details>
<summary>Show Answer</summary>

**Answer: A) The package record was deleted in an upper layer, but it remains in a lower layer.**

**Explanation:**
Layers only stack. Deleting a file above creates a whiteout, and the file disappears only from the final view. `squashed` looks at the final view and `all-layers` at every layer. The 7 packages in `squashed` were recognized by other catalogers from the contents of executables. A missing record does not mean the programs were deleted. This table alone does not show whether they remain, so check the files directly.

</details>

3. A Dockerfile contains the lines below. `mytool` is a shell script written in-house. Syft's list shows the other 78 Debian packages but not `mytool`. What is the best explanation?

   ```dockerfile
   FROM debian:trixie-slim
   COPY mytool /usr/local/bin/mytool
   ```

   - A) Files added with `COPY` do not go into a layer.
   - B) The image has to run once before the list is updated.
   - C) Syft cannot see anything under `/usr/local`.
   - D) The file is in a layer, but it is not in dpkg's record and has no other clue the tool recognizes.

<details>
<summary>Show Answer</summary>

**Answer: D) The file is in a layer, but it is not in dpkg's record and has no other clue the tool recognizes.**

**Explanation:**
`COPY` only puts the file in place and does not tell dpkg. Syft also recognizes well-known binaries, executables with package notes and records of language packages, but a script you wrote yourself has none of these clues. Because the other 78 packages appear as usual, it is hard to notice that something is missing.

</details>

4. You are matching saved SBOMs with running Pods. For a Pod on an arm64 node, the result says there is no matching SBOM. What should you suspect first?

   ```text
   Pod imageID:              registry.example.com/web@sha256:I…
   Digest in the SBOM:       sha256:M…  (arm64)

   Content of sha256:I… :
     amd64 → sha256:K…
     arm64 → sha256:M…
   ```

   - A) The Pod is running a tampered image.
   - B) `I` is the index and `M` is the arm64 manifest inside it. Two levels of the same image were compared.
   - C) The SBOM was made from the amd64 image.
   - D) The tag moved, so the SBOM is useless.

<details>
<summary>Show Answer</summary>

**Answer: B) `I` is the index and `M` is the arm64 manifest inside it. Two levels of the same image were compared.**

**Explanation:**
When a multi-architecture image is pulled by tag, imageID can show the digest of the index. Opening the index shows that its arm64 entry is `M`, so this SBOM is the right one. Recording the digest you asked for (`I`), the digest actually read (`M`) and the architecture together when you save an SBOM prevents this.

</details>

5. An investigation script gave the answers below. Your manager asks, "So how many are safe?" What is the most accurate report?

   ```text
   web      sha256:A…  not listed
   batch    sha256:B…  found
   legacy   sha256:C…  unknown: no package record
   vendor   sha256:D…  unknown: cannot read the image
   ```

   - A) One is found, one is not listed, and two are unknown. `legacy` and `vendor` have to be checked another way.
   - B) Fix `batch` and the other three are safe.
   - C) `unknown` is a bug in the script, so discard all the results.
   - D) `legacy` has no package record, so it has no packages. Only `vendor` needs checking.

<details>
<summary>Show Answer</summary>

**Answer: A) One is found, one is not listed, and two are unknown. `legacy` and `vendor` have to be checked another way.**

**Explanation:**
`unknown` means no answer was obtained, not "absent". `legacy` may be an image whose record was deleted or never existed, so check its build process or its files directly. For `vendor`, get permission to read the image or find a saved SBOM. Even for `web`, you can say only "not listed", not "safe". Someone may have copied in just the file.

</details>

6. This is what happened on one node. After event 5, which image is `job-2` running?

   ```text
   1. In the registry, tool:1.0 → sha256:A…
   2. job-1 starts (image: tool:1.0)          the node pulls sha256:A…
   3. A new image is pushed under the same tag. tool:1.0 → sha256:B…
   4. The images on the node are not deleted
   5. job-2 starts (image: tool:1.0, imagePullPolicy: IfNotPresent)
   ```

   - A) `sha256:B…`. A newly started Pod always uses the latest image in the registry.
   - B) A new image that merges the two
   - C) `sha256:A…`. The node already has `tool:1.0`, so it does not pull again.
   - D) The tag changed, so `job-2` cannot start.

<details>
<summary>Show Answer</summary>

**Answer: C) `sha256:A…`. The node already has `tool:1.0`, so it does not pull again.**

**Explanation:**
With `IfNotPresent`, the node uses the image it already has under that name. So you cannot assume "it started after the tag changed, so it runs the new image". On another node that had never pulled the image, it would be `sha256:B…`. To be sure, check the imageID. To prevent the mix in the first place, deploy by digest, as in `tool@sha256:…`.

</details>

7. A running Pod gave these results. Which reason fits the difference?

   ```text
   $ kubectl exec web -- dpkg-query -W -f '${db:Status-Status} ${Version}' nettool
   installed 1.2-1

   $ syft registry:registry.example.com/web@sha256:A… | grep nettool     # imageID of web
   (no output)
   ```

   - A) The imageID is wrong. Installing a package should have changed it to a new value.
   - B) It may have been installed after the container started. Such a change stays in the container's writable layer, not in the image.
   - C) `dpkg-query` shows the packages installed on the node.
   - D) Syft cannot read an image that is running.

<details>
<summary>Show Answer</summary>

**Answer: B) It may have been installed after the container started. Such a change stays in the container's writable layer, not in the image.**

**Explanation:**
The image does not change, so the imageID stays the same, and a list made from the image knows nothing about what happened after the start. `dpkg-query` inside the container looks at the container's file system, not the node's. Who installed it in a production container, and why, needs a separate investigation. Recreating the Pod removes the writable layer and the traces with it, so preserve it first if you need evidence.

</details>

8. An upstream project announced that it fixed a defect in `4.0`. You find the entry below in an SBOM. What is the best next action?

   ```text
   pkg:deb/debian/demo@3.8-2+deb13u4?arch=arm64&distro=debian-13.8
   ```

   - A) `3.8` is lower than `4.0`, so conclude that it is vulnerable.
   - B) It has `+deb13u4`, so conclude that this defect is fixed.
   - C) Compare `3.8-2+deb13u4` and `4.0` alphabetically.
   - D) Find the fixed version for this defect in the Debian 13 security notices and compare by dpkg's rules.

<details>
<summary>Show Answer</summary>

**Answer: D) Find the fixed version for this defect in the Debian 13 security notices and compare by dpkg's rules.**

**Explanation:**
In a stable release, Debian often carries only the fix back to the version it already ships instead of moving to a new one. The package may therefore already be fixed even though it is lower than `4.0`. `+deb13u4` is only a clue that the package was updated within Debian 13, not proof that **this defect** was fixed. Use `distro=debian-13.8` to find the notice for that distribution.

</details>

## Related Documents

- [Principles of Package Lists in Container Images](../../security/19-image-package-records.md)
- [Image Package Lists and Pods Lab](../../labs/security/19-image-package-records-lab.md)
