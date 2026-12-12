#!/bin/sh
# Tries scripts/commit_profile.sh against a throwaway repo in the system's temporary folder.
# Run: sh scripts/test_commit_profile.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
fail() { echo "FAIL: $1" >&2; exit 1; }
count() { git -C "$T/remote.git" rev-list --count refs/heads/main; }

git init -q --bare -b main "$T/remote.git"
git clone -q "$T/remote.git" "$T/run" 2>/dev/null
cd "$T/run"
git checkout -q -b main
echo one > README.md; git add README.md; git commit -q -m start; git push -q origin main

# 1. first run: README changed, no media/cards folder yet
echo two > README.md
sh "$here/commit_profile.sh" >/dev/null || fail "first run without media/cards"
[ "$(count)" = 2 ] || fail "first run did not push"

# 2. nothing changed
sh "$here/commit_profile.sh" >/dev/null || fail "unchanged run"
[ "$(count)" = 2 ] || fail "unchanged run made a commit"

# 3. only a card changed
mkdir -p media/cards; echo jpg > media/cards/a.jpg
sh "$here/commit_profile.sh" >/dev/null || fail "card-only run"
[ "$(count)" = 3 ] || fail "card-only run did not push"

# 4. the branch moves while this run is building: end cleanly, push nothing
git clone -q "$T/remote.git" "$T/owner"
(cd "$T/owner" && echo note > NOTES.md && git add NOTES.md && git commit -q -m "owner push" && git push -q origin main)
echo three > README.md
out=$(sh "$here/commit_profile.sh" 2>/dev/null) || fail "moved branch must end cleanly"
echo "$out" | grep -q "stale" || fail "moved branch must say the page is stale"
[ "$(count)" = 4 ] || fail "moved branch: a stale page was pushed"
[ "$(git -C "$T/remote.git" show refs/heads/main:README.md)" = two ] || fail "moved branch: remote README changed"

# 5. the push fails and the branch did not move: a real failure, not a clean end
git clone -q "$T/remote.git" "$T/run2"
cd "$T/run2"
echo four > README.md
git remote set-url --push origin "$T/nowhere.git"
if sh "$here/commit_profile.sh" >/dev/null 2>&1; then fail "a real push failure must not end cleanly"; fi

# 5a. restoring push access does not make the previous local commit published
pending=$(git rev-parse HEAD)
before=$(count)
git remote set-url --push origin "$T/remote.git"
if out=$(sh "$here/commit_profile.sh" 2>&1); then fail "retry reported success with the update unpublished"; fi
echo "$out" | grep -q "profile update remains unpublished" || fail "retry did not explain that the update is unpublished"
[ "$(git rev-parse HEAD)" = "$pending" ] || fail "retry changed the pending commit"
[ "$(count)" = "$before" ] || fail "retry unexpectedly pushed a commit"
[ "$(git -C "$T/remote.git" show refs/heads/main:README.md)" = two ] || fail "retry unexpectedly changed the remote README"
echo "fresh rebuild" > README.md
if sh "$here/commit_profile.sh" >/dev/null 2>&1; then fail "changed retry did not stop at the unpublished commit"; fi
[ "$(git rev-parse HEAD)" = "$pending" ] || fail "changed retry stacked another commit"
[ "$(count)" = "$before" ] || fail "changed retry pushed an earlier unpublished commit"

# 6. temporary files are never published: alone they are no change, and beside a real change they stay out
git clone -q "$T/remote.git" "$T/run3"
cd "$T/run3"
before=$(count)
echo half > media/cards/.tmpabc.part; echo half > media/cards/a.jpg.part; echo half > .tmpxyz.part; echo half > README.md.part
sh "$here/commit_profile.sh" >/dev/null || fail "temporary files alone"
[ "$(count)" = "$before" ] || fail "a temporary file was published as a change"
echo five > README.md
sh "$here/commit_profile.sh" >/dev/null || fail "real change beside temporary files"
[ "$(count)" = "$((before + 1))" ] || fail "real change beside temporary files was not pushed"
if git -C "$T/remote.git" ls-tree -r --name-only refs/heads/main | grep -q "part$"; then fail "a temporary file reached the remote"; fi

# 7. a tag with the same name as the branch: the branch is still the one pushed and the one checked
git clone -q "$T/remote.git" "$T/run4"
cd "$T/run4"
git tag main "$(git rev-list --max-parents=0 HEAD)"; git push -q origin refs/tags/main
before=$(count)
echo six > README.md
sh "$here/commit_profile.sh" >/dev/null 2>&1 || fail "push with a tag named like the branch"
[ "$(count)" = "$((before + 1))" ] || fail "tag named like the branch: the branch was not pushed"
# 7a. with that tag, the branch stays put and the push fails: a real failure
git clone -q "$T/remote.git" "$T/run5"
cd "$T/run5"
echo seven > README.md
git remote set-url --push origin "$T/nowhere.git"
if sh "$here/commit_profile.sh" >/dev/null 2>&1; then fail "tag named like the branch: a real failure ended cleanly"; fi
# 7b. with that tag, the branch moves during the run: a clean, stale end
git clone -q "$T/remote.git" "$T/run6"
(cd "$T/owner" && git pull -q origin refs/heads/main && echo more >> NOTES.md && git commit -q -am "owner push 2" && git push -q origin HEAD:refs/heads/main)
cd "$T/run6"
echo eight > README.md
out=$(sh "$here/commit_profile.sh" 2>/dev/null) || fail "tag named like the branch: a moved branch must end cleanly"
echo "$out" | grep -q "stale" || fail "tag named like the branch: moved branch must say stale"

# 8. not on a branch at all: say so and fail
git clone -q "$T/remote.git" "$T/run7"
cd "$T/run7"
git checkout -q --detach
echo nine > README.md
if sh "$here/commit_profile.sh" >/dev/null 2>&1; then fail "a detached checkout must not end cleanly"; fi

# 9. a pre-staged unfinished card alone is no publishable change
git clone -q "$T/remote.git" "$T/staged-temp-only"
cd "$T/staged-temp-only"
echo half > media/cards/a.jpg.part
git add -- media/cards/a.jpg.part
before=$(count)
sh "$here/commit_profile.sh" >/dev/null || fail "pre-staged temporary file alone"
[ "$(count)" = "$before" ] || fail "pre-staged temporary file alone was published"
[ "$(git diff --cached --name-only)" = media/cards/a.jpg.part ] || fail "pre-staged temporary file was unstaged"

# 10. a real profile change preserves unrelated staged entries and excludes them from the commit
git clone -q "$T/remote.git" "$T/staged-temp-with-readme"
cd "$T/staged-temp-with-readme"
echo half > media/cards/a.jpg.part
echo staged >> NOTES.md
git add -- media/cards/a.jpg.part NOTES.md
staged=$(git diff --cached --raw)
echo changed > README.md
before=$(count)
sh "$here/commit_profile.sh" >/dev/null || fail "real change with pre-staged files"
[ "$(count)" = "$((before + 1))" ] || fail "real change with pre-staged files was not pushed"
[ "$(git -C "$T/remote.git" diff-tree --no-commit-id --name-only -r refs/heads/main)" = README.md ] || fail "unrelated staged files reached the remote"
[ "$(git diff --cached --raw)" = "$staged" ] || fail "unrelated staged entries changed"

# 11. deleting the last picture alone still publishes a commit
git clone -q --bare "$T/remote.git" "$T/card-deletion-only.git"
git clone -q "$T/card-deletion-only.git" "$T/card-deletion-only"
cd "$T/card-deletion-only"
unlink media/cards/a.jpg
sh "$here/commit_profile.sh" >/dev/null || fail "only card deletion"
[ "$(git -C "$T/card-deletion-only.git" diff-tree --no-commit-id --name-status -r refs/heads/main)" = "$(printf 'D\tmedia/cards/a.jpg')" ] || fail "last card removal was not pushed"

# 12. deleting the last picture alongside a README update publishes both changes
git clone -q "$T/remote.git" "$T/card-deletion-with-readme"
cd "$T/card-deletion-with-readme"
unlink media/cards/a.jpg
echo "page without the card" > README.md
sh "$here/commit_profile.sh" >/dev/null || fail "card deletion with updated README"
[ "$(git -C "$T/remote.git" show refs/heads/main:README.md)" = "page without the card" ] || fail "README update was not pushed"
[ -z "$(git -C "$T/remote.git" ls-tree -r --name-only refs/heads/main -- media/cards)" ] || fail "last card remained after the README update"

# 13. an unchanged page in a full or shallow checkout stays clean when origin advances
git clone -q "$T/remote.git" "$T/full"
git clone -q --depth 1 "file://$T/remote.git" "$T/shallow"
[ "$(git -C "$T/full" rev-parse --is-shallow-repository)" = false ] || fail "full clone is shallow"
[ "$(git -C "$T/shallow" rev-parse --is-shallow-repository)" = true ] || fail "depth-1 clone is not shallow"
(cd "$T/owner" && git pull -q origin refs/heads/main && echo newer >> NOTES.md && git commit -q -am "owner advances" && git push -q origin HEAD:refs/heads/main)
moved_to=$(git -C "$T/remote.git" rev-parse refs/heads/main)
check_unchanged_moved() {
    label=$1
    built_on=$(git rev-parse HEAD)
    [ "$built_on" != "$moved_to" ] || fail "$label did not start behind origin"
    status=0
    out=$(sh "$here/commit_profile.sh" 2>&1) || status=$?
    [ "$status" = 0 ] || fail "$label unchanged checkout with moved branch exited $status: $out"
    [ "$out" = "Profile unchanged. The branch moved and nothing was published." ] || fail "$label unchanged checkout reported: $out"
    [ "$(git rev-parse HEAD)" = "$built_on" ] || fail "$label unchanged checkout changed its local commit"
    [ "$(git -C "$T/remote.git" rev-parse refs/heads/main)" = "$moved_to" ] || fail "$label unchanged checkout moved the origin branch"
}
for clone in full shallow; do
    cd "$T/$clone"
    check_unchanged_moved "$clone"
done
cd "$T/full"
git fetch -q origin
check_unchanged_moved "full after fetch"

# 14. an unchanged retry still fails when an unpublished local commit diverges from origin
git clone -q "$T/remote.git" "$T/diverged-retry"
cd "$T/diverged-retry"
built_on=$(git rev-parse HEAD)
readme_before=$(git show HEAD:README.md)
echo pending > README.md
git remote set-url --push origin "$T/nowhere.git"
status=0
sh "$here/commit_profile.sh" >/dev/null 2>&1 || status=$?
[ "$status" = 1 ] || fail "diverged retry setup: broken push exited $status"
pending=$(git rev-parse HEAD)
[ "$pending" != "$built_on" ] || fail "diverged retry setup: no pending local commit"
[ -z "$(git status --porcelain)" ] || fail "diverged retry setup: working tree changed"
(cd "$T/owner" && echo "while pending" >> NOTES.md && git commit -q -am "owner advances again" && git push -q origin HEAD:refs/heads/main)
moved_to=$(git -C "$T/remote.git" rev-parse refs/heads/main)
git remote set-url --push origin "$T/remote.git"
status=0
sh "$here/commit_profile.sh" >/dev/null 2>&1 || status=$?
[ "$status" = 1 ] || fail "diverged retry with an unpublished commit exited $status"
[ "$(git rev-parse HEAD)" = "$pending" ] || fail "diverged retry changed the pending local commit"
[ "$(git -C "$T/remote.git" rev-parse refs/heads/main)" = "$moved_to" ] || fail "diverged retry moved the origin branch"
[ "$(git -C "$T/remote.git" show refs/heads/main:README.md)" = "$readme_before" ] || fail "diverged retry changed the remote README"

echo ok
