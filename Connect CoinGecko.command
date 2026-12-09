#!/bin/zsh
cd -- "${0:A:h}" || exit 1
python3 -B ./refresh-analyst.py
result=$?
print
read -r 'answer?Press Return to close this window. '
exit "$result"
