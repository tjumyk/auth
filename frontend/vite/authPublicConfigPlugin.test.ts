import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

import { afterEach, describe, expect, it } from 'vitest'

import {
  isForbiddenServerConfigPath,
  readServerConfigFile,
  resolveConfigImportPath,
} from './authPublicConfigPlugin'

const tempDirs: string[] = []

afterEach(() => {
  for (const dir of tempDirs.splice(0)) {
    fs.rmSync(dir, { recursive: true, force: true })
  }
})

function makeRepo(): string {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'auth-public-config-'))
  tempDirs.push(dir)
  return dir
}

describe('isForbiddenServerConfigPath', () => {
  it('blocks repo-root server config and env files', () => {
    const root = '/repo'
    expect(isForbiddenServerConfigPath(root, '/repo/config.json')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/config.prod.json')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/config.example.json')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/.env')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/.env.production')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/frontend/.env')).toBe(true)
    expect(isForbiddenServerConfigPath(root, '/repo/.env.example')).toBe(false)
    expect(isForbiddenServerConfigPath(root, '/repo/frontend/.env.example')).toBe(false)
    expect(isForbiddenServerConfigPath(root, '/repo/frontend/package.json')).toBe(false)
  })
})

describe('resolveConfigImportPath', () => {
  it('resolves a relative config import from a client module', () => {
    expect(
      resolveConfigImportPath(
        '../../../config.json?raw',
        '/repo/frontend/src/models/siteConfig.ts',
      ),
    ).toBe('/repo/config.json')
  })

  it('ignores the public virtual module', () => {
    expect(resolveConfigImportPath('virtual:auth-public-config', undefined)).toBeNull()
  })
})

describe('readServerConfigFile', () => {
  it('prefers config.json and does not require the caller to receive secret fields', () => {
    const root = makeRepo()
    fs.writeFileSync(
      path.join(root, 'config.json'),
      JSON.stringify({
        SECRET_KEY: 'real-secret',
        SITE: { name: 'From file' },
      }),
    )
    fs.writeFileSync(
      path.join(root, 'config.example.json'),
      JSON.stringify({ SITE: { name: 'From example' } }),
    )
    const loaded = readServerConfigFile(root)
    expect(loaded.path).toBe(path.join(root, 'config.json'))
    expect(loaded.raw).toMatchObject({ SITE: { name: 'From file' } })
  })

  it('falls back to config.example.json', () => {
    const root = makeRepo()
    fs.writeFileSync(
      path.join(root, 'config.example.json'),
      JSON.stringify({ SITE: { name: 'From example' } }),
    )
    expect(readServerConfigFile(root).raw).toMatchObject({ SITE: { name: 'From example' } })
  })

  it('returns an empty config when no file exists', () => {
    expect(readServerConfigFile(makeRepo())).toEqual({ path: null, raw: undefined })
  })
})
