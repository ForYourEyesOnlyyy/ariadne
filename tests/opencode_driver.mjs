// Drives opencode/ariadne.js the way OpenCode would, for tests/test_opencode.py.
//
// Usage: node opencode_driver.mjs <plugin file>   (scenario JSON on stdin)
// Scenario: {"api": "v2" | "v1", "directory": ..., "messages": [...], "calls": [...]}
// Each call: {"hook": "before" | "after" | "compact", "tool", "input", "sessionID", "id", "result"}
// Prints one JSON line: {"id": ..., "loaded": bool, "results": [{"held": ..., "result": ...}]}

import { pathToFileURL } from "node:url"

const plugin = (await import(pathToFileURL(process.argv[2]).href)).default
const chunks = []
for await (const chunk of process.stdin) chunks.push(chunk)
const scenario = JSON.parse(Buffer.concat(chunks).toString("utf8"))
const results = []

async function attempt(fn) {
  try {
    await fn()
    return null
  } catch (error) {
    return error.message
  }
}

if (scenario.api === "v2") {
  const hooks = { tool: {}, session: {} }
  const ctx = {
    location: { directory: scenario.directory, project: { id: "p", directory: scenario.directory } },
    tool: { hook: async (name, cb) => { hooks.tool[name] = cb; return { dispose: async () => {} } } },
    session: {
      hook: async (name, cb) => { hooks.session[name] = cb; return { dispose: async () => {} } },
      wait: async () => {},
      context: async () => scenario.messages || [],
    },
  }
  await plugin.setup(ctx)
  const loaded = Object.keys(hooks.tool).length > 0
  for (const call of scenario.calls) {
    const base = { tool: call.tool, input: call.input, sessionID: call.sessionID || "s1", id: call.id || "c1",
                   agent: "build", messageID: "m1", codemode: false }
    if (call.hook === "before") {
      const event = { ...base }
      const held = hooks.tool["execute.before"] ? await attempt(() => hooks.tool["execute.before"](event)) : null
      results.push({ held })
    } else if (call.hook === "after") {
      const event = { ...base, status: "completed", result: call.result || { content: "ok" } }
      if (hooks.tool["execute.after"]) await hooks.tool["execute.after"](event)
      results.push({ result: event.result })
    } else if (call.hook === "compact") {
      if (hooks.session.compaction) await hooks.session.compaction({ sessionID: base.sessionID, messages: [] })
      results.push({})
    }
  }
  console.log(JSON.stringify({ id: plugin.id, loaded, results }))
} else {
  const hooks = await plugin.server({ directory: scenario.directory, worktree: scenario.directory })
  const loaded = Object.keys(hooks).length > 0
  for (const call of scenario.calls) {
    const input = { tool: call.tool, sessionID: call.sessionID || "s1", callID: call.id || "c1" }
    if (call.hook === "before") {
      const output = { args: call.input }
      const held = hooks["tool.execute.before"] ? await attempt(() => hooks["tool.execute.before"](input, output)) : null
      results.push({ held })
    } else if (call.hook === "after") {
      const output = { title: "", output: call.result === undefined ? "ok" : call.result, metadata: {} }
      if (hooks["tool.execute.after"]) await hooks["tool.execute.after"]({ ...input, args: call.input }, output)
      results.push({ result: output.output })
    } else if (call.hook === "compact") {
      if (hooks.event) await hooks.event({ event: { type: "session.compacted", properties: { sessionID: input.sessionID } } })
      results.push({})
    }
  }
  console.log(JSON.stringify({ id: plugin.id, loaded, results }))
}
