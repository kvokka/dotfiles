#!/bin/sh
# A file holds at most 500 lines. Exit status: 0 each file named on the command line does, 1 one is longer.
status=0
for file; do
  lines=$(wc -l < "$file") || exit 1
  if [ "$lines" -gt 500 ]; then
    echo "$file: $lines lines, at most 500: split it by what it holds"
    status=1
  fi
done
exit $status
