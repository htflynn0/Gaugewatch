#!/usr/bin/env bash
# Copy a folder's files onto the orphan `data` branch and push them, creating the branch
# on first use (ADR-0001). Used by the Collect workflow; needs GH_TOKEN with
# `contents: write`. Never touches `main`.
#
# Usage: scripts/publish-data-branch.sh <folder>
set -euo pipefail

src=${1:?usage: publish-data-branch.sh <folder>}
branch=data
# PUBLISH_REPO_URL lets a test publish to a local repository instead.
repo_url=${PUBLISH_REPO_URL:-"https://github.com/${GITHUB_REPOSITORY:?}.git"}
work=$(mktemp -d)

# Set the bot identity for this script only, never in anyone's git config.
export GIT_AUTHOR_NAME="github-actions[bot]"
export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME
export GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL

if git ls-remote --exit-code --heads "$repo_url" "$branch" >/dev/null; then
  git clone --quiet --depth 1 --branch "$branch" "$repo_url" "$work"
else
  git init --quiet --initial-branch "$branch" "$work"
fi

cp -R "$src"/. "$work"/
cd "$work"
git add --all
if git diff --cached --quiet; then
  echo "Nothing new to publish."
  exit 0
fi
git commit --quiet -m "data: publish report for $(date -u +%Y-%m-%d)"
# The token goes in a header for this one command only, so it's never stored in
# .git/config. GitHub masks it in logs.
auth=$(printf 'x-access-token:%s' "${GH_TOKEN:?}" | base64 -w0)
git -c http.extraHeader="Authorization: basic $auth" push --quiet "$repo_url" "HEAD:$branch"
echo "Published to the $branch branch."
