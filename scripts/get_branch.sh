#!/bin/sh
# Copy a branch of $REMOTE into a folder: sh scripts/get_branch.sh ratings out
# Starts an empty folder only if the branch does not exist. If GitHub cannot be
# reached this fails, because an empty copy would erase what is published.
branch=$1 folder=$2
for wait in 5 20 0; do
  git ls-remote --exit-code "$REMOTE" "refs/heads/$branch" > /dev/null
  case $? in
    0) git clone -q --depth 1 -b "$branch" "$REMOTE" "$folder" && exit 0 ;;
    2) git init -q -b "$branch" "$folder" && exit 0 ;;
  esac
  rm -rf "$folder"
  sleep "$wait"
done
echo "::error::Could not copy the $branch branch, so nothing was published."
exit 1
