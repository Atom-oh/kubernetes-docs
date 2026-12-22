# ConfigMap 볼륨 갱신과 파일 참조의 원리 퀴즈

이 퀴즈는 관찰 결과를 보고 프로세스가 어떤 파일을 붙잡고 있는지 해석하는 연습입니다. 별도 언급이 없으면 ConfigMap 볼륨을 `/config`에 디렉터리로 마운트했고, 변경 뒤 갱신을 충분히 기다렸습니다.

1. `log_level`을 `INFO`에서 `DEBUG`로 바꾼 뒤 컨테이너에서 다음을 확인했습니다. PID 1이 읽고 있는 값과 그 이유로 옳은 것은 무엇일까요?

   ```text
   $ cat /config/log_level
   DEBUG
   $ readlink /proc/1/fd/3
   /config/..2026_12_22_13_33_46.3752568784/log_level (deleted)
   ```

   PID 1은 시작할 때 이 파일을 열어 fd 3으로 계속 읽습니다.
   - A) `DEBUG`. fd 3도 `/config/log_level`을 연 것이므로 `cat`과 같은 파일을 읽는다.
   - B) `INFO`. fd 3은 이름이 지워진 옛 파일을 여전히 가리킨다.
   - C) 읽기 오류. 파일이 지워졌으므로 fd 3은 쓸 수 없다.
   - D) 빈 값. 파일이 지워지면서 내용도 비워졌다.

<details>
<summary>정답 보기</summary>

**정답: B) `INFO`. fd 3은 이름이 지워진 옛 파일을 여전히 가리킨다.**

**설명:**
`cat`은 경로를 새로 해석해 `..data`가 가리키는 새 디렉터리의 파일을 열었습니다. PID 1의 fd는 처음 열 때 찾은 inode를 붙잡고 있습니다. `(deleted)`는 그 파일의 이름이 지워졌다는 표시일 뿐입니다. 열어 둔 fd가 있는 동안 파일은 남아 있으므로 오류 없이 옛 내용을 읽습니다.

</details>

2. 변경 전후에 `/config/log_level`을 두 명령으로 확인했습니다. 동료가 첫 번째 줄만 보고 "inode가 그대로이니 볼륨이 갱신되지 않았다"고 말합니다. 어떻게 답해야 할까요?

   | 명령 | 변경 전 | 변경 후 |
   |---|---|---|
   | `stat -c %i /config/log_level` | 104664341 | 104664341 |
   | `stat -L -c %i /config/log_level` | 127562822 | 631049549 |

   - A) 맞다. inode가 같으면 같은 파일이므로 갱신되지 않았다.
   - B) 두 명령의 결과가 다르므로 볼륨이 손상되었다.
   - C) kubelet이 옛 파일의 내용을 덮어썼기 때문에 첫 번째 inode가 유지되었다.
   - D) 첫 번째는 링크 자체의 inode다. 링크를 따라간 파일의 inode가 달라졌으므로 갱신되었다.

<details>
<summary>정답 보기</summary>

**정답: D) 첫 번째는 링크 자체의 inode다. 링크를 따라간 파일의 inode가 달라졌으므로 갱신되었다.**

**설명:**
`log_level`은 `..data/log_level`이라는 글자를 담은 심볼릭 링크입니다. 교체되는 것은 `..data`이므로 `log_level` 링크는 그대로 둬도 됩니다. `-L`을 붙이면 링크를 끝까지 따라간 실제 파일을 봅니다. 제자리에서 덮어썼다면 두 번째 줄의 inode도 그대로였을 것입니다.

</details>

3. 두 컨테이너가 같은 코드로 `/config/log_level`을 매번 새로 엽니다. 하나는 `DEBUG`, 다른 하나는 `INFO`를 읽습니다. `INFO`를 읽는 컨테이너의 `mountinfo`에서 원본과 마운트 지점을 뽑으니 다음과 같습니다. 해석으로 옳은 것은 무엇일까요?

   ```text
   config/..2026_12_22_13_33_46.3752568784/log_level//deleted  ->  /config/log_level
   ```

   - A) `subPath`로 파일 하나를 마운트했고, 그 마운트가 이름이 지워진 옛 파일에 고정되어 있다.
   - B) kubelet이 아직 이 Pod를 동기화하지 않았다. 더 기다리면 `DEBUG`가 된다.
   - C) 이 컨테이너의 프로세스가 fd를 닫지 않아서 생긴 결과다.
   - D) 마운트가 삭제되어 컨테이너 이미지에 들어 있던 파일이 보인다.

<details>
<summary>정답 보기</summary>

**정답: A) `subPath`로 파일 하나를 마운트했고, 그 마운트가 이름이 지워진 옛 파일에 고정되어 있다.**

**설명:**
마운트 원본이 볼륨 디렉터리가 아니라 옛 디렉터리 안의 파일입니다. 컨테이너를 시작할 때 링크를 끝까지 해석해 찾은 파일을 bind mount했기 때문입니다. `//deleted`는 kubelet이 옛 파일을 이미 지웠다는 뜻이므로 볼륨 갱신은 끝났습니다. 더 기다려도 바뀌지 않습니다. 매번 새로 여는 코드라서 fd를 유지한 탓도 아닙니다.

</details>

4. 어떤 앱은 `SIGHUP`을 받으면 경로를 다시 열어 읽은 값을 메모리에 저장합니다. `kubectl patch configmap` 직후에 `SIGHUP`을 보냈습니다. 1분 뒤 그 앱의 컨테이너에서 `cat /config/log_level`은 `WARN`인데 앱은 이전 값 `DEBUG`를 씁니다. 신호는 정상으로 처리되었습니다. 가장 가능성이 큰 설명은 무엇일까요?
   - A) `SIGHUP`으로는 메모리의 값을 바꿀 수 없다.
   - B) 앱이 `subPath`로 마운트한 파일을 읽었다.
   - C) 신호를 받은 시점에는 경로가 아직 옛 파일로 이어져서 옛 값을 다시 읽었다.
   - D) API Server가 `WARN`을 저장하기까지 1분이 걸렸다.

<details>
<summary>정답 보기</summary>

**정답: C) 신호를 받은 시점에는 경로가 아직 옛 파일로 이어져서 옛 값을 다시 읽었다.**

**설명:**
API의 값이 바뀌는 시점과 볼륨의 `..data`가 교체되는 시점은 다릅니다. 교체는 kubelet이 그 Pod를 동기화할 때 일어납니다. 그 전에 경로를 다시 열면 옛 파일이 열립니다. 같은 컨테이너의 `cat`이 `WARN`을 보여 주므로 `subPath` 문제는 아닙니다. 파일이 바뀐 것을 확인한 뒤 신호를 다시 보내면 새 값을 읽습니다.

</details>

5. BusyBox `inotifyd`로 파일 `/config/log_level`과 디렉터리 `/config`를 함께 감시하고 ConfigMap을 두 번 바꿨습니다. 이 볼륨은 감시 프로그램만 씁니다. 출력에 대한 해석으로 옳은 것은 무엇일까요?

   ```text
   y	/config	..data
   e	/config/log_level
   D	/config/log_level
   x	/config/log_level
   y	/config	..data
   ```

   `y`는 디렉터리 안으로 이름이 옮겨짐, `e`는 메타데이터 변경, `D`는 파일 삭제, `x`는 더는 감시할 수 없음을 뜻합니다.
   - A) 두 번째 변경은 파일 내용이 같아서 파일 이벤트가 없었다.
   - B) 파일 감시는 옛 inode와 함께 끝났고, 두 번째 변경은 디렉터리 감시만 알아챘다.
   - C) kubelet이 `/config/log_level`을 열어 새 값을 썼다.
   - D) `D`가 나왔으므로 두 번째 변경 뒤 `/config/log_level` 경로는 열 수 없다.

<details>
<summary>정답 보기</summary>

**정답: B) 파일 감시는 옛 inode와 함께 끝났고, 두 번째 변경은 디렉터리 감시만 알아챘다.**

**설명:**
파일 감시는 감시를 걸 때 찾은 inode에 묶입니다. 그 파일이 지워지자 커널이 감시를 없앴고(`x`), 새 파일에는 감시가 없습니다. 첫 변경만 시험하면 정상으로 보이는 이유입니다. 내용 수정(`c`)이나 쓰기 완료(`w`)가 없으므로 제자리에서 쓴 것도 아닙니다. 순서도 AtomicWriter와 맞습니다. `..data`를 먼저 교체하고(`y`) 옛 파일을 나중에 지웁니다.

</details>

6. 파일 감시 프로그램을 고쳐, `IN_IGNORED`를 받으면 `/config/log_level`에 감시를 다시 걸게 했습니다. 혼자 쓰는 볼륨에서는 잘 되는데, 다른 프로세스가 같은 `/config/log_level` 파일을 계속 열어 둔 Pod에서는 첫 변경에 `IN_ATTRIB` 하나만 오고 두 번째 변경부터 놓칩니다. 왜 그럴까요?
   - A) 다른 프로세스가 옛 파일을 붙잡고 있어 파일이 사라지지 않았고, 그래서 `IN_IGNORED`가 아직 오지 않았다.
   - B) 파일을 연 프로세스가 있으면 kubelet이 볼륨을 갱신하지 않는다.
   - C) `inotify`는 한 파일을 한 프로세스만 감시할 수 있다.
   - D) `IN_ATTRIB`은 새 파일이 만들어졌다는 뜻이므로 감시가 이미 새 파일로 옮겨졌다.

<details>
<summary>정답 보기</summary>

**정답: A) 다른 프로세스가 옛 파일을 붙잡고 있어 파일이 사라지지 않았고, 그래서 `IN_IGNORED`가 아직 오지 않았다.**

**설명:**
이름을 지우면 링크 수가 줄어 `IN_ATTRIB`이 옵니다. 하지만 누군가 파일을 열고 있는 동안에는 파일 자체가 남으므로 `IN_DELETE_SELF`와 `IN_IGNORED`가 오지 않습니다. 두 이벤트는 그 프로세스가 파일을 놓은 뒤에야 옵니다. 그때까지 감시는 옛 inode에 머물고, 그 사이의 변경은 놓칩니다. 디렉터리에서 `..data`의 `IN_MOVED_TO`를 보면 옛 파일이 사라지는지와 관계없이 교체를 알 수 있습니다.

</details>

7. 값을 `INFO` → `DEBUG` → `WARN`으로 바꾼 뒤, 한 프로세스가 세 가지 방법으로 읽은 값을 로그에 남겼습니다. `SIGHUP`은 한 번만 보냈고, 처리기는 경로를 다시 열어 `memory`를 바꿉니다. 로그로 알 수 있는 것은 무엇일까요?

   ```text
   path=INFO fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=INFO
   path=DEBUG fd=INFO memory=DEBUG
   path=WARN fd=INFO memory=DEBUG
   ```

   - A) `fd`가 `INFO`인 것은 kubelet이 두 번째 변경에서 실패했기 때문이다.
   - B) `memory`는 파일이 바뀔 때마다 자동으로 따라가지만 한 단계 늦다.
   - C) `SIGHUP`은 `DEBUG` 파일이 보인 뒤에 처리되었고, `fd`는 그때도 다시 열리지 않았다.
   - D) `memory`와 `fd`는 같은 파일을 붙잡고 있다.

<details>
<summary>정답 보기</summary>

**정답: C) `SIGHUP`은 `DEBUG` 파일이 보인 뒤에 처리되었고, `fd`는 그때도 다시 열리지 않았다.**

**설명:**
셋째 줄에서 `path`는 이미 `DEBUG`이고 `memory`만 `INFO`에서 `DEBUG`로 바뀌었습니다. 새 파일이 보인 뒤 리로드했다는 뜻입니다. `fd`는 처음 연 inode를 붙잡으므로 몇 번을 바꿔도 `INFO`입니다. `memory`는 파일을 붙잡은 것이 아니라 읽은 값을 복사해 둔 것입니다. 다음 리로드 전까지 `DEBUG`에 머뭅니다.

</details>

## 관련 문서

- [ConfigMap 볼륨 갱신과 파일 참조의 원리](../../kernel/05-configmap-volume-file-reference.md)
- [ConfigMap 볼륨 갱신과 파일 참조 실습](../../labs/kernel/05-configmap-volume-file-reference-lab.md)
