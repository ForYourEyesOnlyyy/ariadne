// Ariadne for OpenCode: runs Ariadne's hooks on OpenCode's tool calls.
//
// One file, two uses:
//   - Loaded from an Ariadne checkout (opencode/install writes a one-line plugin that
//     re-exports this file), it guards edits and shell commands that write files with memory/area-hook and logs the
//     pipeline's subagent dispatches and edits with skills/ariadne/scripts/progress-hook.
//   - Copied into a repository as .opencode/plugins/ariadne-area-hook.js by memory/install,
//     it guards edits with the repository's own .ariadne/bin/area-hook, for anyone who
//     opens the repository in OpenCode without Ariadne installed.
// Where the repository has its own copy, the checkout's copy leaves the edit guard to it,
// so the entries are never shown twice.
//
// The hooks themselves stay the Python scripts Claude Code runs; this file translates
// OpenCode's tool events into the Claude Code hook events those scripts read. It supports
// the OpenCode 2 plugin API (`setup`) and the OpenCode 1 object form (`server`). It has no
// named exports, because OpenCode 1 may call every exported function as a plugin.
// Any failure lets the tool call through: a broken record must never block work.

// Vendored into repositories by Ariadne. It is not the host project's code.
/* eslint-disable */

import { spawnSync, spawn } from "node:child_process"
import { existsSync } from "node:fs"
import { dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const HERE = dirname(fileURLToPath(import.meta.url))
const CHECKOUT = existsSync(join(HERE, "..", "memory", "area-hook")) ? join(HERE, "..") : null
const VENDORED_NAME = "ariadne-area-hook.js"

const EDIT_TOOLS = new Set(["edit", "write", "multiedit"])
const PATCH_TOOLS = new Set(["patch", "apply_patch"])
const READ_TOOLS = new Set(["read"])
const SHELL_TOOLS = new Set(["bash", "shell"])
const AGENT_TOOLS = new Set(["subagent", "task"])
const PATCH_PATH = /^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$/gm

function patchPaths(text) {
  return [...String(text || "").matchAll(PATCH_PATH)].map((m) => m[1])
}

/** The files a tool call writes or reads, from either version's argument names. */
function targets(tool, input) {
  input = input || {}
  if (PATCH_TOOLS.has(tool)) return patchPaths(input.patchText || input.patch)
  const one = input.filePath || input.path || input.file_path
  return one ? [one] : []
}

function python() {
  return process.env.ARIADNE_PYTHON || "python3"
}

/** Run one of Ariadne's Python hooks with a Claude Code hook event on stdin. */
function runHook(script, event, cwd) {
  const env = { ...process.env }
  delete env.CLAUDE_PROJECT_DIR
  const p = spawnSync(python(), [script], {
    input: JSON.stringify({ cwd, ...event }),
    cwd,
    env,
    encoding: "utf8",
    timeout: 15000,
  })
  return { code: p.status === null ? 0 : p.status, stderr: p.stderr || "" }
}

function runHookDetached(script, event, cwd) {
  try {
    const env = { ...process.env }
    delete env.CLAUDE_PROJECT_DIR
    const child = spawn(python(), [script], { cwd, env, stdio: ["pipe", "ignore", "ignore"] })
    child.on("error", () => {})
    child.stdin.on("error", () => {})
    child.stdin.end(JSON.stringify({ cwd, ...event }))
  } catch {}
}

/** The nearest `rel` at or above `directory`, or null. */
function findUp(directory, rel) {
  let dir = directory
  for (;;) {
    const candidate = join(dir, rel)
    if (existsSync(candidate)) return candidate
    const parent = dirname(dir)
    if (parent === dir) return null
    dir = parent
  }
}

/** Which area-hook guards edits in `directory`, or null when this copy stands aside. */
function areaHook(directory) {
  if (CHECKOUT) {
    const copy = findUp(directory, join(".opencode", "plugins", VENDORED_NAME))
    if (copy && findUp(directory, join(".ariadne", "bin", "area-hook"))) return null
    return join(CHECKOUT, "memory", "area-hook")
  }
  return findUp(directory, join(".ariadne", "bin", "area-hook"))
}

function progressHook() {
  if (!CHECKOUT) return null
  const script = join(CHECKOUT, "skills", "ariadne", "scripts", "progress-hook")
  return existsSync(script) ? script : null
}

/**
 * The hooks, independent of OpenCode's version. Each takes plain values and returns what
 * should happen: `before` returns a message when the call must be held, `after` returns
 * text to append to the tool's output.
 */
function createHooks(directory) {
  const guard = areaHook(directory)
  const progress = progressHook()
  const session = (sessionID) => ({ session_id: String(sessionID || ""), agent_id: "" })

  return {
    guard,
    progress,
    before(tool, input, call) {
      if (guard && SHELL_TOOLS.has(tool) && input && typeof input.command === "string") {
        // area-hook finds the files the command writes: redirects, tee, sed -i, mv, cp and the like.
        const event = {
          ...session(call.sessionID),
          hook_event_name: "PreToolUse",
          tool_name: "Bash",
          tool_input: { command: input.command },
        }
        const cwd = typeof input.workdir === "string" ? resolve(directory, input.workdir) : directory
        const { code, stderr } = runHook(guard, { ...event, cwd }, directory)
        if (code === 2 && stderr.trim()) return stderr.trim()
      }
      if (guard && (EDIT_TOOLS.has(tool) || PATCH_TOOLS.has(tool))) {
        for (const file of targets(tool, input)) {
          const event = {
            ...session(call.sessionID),
            hook_event_name: "PreToolUse",
            tool_name: tool === "write" ? "Write" : "Edit",
            tool_input: { file_path: file },
          }
          const { code, stderr } = runHook(guard, event, directory)
          if (code === 2 && stderr.trim()) return stderr.trim()
        }
      }
      if (progress && AGENT_TOOLS.has(tool) && input && typeof input.prompt === "string") {
        runHook(progress, {
          hook_event_name: "PreToolUse",
          tool_name: "Agent",
          tool_use_id: String(call.id || ""),
          tool_input: { prompt: input.prompt },
        }, directory)
      }
      return null
    },
    after(tool, input, call) {
      if (progress && (EDIT_TOOLS.has(tool) || PATCH_TOOLS.has(tool))) {
        for (const file of targets(tool, input)) {
          runHookDetached(progress, {
            hook_event_name: "PostToolUse",
            tool_name: "Edit",
            tool_input: { file_path: file },
          }, directory)
        }
      }
      if (!guard) return null
      const read = READ_TOOLS.has(tool)
      if (!read && !EDIT_TOOLS.has(tool) && !PATCH_TOOLS.has(tool)) return null
      const notes = []
      for (const file of targets(tool, input)) {
        const event = {
          ...session(call.sessionID),
          hook_event_name: "PostToolUse",
          tool_name: read ? "Read" : "Edit",
          tool_input: { file_path: file },
        }
        const { code, stderr } = runHook(guard, event, directory)
        if (code === 2 && stderr.trim()) notes.push(stderr.trim())
      }
      return notes.length ? notes.join("\n\n") : null
    },
    reply(input, call, response) {
      if (!progress || !input || typeof input.prompt !== "string") return
      runHookDetached(progress, {
        hook_event_name: "PostToolUse",
        tool_name: "Agent",
        tool_use_id: String(call.id || ""),
        tool_input: { prompt: input.prompt },
        tool_response: response,
      }, directory)
    },
    compacted(sessionID) {
      if (!guard) return
      runHook(guard, { ...session(sessionID), hook_event_name: "SessionStart", source: "compact" }, directory)
    },
  }
}

function safe(fn) {
  try {
    return fn()
  } catch {
    return null
  }
}

/** The last assistant message of a finished subagent session, for the progress log. */
function lastAssistant(messages) {
  const list = Array.isArray(messages) ? messages : (messages && messages.data) || []
  for (let i = list.length - 1; i >= 0; i--) {
    if (list[i] && list[i].type === "assistant") return list[i]
  }
  return ""
}

/** A tool result's content with a note appended, keeping what the tool returned. */
function withNote(result, note) {
  result = result || {}
  let content = result.content
  if (typeof content === "string") content = [{ type: "text", text: content }]
  else if (Array.isArray(content) && content.length) content = [...content]
  else if (result.output !== undefined) {
    content = [{ type: "text", text: typeof result.output === "string" ? result.output : JSON.stringify(result.output) }]
  } else content = []
  return { ...result, content: [...content, { type: "text", text: note }] }
}

// OpenCode 2: Plugin.define({ id, setup(ctx) }).
async function setup(ctx) {
  const directory = (ctx.location && ctx.location.directory) || process.cwd()
  const hooks = createHooks(directory)
  if (!hooks.guard && !hooks.progress) return

  await ctx.tool.hook("execute.before", (event) => {
    const held = safe(() => hooks.before(event.tool, event.input, { sessionID: event.sessionID, id: event.id }))
    if (held) throw new Error(held)
  })

  await ctx.tool.hook("execute.after", (event) => {
    if (event.status !== "completed") return
    if (AGENT_TOOLS.has(event.tool)) {
      const output = (event.result && event.result.output) || {}
      const call = { sessionID: event.sessionID, id: event.id }
      if (output.sessionID && ctx.session && ctx.session.wait) {
        // Subagents run in the background in OpenCode 2: log the reply once the child goes idle.
        ;(async () => {
          await ctx.session.wait({ sessionID: output.sessionID })
          const messages = await ctx.session.context({ sessionID: output.sessionID })
          hooks.reply(event.input, call, lastAssistant(messages))
        })().catch(() => {})
      } else {
        safe(() => hooks.reply(event.input, call, event.result && (event.result.content || event.result.output)))
      }
      return
    }
    const note = safe(() => hooks.after(event.tool, event.input, { sessionID: event.sessionID, id: event.id }))
    if (note) event.result = withNote(event.result, note)
  })

  if (hooks.guard && ctx.session && ctx.session.hook) {
    await ctx.session.hook("compaction", (event) => {
      safe(() => hooks.compacted(event.sessionID || (event.session && event.session.id)))
    })
  }
}

// OpenCode 1: server() returns the hooks object.
async function server(input) {
  const directory = (input && (input.directory || input.worktree)) || process.cwd()
  const hooks = createHooks(directory)
  if (!hooks.guard && !hooks.progress) return {}
  return {
    "tool.execute.before": async (input, output) => {
      const held = safe(() => hooks.before(input.tool, output.args, { sessionID: input.sessionID, id: input.callID }))
      if (held) throw new Error(held)
    },
    "tool.execute.after": async (input, output) => {
      const args = input.args || (output && output.metadata && output.metadata.args) || {}
      if (AGENT_TOOLS.has(input.tool)) {
        safe(() => hooks.reply(args, { sessionID: input.sessionID, id: input.callID }, output && output.output))
        return
      }
      const note = safe(() => hooks.after(input.tool, args, { sessionID: input.sessionID, id: input.callID }))
      if (note && output) output.output = (output.output ? output.output + "\n\n" : "") + note
    },
    event: async ({ event }) => {
      if (event && event.type === "session.compacted") {
        safe(() => hooks.compacted(event.properties && event.properties.sessionID))
      }
    },
  }
}

export default {
  id: CHECKOUT ? "ariadne" : "ariadne.area-hook",
  setup,
  server,
}
