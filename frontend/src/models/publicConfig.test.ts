import { describe, expect, it } from 'vitest'

import {
  extractPublicConfig,
  findServerConfigLeak,
  renderPublicConfigModule,
} from '@/models/publicConfig'

const serverConfig = {
  SECRET_KEY: 'super-secret-key-value',
  SQLALCHEMY_DATABASE_URI: 'postgresql://auth:db-password@db/auth',
  SQLALCHEMY_TRACK_MODIFICATIONS: false,
  SESSION_COOKIE_NAME: 'idm_session',
  MAX_CONTENT_LENGTH: 262144,
  MAIL: {
    enabled: false,
    display_name: 'Identity',
    from: 'noreply@example.com',
    reply_to: 'reply@example.com',
    mock_folder: '/tmp/mailbox',
  },
  SITE: {
    name: 'Identity',
    root_url: 'http://localhost:8080',
    base_url: '/',
    behind_proxy: true,
    organization_name: 'Default Organization',
    group_name: 'Default Group',
    copyright: 'Copyright Example',
  },
  ADMIN: {
    name: 'admin',
    password: 'admin-password-value',
    email: 'admin@example.com',
  },
  UPLOAD: {
    root_folder: 'upload',
  },
  UI: {
    force_theme: 'dark',
    force_locale: 'zh-Hans',
    internal_note: 'do-not-ship-this-note',
  },
  EXTERNAL_USER_INFO: [
    {
      id: 'local_pwd_agent',
      type: 'pwd_agent',
      host: 'pwd.internal',
      port: 6391,
      token: 'pwd-agent-token-value',
    },
  ],
  EXTERNAL_AUTH_PROVIDERS: [
    {
      type: 'kerberos',
      endpoint_url: 'krbtgt/EXAMPLE.COM',
    },
  ],
  IP_CHECK: {
    url: 'http://127.0.0.1:6373',
    secret: 'ip-check-secret-value',
  },
  CAPTCHA: {
    enabled: true,
    service_url: 'http://recaptcha:8090',
    secret: 'captcha-shared-secret',
  },
}

describe('extractPublicConfig', () => {
  it('keeps only public site, ui, and mail fields', () => {
    expect(extractPublicConfig(serverConfig)).toEqual({
      site: {
        name: 'Identity',
        organization_name: 'Default Organization',
        group_name: 'Default Group',
        copyright: 'Copyright Example',
      },
      ui: {
        force_theme: 'dark',
        force_locale: 'zh-Hans',
      },
      mail: {
        enabled: false,
      },
      externalUserInfoEnabled: true,
    })
  })

  it('does not serialize secrets into the public module', () => {
    const rendered = renderPublicConfigModule(serverConfig)
    expect(rendered).not.toContain('super-secret-key-value')
    expect(rendered).not.toContain('db-password')
    expect(rendered).not.toContain('admin-password-value')
    expect(rendered).not.toContain('admin@example.com')
    expect(rendered).not.toContain('noreply@example.com')
    expect(rendered).not.toContain('captcha-shared-secret')
    expect(rendered).not.toContain('ip-check-secret-value')
    expect(rendered).not.toContain('pwd-agent-token-value')
    expect(rendered).not.toContain('pwd.internal')
    expect(rendered).not.toContain('SECRET_KEY')
    expect(rendered).not.toContain('root_url')
    expect(rendered).not.toContain('do-not-ship-this-note')
    expect(JSON.parse(rendered.replace('export default ', '').trim())).toMatchObject({
      site: { name: 'Identity' },
      mail: { enabled: false },
      externalUserInfoEnabled: true,
    })
  })

  it('treats missing or empty external user info as disabled', () => {
    expect(extractPublicConfig({}).externalUserInfoEnabled).toBe(false)
    expect(
      extractPublicConfig({
        EXTERNAL_USER_INFO: [{ type: '  ' }, { host: 'only-host' }],
      }).externalUserInfoEnabled,
    ).toBe(false)
  })

  it('ignores a non-boolean mail enabled flag', () => {
    expect(extractPublicConfig({ MAIL: { enabled: 'true' } }).mail.enabled).toBeUndefined()
  })

  it('returns an empty public config for non-objects', () => {
    expect(extractPublicConfig(null)).toEqual({
      site: {},
      ui: {},
      mail: {},
      externalUserInfoEnabled: false,
    })
  })
})

describe('findServerConfigLeak', () => {
  it('flags a bundle that contains the server config document', () => {
    const leak = findServerConfigLeak(JSON.stringify(serverConfig), serverConfig, '')
    expect(leak).toBe('marker SECRET_KEY')
  })

  it('flags a leaked secret value that is not part of client source', () => {
    const leak = findServerConfigLeak(
      `const label = "admin-password-value"`,
      serverConfig,
      'const label = "Password"',
    )
    expect(leak).toBe('ADMIN.password')
  })

  it('ignores a server string that already exists in client source', () => {
    const leak = findServerConfigLeak(
      'contact noreply@example.com',
      serverConfig,
      'contact noreply@example.com',
    )
    expect(leak).toBeNull()
  })

  it('allows the public subset in the bundle', () => {
    const leak = findServerConfigLeak(renderPublicConfigModule(serverConfig), serverConfig, '')
    expect(leak).toBeNull()
  })
})
