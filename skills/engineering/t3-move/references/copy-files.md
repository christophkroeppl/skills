# Copy `.env` files and Claude memory

Never show their contents: work with names, counts, sizes and checksums. Never send them through Git, a chat or an outside service. Ask the user before copying secrets.

**What to copy**
- Untracked `.env*` files of every worktree, to the same worktree on the target.
- Notes and plans beside the worktrees. They are in no branch, so they are easy to forget.
- `~/.claude/projects/<folder with / as ->/memory/`. The folder name comes from the path, so on a target with another path it gets **another name**. Paths inside the notes may need an update.

**With SSH:** `rsync -a --relative` or `tar | ssh`, done.

**Without SSH, same network:** encrypt to a key that exists only on the target.

```bash
# target
umask 077; T=$(mktemp -d)
openssl req -x509 -newkey rsa:3072 -nodes -days 1 -subj /CN=copy -keyout $T/key.pem -out $T/cert.pem
# source: cert.pem is not secret; list.txt holds paths relative to the project, one per line
umask 077; W=$(mktemp -d)
tar -C <project> -cf - -T list.txt | openssl cms -encrypt -binary -stream -aes256 -outform DER -out $W/files.cms cert.pem
sha256sum $W/files.cms
timeout 1800 python3 -m http.server 8123 --bind <LAN address> --directory $W
# target
curl -o $T/files.cms http://<source>:8123/files.cms && sha256sum $T/files.cms
openssl cms -decrypt -binary -inform DER -in $T/files.cms -inkey $T/key.pem | tar -C <project> -tvf -    # look first, then -x
```

Compare the fingerprint of `cert.pem` on both sides before encrypting. Afterwards compare checksums of the files, and delete the package, the key and the server on both machines.

Then install dependencies on the target; don't copy `node_modules`.
