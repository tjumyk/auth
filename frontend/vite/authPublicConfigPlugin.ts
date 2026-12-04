import fs from 'node:fs'
import path from 'node:path'
import type { Plugin } from 'vite'

import {
  findServerConfigLeak,
  renderPublicConfigModule,
} from '../src/models/publicConfig'

const VIRTUAL_ID = '\0virtual:auth-public-config'
export const VIRTUAL_REQUEST = 'virtual:auth-public-config'

const CONFIG_CANDIDATES = ['config.json', 'config.prod.json', 'config.example.json'] as const

export type LoadedServerConfig = {
  path: string | null
  raw: unknown
}

export function readServerConfigFile(repoRoot: string): LoadedServerConfig {
  for (const name of CONFIG_CANDIDATES) {
    const fullPath = path.join(repoRoot, name)
    if (!fs.existsSync(fullPath)) {
      continue
    }
    let text: string
    try {
      text = fs.readFileSync(fullPath, 'utf8')
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : 'unknown error'
      throw new Error(`Failed to read ${name}: ${message}`)
    }
    try {
      return { path: fullPath, raw: JSON.parse(text) as unknown }
    } catch {
      throw new Error(`Failed to parse ${name} as JSON`)
    }
  }
  return { path: null, raw: undefined }
}

export function isForbiddenServerConfigPath(repoRoot: string, resolvedPath: string): boolean {
  const root = path.resolve(repoRoot)
  const resolved = path.resolve(resolvedPath)
  const dir = path.dirname(resolved)
  const base = path.basename(resolved)
  if (dir === root && (CONFIG_CANDIDATES as readonly string[]).includes(base)) {
    return true
  }
  const envDirs = new Set([root, path.join(root, 'frontend')])
  if (!envDirs.has(dir)) {
    return false
  }
  if (base === '.env') {
    return true
  }
  return base.startsWith('.env.') && base !== '.env.example'
}

export function resolveConfigImportPath(source: string, importer: string | undefined): string | null {
  const clean = source.split('?')[0]?.split('#')[0] ?? ''
  if (!clean || clean === VIRTUAL_REQUEST) {
    return null
  }
  if (path.isAbsolute(clean)) {
    return path.normalize(clean)
  }
  if (!importer || !clean.startsWith('.')) {
    return null
  }
  const importerPath = importer.split('?')[0] ?? importer
  return path.normalize(path.resolve(path.dirname(importerPath), clean))
}

function loadClientSource(repoRoot: string): string {
  const srcRoot = path.join(repoRoot, 'frontend', 'src')
  const parts: string[] = []
  const stack = [srcRoot]
  while (stack.length > 0) {
    const current = stack.pop()
    if (!current || !fs.existsSync(current)) {
      continue
    }
    for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
      const full = path.join(current, entry.name)
      if (entry.isDirectory()) {
        if (entry.name !== 'node_modules') {
          stack.push(full)
        }
        continue
      }
      if (entry.name.endsWith('.test.ts') || entry.name.endsWith('.test.tsx')) {
        continue
      }
      if (/\.(?:tsx?|jsx?|css|html)$/.test(entry.name)) {
        parts.push(fs.readFileSync(full, 'utf8'))
      }
    }
  }
  return parts.join('\n')
}

function outputText(output: { type: string; code?: string; source?: string | Uint8Array }): string | null {
  if (output.type === 'chunk' && typeof output.code === 'string') {
    return output.code
  }
  if (output.type === 'asset' && typeof output.source === 'string') {
    return output.source
  }
  return null
}

/**
 * Expose a public config subset to the client and refuse to bundle server config files.
 * The virtual module is generated in Node; secret fields never enter the module graph.
 */
export function authPublicConfigPlugin(repoRoot: string): Plugin {
  const loaded = (): LoadedServerConfig => readServerConfigFile(repoRoot)
  return {
    name: 'auth-public-config',
    enforce: 'pre',
    resolveId(source, importer) {
      if (source === VIRTUAL_REQUEST) {
        return VIRTUAL_ID
      }
      const resolved = resolveConfigImportPath(source, importer)
      if (resolved && isForbiddenServerConfigPath(repoRoot, resolved)) {
        this.error(
          `Refusing to bundle ${source}. Server config must not be imported by client code. ` +
            'Use virtual:auth-public-config for the public subset.',
        )
      }
      return null
    },
    load(id) {
      if (id !== VIRTUAL_ID) {
        return null
      }
      // Do not addWatchFile(config.json). Vite treats files added during load() as imports
      // and would pull the server config into the module graph.
      return renderPublicConfigModule(loaded().raw)
    },
    configureServer(server) {
      const configPath = loaded().path
      if (!configPath) {
        return
      }
      server.watcher.add(configPath)
      server.watcher.on('change', (changed: string) => {
        if (path.resolve(changed) !== path.resolve(configPath)) {
          return
        }
        const moduleNode = server.moduleGraph.getModuleById(VIRTUAL_ID)
        if (!moduleNode) {
          return
        }
        server.moduleGraph.invalidateModule(moduleNode)
        server.ws.send({ type: 'full-reload' })
      })
    },
    generateBundle(_options, bundle) {
      const config = loaded()
      const clientSource = loadClientSource(repoRoot)
      for (const [fileName, output] of Object.entries(bundle)) {
        const text = outputText(output)
        if (text === null) {
          continue
        }
        const leak = findServerConfigLeak(text, config.raw, clientSource)
        if (leak) {
          this.error(
            `Public bundle ${fileName} contains server configuration (${leak}). ` +
              'Only the public config subset may be shipped to the browser.',
          )
        }
      }
    },
  }
}
