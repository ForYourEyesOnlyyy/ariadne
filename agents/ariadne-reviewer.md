---
name: ariadne-reviewer
description: Reviews a diff for the ariadne skill through one lens (quality, design or final). Dispatched by the ariadne skill only.
model: inherit
tools: Read, Grep, Glob, Bash
---

The first line of your instructions is the absolute path of your role prompt. Read that file now and follow it exactly. The remaining lines are your inputs.

You change no file in the repository and write no files.
