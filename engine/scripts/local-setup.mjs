#!/usr/bin/env node
import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import {
  cp,
  mkdir,
  readFile,
  readdir,
  rm,
  stat,
  writeFile,
} from 'node:fs/promises'
import { dirname, isAbsolute, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = dirname(fileURLToPath(import.meta.url))
const ROOT = resolve(__dirname, '..')
const VERSION = '2.1.88'
const BUILD = join(ROOT, 'build-src')
const ENTRY = join(BUILD, 'entry.ts')
const DIST = join(ROOT, 'dist')

const RUNTIME_PACKAGES = [
  'lodash-es',
  '@anthropic-ai/sdk',
  'emoji-regex',
  'get-east-asian-width',
  'strip-ansi',
  'env-paths',
  'zod',
  'chalk',
  'figures',
  'react',
  'react-reconciler',
  'ink',
  'wrap-ansi',
  'cli-boxes',
  'supports-hyperlinks',
  'stack-utils',
  '@alcalzone/ansi-tokenize',
  'yaml',
  'axios',
  '@modelcontextprotocol/sdk',
  '@commander-js/extra-typings@12.1.0',
  'commander@12.1.0',
  '@growthbook/growthbook',
  'semver',
  'execa',
  'shell-quote',
  'signal-exit',
  'proper-lockfile',
  'p-map',
  'usehooks-ts',
  'marked',
  'diff',
  'ignore',
  'lru-cache',
  'jsonc-parser@3.2.1',
  'picomatch',
  'fuse.js',
  'chokidar',
  'ws',
  'undici',
  'qrcode',
  'asciichart',
  'bidi-js',
  'xss',
  'turndown',
  'tree-kill',
  '@anthropic-ai/mcpb',
  'fflate',
  'https-proxy-agent',
  '@opentelemetry/api',
  '@opentelemetry/api-logs',
  '@opentelemetry/core',
  '@opentelemetry/exporter-logs-otlp-grpc',
  '@opentelemetry/exporter-logs-otlp-http',
  '@opentelemetry/exporter-logs-otlp-proto',
  '@opentelemetry/exporter-metrics-otlp-grpc',
  '@opentelemetry/exporter-metrics-otlp-http',
  '@opentelemetry/exporter-metrics-otlp-proto',
  '@opentelemetry/exporter-prometheus',
  '@opentelemetry/exporter-trace-otlp-grpc',
  '@opentelemetry/exporter-trace-otlp-http',
  '@opentelemetry/exporter-trace-otlp-proto',
  '@opentelemetry/resources',
  '@opentelemetry/sdk-logs',
  '@opentelemetry/sdk-metrics',
  '@opentelemetry/sdk-trace-base',
  '@opentelemetry/semantic-conventions',
  'vscode-jsonrpc',
  'vscode-languageserver-protocol',
  'vscode-languageserver-types',
  'color-diff-napi',
  '@anthropic-ai/sandbox-runtime',
  'esbuild@0.27.4',
  'typescript@6.0.2',
]

const EXTERNAL = [
  'bun:*',
  '@ant/*',
  '@commander-js/extra-typings',
  '@commander-js/extra-typings/*',
  'commander',
  'commander/*',
  'execa',
  'execa/*',
  'cross-spawn',
  'cross-spawn/*',
  'axios',
  'axios/*',
  'form-data',
  'combined-stream',
  'delayed-stream',
  'follow-redirects',
  'proxy-from-env',
  'https-proxy-agent',
  'https-proxy-agent/*',
  'debug',
  'debug/*',
  'agent-base',
  'agent-base/*',
  '@opentelemetry/*',
  'tree-kill',
  'tree-kill/*',
  '@anthropic-ai/sandbox-runtime',
  '@anthropic-ai/sandbox-runtime/*',
  'stack-utils',
  'stack-utils/*',
  'audio-capture-napi',
  'audio-capture.node',
  'image-processor-napi',
  'modifiers-napi',
  'url-handler-napi',
  'sharp',
  '@anthropic-ai/bedrock-sdk',
  '@anthropic-ai/vertex-sdk',
  '@anthropic-ai/foundry-sdk',
  '@aws-sdk/*',
  '@azure/identity',
  '@smithy/*',
  'google-auth-library',
]

const MACROS = {
  'MACRO.VERSION_CHANGELOG': "''",
  'MACRO.FEEDBACK_CHANNEL_URL':
    "'https://github.com/anthropics/claude-code/issues'",
  'MACRO.ISSUES_EXPLAINER_URL':
    "'https://github.com/anthropics/claude-code/issues/new/choose'",
  'MACRO.FEEDBACK_CHANNEL':
    "'https://github.com/anthropics/claude-code/issues'",
  'MACRO.ISSUES_EXPLAINER':
    "'https://github.com/anthropics/claude-code/issues/new/choose'",
  'MACRO.NATIVE_PACKAGE_URL': "'@anthropic-ai/claude-code'",
  'MACRO.PACKAGE_URL': "'@anthropic-ai/claude-code'",
  'MACRO.BUILD_TIME': "''",
  'MACRO.VERSION': `'${VERSION}'`,
}

async function exists(path) {
  try {
    await stat(path)
    return true
  } catch {
    return false
  }
}

async function* walk(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.isDirectory() && entry.name !== 'node_modules') yield* walk(path)
    else yield path
  }
}

function installRuntimePackages() {
  console.log('Installing local runtime dependencies...')
  const bundledNpmCli = join(
    dirname(process.execPath),
    'node_modules',
    'npm',
    'bin',
    'npm-cli.js',
  )
  const npmExecPath =
    process.env.npm_execpath && process.env.npm_execpath.endsWith('.js')
      ? process.env.npm_execpath
      : existsSync(bundledNpmCli)
        ? bundledNpmCli
        : null

  const npmCommand = npmExecPath ? process.execPath : 'npm'
  const npmArgs = npmExecPath ? [npmExecPath] : []
  execFileSync(
    npmCommand,
    [
      ...npmArgs,
      'install',
      '--no-save',
      '--package-lock=false',
      '--no-audit',
      '--no-fund',
      ...RUNTIME_PACKAGES,
    ],
    { cwd: ROOT, stdio: 'inherit', shell: false },
  )
}

async function writeFileEnsured(path, content) {
  await mkdir(dirname(path), { recursive: true })
  await writeFile(path, content, 'utf8')
}

async function restoreRuntimeStubs() {
  console.log('Restoring local runtime stubs...')
  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/claude-for-chrome-mcp/package.json'),
    JSON.stringify(
      {
        name: '@ant/claude-for-chrome-mcp',
        version: '0.0.0-stub',
        type: 'module',
        exports: { '.': './index.js' },
      },
      null,
      2,
    ) + '\n',
  )
  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/claude-for-chrome-mcp/index.js'),
    `export const BROWSER_TOOLS = [];\n\nexport function createClaudeForChromeMcpServer() {\n  return { connect: async () => {}, setRequestHandler: () => {} };\n}\n`,
  )

  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/computer-use-mcp/package.json'),
    JSON.stringify(
      {
        name: '@ant/computer-use-mcp',
        version: '0.0.0-stub',
        type: 'module',
        exports: {
          '.': './index.js',
          './types': './types.js',
          './sentinelApps': './sentinelApps.js',
        },
      },
      null,
      2,
    ) + '\n',
  )
  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/computer-use-mcp/index.js'),
    `export const DEFAULT_GRANT_FLAGS = {};\nexport const API_RESIZE_PARAMS = {};\nexport function buildComputerUseTools() { return []; }\nexport function bindSessionContext(value) { return value; }\nexport function createComputerUseMcpServer() {\n  return { connect: async () => {}, setRequestHandler: () => {} };\n}\nexport function targetImageSize(width, height) { return [width, height]; }\n`,
  )
  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/computer-use-mcp/types.js'),
    'export const DEFAULT_GRANT_FLAGS = {};\n',
  )
  await writeFileEnsured(
    join(ROOT, 'node_modules/@ant/computer-use-mcp/sentinelApps.js'),
    'export function getSentinelCategory() { return undefined; }\n',
  )

  for (const pkg of ['computer-use-input', 'computer-use-swift']) {
    await writeFileEnsured(
      join(ROOT, `node_modules/@ant/${pkg}/package.json`),
      JSON.stringify(
        {
          name: `@ant/${pkg}`,
          version: '0.0.0-stub',
          type: 'module',
          exports: { '.': './index.js' },
        },
        null,
        2,
      ) + '\n',
    )
    await writeFileEnsured(
      join(ROOT, `node_modules/@ant/${pkg}/index.js`),
      'export const isSupported = false;\n',
    )
  }

  await writeFileEnsured(
    join(ROOT, 'node_modules/color-diff-napi/package.json'),
    JSON.stringify(
      {
        name: 'color-diff-napi',
        version: '0.0.0-stub',
        type: 'module',
        exports: { '.': './index.js' },
      },
      null,
      2,
    ) + '\n',
  )
  await writeFileEnsured(
    join(ROOT, 'node_modules/color-diff-napi/index.js'),
    `export class ColorDiff {\n  render() { return []; }\n}\nexport class ColorFile {}\nexport function getSyntaxTheme() { return undefined; }\n`,
  )
}

async function transformSource() {
  await rm(BUILD, { recursive: true, force: true })
  await mkdir(BUILD, { recursive: true })
  await cp(join(ROOT, 'src'), join(BUILD, 'src'), { recursive: true })

  let transformed = 0
  const macroEntries = Object.entries(MACROS).sort(
    ([a], [b]) => b.length - a.length,
  )

  for await (const file of walk(join(BUILD, 'src'))) {
    if (!/\.[tj]sx?$/.test(file)) continue
    let source = await readFile(file, 'utf8')
    const original = source

    source = source.replace(
      /import\s*\{\s*feature\s*\}\s*from\s*['"]bun:bundle['"];?\n?/g,
      '// feature() replaced with false at build time\n',
    )
    source = source.replace(
      /\bfeature\s*\(\s*['"][^'"]+['"]\s*,?\s*\)/gs,
      'false',
    )
    for (const [macro, replacement] of macroEntries) {
      source = source.replaceAll(macro, replacement)
    }
    source = source.replace(/import\s*['"][.\/]*global\.d\.ts['"];?\n?/g, '')
    source = source.replaceAll(`'${VERSION}'_CHANGELOG`, "''")

    if (source !== original) {
      await writeFile(file, source, 'utf8')
      transformed++
    }
  }

  await writeFile(
    ENTRY,
    `#!/usr/bin/env node\nimport './src/entrypoints/cli.tsx'\n`,
    'utf8',
  )
  console.log(`Prepared build-src (${transformed} transformed files).`)
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function cleanExportName(raw) {
  let name = raw.trim().replace(/^type\s+/, '').trim()
  if (!name) return null
  if (name.includes(' as ')) name = name.split(/\s+as\s+/).pop().trim()
  name = name.split(':')[0].trim()
  return /^[A-Za-z_$][\w$]*$/.test(name) ? name : null
}

async function extractImportedNames(importerFile, specifier) {
  const names = new Set()
  const file = join(ROOT, importerFile)
  if (!(await exists(file))) return names
  const source = await readFile(file, 'utf8')
  const spec = escapeRegExp(specifier)
  for (const regex of [
    new RegExp(`import\\s*\\{([\\s\\S]*?)\\}\\s*from\\s*['"]${spec}['"]`, 'g'),
    new RegExp(`export\\s*\\{([\\s\\S]*?)\\}\\s*from\\s*['"]${spec}['"]`, 'g'),
  ]) {
    let match
    while ((match = regex.exec(source))) {
      for (const part of match[1].split(',')) {
        const name = cleanExportName(part)
        if (name) names.add(name)
      }
    }
  }
  return names
}

async function writeBuildStub(target, names = new Set()) {
  await mkdir(dirname(target), { recursive: true })
  if (target.endsWith('.json')) {
    if (!(await exists(target))) await writeFile(target, '{}\n', 'utf8')
    return true
  }
  if (target.endsWith('.md') || target.endsWith('.txt')) {
    if (!(await exists(target))) await writeFile(target, '', 'utf8')
    return true
  }
  if (target.endsWith('.d.ts')) {
    if (!(await exists(target))) await writeFile(target, 'export {}\n', 'utf8')
    return true
  }

  const previous = (await exists(target)) ? await readFile(target, 'utf8') : ''
  const allNames = new Set(names)
  for (const match of previous.matchAll(/export const ([A-Za-z_$][\w$]*)/g)) {
    allNames.add(match[1])
  }

  let body =
    '// Auto-generated temporary build stub.\nconst stub = undefined;\nexport default stub;\n'
  for (const name of [...allNames].sort()) body += `export const ${name} = stub;\n`

  if (body !== previous) await writeFile(target, body, 'utf8')
  return body !== previous
}

function resolveMissing(importerFile, specifier) {
  const importerAbs = join(ROOT, importerFile)
  if (specifier.startsWith('.')) return resolve(dirname(importerAbs), specifier)
  if (specifier.startsWith('src/')) return join(BUILD, specifier)
  return null
}

async function buildDist() {
  const esbuild = await import('esbuild')
  await rm(DIST, { recursive: true, force: true })

  const buildOptions = {
    entryPoints: [ENTRY],
    bundle: true,
    splitting: true,
    platform: 'node',
    target: 'node18',
    format: 'esm',
    banner: {
      js:
        "import { createRequire as __claudeLocalCreateRequire } from 'node:module';\n" +
        'const require = __claudeLocalCreateRequire(import.meta.url);\n',
    },
    outdir: DIST,
    entryNames: 'cli',
    chunkNames: 'chunks/[name]-[hash]',
    external: EXTERNAL,
    allowOverwrite: true,
    logLevel: 'silent',
    sourcemap: true,
    loader: { '.md': 'text', '.txt': 'text' },
    tsconfigRaw: {
      compilerOptions: {
        target: 'ES2022',
        module: 'ESNext',
        moduleResolution: 'bundler',
        esModuleInterop: true,
        allowSyntheticDefaultImports: true,
        jsx: 'react-jsx',
        baseUrl: BUILD,
        paths: { 'src/*': ['src/*'] },
        resolveJsonModule: true,
      },
    },
  }

  for (let round = 1; round <= 12; round++) {
    try {
      await esbuild.build(buildOptions)
      const { size } = await stat(join(DIST, 'cli.js'))
      console.log(`Built dist/cli.js (${(size / 1024).toFixed(1)}KB entry).`)
      return
    } catch (error) {
      let stubUpdates = 0
      const otherErrors = []
      for (const err of error.errors ?? []) {
        const missing = /^Could not resolve "([^"]+)"$/.exec(err.text ?? '')
        if (missing && err.location?.file) {
          const specifier = missing[1]
          const target = resolveMissing(err.location.file, specifier)
          if (target && target.startsWith(BUILD)) {
            const names = await extractImportedNames(err.location.file, specifier)
            if (await writeBuildStub(target, names)) stubUpdates++
            continue
          }
        }

        const noExport =
          /^No matching export in "([^"]+)" for import "([^"]+)"$/.exec(
            err.text ?? '',
          )
        if (noExport) {
          const target = isAbsolute(noExport[1])
            ? noExport[1]
            : join(ROOT, noExport[1])
          if (target.startsWith(BUILD)) {
            if (await writeBuildStub(target, new Set([noExport[2]]))) {
              stubUpdates++
            }
            continue
          }
        }

        otherErrors.push(
          `${err.text} at ${err.location?.file}:${err.location?.line}:${err.location?.column}`,
        )
      }

      if (otherErrors.length || stubUpdates === 0) {
        throw new Error(otherErrors.slice(0, 20).join('\n') || error.message)
      }
      console.log(`Build round ${round}: wrote ${stubUpdates} temporary stubs.`)
    }
  }
  throw new Error('Build failed after all stub rounds.')
}

installRuntimePackages()
await restoreRuntimeStubs()
await transformSource()
await buildDist()
console.log('Local setup complete.')
