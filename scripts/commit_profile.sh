#!/bin/sh
# Commit and push the rebuilt profile page, when it changed.
# Run from the repo root, after scripts/build_readme.py.
set -eu

# The exact branch this run is on, by its full name, so a tag with the same short name is never read.
ref=$(git symbolic-ref -q HEAD) || { echo "Not on a branch: nothing can be pushed from here." >&2; exit 1; }
built_on=$(git rev-parse --verify -q "HEAD^{commit}")

origin_tip() {
  refs=$(git ls-remote --refs origin "$ref") || return
  printf '%s\n' "$refs" | awk -v ref="$ref" '$2 == ref { print $1; found = 1 } END { if (!found) exit 1 }'
}

# An unchanged worktree can still have a local profile commit from a failed push.
remote_now=$(origin_tip) || remote_now=
if [ -n "$remote_now" ] && [ "$remote_now" != "$built_on" ] &&
    git merge-base --is-ancestor "$remote_now" "$built_on" 2>/dev/null; then
  echo "The local branch has commits ahead of origin. The profile update remains unpublished." >&2
  exit 1
fi

# Publish finished files only: the page, and the card pictures. Never a temporary file.
cards=':(top,glob)media/cards/*.jpg'
git add -- README.md
if [ -n "$(git ls-files --cached --others --exclude-standard -- "$cards")" ]; then
  git add -A -- "$cards"
fi
if git diff --cached --quiet -- README.md "$cards"; then
  if [ -z "$remote_now" ]; then
    echo "Profile publication could not be confirmed: the branch could not be read from origin." >&2
    exit 1
  fi
  if [ "$remote_now" != "$built_on" ]; then
    # A shallow checkout may not have the new origin commit yet. Its tracking ref
    # still records the published revision it started from.
    tracking_ref="refs/remotes/origin/${ref#refs/heads/}"
    if [ "$(git rev-parse --verify -q "$tracking_ref^{commit}")" = "$built_on" ] ||
        git merge-base --is-ancestor "$built_on" "$remote_now" 2>/dev/null; then
      echo "Profile unchanged. The branch moved and nothing was published."
      exit 0
    fi
    echo "Profile publication could not be confirmed: the local revision differs from origin." >&2
    exit 1
  fi
  echo "Profile unchanged: nothing to commit."
  exit 0
fi

# A path-limited commit leaves other staged work in the index. Include the card
# pathspec only when it changed, so the commit also works before any cards exist.
set -- README.md
if ! git diff --cached --quiet -- "$cards"; then
  set -- "$@" "$cards"
fi
git -c user.name="github-actions[bot]" \
    -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
    commit -q -m "Update profile: newest repos" --only -- "$@"

if git push -q origin "HEAD:$ref"; then
  echo "Profile updated."
  exit 0
fi

# The push was refused. If the branch moved while this run was building, this page is stale:
# leave it unpushed and end cleanly; the next run builds from the branch as it is now.
if remote_now=$(origin_tip) && [ "$remote_now" != "$built_on" ]; then
  echo "The branch moved during this run. This page is stale and was not pushed; the next run rebuilds it."
  exit 0
fi
echo "The push failed and the branch did not move: this is a real failure." >&2
exit 1
