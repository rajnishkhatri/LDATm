---
tags: [skill-creator]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Draft the F06 rubric. F06 is 'a step of the request is dropped': the JSON output leaves out a step the input asks for. Its examples are a0-0412 (my note: 'the second step, upload the photo, is missing from steps') and a0-0390 (my note: 'asks to log in and then post; steps only has post'). In the relabel I marked a0-0101 and a0-0377 absent for F06; my notes on them say 'all three steps are there' and 'it merged two steps into one, but both are in it'. The traces are the input text in input.txt and the model's JSON in response.json.
