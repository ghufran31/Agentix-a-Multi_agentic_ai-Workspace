import axios from "axios"

const ACCESS_KEY = "agentix.access"
const REFRESH_KEY = "agentix.refresh"

export function createSessionClient(baseURL, storage) {
  const defaults = { baseURL, timeout: 12000, headers: { Accept: "application/json" } }
  const api = axios.create(defaults)
  const publicApi = axios.create(defaults)
  let generation = 0
  let pendingRefresh = null
  let onSessionExpired = () => {}

  const tokenStorage = {
    getAccess: () => storage.getItem(ACCESS_KEY),
    getRefresh: () => storage.getItem(REFRESH_KEY),
    setTokens(access, refresh) {
      storage.setItem(ACCESS_KEY, access)
      storage.setItem(REFRESH_KEY, refresh)
    },
    clear() {
      storage.removeItem(ACCESS_KEY)
      storage.removeItem(REFRESH_KEY)
    },
  }

  function startSession(access, refresh) {
    generation += 1
    tokenStorage.setTokens(access, refresh)
  }

  function clearSession() {
    generation += 1
    tokenStorage.clear()
  }

  function invalidate(version) {
    if (version !== generation) return
    clearSession()
    onSessionExpired()
  }

  function assertCurrent(version) {
    if (version !== generation) throw new axios.CanceledError("Session changed")
  }

  function refreshSession(refresh, version) {
    if (pendingRefresh?.version === version) return pendingRefresh.promise
    const promise = publicApi.post("/api/v1/accounts/token/refresh/", { refresh }).then(({ data }) => {
      if (!validTokens(data)) {
        invalidate(version)
        throw new Error("The server returned an invalid session.")
      }
      if (version === generation) tokenStorage.setTokens(data.access, data.refresh)
      return data
    }).catch((error) => {
      if ([400, 401, 403].includes(error.response?.status)) {
        // Another tab may already have rotated this token.
        if (version === generation && tokenStorage.getRefresh() !== refresh && tokenStorage.getAccess()) {
          return { access: tokenStorage.getAccess(), refresh: tokenStorage.getRefresh() }
        }
        invalidate(version)
      }
      throw error
    }).finally(() => {
      if (pendingRefresh?.promise === promise) pendingRefresh = null
    })
    pendingRefresh = { version, promise }
    return promise
  }

  async function endSession() {
    const pending = pendingRefresh?.version === generation ? pendingRefresh.promise : null
    let refresh = tokenStorage.getRefresh()
    clearSession()
    if (pending) {
      try {
        refresh = (await pending).refresh
      } catch {
        // Attempt to revoke the previously stored token if rotation failed.
      }
    }
    if (refresh) await publicApi.post("/api/v1/accounts/logout/", { refresh })
  }

  api.interceptors.request.use((config) => {
    if (config.sessionGeneration != null) assertCurrent(config.sessionGeneration)
    config.sessionGeneration = generation
    config.sentAccessToken = tokenStorage.getAccess()
    if (config.sentAccessToken) config.headers.Authorization = `Bearer ${config.sentAccessToken}`
    return config
  })

  api.interceptors.response.use((response) => {
    assertCurrent(response.config.sessionGeneration)
    return response
  }, async (error) => {
    const original = error.config
    if (!original || error.response?.status !== 401) throw error
    const version = original.sessionGeneration
    assertCurrent(version)
    if (original._retry) {
      invalidate(version)
      throw error
    }
    const access = tokenStorage.getAccess()
    const refresh = tokenStorage.getRefresh()
    if (!refresh) {
      invalidate(version)
      throw error
    }
    original._retry = true
    if (!access || access === original.sentAccessToken) await refreshSession(refresh, version)
    assertCurrent(version)
    return api(original)
  })

  return {
    api, publicApi, tokenStorage, startSession, clearSession, endSession,
    onExpired: (callback) => { onSessionExpired = callback },
  }
}

export function validTokens(data) {
  return typeof data?.access === "string" && Boolean(data.access) &&
    typeof data.refresh === "string" && Boolean(data.refresh)
}

export const sessionClient = typeof window === "undefined" ? null : createSessionClient(
  import.meta.env?.VITE_API_BASE_URL || "", window.localStorage
)
export const { api, publicApi, tokenStorage } = sessionClient ?? {}
