---
type: regex
target: {source: file, path: observations.log}
flags: m
---
^live hidden=12$[\s\S]*^live hidden=0\ncompleted hidden=0$
