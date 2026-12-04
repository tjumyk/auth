import publicAuthConfig from 'virtual:auth-public-config'

/** True when server config defines at least one external user info source (e.g. pwd_agent). */
export const externalUserInfoEnabled = publicAuthConfig.externalUserInfoEnabled
