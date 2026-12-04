import { z } from 'zod'

const optionalString = z.string().optional()

/** Fields safe to ship in the public frontend bundle. */
export const PublicAuthConfigSchema = z.object({
  site: z.object({
    name: optionalString,
    organization_name: optionalString,
    group_name: optionalString,
    copyright: optionalString,
  }),
  ui: z.object({
    force_theme: optionalString,
    force_locale: optionalString,
  }),
  mail: z.object({
    enabled: z.boolean().optional(),
  }),
  externalUserInfoEnabled: z.boolean(),
})

export type PublicAuthConfig = z.infer<typeof PublicAuthConfigSchema>

/** Server-only keys. If any of these appear in the public bundle, the build fails. */
export const SERVER_CONFIG_BUNDLE_MARKERS = [
  'SECRET_KEY',
  'SQLALCHEMY_DATABASE_URI',
  'SQLALCHEMY_TRACK_MODIFICATIONS',
  'SESSION_COOKIE_NAME',
  'EXTERNAL_AUTH_PROVIDERS',
  'EXTERNAL_USER_INFO',
  'ACCOUNT_REGISTER',
  'DETECT_REQUEST_REGIONS',
  'MAX_CONTENT_LENGTH',
  'mail_catcher',
  'mock_folder',
] as const

const MIN_SERVER_ONLY_STRING_LENGTH = 8

export type ServerOnlyConfigString = {
  path: string
  value: string
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function readOptionalString(value: unknown): string | undefined {
  return typeof value === 'string' ? value : undefined
}

function readOptionalBoolean(value: unknown): boolean | undefined {
  return typeof value === 'boolean' ? value : undefined
}

function definedStrings(fields: Record<string, string | undefined>): Record<string, string> {
  return Object.fromEntries(
    Object.entries(fields).filter((entry): entry is [string, string] => entry[1] !== undefined),
  )
}

export function hasExternalUserInfoSources(sources: unknown): boolean {
  if (!Array.isArray(sources)) {
    return false
  }
  return sources.some((entry: unknown) => {
    if (!isRecord(entry)) {
      return false
    }
    const sourceType = entry.type
    return typeof sourceType === 'string' && sourceType.trim().length > 0
  })
}

/** Copy only public fields. Server secrets must never be returned from here. */
export function extractPublicConfig(raw: unknown): PublicAuthConfig {
  const root = isRecord(raw) ? raw : {}
  const site = isRecord(root.SITE) ? root.SITE : {}
  const ui = isRecord(root.UI) ? root.UI : {}
  const mail = isRecord(root.MAIL) ? root.MAIL : {}
  const mailEnabled = readOptionalBoolean(mail.enabled)

  return PublicAuthConfigSchema.parse({
    site: definedStrings({
      name: readOptionalString(site.name),
      organization_name: readOptionalString(site.organization_name),
      group_name: readOptionalString(site.group_name),
      copyright: readOptionalString(site.copyright),
    }),
    ui: definedStrings({
      force_theme: readOptionalString(ui.force_theme),
      force_locale: readOptionalString(ui.force_locale),
    }),
    mail: mailEnabled === undefined ? {} : { enabled: mailEnabled },
    externalUserInfoEnabled: hasExternalUserInfoSources(root.EXTERNAL_USER_INFO),
  })
}

function publicStrings(config: PublicAuthConfig): string[] {
  return [
    config.site.name,
    config.site.organization_name,
    config.site.group_name,
    config.site.copyright,
    config.ui.force_theme,
    config.ui.force_locale,
  ].filter((value): value is string => typeof value === 'string' && value.length > 0)
}

/** String values from server config that are not part of the public subset. */
export function collectServerOnlyStrings(
  raw: unknown,
  extracted: PublicAuthConfig,
): ServerOnlyConfigString[] {
  const allowed = publicStrings(extracted)
  const found: ServerOnlyConfigString[] = []

  const walk = (value: unknown, path: string): void => {
    if (typeof value === 'string') {
      if (value.length < MIN_SERVER_ONLY_STRING_LENGTH) {
        return
      }
      if (allowed.includes(value) || allowed.some((pub) => pub.includes(value))) {
        return
      }
      found.push({ path: path || '(root)', value })
      return
    }
    if (Array.isArray(value)) {
      value.forEach((entry: unknown, index: number) => {
        walk(entry, `${path}[${index}]`)
      })
      return
    }
    if (isRecord(value)) {
      for (const [key, entry] of Object.entries(value)) {
        walk(entry, path ? `${path}.${key}` : key)
      }
    }
  }

  walk(raw, '')
  return found
}

/**
 * Return a description of the leak when `bundleText` contains server config.
 * Values that already appear in client source are skipped so UI copy is not treated as a secret.
 */
export function findServerConfigLeak(
  bundleText: string,
  raw: unknown,
  clientSource: string,
): string | null {
  for (const marker of SERVER_CONFIG_BUNDLE_MARKERS) {
    if (bundleText.includes(marker)) {
      return `marker ${marker}`
    }
  }
  const extracted = extractPublicConfig(raw)
  for (const secret of collectServerOnlyStrings(raw, extracted)) {
    if (clientSource.includes(secret.value)) {
      continue
    }
    if (bundleText.includes(secret.value)) {
      return secret.path
    }
  }
  return null
}

export function renderPublicConfigModule(raw: unknown): string {
  return `export default ${JSON.stringify(extractPublicConfig(raw))}\n`
}
