#!/usr/bin/env bash
# Usage: scripts/post_screenshots.sh <pr-number>
#
# Copies screenshots/*.png to the ci-screenshots branch under pr-<n>/<short-sha>/,
# then creates or updates ONE PR comment titled "UI screenshots" with a table:
# AC id | screenshot | matching mock from specs/*/mock/ (same file name), if any.
# Runs in CI (ci.yml, acceptance job) with GH_TOKEN and GITHUB_REPOSITORY set.
set -euo pipefail

pr="${1:?usage: post_screenshots.sh <pr-number>}"
[[ "$pr" =~ ^[0-9]+$ ]] || { echo "PR number must be numeric" >&2; exit 2; }
repo="${GITHUB_REPOSITORY:?GITHUB_REPOSITORY must be set}"

shopt -s nullglob
shots=()
for f in screenshots/*.png; do
  # Only simple names reach the comment, so a file name can't inject markdown.
  if [[ "$(basename "$f")" =~ ^[a-z0-9_-]+\.png$ ]]; then shots+=("$f"); fi
done
(( ${#shots[@]} )) || { echo "No screenshots to post."; exit 0; }

full_sha="${HEAD_SHA:-$(git rev-parse HEAD)}"
sha="${full_sha:0:7}"
dest="pr-${pr}/${sha}"
work="$(mktemp -d)"
trap 'git worktree remove --force "$work" >/dev/null 2>&1 || true' EXIT

if git ls-remote --exit-code --heads origin ci-screenshots >/dev/null 2>&1; then
  git fetch -q --depth 1 origin ci-screenshots
  git worktree add -q --detach "$work" FETCH_HEAD
else
  git worktree add -q --detach "$work"
  git -C "$work" checkout -q --orphan ci-screenshots
  git -C "$work" rm -rqf --ignore-unmatch .
fi

mkdir -p "$work/$dest"
cp "${shots[@]}" "$work/$dest/"
git -C "$work" add "$dest"
git -C "$work" \
  -c user.name="github-actions[bot]" \
  -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -qm "screenshots: PR #${pr} @ ${sha}"
git -C "$work" push -q origin HEAD:refs/heads/ci-screenshots

body="$(mktemp)"
{
  echo "## UI screenshots"
  echo
  echo "Commit \`${sha}\`. Compare each screenshot with its mock, then add the \`ui-approved\` label."
  echo
  echo "| AC id | Screenshot | Mock |"
  echo "| --- | --- | --- |"
  for f in "${shots[@]}"; do
    name="$(basename "$f" .png)"
    ac="$(printf '%s' "$name" | tr '[:lower:]_' '[:upper:]-')"
    shot="![${name}](https://github.com/${repo}/blob/ci-screenshots/${dest}/${name}.png?raw=true)"
    mock_path="$(compgen -G "specs/*/mock/${name}.png" | head -n 1 || true)"
    if [[ -n "$mock_path" ]]; then
      mock="![mock](https://github.com/${repo}/blob/${full_sha}/${mock_path}?raw=true)"
    else
      mock="(no mock)"
    fi
    echo "| ${ac} | ${shot} | ${mock} |"
  done
} > "$body"

comment_id="$(gh api "repos/${repo}/issues/${pr}/comments" --paginate \
  --jq '.[] | select(.user.login == "github-actions[bot]")
             | select(.body | startswith("## UI screenshots")) | .id' | head -n 1)"
if [[ -n "$comment_id" ]]; then
  gh api -X PATCH "repos/${repo}/issues/comments/${comment_id}" -F body=@"$body" >/dev/null
else
  gh pr comment "$pr" --repo "$repo" --body-file "$body" >/dev/null
fi
echo "Posted ${#shots[@]} screenshot(s) to PR #${pr}."
