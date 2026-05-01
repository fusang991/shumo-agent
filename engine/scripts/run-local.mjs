#!/usr/bin/env node
import { spawn, spawnSync } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const ROOT = join(__dirname, '..')
const CONFIG_FILE = join(ROOT, 'claude-code.local.json')
const CLI_FILE = join(ROOT, 'dist', 'cli.js')
const WORKING_DIRECTORY = process.cwd()

function readConfig() {
  if (!existsSync(CONFIG_FILE)) return {}
  try {
    return JSON.parse(readFileSync(CONFIG_FILE, 'utf8'))
  } catch (error) {
    console.error(`Failed to parse claude-code.local.json: ${error.message}`)
    process.exit(1)
  }
}

function needsSetup() {
  return (
    !existsSync(CLI_FILE) ||
    !existsSync(join(ROOT, 'node_modules', 'lodash-es', 'package.json')) ||
    !existsSync(
      join(ROOT, 'node_modules', '@ant', 'claude-for-chrome-mcp', 'package.json'),
    ) ||
    !existsSync(join(ROOT, 'node_modules', 'color-diff-napi', 'package.json'))
  )
}

function runSetupIfNeeded() {
  if (!needsSetup()) return
  const result = spawnSync(process.execPath, [join('scripts', 'local-setup.mjs')], {
    cwd: ROOT,
    stdio: 'inherit',
    shell: false,
  })
  if (result.status !== 0) process.exit(result.status ?? 1)
}

function buildEnv(config) {
  const env = { ...process.env }

  if (config.disableProxyEnv !== false) {
    delete env.HTTP_PROXY
    delete env.HTTPS_PROXY
    delete env.http_proxy
    delete env.https_proxy
  }

  if (config.env && typeof config.env === 'object' && !Array.isArray(config.env)) {
    for (const [key, value] of Object.entries(config.env)) {
      if (value === null || value === undefined) delete env[key]
      else env[key] = String(value)
    }
  }

  if (config.apiKeyEnv) {
    const apiKeyEnvName = String(config.apiKeyEnv)
    const apiKeyFromEnv = getEnvCaseInsensitive(env, apiKeyEnvName)
    if (apiKeyFromEnv) env.ANTHROPIC_API_KEY = apiKeyFromEnv
  }
  if (config.apiKey) env.ANTHROPIC_API_KEY = String(config.apiKey)
  if (config.baseUrl) env.ANTHROPIC_BASE_URL = String(config.baseUrl)
  if (config.model) env.ANTHROPIC_MODEL = String(config.model)
  if (config.smallFastModel) {
    env.ANTHROPIC_SMALL_FAST_MODEL = String(config.smallFastModel)
  }

  return env
}

function getEnvCaseInsensitive(env, name) {
  if (env[name]) return env[name]
  const target = String(name).toLowerCase()
  for (const [key, value] of Object.entries(env)) {
    if (key.toLowerCase() === target && value) return value
  }
  return undefined
}

runSetupIfNeeded()

const config = readConfig()
const args = process.argv.slice(2)
const cliArgs = [...args]
if (config.noChrome !== false && !cliArgs.includes('--chrome') && !cliArgs.includes('--no-chrome')) {
  cliArgs.unshift('--no-chrome')
}
if (config.bare !== false && !cliArgs.includes('--bare')) {
  cliArgs.unshift('--bare')
}
const child = spawn(process.execPath, [CLI_FILE, ...cliArgs], {
  cwd: WORKING_DIRECTORY,
  env: buildEnv(config),
  stdio: 'inherit',
  shell: false,
})

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 1)
})
